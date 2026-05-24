"""Planner engine orchestration: rules resolution, scope check, and tools."""

from __future__ import annotations

import logging
import json
from typing import Any, Optional

from src.planner.models import (
    PlannerForm,
    PlannerOutput,
    ScopeCheck,
    HackathonRules,
    Task,
    Dependency,
    Assignment,
    TimelineItem,
    ScheduleItem,
    RiskItem,
)
from src.planner.rules import RulesResolver

logger = logging.getLogger(__name__)


class PlannerEngine:
    """Orchestrates planning steps: resolve rules, persist them, run scope checks.

    The engine intentionally keeps generation deterministic and limited to scope
    checking. Idea edits are handled by a separate tool (outside this engine).
    """

    def __init__(self, rules_resolver: Optional[RulesResolver] = None, memory: Optional[object] = None, use_llm: bool = True) -> None:
        # Backward-compatible constructor: callers may pass an LLM-like object as the first arg.
        if rules_resolver is not None and not isinstance(rules_resolver, RulesResolver) and (hasattr(rules_resolver, "invoke") or callable(rules_resolver)):
            self.llm = rules_resolver
            self.rules_resolver = RulesResolver(rules_resolver)
        else:
            self.llm = None
            self.rules_resolver = rules_resolver if isinstance(rules_resolver, RulesResolver) else RulesResolver()
        self.use_llm = use_llm
        self.web_client = self._build_web_client()
        # Memory is optional and initialized lazily to avoid blocking tests on DB access.
        self.memory = memory

    def _build_web_client(self) -> Any:
        try:
            from src.assistant.web_tools import WebSearchClient

            return WebSearchClient()
        except Exception:
            class _NullWebClient:
                def search(self, query: str, max_results: int = 3):
                    return []

            return _NullWebClient()

    def _coerce_form(self, *args: Any) -> PlannerForm:
        if len(args) == 1 and isinstance(args[0], PlannerForm):
            return args[0]
        if len(args) == 3:
            rules, idea, team = args
            return PlannerForm(hackathon=rules, idea=idea, team=team)
        raise TypeError("generate_plan expects either a PlannerForm or (rules, idea, team).")

    def _generate_plan_via_llm(self, form: PlannerForm) -> PlannerOutput | None:
        if self.llm is None:
            return None
        prompt = (
            "You are a hackathon project planner. Return a JSON object with keys scope_check, tasks, "
            "dependencies, assignments, timeline, schedule, risks, and idea_updates.\n\n"
            f"Hackathon: {form.hackathon.model_dump()}\n"
            f"Idea: {form.idea.model_dump()}\n"
            f"Team: {form.team.model_dump()}\n"
        )
        try:
            if hasattr(self.llm, "invoke"):
                response = self.llm.invoke(prompt)
                content = getattr(response, "content", response)
            else:
                content = self.llm(prompt)
            payload = json.loads(str(content))
            return PlannerOutput.model_validate(payload)
        except Exception as exc:
            logger.info("LLM plan generation failed, falling back to heuristics: %s", exc)
            return None

    def generate_plan(self, *args: Any) -> PlannerOutput:
        """Resolve rules for the hackathon, persist if possible, and perform a scope check.

        Returns a minimal PlannerOutput containing only a scope check and empty lists
        for the other plan artifacts. This keeps the engine safe and deterministic.
        """
        form = self._coerce_form(*args)

        # Prefer an LLM-generated full plan when available for backward compatibility.
        llm_plan = self._generate_plan_via_llm(form)
        if llm_plan is not None:
            return llm_plan

        # Resolve rules (scrape /rules when a URL is present)
        rules: HackathonRules = self.rules_resolver.resolve(form=form)

        # Persist scraped rules back to memory if available
        try:
            if self.memory is not None and form.hackathon and form.hackathon.url:
                self.memory.upsert_rules(
                    url=form.hackathon.url,
                    rules_text=rules.rules_text or rules.description or "",
                    rules_url=rules.url or form.hackathon.url,
                )
        except Exception as exc:  # pragma: no cover - DB environments vary
            logger.warning("Failed to persist rules to memory: %s", exc)

        # Basic deterministic scope check
        time_available = float(form.team.total_available_hours) if form.team else 0.0
        time_required = float(rules.time_limit_hours or 0.0) or 72.0

        violations: list[str] = []
        if rules.team_size_limit and len(form.team.members) > rules.team_size_limit:
            violations.append(
                f"Team size ({len(form.team.members)}) exceeds limit of {rules.team_size_limit}."
            )

        # Check for obvious prohibitions mentioned in rules
        if rules.prohibited_tools:
            violations.append(f"Prohibited tools listed: {', '.join(rules.prohibited_tools)}")

        is_feasible = time_available >= time_required
        recommendation = "Focus on MVP and reduce scope to fit available time." if not is_feasible else "Proceed with MVP plan focusing on highest-impact features."

        scope = ScopeCheck(
            is_feasible=is_feasible,
            time_required_hours=time_required,
            time_available_hours=time_available,
            rule_violations=violations,
            report=(rules.brief or rules.description or "").strip(),
            mvp_focus=True,
            recommendation=recommendation,
            warnings=(getattr(rules, "warnings", []) or []),
        )

        output = PlannerOutput(scope_check=scope)
        # Backward-compatible convenience fields for older tests and callers
        tasks, _task_warnings = self.generate_tasks(form)
        dependencies, _dependency_warnings = self.list_dependencies(tasks)
        output.tasks = tasks
        output.dependencies = dependencies
        output.assignments = self.generate_assignments(form, output.tasks)
        output.timeline = self.build_timeline(form)
        output.schedule = self.build_schedule(form, output.tasks)
        output.risks = self.build_risks(form)
        return output

    def scope_check(self, form: PlannerForm) -> ScopeCheck:
        return self.generate_plan(form).scope_check

    def generate_tasks(self, form: PlannerForm) -> tuple[list[Task], list[str]]:
        idea = form.idea
        tasks = []
        features = list(getattr(idea, "core_features", []) or getattr(idea, "features", []) or [])
        if not features:
            features = [idea.one_liner or idea.name or "MVP"]
        for idx, feature in enumerate(features, start=1):
            tasks.append(
                Task(
                    id=f"t{idx}",
                    name=str(feature),
                    description=f"Deliver {feature}",
                    estimated_hours=3.0,
                    is_mvp=True,
                )
            )
        return tasks, []

    def list_dependencies(self, tasks: list[Task] | tuple[list[Task], list[str]]) -> tuple[list[Dependency], list[str]]:
        if isinstance(tasks, tuple):
            tasks = tasks[0]
        if len(tasks) < 2:
            return [], []
        deps = []
        for previous, current in zip(tasks, tasks[1:]):
            deps.append(Dependency(task_id=current.id, depends_on_task_id=previous.id, reason="Sequential MVP build"))
        return deps, []

    def generate_assignments(self, form: PlannerForm, tasks: list[Task]) -> list[Assignment]:
        members = list(getattr(form.team, "members", []) or [])
        if not members:
            return []
        assignments = []
        for idx, task in enumerate(tasks):
            member = members[idx % len(members)]
            assignments.append(
                Assignment(
                    task_id=task.id,
                    task_name=task.name,
                    member_name=member.name,
                    member_role=getattr(member, "role", ""),
                    estimated_hours=task.estimated_hours,
                    rationale="Round-robin assignment",
                )
            )
        return assignments

    def build_timeline(self, form: PlannerForm) -> list[TimelineItem]:
        tasks, _warnings = self.generate_tasks(form)
        return [
            TimelineItem(time_offset_hours=float(idx * 2), title=task.name, details=task.description, task_ids=[task.id], member_names=[])
            for idx, task in enumerate(tasks)
        ]

    def build_schedule(self, form: PlannerForm, tasks: list[Task]) -> list[ScheduleItem]:
        members = list(getattr(form.team, "members", []) or [])
        if not members:
            return []
        schedule = []
        for member in members:
            schedule.append(ScheduleItem(member_name=member.name, tasks_timeline=[task.name for task in tasks], time_window="Hackathon window", notes=[]))
        return schedule

    def build_risks(self, form: PlannerForm) -> list[RiskItem]:
        risks = []
        if form.hackathon.time_limit_hours and form.team.total_available_hours < form.hackathon.time_limit_hours:
            risks.append(RiskItem(name="Time pressure", description="Team hours are below the hackathon time limit.", mitigation="Cut scope to MVP."))
        return risks

    def _db_tool_get_rules(self, url: str) -> Optional[dict]:
        """Tool for the LLM to query persisted rules for a hackathon URL."""
        if not self.memory:
            return None
        try:
            hack = self.memory.get_hackathon(url)
            if not hack:
                return None
            return {
                "url": hack.url,
                "name": hack.name,
                "rules_text": hack.rules_text,
                "rules_url": hack.rules_url,
                "rules_last_scraped_at": hack.rules_last_scraped_at,
            }
        except Exception as exc:
            logger.warning("DB tool error fetching hackathon %s: %s", url, exc)
            return None

    def _web_search_tool(self, query: str, max_results: int = 3) -> str:
        try:
            results = self.web_client.search(query, max_results=max_results)
            if not results:
                return "No web search results found."
            snippets = [f"{r.title} — {r.url}" for r in results[:max_results]]
            return "\n".join(snippets)
        except Exception as exc:
            logger.info("Web search tool unavailable: %s", exc)
            return "Web search unavailable in this environment."

    def _invoke_llm(self, prompt: str) -> str:
        if self.llm is None:
            return ""
        if hasattr(self.llm, "invoke"):
            response = self.llm.invoke(prompt)
            return str(getattr(response, "content", response))
        return str(self.llm(prompt))

    def _run_react_chat(self, query: str, *, use_web_search: bool = True) -> str:
        tool_description = (
            "Available tools:\n"
            "- web_search(query): search the web for current or missing information.\n\n"
            "Use this format exactly when you need a tool:\n"
            "Thought: ...\n"
            "Action: web_search\n"
            "Action Input: <query>\n\n"
            "When you can answer directly, respond with:\n"
            "Final: <answer>"
        )

        scratchpad = ""
        for _ in range(2):
            prompt = (
                "You are a hackathon planner assistant. Decide whether you need the web_search tool. "
                "Think step by step, but only output the ReAct fields.\n\n"
                f"{tool_description}\n\n"
                f"User query: {query}\n\n"
                f"{scratchpad}"
            )
            llm_output = self._invoke_llm(prompt).strip()
            upper_output = llm_output.upper()

            if "FINAL:" in upper_output:
                final_index = upper_output.rfind("FINAL:")
                return llm_output[final_index + len("FINAL:"):].strip()

            action = ""
            action_input = query
            for line in llm_output.splitlines():
                stripped = line.strip()
                lower = stripped.lower()
                if lower.startswith("action:"):
                    action = stripped.split(":", 1)[1].strip().lower()
                elif lower.startswith("action input:"):
                    action_input = stripped.split(":", 1)[1].strip() or query

            if action == "web_search" and use_web_search:
                observation = self._web_search_tool(action_input, max_results=3)
                scratchpad = (
                    f"Thought: I should use the web_search tool.\n"
                    f"Action: web_search\n"
                    f"Action Input: {action_input}\n"
                    f"Observation: {observation}\n\n"
                )
                continue

            if "FINAL:" in upper_output:
                final_index = upper_output.rfind("FINAL:")
                return llm_output[final_index + len("FINAL:"):].strip()

        return self._invoke_llm(
            "You are a hackathon planner assistant. Answer the user's question clearly and concisely. "
            f"User query: {query}"
        )

    def chat(self, query: str, *, use_web_search: bool = True):
        """Lightweight chat wrapper that can call the web-search tool when available.

        The chat path now uses a small ReAct-style loop so the model can decide when
        to call ``web_search`` instead of the engine probing up front.
        """
        if self.llm is not None:
            try:
                return self._run_react_chat(query, use_web_search=use_web_search)
            except Exception as exc:
                logger.info("ReAct chat path unavailable: %s", exc)

        if use_web_search:
            try:
                result_text = self._web_search_tool(query, max_results=3)
                if result_text and not result_text.startswith("No web search results found"):
                    return "Search results:\n" + result_text
                return "No web search results found."
            except Exception as exc:
                logger.info("Web search unavailable: %s", exc)
                return "Web search unavailable in this environment."

        return "Web search disabled."


__all__ = ["PlannerEngine"]
