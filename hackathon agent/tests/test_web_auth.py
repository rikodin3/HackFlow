"""Integration tests for web authentication, session cookies, and profile endpoints."""

import os
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient

from src.web.main import app
from src.web.database import SessionLocal
from src.web.models import User

client = TestClient(app)


@pytest.fixture(scope="module")
def test_user_credentials():
    """Generates unique login credentials for the test module."""
    uid = uuid4().hex[:8]
    return {
        "email": f"test_user_{uid}@example.com",
        "password": "SuperSecurePassword123!"
    }


def test_auth_and_profile_flow(test_user_credentials):
    """Test user signup, login, cookie setting, profile update, token rotation, and deletion."""
    email = test_user_credentials["email"]
    password = test_user_credentials["password"]

    # 1. Test Signup
    signup_resp = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password}
    )
    assert signup_resp.status_code == 201
    signup_data = signup_resp.json()
    assert signup_data["email"] == email
    assert signup_data["role"] == "USER"
    assert signup_data["is_active"] is True

    # 2. Test Login
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password}
    )
    assert login_resp.status_code == 200
    assert "access_token" in client.cookies
    assert "refresh_token" in client.cookies

    # 3. Test Profile Inspection (Get profile /me)
    profile_resp = client.get("/api/v1/users/me")
    assert profile_resp.status_code == 200
    profile_data = profile_resp.json()
    assert profile_data["display_name"] == email.split("@")[0]
    assert profile_data["onboarding_complete"] is False

    # 4. Test Profile Update (Patch profile /me)
    patch_resp = client.patch(
        "/api/v1/users/me",
        json={
            "full_name": "Test User Name",
            "display_name": "tester",
            "bio": "Bio content",
            "skills": ["Python", "FastAPI"]
        }
    )
    assert patch_resp.status_code == 200
    patched_data = patch_resp.json()
    assert patched_data["full_name"] == "Test User Name"
    assert patched_data["display_name"] == "tester"
    assert patched_data["onboarding_complete"] is True  # Onboarding is completed when name/skills are filled

    # 4a. Verify that initial recommendations were computed automatically during onboarding
    latest_resp = client.get("/api/v1/recommendations/latest")
    assert latest_resp.status_code == 200
    latest_data = latest_resp.json()
    assert "recommendations" in latest_data["result_json"]

    # 4b. Run the standalone daily CLI task and verify it updates history
    from src.web.tasks.daily_recommendations import daily_run
    daily_run()

    history_resp = client.get("/api/v1/recommendations/history")
    assert history_resp.status_code == 200
    history_data = history_resp.json()
    assert len(history_data) >= 2

    # 5. Test Session Refresh (Token Rotation)
    refresh_resp = client.post("/api/v1/auth/refresh")
    assert refresh_resp.status_code == 200
    assert "access_token" in client.cookies
    assert "refresh_token" in client.cookies

    # 6. Test Logout
    logout_resp = client.post("/api/v1/auth/logout")
    assert logout_resp.status_code == 200
    # Cookies should be deleted / cleared
    assert not client.cookies.get("access_token")
    assert not client.cookies.get("refresh_token")

    # Clean up test user from the database
    db = SessionLocal()
    try:
        db_user = db.query(User).filter_by(email=email).first()
        if db_user:
            db.delete(db_user)
            db.commit()
    finally:
        db.close()
