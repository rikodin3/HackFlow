from __future__ import annotations

from datetime import datetime, timedelta, timezone

from src.modules.allocator.optimizer import allocate_heuristic
from src.modules.allocator.skill_matcher import score_skill_match
from src.modules.matching_engine.scoring import recency_weight
from src.modules.matching_engine.taxonomy import normalize_hackathon_requirements
from src.modules.shared.schemas import BlueprintTask, TeamMemberInput, TeamProfileInput


def test_google_ai_ultra_normalizes_to_agentic_requirements():
    requirements = normalize_hackathon_requirements(
        "Google AI Ultra challenge for building agentic systems with Gemini tool calling"
    )

    concepts = {requirement.concept for requirement in requirements}

    assert "Agentic Workflows" in concepts
    assert "Gemini API" in concepts


def test_semantic_skill_match_handles_related_terms():
    score = score_skill_match(
        ["Agentic Workflows", "Gemini API"],
        ["LangChain agents", "Google AI Ultra integration"],
    )

    assert score >= 0.9


def test_recency_weight_prioritizes_recent_evidence():
    now = datetime.now(timezone.utc)
    recent = recency_weight(now - timedelta(days=30), now)
    stale = recency_weight(now - timedelta(days=900), now)

    assert recent > stale
    assert stale <= 0.35


def test_allocator_balances_work_across_three_person_team():
    tasks = [
        BlueprintTask(id=f"T{i}", title=f"Task {i}", required_skills=["React"], estimated_hours=2.0)
        for i in range(1, 7)
    ]
    team = TeamProfileInput(
        team_name="Balance Test",
        members=[
            TeamMemberInput(name="A", skills=["React", "Tailwind"], available_hours=20.0),
            TeamMemberInput(name="B", skills=["React"], available_hours=20.0),
            TeamMemberInput(name="C", skills=["React"], available_hours=20.0),
        ],
    )

    result = allocate_heuristic(tasks, team)
    assigned_hours = {
        workload.member_name: workload.total_assigned_hours
        for workload in result.member_workload
    }

    assert max(assigned_hours.values()) <= 6.0
    assert len([hours for hours in assigned_hours.values() if hours > 0]) == 3
