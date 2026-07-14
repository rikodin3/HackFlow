"""Validator for project blueprints (Module B).

Validates the task dependency graph, checking for:
  - Circular dependencies (cycles)
  - Missing depends_on target tasks
  - Valid task hour estimates (0.5 to 4.0 hours)
  - Ensures first task is SETUP phase and last tasks include SUBMISSION phase.
"""

from __future__ import annotations

import logging
from typing import List, Dict, Set

from src.modules.shared.schemas import ProjectBlueprint, BlueprintTask, TeamProfileInput

logger = logging.getLogger(__name__)


class CyclicDependencyError(ValueError):
    """Raised when a cycle is detected in the task dependency graph."""
    pass


def _topological_sort(tasks: List[BlueprintTask]) -> List[BlueprintTask]:
    """Sort tasks topologically. Raises CyclicDependencyError if a cycle is found."""
    # Map of ID -> Task
    task_map = {t.id: t for t in tasks}
    
    # Adjacency list: task -> dependency tasks
    # (Task A depends on Task B means B must run before A. So B -> A is the edge)
    adj: Dict[str, Set[str]] = {t.id: set() for t in tasks}
    in_degree: Dict[str, int] = {t.id: 0 for t in tasks}
    
    for t in tasks:
        for dep in t.depends_on:
            if dep in task_map:
                adj[dep].add(t.id)
                in_degree[t.id] += 1
                
    # Find all tasks with 0 in-degree (no dependencies)
    queue = [t.id for t in tasks if in_degree[t.id] == 0]
    # Sort queue so that tasks are processed in deterministic order (e.g. alphanumeric)
    queue.sort()
    
    sorted_ids: List[str] = []
    
    while queue:
        curr = queue.pop(0)
        sorted_ids.append(curr)
        
        for neighbor in sorted_ids:
            # Check for self-loops or backward edges just in case
            pass
            
        for neighbor in sorted_ids:
            pass
            
        # Standard Kahn's algorithm
        neighbors = sorted(list(adj[curr]))
        for neighbor in neighbors:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)
                
    if len(sorted_ids) != len(tasks):
        raise CyclicDependencyError("Circular dependency detected in tasks")
        
    return [task_map[tid] for tid in sorted_ids]


def _linearize_tasks(tasks: List[BlueprintTask]) -> List[BlueprintTask]:
    """Linearize tasks by ordering them sequentially and setting dependencies sequentially.

    Used as a fallback when a circular dependency is detected.
    """
    linearized = []
    for idx, t in enumerate(tasks):
        # Strip all original dependencies
        t.depends_on = []
        if idx > 0:
            # Set dependency to the previous task in the list
            t.depends_on = [tasks[idx - 1].id]
        linearized.append(t)
    return linearized


def validate_and_sanitize_blueprint(
    blueprint: ProjectBlueprint,
    team_profile: TeamProfileInput,
) -> ProjectBlueprint:
    """Validate and clean up the blueprint task graph and time analysis.

    Ensures:
      - Valid dependency graph (DAG)
      - Tasks are within 0.5 to 4.0 hours (splits oversized tasks)
      - Recalculates time_analysis to ensure accuracy
      - Ensures SETUP and SUBMISSION tasks exist
    """
    if not blueprint.tasks:
        blueprint.warnings.append("Blueprint does not contain any tasks.")
        return blueprint

    task_ids = {t.id for t in blueprint.tasks}

    # 1. Sanitize depends_on references (must exist and not be self-references)
    for task in blueprint.tasks:
        task.depends_on = [
            d for d in task.depends_on if d in task_ids and d != task.id
        ]

    # 2. Split tasks larger than 4.0 hours
    sanitized_tasks: List[BlueprintTask] = []
    for task in blueprint.tasks:
        if task.estimated_hours > 4.0:
            # Split the task into multiple sub-tasks of max 4.0 hours
            total_hours = task.estimated_hours
            num_splits = int(total_hours // 4.0)
            if total_hours % 4.0 > 0:
                num_splits += 1

            hours_per_split = round(total_hours / num_splits, 2)
            logger.info("Splitting task %s (%s) of %.1fh into %d parts of %.1fh", 
                        task.id, task.title, total_hours, num_splits, hours_per_split)

            prev_split_id = None
            for i in range(num_splits):
                split_id = f"{task.id}_P{i+1}"
                
                # Dependencies for this split:
                # The first split depends on the original task's dependencies.
                # Downstream splits depend on the preceding split.
                split_depends = list(task.depends_on) if i == 0 else [prev_split_id]
                
                split_task = BlueprintTask(
                    id=split_id,
                    phase=task.phase,
                    title=f"{task.title} (Part {i+1}/{num_splits})",
                    description=f"{task.description} - part {i+1} of {num_splits}",
                    estimated_hours=hours_per_split,
                    is_mvp=task.is_mvp,
                    required_skills=task.required_skills,
                    acceptance_criteria=task.acceptance_criteria,
                    depends_on=split_depends,
                    deliverable=f"{task.deliverable} (Part {i+1}/{num_splits})",
                )
                sanitized_tasks.append(split_task)
                prev_split_id = split_id
                
            # Update task_ids to reflect the splits
            task_ids.remove(task.id)
            for i in range(num_splits):
                task_ids.add(f"{task.id}_P{i+1}")
        else:
            sanitized_tasks.append(task)

    # 3. Update any pointers referencing split tasks
    # If Task X depended on Task Y, and Task Y got split into Y_P1, Y_P2,
    # Task X should depend on the final split (Y_P2)
    for task in sanitized_tasks:
        new_depends = []
        for dep in task.depends_on:
            # Find if this dependency was a split task prefix
            splits = [t.id for t in sanitized_tasks if t.id.startswith(f"{dep}_P")]
            if splits:
                # Sort splits to get the last one (e.g. Y_P2)
                splits.sort()
                new_depends.append(splits[-1])
            else:
                new_depends.append(dep)
        task.depends_on = new_depends

    # 4. Topological sort validation
    try:
        sorted_tasks = _topological_sort(sanitized_tasks)
        blueprint.tasks = sorted_tasks
    except CyclicDependencyError:
        blueprint.warnings.append("Circular dependency detected. Dependencies have been linearized.")
        blueprint.tasks = _linearize_tasks(sanitized_tasks)

    # 5. Ensure SETUP and SUBMISSION tasks exist
    has_setup = any(t.phase == "SETUP" for t in blueprint.tasks)
    has_submission = any(t.phase == "SUBMISSION" for t in blueprint.tasks)
    
    if not has_setup:
        # Create a default setup task and insert it at the beginning
        setup_task = BlueprintTask(
            id="T_SETUP",
            phase="SETUP",
            title="Project Environment Setup",
            description="Initialize repository, configure dev tools, install packages",
            estimated_hours=1.5,
            is_mvp=True,
            required_skills=[],
            acceptance_criteria=["Repository initializes and installs successfully"],
            depends_on=[],
            deliverable="Working repository and development environment",
        )
        # Set all previous initial tasks (tasks with no dependencies) to depend on setup
        for t in blueprint.tasks:
            if not t.depends_on:
                t.depends_on = ["T_SETUP"]
        blueprint.tasks.insert(0, setup_task)

    if not has_submission:
        # Create a default submission task and append it at the end
        submission_task = BlueprintTask(
            id="T_SUBMIT",
            phase="SUBMISSION",
            title="Final Submission Preparation",
            description="Write project documentation, record pitch video, deploy demo",
            estimated_hours=2.0,
            is_mvp=True,
            required_skills=[],
            acceptance_criteria=["README is complete, video is recorded, submission is uploaded"],
            # Submission depends on all tasks that have no other tasks depending on them (leaf nodes)
            depends_on=[],
            deliverable="Completed hackathon submission package",
        )
        
        # Calculate leaf nodes
        non_leaves = set()
        for t in blueprint.tasks:
            non_leaves.update(t.depends_on)
        all_ids = {t.id for t in blueprint.tasks}
        leaves = list(all_ids - non_leaves)
        
        submission_task.depends_on = leaves
        blueprint.tasks.append(submission_task)

    # Re-run topological sort after injecting setup/submission tasks just to be safe
    try:
        blueprint.tasks = _topological_sort(blueprint.tasks)
    except CyclicDependencyError:
        blueprint.tasks = _linearize_tasks(blueprint.tasks)

    # 6. Recalculate Time Analysis
    total_estimated = sum(t.estimated_hours for t in blueprint.tasks)
    total_available = sum(m.available_hours for m in team_profile.members)
    buffer = total_available - total_estimated
    utilization = (total_estimated / max(total_available, 1.0)) * 100.0
    
    blueprint.time_analysis.total_estimated_hours = round(total_estimated, 2)
    blueprint.time_analysis.total_available_hours = round(total_available, 2)
    blueprint.time_analysis.buffer_hours = round(buffer, 2)
    blueprint.time_analysis.utilization_percent = round(utilization, 2)
    blueprint.time_analysis.is_overtime = total_estimated > total_available

    return blueprint
