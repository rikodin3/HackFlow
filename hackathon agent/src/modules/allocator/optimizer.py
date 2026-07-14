"""Workforce task allocation optimization (Module C).

Contains:
  1. Heuristic task allocator (deterministic skill matching + load balancing).
  2. LLM task allocator (uses ALLOCATOR_PROMPT to optimize assignment rationales).
  3. Cycle/topological sort validation to ensure correct assignment ordering.
"""

from __future__ import annotations

import json
import logging
from typing import List, Dict, Optional, Tuple

from src.modules.shared.schemas import (
    BlueprintTask,
    TeamProfileInput,
    AllocationResult,
    TaskAssignment,
    MemberWorkload,
    Bottleneck,
    UnassignableTask,
)
from src.modules.allocator.skill_matcher import score_skill_match
from src.modules.shared.prompts import ALLOCATOR_PROMPT
from src.modules.shared.llm_client import invoke_llm_json
from src.settings import Settings

logger = logging.getLogger(__name__)
settings = Settings()


def _topological_sort_tasks(tasks: List[BlueprintTask]) -> List[BlueprintTask]:
    """Helper to topologically sort tasks for ordering execution dependencies."""
    task_map: Dict[str, BlueprintTask] = {}
    adj = {t.id: set() for t in tasks}
    in_degree = {t.id: 0 for t in tasks}
    
    for t in tasks:
        task_map[t.id] = t
        for dep in t.depends_on:
            if dep in task_map:
                adj[dep].add(t.id)
                in_degree[t.id] += 1
                
    queue = [t.id for t in tasks if in_degree[t.id] == 0]
    queue.sort()
    
    sorted_ids: List[str] = []
    while queue:
        curr = queue.pop(0)
        sorted_ids.append(curr)
        for neighbor in sorted(list(adj[curr])):
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)
                
    # If cycle detected, fallback to original list order
    if len(sorted_ids) != len(tasks):
        return list(tasks)
        
    return [task_map[tid] for tid in sorted_ids]


def allocate_heuristic(
    tasks: List[BlueprintTask],
    team_profile: TeamProfileInput,
) -> AllocationResult:
    """Deterministic, load-balanced task allocator.

    Sorts tasks by dependencies, matches required skills, assigns to members
    based on load, and identifies bottlenecks and unassignable tasks.
    """
    logger.info("Running deterministic heuristic allocator")
    members = team_profile.members
    
    # 1. Initialize workload trackers
    workloads: Dict[str, float] = {m.name: 0.0 for m in members}
    member_skills: Dict[str, List[str]] = {m.name: m.skills for m in members}
    member_capacities: Dict[str, float] = {m.name: m.available_hours for m in members}
    
    assignments: List[TaskAssignment] = []
    unassignable_tasks: List[UnassignableTask] = []
    
    # 2. Sort tasks by dependencies
    ordered_tasks = _topological_sort_tasks(tasks)
    total_task_hours = sum(max(t.estimated_hours, 0.0) for t in ordered_tasks)
    fair_share_hours = total_task_hours / max(len(members), 1)
    fair_share_ceiling = fair_share_hours * 1.4
    
    for task in ordered_tasks:
        # If no members exist, task is unassignable
        if not members:
            unassignable_tasks.append(UnassignableTask(
                task_id=task.id,
                reason="Team profile contains no members.",
                suggestion="Add members to the project team.",
            ))
            continue

        # Find best candidate member
        best_candidate: Optional[str] = None
        best_score = -1.0
        best_match_score = 0.0
        rationale = ""
        
        # Calculate skill matches for all members. The score is deterministic:
        # semantic skill fit, then available capacity, with a hard fairness cap
        # for teams of three or more unless no qualified alternative exists.
        matches = []
        for m in members:
            skill_score = score_skill_match(task.required_skills, m.skills)
            # Remaining hours capacity percentage
            cap = member_capacities[m.name]
            load = workloads[m.name]
            
            # Avoid assigning if they are already overloaded
            is_overloaded = load + task.estimated_hours > cap
            exceeds_fair_share = (
                len(members) > 2
                and fair_share_ceiling > 0
                and load + task.estimated_hours > fair_share_ceiling
            )
            
            # Score formula: skill_score * 0.75 + remaining capacity * 0.25,
            # minus a gradual load penalty once the member crosses fair share.
            capacity_ratio = (cap - load) / max(cap, 1.0)
            load_penalty = max(0.0, load - fair_share_hours) / max(total_task_hours, 1.0)
            candidate_score = (skill_score * 0.75) + (capacity_ratio * 0.25) - load_penalty
            
            if is_overloaded:
                # Penalty for overloading
                candidate_score -= 1.0
            if exceeds_fair_share:
                candidate_score -= 0.75
                
            matches.append((m.name, candidate_score, skill_score, is_overloaded, exceeds_fair_share))
            
        # Sort candidates by score descending
        matches.sort(key=lambda x: x[1], reverse=True)
        
        # Check if the task requires skills that NOBODY has
        has_skill_match = any(m[2] > 0 for m in matches)
        if task.required_skills and not has_skill_match:
            unassignable_tasks.append(UnassignableTask(
                task_id=task.id,
                reason=f"No team member possesses the required skills: {', '.join(task.required_skills)}",
                suggestion=f"Provide training on {', '.join(task.required_skills)} or outsource/simplify.",
            ))
            # Assign it to the person with the most capacity anyway as fallback
            fallback_member = min(workloads, key=lambda name: workloads[name])
            assignments.append(TaskAssignment(
                task_id=task.id,
                task_title=task.title,
                assigned_to=fallback_member,
                rationale="Fallback: assigned to member with most capacity because skill requirements are unmatched.",
                skill_match_score=0.0,
                estimated_hours=task.estimated_hours,
            ))
            workloads[fallback_member] += task.estimated_hours
            continue
            
        qualified_under_fair_cap = [
            match for match in matches
            if match[2] >= 0.45 and not match[3] and not match[4]
        ]
        if qualified_under_fair_cap:
            selected = qualified_under_fair_cap[0]
        else:
            selected = matches[0]

        best_name, best_candidate_score, best_match_score, was_overloaded, exceeded_fair_share = selected
        
        if was_overloaded:
            rationale = "Assigned despite workload constraints as best available fit."
        elif exceeded_fair_share:
            rationale = "Assigned as specialist fallback after fair-share alternatives were below fit threshold."
        else:
            rationale = f"Selected based on skill match ({best_match_score:.0%}) and workload availability."
            
        assignments.append(TaskAssignment(
            task_id=task.id,
            task_title=task.title,
            assigned_to=best_name,
            rationale=rationale,
            skill_match_score=best_match_score,
            estimated_hours=task.estimated_hours,
        ))
        workloads[best_name] += task.estimated_hours

    # 3. Calculate workloads & bottlenecks
    member_workload: List[MemberWorkload] = []
    bottlenecks: List[Bottleneck] = []
    
    total_assigned_hours = sum(workloads.values())
    
    for m in members:
        load = workloads[m.name]
        cap = m.available_hours
        util = (load / max(cap, 1.0)) * 100.0
        
        # Find unmatched skills for tasks assigned to this member
        unmatched_skills = set()
        member_tasks = [t for t in assignments if t.assigned_to == m.name]
        for mt in member_tasks:
            # Re-fetch actual BlueprintTask to get required_skills
            orig_task = next((t for t in tasks if t.id == mt.task_id), None)
            if orig_task:
                for skill in orig_task.required_skills:
                    if score_skill_match([skill], m.skills) == 0.0:
                        unmatched_skills.add(skill)
                        
        member_workload.append(MemberWorkload(
            member_name=m.name,
            total_assigned_hours=round(load, 2),
            available_hours=round(cap, 2),
            utilization_percent=round(util, 2),
            is_overloaded=load > cap,
            unmatched_skills_needed=list(unmatched_skills),
        ))
        
        # Overloaded bottleneck
        if load > cap:
            affected_ids = [a.task_id for a in assignments if a.assigned_to == m.name]
            bottlenecks.append(Bottleneck(
                description=f"Member '{m.name}' is overloaded (assigned {load:.1f}h of {cap:.1f}h).",
                affected_tasks=affected_ids,
                suggestion=f"Distribute tasks to other members or reduce feature scope.",
            ))
            
        # Utilization skew bottleneck (>40% of total project hours for teams of 3+)
        skew_limit = 0.4 if len(members) > 2 else 0.6
        if total_assigned_hours > 0 and (load / total_assigned_hours) > skew_limit and len(members) > 1:
            affected_ids = [a.task_id for a in assignments if a.assigned_to == m.name]
            bottlenecks.append(Bottleneck(
                description=f"Workload skew: '{m.name}' handles {load / total_assigned_hours:.0%} of all project tasks.",
                affected_tasks=affected_ids,
                suggestion="Re-allocate tasks to balance the workload across team members.",
            ))

    return AllocationResult(
        assignments=assignments,
        member_workload=member_workload,
        bottlenecks=bottlenecks,
        unassignable_tasks=unassignable_tasks,
    )


def _clean_json_markdown(text: str) -> str:
    """Helper to strip code fences or extract raw JSON from conversational wrapper."""
    cleaned = (text or "").strip()
    
    # 1. Search for code blocks anywhere in the text
    import re
    matches = re.findall(r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if matches:
        return matches[0].strip()
        
    # 2. Extract JSON by searching for first '{' and last '}'
    first_brace = cleaned.find('{')
    last_brace = cleaned.rfind('}')
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        return cleaned[first_brace:last_brace+1].strip()
        
    return cleaned


def allocate_via_llm(
    tasks: List[BlueprintTask],
    team_profile: TeamProfileInput,
) -> Optional[AllocationResult]:
    """Call Groq LLM to generate task allocations using ALLOCATOR_PROMPT.

    Returns None on exception, timeout, or invalid format.
    """
    logger.info("Attempting LLM allocation optimization")
    
    payload = {
        "tasks": [t.model_dump() for t in tasks],
        "team": team_profile.model_dump(),
    }
    user_message = json.dumps(payload, indent=2, default=str)
    
    models_to_try = [settings.MODEL_HEAVYWEIGHT, settings.MODEL_LIGHTWEIGHT]
    last_exc = None

    for model_name in models_to_try:
        try:
            logger.info("Attempting task allocation with model: %s", model_name)
            response_content = invoke_llm_json(
                model=model_name,
                system_prompt=ALLOCATOR_PROMPT,
                user_message=user_message,
                temperature=0.1,
                max_tokens=4096,
            )
            
            cleaned = _clean_json_markdown(response_content)
            parsed = json.loads(cleaned)

            # Pydantic validation
            result = AllocationResult.model_validate(parsed)
            logger.info("Successfully optimized allocations via %s.", model_name)
            return result
            
        except Exception as exc:
            logger.warning("LLM allocation optimization failed with model %s: %s", model_name, exc)
            last_exc = exc

    logger.warning("All LLM models failed for task allocation. Falling back to heuristics. Last error: %s", last_exc)
    return None
