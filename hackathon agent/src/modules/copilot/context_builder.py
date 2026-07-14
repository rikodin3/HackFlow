"""Stateful Context Builder for the Chat Copilot (Module D).

Fetches the complete project context (hackathon rules, latest blueprint, and
member workloads/allocations) and formats it into a clean markdown structure
for prompt injection.
"""

from __future__ import annotations

import json
import logging

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def build_copilot_context(project_id: int, db: Session, idea_id: int | None = None) -> str:
    """Assembles all project context data from the database into a markdown block.

    Includes:
      1. Hackathon Rules (judging criteria, constraints, deliverables, deadlines).
      2. Project Blueprint (feasibility score, verdict, scope, key risks).
      3. Task Assignments (team workloads, bottlenecks, unassigned tasks).
    """
    from src.web.models import Project, ProjectIdea, HackathonContextRecord, ProjectBlueprintRecord

    logger.info("Building copilot context for project: %d", project_id)
    sections = []

    # Load project to find hackathon url
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        return "## CONTEXT\nNo project context available."

    if idea_id:
        idea = db.query(ProjectIdea).filter_by(id=idea_id, project_id=project_id).first()
        if not idea:
            return "## CONTEXT\nThe requested idea does not belong to this workspace."
        sections.append(f"## ACTIVE IDEA (ISOLATED CONTEXT)\n- Title: {idea.title}\n- Description: {idea.description or 'None supplied'}\n- Target users: {', '.join(idea.target_users or [])}\n- MVP features: {', '.join(idea.mvp_features or [])}\n- Feasibility: {json.dumps(idea.feasibility or {}, default=str)}\n- Locked: {idea.is_locked}")

    # 1. Fetch Hackathon Context
    if project.hackathon_url:
        ctx = (
            db.query(HackathonContextRecord)
            .filter_by(hackathon_url=project.hackathon_url.strip().rstrip("/"))
            .first()
        )
        if ctx:
            deadlines_json = json.dumps(ctx.deadlines, indent=2, default=str)
            rules_summary = ctx.rules_summary or "None specified."
            required_tech = ctx.technology_constraints.get("required_technologies", [])
            prohibited_tech = ctx.technology_constraints.get("prohibited_technologies", [])
            suggested_tech = ctx.technology_constraints.get("suggested_technologies", [])
            api_constraints = ctx.technology_constraints.get("api_constraints") or "None specified."
            
            judging_list = []
            for item in ctx.judging_criteria:
                weight = f" ({item.get('weight_percent')}%)" if item.get("weight_percent") else ""
                desc = f": {item.get('description')}" if item.get("description") else ""
                judging_list.append(f"  - {item.get('criterion')}{weight}{desc}")
            judging_str = "\n".join(judging_list) if judging_list else "  - None specified."

            deliverables_str = ", ".join(ctx.submission_deliverables.get("required", [])) or "None specified."

            sections.append(f"""## HACKATHON RULES
- Name: {ctx.hackathon_name}
- Organizer: {ctx.organizer}
- Submission Deadline: {ctx.deadlines.get("submission_deadline") or "Unknown"}
- Time Limit: {ctx.time_limit_hours or "Unknown"} hours
- Required Tech: {", ".join(required_tech) or "None specified"}
- Prohibited Tech: {", ".join(prohibited_tech) or "None specified"}
- Suggested Tech: {", ".join(suggested_tech) or "None specified"}
- Sponsor API Constraints: {api_constraints}
- Judging Criteria:
{judging_str}
- Required Deliverables: {deliverables_str}
- Team Size Limit: {ctx.eligibility.get("team_size_max") or "Unknown"}
- Rules Summary: {rules_summary}""")

    # 2. Fetch Latest Project Blueprint
    latest_bp = (
        db.query(ProjectBlueprintRecord)
        .filter_by(project_id=project_id, idea_id=idea_id)
        .order_by(ProjectBlueprintRecord.version.desc())
        .first()
    )
    if latest_bp:
        time_analysis = latest_bp.time_analysis or {}
        scope = latest_bp.scope_recommendations or {}
        
        risks_list = [r.get("risk") for r in latest_bp.risks if r.get("risk")]
        risks_str = "; ".join(risks_list[:3]) if risks_list else "None identified."
        
        violations_list = [
            f"  - [{v.get('severity')}] {v.get('rule')}: {v.get('violation')}"
            for v in latest_bp.rule_violations
        ]
        violations_str = "\n".join(violations_list) if violations_list else "  - None detected."

        sections.append(f"""## PROJECT BLUEPRINT
- Feasibility Score: {latest_bp.feasibility_score:.0%} ({latest_bp.feasibility_verdict})
- Verdict Explanation: {latest_bp.verdict_explanation}
- Total Tasks: {len(latest_bp.task_graph)}
- MVP Tasks: {sum(1 for t in latest_bp.task_graph if t.get("is_mvp"))}
- Estimated Hours: {time_analysis.get("total_estimated_hours", 0.0):.1f}h
- Available Hours: {time_analysis.get("total_available_hours", 0.0):.1f}h
- Buffer: {time_analysis.get("buffer_hours", 0.0):.1f}h
- Key Risks: {risks_str}
- Rule Violations:
{violations_str}
- MVP Definition: {scope.get("mvp_definition") or "None specified."}""")

        # 3. Allocations & Workloads
        workloads = latest_bp.member_workload or []
        workload_lines = []
        for w in workloads:
            workload_lines.append(
                f"  - {w.get('member_name')}: {w.get('total_assigned_hours', 0.0):.1f}h / {w.get('available_hours', 0.0):.1f}h ({w.get('utilization_percent', 0.0):.0f}%)"
            )
        workload_str = "\n".join(workload_lines) if workload_lines else "  - No allocations computed."
        
        bottlenecks_list = [b.get("description") for b in latest_bp.bottlenecks if b.get("description")]
        bottlenecks_str = "; ".join(bottlenecks_list) if bottlenecks_list else "None identified."
        
        unassignable_list = [u.get("task_id") for u in latest_bp.unassignable_tasks if u.get("task_id")]
        unassignable_str = ", ".join(unassignable_list) if unassignable_list else "None."

        sections.append(f"""## TASK ASSIGNMENTS & TEAM WORKLOADS
{workload_str}
- Bottlenecks: {bottlenecks_str}
- Unassignable Tasks: {unassignable_str}""")

    if not sections:
        return "## CONTEXT\nNo project context, blueprint, or team profiles have been established yet."

    return "\n\n".join(sections)
