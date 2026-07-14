"""Integration and unit tests for HackFlow v2 modules (A, B, C, D).

Tests the REST endpoints for context extraction, blueprint generation, task
allocation, and the chat copilot, using mocks for the Groq LLM API calls.
"""

from __future__ import annotations

import json
import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from src.web.main import app
from src.web.models import User, Team, TeamMembership, Project


@pytest.fixture(scope="module")
def api_client():
    return TestClient(app)


@pytest.fixture(scope="module")
def user_credentials():
    uid = uuid.uuid4().hex[:6]
    return {
        "email": f"test_v2_{uid}@example.com",
        "password": "SecurePassword123!"
    }


def test_hackflow_v2_e2e_flow(api_client, user_credentials):
    client = api_client

    # 1. Sign up and login user
    signup_resp = client.post("/api/v1/auth/signup", json=user_credentials)
    assert signup_resp.status_code == 201

    login_resp = client.post("/api/v1/auth/login", json=user_credentials)
    assert login_resp.status_code == 200
    cookies = dict(client.cookies)

    client.cookies.clear()
    client.cookies.update(cookies)

    # 2. Create team
    team_resp = client.post("/api/v1/teams", json={
        "name": "E2E Team V2",
        "description": "testing v2 features",
        "visibility": "private",
    })
    assert team_resp.status_code == 201
    team_data = team_resp.json()
    team_id = team_data["id"]

    # 3. Create project
    project_resp = client.post(f"/api/v1/teams/{team_id}/projects", json={
        "title": "E2E Project V2",
        "description": "e2e v2 description",
        "hackathon_name": "E2E Hackathon",
    })
    assert project_resp.status_code == 201
    project_data = project_resp.json()
    project_id = project_data["id"]

    # --- 4. Test Module A: Smart Scraper & Context Engine ---
    # We mock crawl4ai and invoke_llm_json to return a mock rules extraction
    mock_rules_json = {
        "hackathon_name": "AI Warfare Hackathon",
        "organizer": "Groq Host",
        "eligibility": {
            "age_restriction": "18+",
            "geographic_restriction": "global",
            "team_size_min": 1,
            "team_size_max": 4,
            "other_requirements": []
        },
        "deadlines": {
            "registration_opens": "2026-07-01T00:00:00Z",
            "registration_closes": "2026-08-01T00:00:00Z",
            "submission_deadline": "2026-08-05T23:59:59Z",
            "judging_period": "Aug 6 - Aug 10",
            "winners_announced": "2026-08-12T00:00:00Z"
        },
        "submission_deliverables": {
            "required": ["demo video", "GitHub repo"],
            "optional": [],
            "submission_platform": "Devpost"
        },
        "technology_constraints": {
            "required_technologies": ["Groq API"],
            "prohibited_technologies": ["OpenAI"],
            "suggested_technologies": ["FastAPI", "React"],
            "api_constraints": "Must run on Groq Llama 3 models"
        },
        "judging_criteria": [
            {"criterion": "Innovation", "weight_percent": 40, "description": "Originality of idea"},
            {"criterion": "Execution", "weight_percent": 60, "description": "How well it functions"}
        ],
        "prizes": [
            {"place": "1st", "amount": 10000.0, "currency": "USD", "description": "Grand prize"}
        ],
        "time_limit_hours": 48.0,
        "rules_summary": "48 hour hackathon with $10k grand prize.",
        "extraction_confidence": 0.95,
        "warnings": []
    }

    with patch("src.modules.context_engine.scraper._crawl_page") as mock_crawl, \
         patch("src.modules.shared.llm_client.invoke_llm_json") as mock_llm:
        
        mock_crawl.return_value = "raw rules text scraped from devpost which has been extended to contain more than fifty characters to ensure it passes the length check in the extractor"
        mock_llm.return_value = json.dumps(mock_rules_json)

        # POST /api/v2/projects/{id}/context
        ctx_resp = client.post(
            f"/api/v2/projects/{project_id}/context",
            json={"hackathon_url": "https://devpost.com/hackathons/ai-warfare", "force_rescrape": True}
        )
        assert ctx_resp.status_code == 200
        ctx_data = ctx_resp.json()
        assert ctx_data["hackathon_name"] == "AI Warfare Hackathon"
        assert ctx_data["time_limit_hours"] == 48.0
        assert "Groq API" in ctx_data["technology_constraints"]["required_technologies"]

        # GET /api/v2/projects/{id}/context
        get_ctx_resp = client.get(f"/api/v2/projects/{project_id}/context")
        assert get_ctx_resp.status_code == 200
        assert get_ctx_resp.json()["url"] == "https://devpost.com/hackathons/ai-warfare"

    # --- 5. Test Module B: Feasibility & Blueprint Engine ---
    mock_blueprint_json = {
        "feasibility_score": 0.85,
        "feasibility_verdict": "FEASIBLE",
        "verdict_explanation": "Team has adequate skills and time balance.",
        "time_analysis": {
            "total_estimated_hours": 12.0,
            "total_available_hours": 24.0,
            "utilization_percent": 50.0,
            "buffer_hours": 12.0,
            "is_overtime": False
        },
        "rule_violations": [],
        "judging_alignment": [
            {"criterion": "Innovation", "weight_percent": 40, "project_coverage": "STRONG", "recommendation": "Great fit."}
        ],
        "scope_recommendations": {
            "must_cut": [],
            "must_keep": ["auth", "dashboard"],
            "nice_to_have": [],
            "mvp_definition": "Minimal working FastAPI app"
        },
        "tasks": [
            {
                "id": "T1",
                "phase": "SETUP",
                "title": "Env Setup",
                "description": "Setup project files",
                "estimated_hours": 2.0,
                "is_mvp": True,
                "required_skills": ["Python"],
                "acceptance_criteria": ["runs"],
                "depends_on": [],
                "deliverable": "repo"
            },
            {
                "id": "T2",
                "phase": "CORE",
                "title": "Build API",
                "description": "Create FastAPI routers",
                "estimated_hours": 4.0,
                "is_mvp": True,
                "required_skills": ["FastAPI"],
                "acceptance_criteria": ["endpoints work"],
                "depends_on": ["T1"],
                "deliverable": "api"
            }
        ],
        "risks": [],
        "warnings": []
    }

    with patch("src.modules.blueprint_engine.generator.invoke_llm_json") as mock_llm:
        mock_llm.return_value = json.dumps(mock_blueprint_json)

        # POST /api/v2/projects/{id}/blueprint
        bp_resp = client.post(
            f"/api/v2/projects/{project_id}/blueprint",
            json={
                "project_idea": {
                    "name": "Groq Chat App",
                    "one_liner": "A chat app powered by Groq",
                    "problem_statement": "AI latency",
                    "target_users": ["Developers"],
                    "core_features": ["Fast streaming", "Local history"],
                    "non_goals": [],
                    "tech_stack_preference": ["FastAPI", "React"]
                }
            }
        )
        assert bp_resp.status_code == 200
        bp_data = bp_resp.json()
        assert bp_data["feasibility_verdict"] == "FEASIBLE"
        # Since validator auto-injects default SUBMISSION tasks if missing:
        assert len(bp_data["tasks"]) >= 3 # T1, T2, plus injected T_SUBMIT
        assert any(t["phase"] == "SUBMISSION" for t in bp_data["tasks"])

        # GET /api/v2/projects/{id}/blueprint
        get_bp_resp = client.get(f"/api/v2/projects/{project_id}/blueprint")
        assert get_bp_resp.status_code == 200
        get_bp_data = get_bp_resp.json()
        assert get_bp_data["feasibility_verdict"] == "FEASIBLE"
        assert len(get_bp_data["tasks"]) >= 3, f"GET blueprint data: {get_bp_data}"

    # --- 6. Test Module C: Workforce Allocator ---
    mock_allocation_json = {
        "assignments": [
            {
                "task_id": "T1",
                "task_title": "Env Setup",
                "assigned_to": user_credentials["email"],
                "rationale": "Best matching profile.",
                "skill_match_score": 1.0,
                "estimated_hours": 2.0
            },
            {
                "task_id": "T2",
                "task_title": "Build API",
                "assigned_to": user_credentials["email"],
                "rationale": "Experienced with FastAPI.",
                "skill_match_score": 0.8,
                "estimated_hours": 4.0
            }
        ],
        "member_workload": [
            {
                "member_name": user_credentials["email"],
                "total_assigned_hours": 6.0,
                "available_hours": 24.0,
                "utilization_percent": 25.0,
                "is_overloaded": False,
                "unmatched_skills_needed": []
            }
        ],
        "bottlenecks": [],
        "unassignable_tasks": []
    }

    with patch("src.modules.allocator.optimizer.invoke_llm_json") as mock_llm:
        mock_llm.return_value = json.dumps(mock_allocation_json)

        # POST /api/v2/projects/{id}/allocate
        alloc_resp = client.post(
            f"/api/v2/projects/{project_id}/allocate",
            json={}
        )
        assert alloc_resp.status_code == 200
        alloc_data = alloc_resp.json()
        assert len(alloc_data["assignments"]) >= 2, f"Alloc data: {alloc_data}"
        
        # Verify tasks are synced to Kanban board in the database
        kanban_resp = client.get(f"/api/v1/projects/{project_id}/tasks")
        assert kanban_resp.status_code == 200
        kanban_data = kanban_resp.json()
        assert len(kanban_data) >= 3

    # --- 7. Test Module D: Stateful Copilot ---
    with patch("src.modules.shared.llm_client.get_groq_client") as mock_groq:
        from unittest import mock
        mock_runnable = mock.MagicMock()
        mock_response = mock.MagicMock()
        mock_response.content = "No, that looks perfect. ⚠️ RULE VIOLATION: Banned OpenAI technology is suggested. Please use Groq API instead."
        mock_runnable.invoke.return_value = mock_response
        mock_groq.return_value = mock_runnable

        # POST /api/v2/projects/{id}/chat (Start session)
        chat_resp = client.post(
            f"/api/v2/projects/{project_id}/chat",
            json={"message": "Can we use OpenAI gpt-4o for embeddings?"}
        )
        assert chat_resp.status_code == 200
        chat_data = chat_resp.json()
        assert chat_data["contains_rule_violation"] is True
        assert "RULE VIOLATION" in chat_data["message"]
        session_id = chat_data["session_id"]
        assert session_id != ""

        # GET /api/v2/projects/{id}/chat/history
        history_resp = client.get(
            f"/api/v2/projects/{project_id}/chat/history",
            params={"session_id": session_id}
        )
        assert history_resp.status_code == 200
        history_data = history_resp.json()
        assert history_data["session_id"] == session_id
        assert history_data["total_messages"] == 2 # 1 User message, 1 AI response

        # DELETE /api/v2/projects/{id}/chat/{session_id}
        delete_resp = client.delete(f"/api/v2/projects/{project_id}/chat/{session_id}")
        assert delete_resp.status_code == 204

        # Confirm deleted
        history_check = client.get(
            f"/api/v2/projects/{project_id}/chat/history",
            params={"session_id": session_id}
        )
        assert history_check.status_code == 404
