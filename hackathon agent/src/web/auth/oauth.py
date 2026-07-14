"""OAuth integration logic for Google and GitHub authentication."""

from datetime import datetime, timedelta, timezone
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
import requests
from sqlalchemy.orm import Session

from src.web.database import get_db
from src.web.models import User, UserProfile, UserCredentials, OAuthAccount, RefreshToken, AuditLog
from src.web.config import settings
from src.web.auth.router import set_auth_cookies, hash_token, clear_auth_cookies

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/oauth", tags=["OAuth"])


def utc_now():
    return datetime.now(timezone.utc)


def oauth_profile_links(provider: str, provider_profile: dict) -> dict:
    """Return profile links that can be confidently derived from OAuth data."""
    if provider == "github":
        login = provider_profile.get("login")
        if login:
            return {"github": f"https://github.com/{login}"}

    if provider == "google":
        profile_url = provider_profile.get("profile")
        if profile_url:
            return {"google_profile": profile_url}

    return {}


def merge_profile_links(user: User, provider: str, provider_profile: dict) -> None:
    if not user.profile:
        return

    new_links = oauth_profile_links(provider, provider_profile)
    if not new_links:
        return

    user.profile.links = {
        **(user.profile.links or {}),
        **new_links,
    }


@router.get("/{provider}/login")
def oauth_login(provider: str, request: Request):
    """Redirect user to the OAuth provider's consent screen."""
    provider = provider.lower()
    base_url = str(request.base_url).rstrip("/")
    redirect_uri = f"{base_url}/api/v1/auth/oauth/{provider}/callback"

    if provider == "google":
        if not settings.GOOGLE_CLIENT_ID:
            raise HTTPException(status_code=501, detail="Google OAuth not configured.")
        auth_url = (
            f"https://accounts.google.com/o/oauth2/v2/auth?"
            f"client_id={settings.GOOGLE_CLIENT_ID}&"
            f"redirect_uri={redirect_uri}&"
            f"response_type=code&"
            f"scope=openid%20profile%20email&"
            f"prompt=consent"
        )
        return RedirectResponse(auth_url)

    elif provider == "github":
        if not settings.GITHUB_CLIENT_ID:
            raise HTTPException(status_code=501, detail="GitHub OAuth not configured.")
        auth_url = (
            f"https://github.com/login/oauth/authorize?"
            f"client_id={settings.GITHUB_CLIENT_ID}&"
            f"redirect_uri={redirect_uri}&"
            f"scope=user:email"
        )
        return RedirectResponse(auth_url)

    raise HTTPException(status_code=400, detail=f"Unsupported OAuth provider: {provider}")


@router.get("/{provider}/callback")
def oauth_callback(
    provider: str,
    code: str,
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    """Handle OAuth token exchange and user provisioning/linking."""
    provider = provider.lower()
    base_url = str(request.base_url).rstrip("/")
    redirect_uri = f"{base_url}/api/v1/auth/oauth/{provider}/callback"

    email = None
    provider_user_id = None
    display_name = None
    avatar_url = None
    oauth_email_verified = False
    provider_profile = {}

    try:
        # 1. Fetch tokens and user details from Provider APIs
        if provider == "google":
            # Exchange code for tokens
            token_resp = requests.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "code": code,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
                timeout=10
            )
            token_resp.raise_for_status()
            tokens = token_resp.json()
            access_token = tokens["access_token"]

            # Fetch Google Profile details
            user_resp = requests.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=10
            )
            user_resp.raise_for_status()
            provider_profile = user_resp.json()

            provider_user_id = str(provider_profile["sub"])
            email = provider_profile.get("email").strip().lower()
            display_name = provider_profile.get("name") or provider_profile.get("given_name")
            avatar_url = provider_profile.get("picture")
            oauth_email_verified = provider_profile.get("email_verified", False)

        elif provider == "github":
            # Exchange code for tokens
            token_resp = requests.post(
                "https://github.com/login/oauth/access_token",
                headers={"Accept": "application/json"},
                data={
                    "client_id": settings.GITHUB_CLIENT_ID,
                    "client_secret": settings.GITHUB_CLIENT_SECRET,
                    "code": code,
                    "redirect_uri": redirect_uri,
                },
                timeout=10
            )
            token_resp.raise_for_status()
            tokens = token_resp.json()
            access_token = tokens["access_token"]

            # Fetch GitHub user profile
            user_resp = requests.get(
                "https://api.github.com/user",
                headers={"Authorization": f"token {access_token}"},
                timeout=10
            )
            user_resp.raise_for_status()
            provider_profile = user_resp.json()

            provider_user_id = str(provider_profile["id"])
            display_name = provider_profile.get("name") or provider_profile.get("login")
            avatar_url = provider_profile.get("avatar_url")

            # Fetch verified emails list
            emails_resp = requests.get(
                "https://api.github.com/user/emails",
                headers={"Authorization": f"token {access_token}"},
                timeout=10
            )
            emails_resp.raise_for_status()
            emails = emails_resp.json()

            # Find primary verified email
            for em in emails:
                if em.get("primary") and em.get("verified"):
                    email = em.get("email").strip().lower()
                    oauth_email_verified = True
                    break
            # Fallback if no primary verified
            if not email and emails:
                email = emails[0].get("email").strip().lower()
                oauth_email_verified = emails[0].get("verified", False)

        else:
            raise HTTPException(status_code=400, detail="Invalid provider")

    except Exception as e:
        logger.error(f"OAuth callback exchange failed: {e}")
        # Redirect to login page with error query parameter
        return RedirectResponse(f"{settings.FRONTEND_URL}/login?error=OAuth exchange failed. Try again.")

    if not email:
        return RedirectResponse(f"{settings.FRONTEND_URL}/login?error=Could not retrieve a valid email address.")

    # 2. Check if this OAuth account is already registered
    oauth_record = db.query(OAuthAccount).filter_by(
        provider=provider,
        provider_user_id=provider_user_id
    ).first()

    target_user = None

    if oauth_record:
        # Already linked to a local account, load user
        target_user = oauth_record.user
        oauth_record.last_used_at = utc_now()
        merge_profile_links(target_user, provider, provider_profile)
    else:
        # Check if email is already in use by a local account
        existing_user = db.query(User).filter_by(email=email, is_deleted=False).first()

        if existing_user:
            # --- Safe Linking Rule Verification ---
            # Automatically link ONLY if existing local user is verified AND OAuth provider verified email
            is_local_verified = (
                existing_user.credentials and existing_user.credentials.is_email_verified
            )
            if is_local_verified and oauth_email_verified:
                # Link OAuth account safely
                oauth_record = OAuthAccount(
                    user_id=existing_user.id,
                    provider=provider,
                    provider_user_id=provider_user_id,
                    provider_email=email,
                    linked_at=utc_now()
                )
                db.add(oauth_record)
                target_user = existing_user
                merge_profile_links(target_user, provider, provider_profile)
                logger.info(f"Safely linked OAuth {provider} account to verified user {email}")
            else:
                # Reject automatic link due to hijacking vulnerability
                logger.warning(f"Prevented unverified account link hijack attempt on {email}")
                return RedirectResponse(
                    f"{settings.FRONTEND_URL}/login?error=This email is already in use. Please log in with password first to link OAuth."
                )
        else:
            # 3. Provision new user
            target_user = User(email=email, role="USER", is_active=True)
            db.add(target_user)
            db.flush()

            # Profile creation
            profile = UserProfile(
                user_id=target_user.id,
                full_name=display_name or email.split("@")[0],
                display_name=display_name or email.split("@")[0]
            )
            profile.links = oauth_profile_links(provider, provider_profile)
            db.add(profile)

            # Credentials (empty password for OAuth-only users, marked verified)
            credentials = UserCredentials(
                user_id=target_user.id,
                password_hash=None,
                is_email_verified=True
            )
            db.add(credentials)

            # Link OAuth
            oauth_record = OAuthAccount(
                user_id=target_user.id,
                provider=provider,
                provider_user_id=provider_user_id,
                provider_email=email,
                linked_at=utc_now()
            )
            db.add(oauth_record)
            logger.info(f"Provisioned new OAuth user: {email} ({provider})")

    # 4. Generate Session Cookies & Log Audit
    from src.web.auth.router import create_access_token, create_refresh_token

    access_token = create_access_token({"sub": str(target_user.id)})
    refresh_token = create_refresh_token({"sub": str(target_user.id)})
    hashed_rf = hash_token(refresh_token)

    db_rf = RefreshToken(
        user_id=target_user.id,
        token_hash=hashed_rf,
        device_name=f"{provider.capitalize()} OAuth Login",
        expires_at=utc_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    db.add(db_rf)

    target_user.last_login_at = utc_now()

    audit = AuditLog(
        actor_user_id=target_user.id,
        action=f"login_oauth_{provider}",
        target_type="user",
        target_id=str(target_user.id),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent")
    )
    db.add(audit)
    db.commit()

    # Redirect to profile page on successful authentication
    redirect_resp = RedirectResponse(f"{settings.FRONTEND_URL}/profile")
    set_auth_cookies(redirect_resp, access_token, refresh_token)
    return redirect_resp
