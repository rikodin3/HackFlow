"""FastAPI router for administrative user management, status toggles, and security auditing."""

from datetime import datetime, timezone
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from src.web.database import get_db
from src.web.models import User, AuditLog, RefreshToken
from src.web.schemas import UserOut, AuditLogOut
from src.web.auth.router import get_current_admin

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin", tags=["Admin panel"])


def utc_now():
    return datetime.now(timezone.utc)


@router.get("/users", response_model=List[UserOut])
def list_users(
    skip: int = 0,
    limit: int = 50,
    include_deleted: bool = False,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Retrieve list of users (excluding or including soft-deleted ones) with pagination."""
    query = db.query(User)
    if not include_deleted:
        query = query.filter_by(is_deleted=False)
        
    users = query.offset(skip).limit(limit).all()
    return users


@router.put("/users/{user_id}/role", response_model=UserOut)
def change_user_role(
    user_id: int,
    role: str,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Change a user's role (e.g. 'USER', 'ADMIN'). Admins cannot change their own role."""
    role = role.strip().upper()
    if role not in ("USER", "ADMIN"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role selected. Allowed: 'USER', 'ADMIN'."
        )

    if user_id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own administrative role."
        )

    user = db.query(User).filter_by(id=user_id, is_deleted=False).first()
    if not user:
        raise HTTPException(status_code=404, detail="User account not found.")

    old_role = user.role
    user.role = role

    # Log action
    audit = AuditLog(
        actor_user_id=current_admin.id,
        action="change_user_role",
        target_type="user",
        target_id=str(user.id),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
        details={"old_role": old_role, "new_role": role}
    )
    db.add(audit)
    db.commit()

    logger.info(f"Admin {current_admin.email} changed role of user {user.email} to {role}")
    return user


@router.put("/users/{user_id}/status", response_model=UserOut)
def toggle_user_status(
    user_id: int,
    is_active: bool,
    request: Request,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Enable or disable a user account. Disabling immediately revokes their active sessions."""
    if user_id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot suspend your own administrative account."
        )

    user = db.query(User).filter_by(id=user_id, is_deleted=False).first()
    if not user:
        raise HTTPException(status_code=404, detail="User account not found.")

    user.is_active = is_active

    if not is_active:
        # Revoke all active refresh sessions immediately
        db.query(RefreshToken).filter_by(user_id=user.id, revoked_at=None).update(
            {"revoked_at": utc_now()}
        )
        action_name = "disable_user"
    else:
        action_name = "enable_user"

    audit = AuditLog(
        actor_user_id=current_admin.id,
        action=action_name,
        target_type="user",
        target_id=str(user.id),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent")
    )
    db.add(audit)
    db.commit()

    logger.info(f"Admin {current_admin.email} toggled status of {user.email} to active={is_active}")
    return user


@router.get("/audit-logs", response_model=List[AuditLogOut])
def list_audit_logs(
    skip: int = 0,
    limit: int = 50,
    action_filter: Optional[str] = None,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Retrieve security audit logs with pagination and optional action filtering."""
    query = db.query(AuditLog)
    if action_filter:
        query = query.filter_by(action=action_filter.strip())
        
    logs = query.order_by(AuditLog.created_at.desc()).offset(skip).limit(limit).all()
    return logs
