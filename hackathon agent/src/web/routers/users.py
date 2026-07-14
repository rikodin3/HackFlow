"""FastAPI router for user profile updates, file uploads, data deletion, and exports."""

from datetime import datetime, timezone
import json
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from src.web.database import get_db
from src.web.models import User, UserProfile, UploadedFile, RefreshToken, AuditLog, Recommendation
from src.web.schemas import UserProfileOut, UserProfileUpdate
from src.web.auth.router import get_current_user, clear_auth_cookies
from src.web.utils.storage import save_avatar_file, delete_file, UPLOAD_DIR

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/users", tags=["Users"])


def utc_now():
    return datetime.now(timezone.utc)


def build_profile_response(
    profile: UserProfile,
    current_user: User,
    avatar_url: Optional[str] = None,
) -> UserProfileOut:
    linked_providers = sorted(
        {
            account.provider.lower()
            for account in current_user.oauth_accounts
            if account.provider
        }
    )

    return UserProfileOut(
        user_id=profile.user_id,
        full_name=profile.full_name,
        display_name=profile.display_name,
        bio=profile.bio,
        links=profile.links or {},
        skills=profile.skills,
        domains=profile.domains,
        location=profile.location,
        timezone=profile.timezone,
        onboarding_complete=profile.onboarding_complete,
        avatar_url=avatar_url,
        role=current_user.role,
        linked_providers=linked_providers,
    )


def reconcile_oauth_profile_links(profile: UserProfile, current_user: User) -> bool:
    links = dict(profile.links or {})
    changed = False

    for account in current_user.oauth_accounts:
        provider = (account.provider or "").lower()
        if provider == "github" and account.provider_user_id and not links.get("github"):
            links["github"] = f"https://github.com/user/{account.provider_user_id}"
            changed = True

    if changed:
        profile.links = links

    return changed


@router.get("/me", response_model=UserProfileOut)
def get_my_profile(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = current_user.profile
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not initialized.")

    avatar_url = None
    if profile.avatar_file_id:
        base_url = str(request.base_url).rstrip("/")
        avatar_url = f"{base_url}/api/v1/users/avatar/{profile.avatar_file_id}"

    if reconcile_oauth_profile_links(profile, current_user):
        db.commit()

    return build_profile_response(profile, current_user, avatar_url)


@router.patch("/me", response_model=UserProfileOut)
def update_profile(
    payload: UserProfileUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = current_user.profile
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not initialized.")

    # Update profile fields
    if payload.full_name is not None:
        profile.full_name = payload.full_name.strip()
    if payload.display_name is not None:
        profile.display_name = payload.display_name.strip()
    if payload.bio is not None:
        profile.bio = payload.bio.strip()
    if payload.links is not None:
        profile.links = payload.links
    if payload.skills is not None:
        profile.skills = payload.skills
    if payload.domains is not None:
        profile.domains = payload.domains
    if payload.location is not None:
        profile.location = payload.location.strip()
    if payload.timezone is not None:
        profile.timezone = payload.timezone.strip()

    # Complete onboarding if they fill in the basics
    if profile.full_name and profile.skills and not profile.onboarding_complete:
        profile.onboarding_complete = True
        # Trigger initial recommendations run if none exist yet
        try:
            db.flush()
            from src.web.routers.recommendations import run_user_recommendations
            existing_recs = db.query(Recommendation).filter_by(user_id=current_user.id).first()
            if not existing_recs:
                run_user_recommendations(db, current_user)
        except Exception as e:
            logger.error(f"Failed to generate initial recommendations on onboarding: {e}")

    audit = AuditLog(
        actor_user_id=current_user.id,
        action="update_profile",
        target_type="user",
        target_id=str(current_user.id),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent")
    )
    db.add(audit)
    db.commit()

    avatar_url = None
    if profile.avatar_file_id:
        base_url = str(request.base_url).rstrip("/")
        avatar_url = f"{base_url}/api/v1/users/avatar/{profile.avatar_file_id}"

    if reconcile_oauth_profile_links(profile, current_user):
        db.commit()

    return build_profile_response(profile, current_user, avatar_url)


@router.post("/me/avatar", response_model=UserProfileOut)
def upload_avatar(
    file: UploadFile,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = current_user.profile
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not initialized.")

    # 1. Save file to storage backend
    storage_path, size_bytes, error = save_avatar_file(file, current_user.id)
    if error:
        raise HTTPException(status_code=400, detail=error)

    # 2. Add entry to files table
    uploaded_file = UploadedFile(
        owner_user_id=current_user.id,
        filename=file.filename or "avatar.png",
        storage_path=storage_path,
        mime_type=file.content_type or "image/png",
        size_bytes=size_bytes
    )
    db.add(uploaded_file)
    db.flush()

    # 3. Revoke/delete old avatar file if present
    if profile.avatar_file_id:
        old_file = db.query(UploadedFile).filter_by(id=profile.avatar_file_id).first()
        if old_file:
            delete_file(old_file.storage_path)
            db.delete(old_file)

    # 4. Update profile pointer
    profile.avatar_file_id = uploaded_file.id

    audit = AuditLog(
        actor_user_id=current_user.id,
        action="upload_avatar",
        target_type="file",
        target_id=str(uploaded_file.id),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent")
    )
    db.add(audit)
    db.commit()

    base_url = str(request.base_url).rstrip("/")
    avatar_url = f"{base_url}/api/v1/users/avatar/{uploaded_file.id}"

    if reconcile_oauth_profile_links(profile, current_user):
        db.commit()

    return build_profile_response(profile, current_user, avatar_url)


@router.get("/avatar/{file_id}")
def serve_avatar(file_id: int, db: Session = Depends(get_db)):
    """Serves the user's avatar image publicly from disk."""
    file_record = db.query(UploadedFile).filter_by(id=file_id).first()
    if not file_record:
        raise HTTPException(status_code=404, detail="Avatar image not found.")

    filename = Path(file_record.storage_path).name
    physical_path = UPLOAD_DIR / filename

    if not physical_path.exists():
        raise HTTPException(status_code=404, detail="Avatar image not found on disk.")

    return FileResponse(physical_path, media_type=file_record.mime_type)


@router.post("/me/export")
def export_user_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generates and returns all PII and history associated with the user (GDPR Art 20 compliance)."""
    profile = current_user.profile
    
    # Load recommendations and audit logs
    recommendations_db = db.query(Recommendation).filter_by(user_id=current_user.id).all()
    logs_db = db.query(AuditLog).filter_by(actor_user_id=current_user.id).all()

    export_payload = {
        "identity": {
            "email": current_user.email,
            "created_at": current_user.created_at.isoformat(),
            "last_login_at": current_user.last_login_at.isoformat() if current_user.last_login_at else None
        },
        "profile": {
            "full_name": profile.full_name if profile else "",
            "display_name": profile.display_name if profile else "",
            "bio": profile.bio if profile else "",
            "links": profile.links if profile else {},
            "skills": profile.skills if profile else [],
            "domains": profile.domains if profile else [],
            "location": profile.location if profile else "",
            "timezone": profile.timezone if profile else ""
        },
        "recommendations_history": [
            {
                "input": rec.input_json,
                "result": rec.result_json,
                "created_at": rec.created_at.isoformat()
            }
            for rec in recommendations_db
        ],
        "activity_logs": [
            {
                "action": log.action,
                "target_type": log.target_type,
                "target_id": log.target_id,
                "ip_address": log.ip_address,
                "created_at": log.created_at.isoformat()
            }
            for log in logs_db
        ]
    }

    # Return as downloadable attachment
    headers = {"Content-Disposition": f'attachment; filename="hackflow_user_data_{current_user.id}.json"'}
    return Response(
        content=json.dumps(export_payload, indent=2),
        media_type="application/json",
        headers=headers
    )


@router.delete("/me")
def delete_my_account(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Soft-deletes the user account immediately. Sessions are revoked and data is scheduled for cleanup."""
    # 1. Set Soft Delete flag
    current_user.is_deleted = True
    current_user.is_active = False

    # 2. Revoke active refresh tokens
    db.query(RefreshToken).filter_by(user_id=current_user.id, revoked_at=None).update(
        {"revoked_at": utc_now()}
    )

    # 3. Log Audit event
    audit = AuditLog(
        actor_user_id=current_user.id,
        action="delete_account_soft",
        target_type="user",
        target_id=str(current_user.id),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
        details={"notice": "Soft-deleted. Scheduled for permanent deletion in 30 days."}
    )
    db.add(audit)
    db.commit()

    # 4. Clear Cookies
    clear_auth_cookies(response)
    return {"message": "Your account has been deactivated. It will be permanently removed in 30 days."}
