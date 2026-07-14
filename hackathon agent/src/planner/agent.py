"""Planner agent built with ``langchain_core`` runnables and a lightweight fallback.

The runnable path formats planner context and sends it through a chat model when
available. If no runnable-compatible model is available, the agent falls back to
``PlannerEngine.chat()``.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda, RunnablePassthrough

from src.planner.engine import PlannerEngine
from src.planner.models import PlannerForm, IdeaInput
from src.settings import Settings

logger = logging.getLogger(__name__)


class ToolUnavailableError(RuntimeError):
    pass


class PlannerAgent:
    """Planner wrapper that prefers a runnable chat chain when possible."""

    def __init__(self, engine: Optional[PlannerEngine] = None, llm: Optional[Any] = None):
        self.engine = engine or PlannerEngine()
        self.llm = llm or getattr(self.engine, "llm", None) or self._build_default_llm()
        self.chain = self._build_chain()
        self.active_form: Optional[PlannerForm] = None
        self.chat_history: list[dict[str, str]] = []

    def set_active_form(self, form: PlannerForm | dict | str | None) -> Optional[PlannerForm]:
        if form is None:
            return self.active_form

        if isinstance(form, PlannerForm):
            self.active_form = form
            return self.active_form

        try:
            payload = json.loads(form) if isinstance(form, str) else form
            self.active_form = PlannerForm.model_validate(payload)
            return self.active_form
        except Exception as exc:
            logger.warning("Unable to set active planner form: %s", exc)
            return self.active_form

    def _is_idea_followup(self, query: str) -> bool:
        text = query.lower().strip()
        if not text:
            return False

        idea_followup_markers = [
            "improve",
            "improvements",
            "suggest some improvements",
            "refine",
            "enhance",
            "better",
            "feedback",
            "critique",
            "revise",
            "idea",
            "project idea",
            "thoughts on the idea",
        ]
        return any(marker in text for marker in idea_followup_markers)


    def _summarize_active_idea(self) -> str:
        if self.active_form is None:
            return ""

        idea = self.active_form.idea
        sections = [
            f"Idea name: {idea.name}" if idea.name else "",
            f"One-liner: {idea.one_liner}" if idea.one_liner else "",
            f"Problem statement: {idea.problem_statement}" if idea.problem_statement else "",
            f"Target users: {', '.join(idea.target_users)}" if idea.target_users else "",
            f"Core features: {', '.join(idea.core_features)}" if idea.core_features else "",
            f"Non-goals: {', '.join(idea.non_goals)}" if idea.non_goals else "",
            f"Success criteria: {', '.join(idea.success_criteria)}" if idea.success_criteria else "",
            f"Constraints: {', '.join(idea.constraints)}" if idea.constraints else "",
            f"Assumptions: {', '.join(idea.assumptions)}" if idea.assumptions else "",
            f"Differentiators: {', '.join(idea.differentiators)}" if idea.differentiators else "",
        ]
        return "\n".join(section for section in sections if section)

    def _idea_improvement_prompt(self, query: str) -> str:
        idea_context = self._summarize_active_idea()
        if not idea_context:
            return query

        return (
            "You are helping improve the current hackathon idea. Give concrete, concise suggestions only. "
            "Focus on product scope, clarity, feasibility, and hackathon fit. Avoid generic advice.\n\n"
            f"Current idea:\n{idea_context}\n\n"
            f"User request: {query}"
        )

    def _build_default_llm(self) -> Optional[Any]:
        settings = Settings()
        if not settings.GROQ_API_KEY:
            return None

        try:
            from langchain_groq import ChatGroq

            return ChatGroq(
                model=settings.MODEL_LIGHTWEIGHT,
                temperature=0.0,
                api_key=settings.GROQ_API_KEY,
            )
        except Exception as exc:  # pragma: no cover - environment dependent
            logger.info("PlannerAgent default LLM unavailable: %s", exc)
            return None

    def _web_search(self, query: str, max_results: int = 3) -> List[Dict[str, str]]:
        try:
            from src.assistant.web_tools import WebSearchClient

            client = WebSearchClient()
            results = client.search(query, max_results=max_results)
            return [{"title": r.title, "url": r.url, "snippet": r.snippet} for r in results]
        except Exception as exc:
            logger.warning("web_search failed: %s", exc)
            return []

    def _collect_context(self, inputs: Dict[str, Any]) -> str:
        query = str(inputs.get("query", "")).strip()
        sections: List[str] = []

        # Include submitted planner form in context when provided.
        form_obj = inputs.get("form")
        if form_obj:
            try:
                # form may be a dict or a JSON string
                if isinstance(form_obj, str):
                    form_json = json.loads(form_obj)
                else:
                    form_json = form_obj
                self.set_active_form(form_json)
                sections.append("Submitted planner form:\n" + json.dumps(form_json, indent=2, default=str))
            except Exception:
                sections.append("Submitted planner form: <unserializable form object>")

        # If we already have an active idea, carry it into follow-up turns.
        if self.active_form is not None:
            idea_summary = self._summarize_active_idea()
            if idea_summary:
                sections.append("Active idea context:\n" + idea_summary)

        if self._is_idea_followup(query) and self.active_form is not None:
            sections.append("Follow-up intent: idea improvement / critique. Do not search externally.")
            return "\n\n".join(sections)

        rules = self.engine._db_tool_get_rules(query)
        if rules:
            sections.append("Persisted rules:\n" + json.dumps(rules, indent=2, default=str))

        # Decide whether to run a web search for this query.
        text = query.lower().strip()
        should_search = False
        if text:
            # Do not search when this is an idea-followup and we have an active form
            if not (self.active_form is not None and self._is_idea_followup(text)):
                external_markers = ["latest", "current", "today", "web", "search", "compare", "framework", "library"]
                if any(marker in text for marker in external_markers):
                    should_search = True

        if should_search:
            web_results = self._web_search(query, max_results=3)
            if web_results:
                web_lines = [f"- {item['title']} | {item['url']} | {item['snippet']}" for item in web_results]
                sections.append("Web search results:\n" + "\n".join(web_lines))

        return "\n\n".join(sections)

    def _build_chain(self):
        if self.llm is None:
            return None

        prompt = ChatPromptTemplate.from_template(
            """You are a hackathon planning assistant.
Use the provided context when it is relevant and answer clearly and concisely.
If the user is asking to improve the current idea, do not browse the web; use the active idea context and return concrete suggestions.

Query: {query}

Context:
{context}
"""
        )

        return (
            RunnablePassthrough.assign(context=RunnableLambda(self._collect_context))
            | prompt
            | self.llm
            | StrOutputParser()
        )

    def run(self, prompt: str, *, max_tokens: int = 512, form: Optional[Any] = None) -> str:
        """Run the agent on a prompt.

        Uses a ``langchain_core`` runnable chain when a chat model is available.
        Falls back to ``PlannerEngine.chat()`` when no runnable-compatible model is
        available or the chain errors.
        """
        try:
            if form is not None:
                self.set_active_form(form)

            if self.chain is None:
                raise ToolUnavailableError("No runnable-compatible planner model available")

            if self.active_form is not None and self._is_idea_followup(prompt):
                prompt = self._idea_improvement_prompt(prompt)

            invoke_payload = {"query": prompt}
            if form is not None:
                # pass form through as raw dict or JSON string for _collect_context
                invoke_payload["form"] = form if not isinstance(form, str) else form
            result = self.chain.invoke(invoke_payload)
            return str(result)
        except Exception as exc:  # pragma: no cover - environment dependent
            logger.info("Planner runnable chain unavailable or errored: %s", exc)
            # If caller provided a serialized form on the prompt, try to preserve it
            # Fallback: include form summary in prompt when available
            fallback_prompt = prompt
            if form is not None:
                try:
                    form_json = form if not isinstance(form, str) else json.loads(form)
                    summary = json.dumps(form_json, indent=2, default=str)
                    fallback_prompt = f"Submitted planner form:\n{summary}\n\nUser query:\n{prompt}"
                except Exception:
                    fallback_prompt = f"Submitted planner form: <unserializable>\n\nUser query:\n{prompt}"

            # If a submitted form was provided, prefer deterministic plan generation
            if form is not None:
                try:
                    from src.planner.models import PlannerForm

                    if isinstance(form, str):
                        form_obj = PlannerForm.model_validate(json.loads(form))
                    elif isinstance(form, dict):
                        form_obj = PlannerForm.model_validate(form)
                    elif isinstance(form, PlannerForm):
                        form_obj = form
                    else:
                        form_obj = PlannerForm.model_validate(form)

                    plan = self.engine.generate_plan(form_obj)
                    # Return as JSON string for CLI consumption
                    return json.dumps(plan.model_dump(), indent=2, default=str)
                except Exception:
                    # Fall back to chat if plan generation fails
                    pass

            resp = self.engine.chat(fallback_prompt, use_web_search=True)
            if isinstance(resp, str):
                return resp
            return getattr(resp, "answer", str(resp))


__all__ = ["PlannerAgent", "ToolUnavailableError"]
