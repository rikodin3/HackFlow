"""Deterministic Heuristic Fallback Blueprint Generator (Module B).

Used when the Groq LLM API is down, rate-limited, or returns invalid content.
Builds a realistic, complete, and dependency-ordered task graph based on the
project idea's core features, target tech stack, and team profiles.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from src.modules.shared.schemas import (
    HackathonContext,
    ProjectIdeaInput,
    TeamProfileInput,
    ProjectBlueprint,
    BlueprintTask,
    TimeAnalysis,
    JudgingAlignment,
    ScopeRecommendations,
    BlueprintRisk,
)

logger = logging.getLogger(__name__)


def generate_heuristic_blueprint(
    hackathon_context: HackathonContext,
    project_idea: ProjectIdeaInput,
    team_profile: TeamProfileInput,
) -> ProjectBlueprint:
    """Generate a valid ProjectBlueprint deterministically without LLM access."""
    logger.info("Generating fallback heuristic blueprint for: %s", project_idea.name)
    
    total_available_hours = sum(m.available_hours for m in team_profile.members)
    features = project_idea.core_features or ["Core MVP Feature"]
    
    # Calculate a rough budget of hours per feature
    # We leave 10 hours for Setup, Integration, Polish, and Submission
    overhead_hours = 8.0
    usable_hours = max(2.0, total_available_hours - overhead_hours)
    hours_per_feature = round(usable_hours / max(len(features), 1), 2)
    
    # Ensure individual task estimates are within 0.5 - 4.0 hours
    # If hours_per_feature exceeds 4.0, we split it into multiple tasks
    tasks: list[BlueprintTask] = []
    
    # 1. SETUP Task
    tasks.append(BlueprintTask(
        id="T1",
        phase="SETUP",
        title="Project Setup & Development Environment",
        description="Initialize repository, configure FastAPI and frontend dev servers, install required libraries.",
        estimated_hours=2.0,
        is_mvp=True,
        required_skills=project_idea.tech_stack_preference or ["Python", "JavaScript"],
        acceptance_criteria=["Repository runs locally with a clean dev server", "Dependencies installed successfully"],
        depends_on=[],
        deliverable="Initial repository commit and configured build scripts",
    ))
    
    # 2. CORE Feature Tasks
    current_task_idx = 2
    previous_core_tasks = ["T1"]
    
    for idx, feature in enumerate(features):
        feature_hours = hours_per_feature
        num_subtasks = 1
        if feature_hours > 4.0:
            num_subtasks = int(feature_hours // 4.0) + (1 if feature_hours % 4.0 > 0 else 0)
            feature_hours = round(feature_hours / num_subtasks, 2)
            
        for sub_idx in range(num_subtasks):
            task_id = f"T{current_task_idx}"
            title = f"Implement: {feature}"
            if num_subtasks > 1:
                title += f" (Part {sub_idx + 1}/{num_subtasks})"
                
            # Each subtask depends on T1 (Setup) and the previous subtask
            depends = ["T1"]
            if sub_idx > 0:
                depends.append(f"T{current_task_idx - 1}")
                
            # Attempt to allocate skills needed
            skills_needed = []
            if "frontend" in feature.lower() or "ui" in feature.lower() or "screen" in feature.lower():
                skills_needed = [s for s in ["React", "JavaScript", "TypeScript", "HTML", "CSS"] if s in (project_idea.tech_stack_preference or [])]
            if not skills_needed:
                skills_needed = list(project_idea.tech_stack_preference or ["Python", "JavaScript"])
                
            tasks.append(BlueprintTask(
                id=task_id,
                phase="CORE",
                title=title,
                description=f"Develop and test the '{feature}' capability in alignment with preferences.",
                estimated_hours=max(0.5, min(4.0, feature_hours)),
                is_mvp=True,
                required_skills=skills_needed,
                acceptance_criteria=[f"Feature '{feature}' behaves correctly under normal test inputs", "Integration tests pass"],
                depends_on=depends,
                deliverable=f"Working codebase implementation for {feature}",
            ))
            previous_core_tasks.append(task_id)
            current_task_idx += 1
            
    # 3. INTEGRATION Task
    integration_task_id = f"T{current_task_idx}"
    tasks.append(BlueprintTask(
        id=integration_task_id,
        phase="INTEGRATION",
        title="System Integration & End-to-End Testing",
        description="Verify backend endpoints connect correctly with the frontend client. Run integration tests.",
        estimated_hours=2.0,
        is_mvp=True,
        required_skills=project_idea.tech_stack_preference or ["Python", "JavaScript"],
        acceptance_criteria=["Data flows from front-to-back without errors", "No major blocking bugs on central user paths"],
        depends_on=[t for t in previous_core_tasks if t != "T1"],
        deliverable="Verified integrated package ready for deployment",
    ))
    current_task_idx += 1
    
    # 4. POLISH Task
    polish_task_id = f"T{current_task_idx}"
    tasks.append(BlueprintTask(
        id=polish_task_id,
        phase="POLISH",
        title="UI/UX Polish & Error Handling",
        description="Add error boundaries, loaders, clear feedback, styling improvements, and optimize queries.",
        estimated_hours=2.0,
        is_mvp=False,
        required_skills=["CSS", "UX", "JavaScript"] if project_idea.tech_stack_preference else [],
        acceptance_criteria=["Application looks professional and handles edge case errors gracefully"],
        depends_on=[integration_task_id],
        deliverable="Sleek user interface with robust input validation",
    ))
    current_task_idx += 1
    
    # 5. SUBMISSION Task
    submission_task_id = f"T{current_task_idx}"
    tasks.append(BlueprintTask(
        id=submission_task_id,
        phase="SUBMISSION",
        title="Final Submission Prep & Deployment",
        description="Write the README, record the 3-minute demo video, and deploy the application to hosting.",
        estimated_hours=2.0,
        is_mvp=True,
        required_skills=[],
        acceptance_criteria=["Live deployment URL is functional", "README describes build and project clearly", "Video demo is uploaded"],
        depends_on=[polish_task_id],
        deliverable="Uploaded submission package and live demo link",
    ))
    
    total_estimated_hours = sum(t.estimated_hours for t in tasks)
    buffer_hours = total_available_hours - total_estimated_hours
    utilization_percent = (total_estimated_hours / max(total_available_hours, 1.0)) * 100.0
    
    # Determine feasibility based on time utilization and skills
    if total_available_hours < total_estimated_hours:
        verdict = "INFEASIBLE"
        explanation = f"The project requires {total_estimated_hours:.1f}h of estimated work, but the team only has {total_available_hours:.1f}h of availability."
        score = 0.2
    elif utilization_percent > 85.0:
        verdict = "RISKY"
        explanation = f"Feasible but tight. Utilization is high at {utilization_percent:.1f}%, leaving small buffer for troubleshooting."
        score = 0.5
    elif utilization_percent > 50.0:
        verdict = "FEASIBLE"
        explanation = f"Comfortable plan with a solid buffer. Estimated work is {total_estimated_hours:.1f}h out of {total_available_hours:.1f}h available."
        score = 0.8
    else:
        verdict = "COMFORTABLE"
        explanation = "The team has abundant capacity relative to the estimated task requirements."
        score = 0.95
        
    # Heuristic Judging Alignment
    alignments = []
    for c in hackathon_context.judging_criteria:
        alignments.append(JudgingAlignment(
            criterion=c.criterion,
            weight_percent=c.weight_percent,
            project_coverage="STRONG",
            recommendation=f"Make sure to emphasize the {c.criterion.lower()} aspect in the presentation.",
        ))
    if not alignments:
        alignments.append(JudgingAlignment(
            criterion="MVP Delivery",
            weight_percent=100,
            project_coverage="STRONG",
            recommendation="Focus on demonstrating a working, bug-free core user scenario.",
        ))
        
    return ProjectBlueprint(
        feasibility_score=score,
        feasibility_verdict=verdict,
        verdict_explanation=explanation,
        time_analysis=TimeAnalysis(
            total_estimated_hours=round(total_estimated_hours, 2),
            total_available_hours=round(total_available_hours, 2),
            utilization_percent=round(utilization_percent, 2),
            buffer_hours=round(buffer_hours, 2),
            is_overtime=total_estimated_hours > total_available_hours,
        ),
        rule_violations=[],
        judging_alignment=alignments,
        scope_recommendations=ScopeRecommendations(
            must_cut=[f for f in features[2:]] if verdict in ["INFEASIBLE", "RISKY"] else [],
            must_keep=features[:2],
            nice_to_have=features[2:],
            mvp_definition=f"A working application implementing {', '.join(features[:2])}.",
        ),
        tasks=tasks,
        risks=[
            BlueprintRisk(
                risk="Tight deadlines and deployment configuration issues",
                likelihood="MEDIUM",
                impact="HIGH",
                mitigation="Deploy a basic Hello World early in the hackathon to verify hosting provider works.",
            )
        ],
        warnings=["This is a deterministic fallback blueprint generated because the LLM engine was unavailable."],
    )
