import os
import uuid
import pytest
from fastapi.testclient import TestClient

from src.web.main import app
from src.web.database import SessionLocal
from src.web.models import User, Team, TeamMembership, Project, ProjectIdea, ProjectTask, ProjectNote

@pytest.fixture(scope="module")
def team_test_client():
    return TestClient(app)

@pytest.fixture(scope="module")
def test_users_credentials():
    uid1 = uuid.uuid4().hex[:6]
    uid2 = uuid.uuid4().hex[:6]
    return {
        "owner": {
            "email": f"owner_{uid1}@example.com",
            "password": "SecurePassword123!"
        },
        "contributor": {
            "email": f"contrib_{uid2}@example.com",
            "password": "SecurePassword123!"
        }
    }

def test_complete_collaboration_workspace_flow(team_test_client, test_users_credentials):
    client = team_test_client
    
    # ─── 1. Create Owner & Contributor Accounts ───
    owner_creds = test_users_credentials["owner"]
    contrib_creds = test_users_credentials["contributor"]
    
    # Sign up owner
    resp = client.post("/api/v1/auth/signup", json=owner_creds)
    assert resp.status_code == 201
    
    # Sign up contributor
    resp = client.post("/api/v1/auth/signup", json=contrib_creds)
    assert resp.status_code == 201

    # Login Owner and save cookies
    login_resp = client.post("/api/v1/auth/login", json=owner_creds)
    assert login_resp.status_code == 200
    owner_cookies = dict(client.cookies)
    
    # Clear client cookies
    client.cookies.clear()
    
    # Login Contributor and save cookies
    login_resp = client.post("/api/v1/auth/login", json=contrib_creds)
    assert login_resp.status_code == 200
    contrib_cookies = dict(client.cookies)
    
    client.cookies.clear()

    # ─── 2. Create Team (as Owner) ───
    client.cookies.update(owner_cookies)
    team_payload = {
        "name": "Super Space Cadets",
        "description": "Building code in zero gravity.",
        "visibility": "private",
        "looking_for_members": True,
        "required_skills": ["Python", "FastAPI"],
        "max_members": 4
    }
    create_team_resp = client.post("/api/v1/teams", json=team_payload)
    assert create_team_resp.status_code == 201
    team_data = create_team_resp.json()
    team_id = team_data["id"]
    assert team_data["name"] == "Super Space Cadets"
    assert team_data["looking_for_members"] is True
    
    # ─── 3. Generate Invite Link (as Owner) ───
    invite_resp = client.post(f"/api/v1/teams/{team_id}/invite-link", json={
        "max_uses": 2,
        "default_role": "contributor",
        "expires_in_hours": 24
    })
    assert invite_resp.status_code in (200, 201)
    invite_data = invite_resp.json()
    invite_code = invite_data["code"]
    
    # ─── 4. Join Team (as Contributor) ───
    client.cookies.clear()
    client.cookies.update(contrib_cookies)
    
    join_resp = client.post(f"/api/v1/teams/join/{invite_code}")
    assert join_resp.status_code == 200
    joined_team_data = join_resp.json()
    assert len(joined_team_data["members"]) == 2
    
    # Verify both members are active and correct roles
    members_map = {m["email"]: m["role"] for m in joined_team_data["members"]}
    assert members_map[owner_creds["email"]] == "owner"
    assert members_map[contrib_creds["email"]] == "contributor"

    # ─── 5. Create Project Workspace (as Owner) ───
    client.cookies.clear()
    client.cookies.update(owner_cookies)
    
    project_payload = {
        "title": "Antigravity Scanner",
        "description": "Prototyping scanner logic.",
        "hackathon_url": "https://hackathon.example.com",
        "hackathon_name": "Zero-G Hackathon 2026",
        "submission_deadline": "2026-07-06T18:00:00Z"
    }
    project_resp = client.post(f"/api/v1/teams/{team_id}/projects", json=project_payload)
    assert project_resp.status_code == 201
    project_data = project_resp.json()
    project_id = project_data["id"]
    assert project_data["title"] == "Antigravity Scanner"

    # ─── 6. Add Idea & Vote (as Contributor) ───
    client.cookies.clear()
    client.cookies.update(contrib_cookies)
    
    idea_resp = client.post(f"/api/v1/projects/{project_id}/ideas", json={
        "title": "Ultrasonic Echo Mapping",
        "description": "Mapping obstacles using ultrasonic signals",
        "target_users": ["Astronauts"],
        "mvp_features": ["Sensor sweep", "3D point cloud"],
        "source": "manual"
    })
    assert idea_resp.status_code == 200
    idea_data = idea_resp.json()
    idea_id = idea_data["id"]
    
    # Vote on idea
    vote_resp = client.post(f"/api/v1/projects/{project_id}/ideas/{idea_id}/vote", json={"vote": "up"})
    assert vote_resp.status_code == 200
    assert vote_resp.json()["vote_score"] == 1

    # ─── 7. Create Task & Move (as Contributor) ───
    task_resp = client.post(f"/api/v1/projects/{project_id}/tasks", json={
        "title": "Integrate Fernet Crypto",
        "description": "Add encryption to oauth credentials storing.",
        "estimated_hours": 3.0,
        "is_mvp": True,
        "phase": "Security"
    })
    assert task_resp.status_code == 200
    task_data = task_resp.json()
    task_id = task_data["id"]
    assert task_data["status"] == "TODO"
    
    # Move task column to IN_PROGRESS
    move_resp = client.patch(f"/api/v1/projects/{project_id}/tasks/{task_id}/move", json={"new_status": "IN_PROGRESS"})
    assert move_resp.status_code == 200
    assert move_resp.json()["status"] == "IN_PROGRESS"

    # ─── 8. Write Notes & Optimistic Lock Verification (as Contributor) ───
    # Fetch initial notes v1
    notes_resp = client.get(f"/api/v1/projects/{project_id}/notes")
    assert notes_resp.status_code == 200
    notes_data = notes_resp.json()
    assert notes_data["version"] == 1
    
    # Save edits to v1, pushing version to v2
    update_resp = client.patch(f"/api/v1/projects/{project_id}/notes", json={
        "content": "First draft of API layout.",
        "expected_version": 1
    })
    assert update_resp.status_code == 200
    assert update_resp.json()["version"] == 2
    
    # Attempt to write again expecting v1 (should trigger 409 conflict since current version is now v2)
    conflict_resp = client.patch(f"/api/v1/projects/{project_id}/notes", json={
        "content": "Stale draft edit attempt.",
        "expected_version": 1
    })
    assert conflict_resp.status_code == 409
    assert conflict_resp.json()["detail"]["latest_version"] == 2

    # ─── 9. Read Activity Timeline ───
    activity_resp = client.get(f"/api/v1/projects/{project_id}/activities?limit=10")
    assert activity_resp.status_code == 200
    activities = activity_resp.json()["items"]
    # Verify task move is in activity logs
    types = [a["activity_type"] for a in activities]
    assert "task_moved" in types
