from src.planner.engine import PlannerEngine
from src.planner.models import HackathonRules, IdeaInput, PlannerForm, TeamInput, TeamMember
from src.settings import Settings


def test_planner_heuristic_outputs():
    form = PlannerForm(
        hackathon=HackathonRules(
            name="Test Hack",
            url="",
            rules_text="Teams must have a working demo.",
            time_limit_hours=20,
            judging_criteria=["demo"],
            constraints=["working demo"],
        ),
        idea=IdeaInput(
            idea_name="Idea",
            one_liner="One line",
            problem_statement="Problem statement",
            target_users=["students"],
            core_features=["Frontend UI", "Backend API"],
            non_goals=["Payments"],
            success_criteria=["demo"],
        ),
        team=TeamInput(
            team=[
                TeamMember(
                    name="A",
                    role="frontend",
                    skills=["React", "UI"],
                    availability_hours=8,
                ),
                TeamMember(
                    name="B",
                    role="backend",
                    skills=["FastAPI", "Python"],
                    availability_hours=8,
                ),
                TeamMember(
                    name="C",
                    role="generalist",
                    skills=["Python", "React", "API"],
                    availability_hours=8,
                ),
            ]
        ),
    )

    engine = PlannerEngine(Settings(), use_llm=False)
    tasks, _warnings = engine.generate_tasks(form)
    dependencies, _dep_warnings = engine.list_dependencies(tasks)
    timeline = engine.build_timeline(form)
    scope = engine.scope_check(form)

    assert tasks
    assert dependencies
    assert timeline
    assert scope.mvp_focus
