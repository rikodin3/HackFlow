"""FastAPI router for user authentication, registration, session management, and recovery."""

from datetime import datetime, timedelta, timezone
import hashlib
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from src.web.database import get_db
from src.web.config import settings
from src.web.models import User, UserProfile, UserCredentials, RefreshToken, AuditLog
from src.web.schemas import UserCreate, UserLogin, UserOut, PasswordResetRequest, PasswordReset
from src.web.auth.service import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from src.web.utils.email import send_verification_email, send_password_reset_email

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])


def utc_now():
    return datetime.now(timezone.utc)


def hash_token(token: str) -> str:
    """Hash raw token string to search safely in database."""
    return hashlib.sha256(token.encode()).hexdigest()


# --- Token Cookie Setters/Clearers ---

def set_auth_cookies(response: Response, access_token: str, refresh_token: str):
    """Set access and refresh tokens in HTTP-only cookies.

    secure=True when COOKIE_SECURE / production HTTPS; False for local HTTP dev.
    """
    secure = settings.COOKIE_SECURE
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        expires=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        samesite="lax",
        secure=secure,
        path="/"
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        expires=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        samesite="lax",
        secure=secure,
        path="/api/v1/auth/refresh"
    )


def clear_auth_cookies(response: Response):
    """Clear access and refresh tokens cookies."""
    response.delete_cookie("access_token", path="/")
    response.delete_cookie("refresh_token", path="/api/v1/auth/refresh")


# --- Authentication Dependency ---

def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """FastAPI dependency to extract and validate the logged-in user from secure cookies."""
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session credentials missing or expired."
        )

    claims = decode_token(token)
    if not claims or claims.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session token."
        )

    user_id = claims.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed session token."
        )

    user = db.query(User).filter_by(id=int(user_id), is_deleted=False).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account no longer exists."
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been disabled."
        )

    return user


def get_current_admin(current_user: User = Depends(get_current_user)) -> User:
    """FastAPI dependency to restrict endpoints to administrators only."""
    if current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative privileges required."
        )
    return current_user


# --- Auth Routes ---

@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def signup(payload: UserCreate, request: Request, db: Session = Depends(get_db)):
    # Validate user existence
    existing = db.query(User).filter_by(email=payload.email).first()
    if existing:
        if existing.is_deleted:
            # Re-activate soft-deleted user in real-world scenarios or reject
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email address is associated with a deactivated account."
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email address is already registered."
        )

    # 1. Create Base User
    new_user = User(email=payload.email, role="USER", is_active=True)
    db.add(new_user)
    db.flush()  # Generate user ID

    # 2. Create Profile
    # Default display name is local part of email
    default_name = payload.email.split("@")[0]
    profile = UserProfile(
        user_id=new_user.id,
        full_name=default_name,
        display_name=default_name
    )
    db.add(profile)

    # 3. Create Credentials
    hashed_pwd = hash_password(payload.password)
    # Generate verification token
    verification_token = create_access_token(
        {"sub": str(new_user.id), "type": "verification"},
        expires_delta=timedelta(hours=24)
    )
    hashed_verification_token = hash_token(verification_token)

    credentials = UserCredentials(
        user_id=new_user.id,
        password_hash=hashed_pwd,
        is_email_verified=False,
        email_verification_token_hash=hashed_verification_token,
        email_verification_expires_at=utc_now() + timedelta(hours=24)
    )
    db.add(credentials)

    # 4. Dispatch verification email (links to React SPA via FRONTEND_URL)
    try:
        email_sent = send_verification_email(new_user.email, verification_token)
    except Exception as e:
        logger.error(f"Failed to dispatch verification email: {e}")
        email_sent = False
    if not email_sent and settings.is_production:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to send verification email. Please try again later.",
        )

    # 5. Log Security Event
    audit = AuditLog(
        actor_user_id=new_user.id,
        action="signup",
        target_type="user",
        target_id=str(new_user.id),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent")
    )
    db.add(audit)
    db.commit()

    return new_user


@router.post("/login")
def login(payload: UserLogin, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=payload.email.strip().lower(), is_deleted=False).first()

    # Reject if no user or no password (OAuth user trying password login)
    if not user or not user.credentials or not user.credentials.password_hash:
        # Record failed audit event
        audit = AuditLog(
            action="failed_login_bad_credentials",
            target_type="user",
            target_id=payload.email,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent")
        )
        db.add(audit)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )

    # Verify Password
    if not verify_password(payload.password, user.credentials.password_hash):
        audit = AuditLog(
            action="failed_login_wrong_password",
            target_type="user",
            target_id=str(user.id),
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent")
        )
        db.add(audit)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )

    # Verify Active Status
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been disabled."
        )

    # If Admin user has 2FA enabled, stop here and prompt for 2FA token
    if user.credentials.two_factor_enabled:
        # For simplicity in Phase 1, we return a 2FA requirement payload
        # This will be verified on /auth/verify-2fa which generates final tokens
        return {
            "require_2fa": True,
            "user_id": user.id,
            "message": "TOTP code required."
        }

    # Generate Session Tokens
    access_token = create_access_token({"sub": str(user.id)})
    refresh_token = create_refresh_token({"sub": str(user.id)})

    # Hash and save refresh token to database
    hashed_rf = hash_token(refresh_token)
    db_rf = RefreshToken(
        user_id=user.id,
        token_hash=hashed_rf,
        device_name="Web Browser",
        expires_at=utc_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    db.add(db_rf)

    # Update metadata
    user.last_login_at = utc_now()

    # Log Security Event
    audit = AuditLog(
        actor_user_id=user.id,
        action="login",
        target_type="user",
        target_id=str(user.id),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent")
    )
    db.add(audit)
    db.commit()

    # Set cookies on response
    set_auth_cookies(response, access_token, refresh_token)
    return {"message": "Success", "user": {"id": user.id, "email": user.email, "role": user.role}}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    refresh_cookie = request.cookies.get("refresh_token")
    if refresh_cookie:
        hashed_rf = hash_token(refresh_cookie)
        db_rf = db.query(RefreshToken).filter_by(token_hash=hashed_rf).first()
        if db_rf:
            db_rf.revoked_at = utc_now()
            db.commit()

    clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.post("/refresh")
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    """Rotates refresh token and returns new tokens in cookies. Implements theft detection."""
    refresh_cookie = request.cookies.get("refresh_token")
    if not refresh_cookie:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again."
        )

    claims = decode_token(refresh_cookie)
    if not claims or claims.get("type") != "refresh":
        clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh session."
        )

    user_id = claims.get("sub")
    hashed_rf = hash_token(refresh_cookie)

    # Fetch token record from database
    db_rf = db.query(RefreshToken).filter_by(token_hash=hashed_rf).first()

    # --- Token Reuse / Theft Detection ---
    if db_rf and db_rf.replaced_by_token_id is not None:
        logger.warning(f"Reused refresh token detected for User ID {user_id}! Possible session hijack.")
        # IMMEDIATELY revoke all active refresh tokens for this user
        db.query(RefreshToken).filter_by(user_id=int(user_id), revoked_at=None).update(
            {"revoked_at": utc_now()}
        )
        db.commit()
        clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Security alert: Session compromised. Please re-authenticate."
        )

    if not db_rf or db_rf.revoked_at or db_rf.expires_at < utc_now():
        clear_auth_cookies(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again."
        )

    # Valid token. Rotate it (generate new access + refresh token)
    new_access = create_access_token({"sub": str(user_id)})
    new_refresh = create_refresh_token({"sub": str(user_id)})
    hashed_new_rf = hash_token(new_refresh)

    # Create new DB token
    new_db_rf = RefreshToken(
        user_id=int(user_id),
        token_hash=hashed_new_rf,
        device_name=db_rf.device_name,
        expires_at=utc_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    db.add(new_db_rf)
    db.flush()

    # Link old token to the new one and revoke old token
    db_rf.replaced_by_token_id = new_db_rf.id
    db_rf.revoked_at = utc_now()
    db.commit()

    # Set cookies
    set_auth_cookies(response, new_access, new_refresh)
    return {"message": "Tokens refreshed."}


@router.post("/verify-email")
def verify_email(token: str, db: Session = Depends(get_db)):
    claims = decode_token(token)
    if not claims or claims.get("type") != "verification":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token."
        )

    user_id = claims.get("sub")
    hashed_token = hash_token(token)

    # Validate against stored token
    credentials = db.query(UserCredentials).filter_by(user_id=int(user_id)).first()
    if not credentials or credentials.email_verification_token_hash != hashed_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification credentials."
        )

    if credentials.email_verification_expires_at < utc_now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification link expired."
        )

    # Verify email
    credentials.is_email_verified = True
    credentials.email_verification_token_hash = None
    credentials.email_verification_expires_at = None
    db.commit()

    return {"message": "Email verified successfully. You can now log in."}


@router.post("/forgot-password")
def forgot_password(payload: PasswordResetRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=payload.email.strip().lower(), is_deleted=False).first()
    # Safe return even if user doesn't exist (prevents account enumeration)
    if not user or not user.credentials:
        return {"message": "If the account exists, a password reset link has been sent."}

    # Generate Reset Token
    reset_token = create_access_token(
        {"sub": str(user.id), "type": "reset"},
        expires_delta=timedelta(hours=1)
    )
    hashed_token = hash_token(reset_token)

    # Save to credentials
    user.credentials.password_reset_token_hash = hashed_token
    user.credentials.password_reset_expires_at = utc_now() + timedelta(hours=1)
    db.commit()

    # Send Email (links to React SPA via FRONTEND_URL)
    try:
        email_sent = send_password_reset_email(user.email, reset_token)
    except Exception as e:
        logger.error(f"Failed to dispatch password reset email: {e}")
        email_sent = False
    if not email_sent:
        logger.error("Password reset email could not be sent for user %s", user.id)

    return {"message": "If the account exists, a password reset link has been sent."}


@router.post("/reset-password")
def reset_password(payload: PasswordReset, db: Session = Depends(get_db)):
    claims = decode_token(payload.token)
    if not claims or claims.get("type") != "reset":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token."
        )

    user_id = claims.get("sub")
    hashed_token = hash_token(payload.token)

    credentials = db.query(UserCredentials).filter_by(user_id=int(user_id)).first()
    if not credentials or credentials.password_reset_token_hash != hashed_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid reset credentials."
        )

    if credentials.password_reset_expires_at < utc_now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset token expired."
        )

    # Update Password
    credentials.password_hash = hash_password(payload.new_password)
    credentials.password_changed_at = utc_now()
    credentials.password_reset_token_hash = None
    credentials.password_reset_expires_at = None

    # Revoke all active refresh tokens/sessions for safety on password change
    db.query(RefreshToken).filter_by(user_id=int(user_id), revoked_at=None).update(
        {"revoked_at": utc_now()}
    )

    db.commit()
    return {"message": "Password changed successfully. Please log in with your new password."}
