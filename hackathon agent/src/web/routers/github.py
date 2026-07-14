import hmac
import hashlib
import logging
import secrets
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Dict
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc

from src.web.database import get_db
from src.web.auth.router import get_current_user
from src.web.models import User, Team, TeamMembership, Project, ProjectTask, ProjectActivity, GitHubRepoLink, GitHubUserToken
from src.web.sync.manager import ws_manager
from src.web.services.activity_service import log_activity
from src.web.services.github_crypto import encrypt_token, decrypt_token, verify_github_signature
from src.web.schemas import (
    GitHubCreateRepo, GitHubLinkRepo, GitHubSyncStatusOut, GitHubUserStatusOut,
    MembershipRole, GitHubSyncStatus, TaskStatus
)

# Note: We will define an alias for github_service imports
import src.web.services.github_service as gh_svc
from src.web.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["GitHub Integration"])


def utc_now():
    return datetime.now(timezone.utc)


# ─── Auth/Access Dependencies ───

def get_project_owner_membership(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> TeamMembership:
    """Verifies user is the owner of the project's team."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    membership = db.query(TeamMembership).filter(
        TeamMembership.team_id == project.team_id,
        TeamMembership.user_id == current_user.id,
        TeamMembership.status == "active",
        TeamMembership.membership_role == MembershipRole.OWNER.value
    ).first()
    
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Only the Team Owner can modify GitHub repository links."
        )
    return membership


def get_project_active_membership(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> TeamMembership:
    """Verifies user is an active member of the project's team."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    membership = db.query(TeamMembership).filter(
        TeamMembership.team_id == project.team_id,
        TeamMembership.user_id == current_user.id,
        TeamMembership.status == "active"
    ).first()
    
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You are not a member of this team."
        )
    return membership


# ─── OAuth Flow Endpoints ───

@router.get("/auth/oauth/github/connect-repos")
def connect_github_oauth(
    request: Request,
    state: str = Query(...),  # State passed by frontend to verify login context
    current_user: User = Depends(get_current_user)
):
    """Initiates GitHub OAuth flow requesting elevated repo permissions."""
    from src.web.config import settings
    # State parameter contains sub user id to verify callback
    base_url = str(request.base_url).rstrip("/")
    oauth_callback_url = f"{base_url}/api/v1/auth/oauth/github/connect-repos/callback"
    state_payload = f"{current_user.id}:{state}"
    scopes = "repo,admin:repo_hook,read:org"
    redirect_uri = f"https://github.com/login/oauth/authorize?client_id={settings.GITHUB_CLIENT_ID}&redirect_uri={oauth_callback_url}&scope={scopes}&state={state_payload}"
    return {"url": redirect_uri}


@router.get("/auth/oauth/github/connect-repos/callback")
def connect_github_callback(
    code: str,
    state: str,
    db: Session = Depends(get_db)
):
    """Handles OAuth redirect callback from GitHub."""
    try:
        parts = state.split(":")
        user_id = int(parts[0])
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid OAuth state parameter.")
        
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=400, detail="User not found.")
        
    try:
        # Exchange code for access token
        token_data = gh_svc.exchange_oauth_code(code)
        access_token = token_data.get("access_token")
        scopes_granted = token_data.get("scope", "").split(",")
        
        # Get user details
        profile_data = gh_svc.get_user_profile(access_token)
        username = profile_data.get("login")
        gh_uid = profile_data.get("id")
        
        # Save token
        encrypted = encrypt_token(access_token)
        
        existing = db.query(GitHubUserToken).filter(GitHubUserToken.user_id == user_id).first()
        if existing:
            existing.access_token_encrypted = encrypted
            existing.github_username = username
            existing.github_user_id = gh_uid
            existing.scopes = scopes_granted
            existing.granted_at = utc_now()
        else:
            new_token = GitHubUserToken(
                user_id=user_id,
                access_token_encrypted=encrypted,
                github_username=username,
                github_user_id=gh_uid,
                scopes=scopes_granted,
                granted_at=utc_now()
            )
            db.add(new_token)
            
        db.commit()
        # Redirect back to frontend page
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/profile?github=connected")
    except Exception as e:
        db.rollback()
        logger.error(f"GitHub OAuth callback failure: {e}")
        return RedirectResponse(url=f"{settings.FRONTEND_URL}/profile?github=error")


@router.get("/github/status", response_model=GitHubUserStatusOut)
def get_github_connection_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Checks if the user has active elevated GitHub repository tokens."""
    token = db.query(GitHubUserToken).filter(GitHubUserToken.user_id == current_user.id).first()
    if not token:
        return GitHubUserStatusOut(connected=False, github_username=None, scopes=[], granted_at=None)
    return GitHubUserStatusOut(
        connected=True,
        github_username=token.github_username,
        scopes=token.scopes,
        granted_at=token.granted_at
    )


@router.delete("/github/disconnect", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_github(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Revokes the user's elevated GitHub token from Hackflow."""
    token = db.query(GitHubUserToken).filter(GitHubUserToken.user_id == current_user.id).first()
    if token:
        try:
            db.delete(token)
            db.commit()
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to delete github token: {e}")
            raise HTTPException(status_code=500, detail="Failed to disconnect account.")


# ─── Workspace Repo Linking Endpoints ───

@router.post("/projects/{project_id}/github/create-repo", response_model=GitHubSyncStatusOut)
def create_project_repo(
    project_id: int,
    payload: GitHubCreateRepo,
    membership: TeamMembership = Depends(get_project_owner_membership),
    db: Session = Depends(get_db),
    request: Request = None
):
    """Creates a new repository on GitHub and registers workspace webhooks. Owner only."""
    user_token = db.query(GitHubUserToken).filter(GitHubUserToken.user_id == membership.user_id).first()
    if not user_token:
        raise HTTPException(
            status_code=status.HTTP_412_PRECONDITION_FAILED,
            detail="You must connect your GitHub account with repository scopes first."
        )
        
    # Check if repo link already exists
    existing = db.query(GitHubRepoLink).filter(GitHubRepoLink.project_id == project_id).first()
    if existing and existing.sync_status != "UNLINKED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This project workspace already has a linked GitHub repository."
        )
        
    token = decrypt_token(user_token.access_token_encrypted)
    webhook_secret = secrets.token_hex(32)
    
    try:
        # Create GitHub repo
        repo_data = gh_svc.create_repository(
            token=token,
            name=payload.name,
            private=payload.private,
            description=payload.description or f"Workspace repository for {payload.name}",
            auto_init=payload.auto_init,
            gitignore_template=payload.gitignore_template
        )
        
        repo_full_name = repo_data.get("full_name")
        repo_id = repo_data.get("id")
        repo_url = repo_data.get("html_url")
        default_branch = repo_data.get("default_branch", "main")
        
        # Register webhook
        base_url = str(request.base_url).rstrip("/")
        # Verify if callback points to local or prod
        callback_url = f"{base_url}/api/v1/webhooks/github"
        owner_name = repo_data.get("owner", {}).get("login")
        
        hook_id = None
        try:
            hook_data = gh_svc.register_webhook(
                token=token,
                owner=owner_name,
                repo=payload.name,
                callback_url=callback_url,
                secret=webhook_secret
            )
            hook_id = hook_data.get("id")
        except Exception as hook_err:
            logger.error(f"Failed to register webhook on created repo: {hook_err}")
            # Non-blocking, fallback to active sync mode with alert
            
        # Seed Repo Link database record
        enc_secret = encrypt_token(webhook_secret)
        
        if existing:
            existing.github_repo_id = repo_id
            existing.repo_full_name = repo_full_name
            existing.repo_url = repo_url
            existing.default_branch = default_branch
            existing.sync_status = GitHubSyncStatus.ACTIVE_SYNC.value
            existing.webhook_id = hook_id
            existing.webhook_secret = enc_secret
            existing.connected_by_user_id = membership.user_id
            existing.created_at = utc_now()
            repo_link = existing
        else:
            repo_link = GitHubRepoLink(
                project_id=project_id,
                github_repo_id=repo_id,
                repo_full_name=repo_full_name,
                repo_url=repo_url,
                default_branch=default_branch,
                sync_status=GitHubSyncStatus.ACTIVE_SYNC.value,
                webhook_id=hook_id,
                webhook_secret=enc_secret,
                connected_by_user_id=membership.user_id,
                created_at=utc_now()
            )
            db.add(repo_link)
            
        db.commit()
        
        # Log and broadcast activity
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(log_activity(
            db=db,
            project_id=project_id,
            activity_type="project_status_changed",
            actor_user_id=membership.user_id,
            actor_display_name=actor_name,
            summary=f"GitHub repository '{repo_full_name}' was created and linked.",
            metadata={"repo_name": repo_full_name}
        ))
        
        return GitHubSyncStatusOut(
            sync_status=GitHubSyncStatus(repo_link.sync_status),
            repo_full_name=repo_link.repo_full_name,
            repo_url=repo_link.repo_url,
            default_branch=repo_link.default_branch,
            cached_commits=repo_link.cached_commits,
            cached_prs=repo_link.cached_prs,
            cached_issues=repo_link.cached_issues,
            last_synced_at=repo_link.last_synced_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"GitHub repository link creation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initialize workspace repository."
        )


@router.post("/projects/{project_id}/github/link-repo", response_model=GitHubSyncStatusOut)
def link_project_repo(
    project_id: int,
    payload: GitHubLinkRepo,
    membership: TeamMembership = Depends(get_project_owner_membership),
    db: Session = Depends(get_db),
    request: Request = None
):
    """Links an existing GitHub repository to the workspace. Owner only."""
    user_token = db.query(GitHubUserToken).filter(GitHubUserToken.user_id == membership.user_id).first()
    if not user_token:
        raise HTTPException(
            status_code=status.HTTP_412_PRECONDITION_FAILED,
            detail="Connect GitHub profile first."
        )
        
    existing = db.query(GitHubRepoLink).filter(GitHubRepoLink.project_id == project_id).first()
    if existing and existing.sync_status != "UNLINKED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A repository is already linked."
        )
        
    token = decrypt_token(user_token.access_token_encrypted)
    parts = payload.repo_full_name.split("/")
    if len(parts) != 2:
        raise HTTPException(status_code=400, detail="Invalid repository path format. Must be owner/repo.")
    owner, repo = parts
    
    webhook_secret = secrets.token_hex(32)
    
    try:
        # Check user admin permissions
        repo_data = gh_svc.get_repo_details(token, owner, repo)
        perms = repo_data.get("permissions", {})
        if not perms.get("admin", False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You must have administrative privileges on the repository to install webhooks."
            )
            
        # Register Webhook
        base_url = str(request.base_url).rstrip("/")
        callback_url = f"{base_url}/api/v1/webhooks/github"
        
        hook_id = None
        try:
            hook_data = gh_svc.register_webhook(
                token=token,
                owner=owner,
                repo=repo,
                callback_url=callback_url,
                secret=webhook_secret
            )
            hook_id = hook_data.get("id")
        except Exception as hook_err:
            logger.error(f"Failed to register webhook on existing repository: {hook_err}")
            
        # Fetch initial commits/PRs/issues
        feed = gh_svc.fetch_repo_feed(token, owner, repo)
        
        # Serialize commits summary
        commits_cached = []
        for c in feed["commits"][:20]:
            commit_info = c.get("commit", {})
            commits_cached.append({
                "sha": c.get("sha", "")[:7],
                "message": commit_info.get("message", ""),
                "author": commit_info.get("author", {}).get("name", "Unknown"),
                "date": commit_info.get("author", {}).get("date", ""),
                "url": c.get("html_url", "")
            })
            
        prs_cached = []
        for pr in feed["prs"][:20]:
            prs_cached.append({
                "number": pr.get("number"),
                "title": pr.get("title"),
                "state": pr.get("state"),
                "author": pr.get("user", {}).get("login"),
                "url": pr.get("html_url")
            })
            
        issues_cached = []
        for i in feed["issues"][:30]:
            issues_cached.append({
                "number": i.get("number"),
                "title": i.get("title"),
                "state": i.get("state"),
                "author": i.get("user", {}).get("login"),
                "url": i.get("html_url")
            })
            
        enc_secret = encrypt_token(webhook_secret)
        
        if existing:
            existing.github_repo_id = payload.repo_id
            existing.repo_full_name = payload.repo_full_name
            existing.repo_url = repo_data.get("html_url")
            existing.default_branch = payload.default_branch
            existing.sync_status = GitHubSyncStatus.ACTIVE_SYNC.value
            existing.webhook_id = hook_id
            existing.webhook_secret = enc_secret
            existing.cached_commits = commits_cached
            existing.cached_prs = prs_cached
            existing.cached_issues = issues_cached
            existing.connected_by_user_id = membership.user_id
            existing.created_at = utc_now()
            existing.last_synced_at = utc_now()
            repo_link = existing
        else:
            repo_link = GitHubRepoLink(
                project_id=project_id,
                github_repo_id=payload.repo_id,
                repo_full_name=payload.repo_full_name,
                repo_url=repo_data.get("html_url"),
                default_branch=payload.default_branch,
                sync_status=GitHubSyncStatus.ACTIVE_SYNC.value,
                webhook_id=hook_id,
                webhook_secret=enc_secret,
                cached_commits=commits_cached,
                cached_prs=prs_cached,
                cached_issues=issues_cached,
                connected_by_user_id=membership.user_id,
                created_at=utc_now(),
                last_synced_at=utc_now()
            )
            db.add(repo_link)
            
        db.commit()
        
        # Log and broadcast activity
        import asyncio
        actor_name = membership.user.profile.display_name if membership.user.profile else membership.user.email
        asyncio.run(log_activity(
            db=db,
            project_id=project_id,
            activity_type="project_status_changed",
            actor_user_id=membership.user_id,
            actor_display_name=actor_name,
            summary=f"GitHub repository '{payload.repo_full_name}' linked successfully.",
            metadata={"repo_name": payload.repo_full_name}
        ))
        
        return GitHubSyncStatusOut(
            sync_status=GitHubSyncStatus(repo_link.sync_status),
            repo_full_name=repo_link.repo_full_name,
            repo_url=repo_link.repo_url,
            default_branch=repo_link.default_branch,
            cached_commits=repo_link.cached_commits,
            cached_prs=repo_link.cached_prs,
            cached_issues=repo_link.cached_issues,
            last_synced_at=repo_link.last_synced_at
        )
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to link repository: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to connect existing repository."
        )


@router.delete("/projects/{project_id}/github/unlink", response_model=GitHubSyncStatusOut)
def unlink_project_repo(
    project_id: int,
    membership: TeamMembership = Depends(get_project_owner_membership),
    db: Session = Depends(get_db)
):
    """Disconnects the GitHub repository link and deletes the webhook. Owner only."""
    repo_link = db.query(GitHubRepoLink).filter(GitHubRepoLink.project_id == project_id).first()
    if not repo_link or repo_link.sync_status == "UNLINKED":
        raise HTTPException(status_code=400, detail="No active repository link found.")
        
    try:
        user_token = db.query(GitHubUserToken).filter(GitHubUserToken.user_id == membership.user_id).first()
        if user_token and repo_link.webhook_id:
            token = decrypt_token(user_token.access_token_encrypted)
            parts = repo_link.repo_full_name.split("/")
            if len(parts) == 2:
                owner, repo = parts
                # Async delete webhook
                gh_svc.delete_webhook(token, owner, repo, repo_link.webhook_id)
                
        # Transition status
        repo_link.sync_status = GitHubSyncStatus.UNLINKED.value
        repo_link.webhook_id = None
        repo_link.last_synced_at = utc_now()
        db.commit()
        db.refresh(repo_link)
        
        # Broadcast unlink
        import asyncio
        asyncio.run(ws_manager.broadcast(project_id, {
            "type": "github_unlinked",
            "event_id": str(uuid.uuid4()),
            "project_id": project_id,
            "actor_user_id": membership.user_id,
            "timestamp": utc_now().isoformat(),
            "payload": {}
        }))
        
        return GitHubSyncStatusOut(
            sync_status=GitHubSyncStatus(repo_link.sync_status),
            repo_full_name=None,
            repo_url=None,
            default_branch=None,
            cached_commits=[],
            cached_prs=[],
            cached_issues=[],
            last_synced_at=repo_link.last_synced_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to unlink repository: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete repository link."
        )


@router.get("/projects/{project_id}/github/sync-status", response_model=GitHubSyncStatusOut)
def get_repo_sync_status(
    project_id: int,
    membership: TeamMembership = Depends(get_project_active_membership),
    db: Session = Depends(get_db)
):
    """Retrieves current repository link synchronization status. Member only."""
    repo_link = db.query(GitHubRepoLink).filter(GitHubRepoLink.project_id == project_id).first()
    if not repo_link:
        return GitHubSyncStatusOut(
            sync_status=GitHubSyncStatus.UNLINKED,
            repo_full_name=None,
            repo_url=None,
            default_branch=None,
            cached_commits=[],
            cached_prs=[],
            cached_issues=[],
            last_synced_at=None
        )
    return GitHubSyncStatusOut(
        sync_status=GitHubSyncStatus(repo_link.sync_status),
        repo_full_name=repo_link.repo_full_name if repo_link.sync_status != "UNLINKED" else None,
        repo_url=repo_link.repo_url if repo_link.sync_status != "UNLINKED" else None,
        default_branch=repo_link.default_branch if repo_link.sync_status != "UNLINKED" else None,
        cached_commits=repo_link.cached_commits if repo_link.sync_status != "UNLINKED" else [],
        cached_prs=repo_link.cached_prs if repo_link.sync_status != "UNLINKED" else [],
        cached_issues=repo_link.cached_issues if repo_link.sync_status != "UNLINKED" else [],
        last_synced_at=repo_link.last_synced_at
    )


@router.post("/projects/{project_id}/github/refresh", response_model=GitHubSyncStatusOut)
def refresh_repo_cache(
    project_id: int,
    membership: TeamMembership = Depends(get_project_active_membership),
    db: Session = Depends(get_db)
):
    """Triggers manual cache force-refresh of commits, PRs, and issues. Member only."""
    repo_link = db.query(GitHubRepoLink).filter(
        GitHubRepoLink.project_id == project_id,
        GitHubRepoLink.sync_status == "ACTIVE_SYNC"
    ).first()
    
    if not repo_link:
        raise HTTPException(status_code=400, detail="No active linked repository found.")
        
    user_token = db.query(GitHubUserToken).filter(GitHubUserToken.user_id == repo_link.connected_by_user_id).first()
    if not user_token:
        # Fallback: find any owner token in team
        project = db.query(Project).filter(Project.id == project_id).first()
        user_token = db.query(GitHubUserToken).filter(GitHubUserToken.user_id == project.team.owner_user_id).first()
        
    if not user_token:
        raise HTTPException(status_code=412, detail="No valid GitHub API credentials connected to this workspace.")
        
    token = decrypt_token(user_token.access_token_encrypted)
    parts = repo_link.repo_full_name.split("/")
    if len(parts) != 2:
        raise HTTPException(status_code=400, detail="Invalid repository path")
    owner, repo = parts
    
    try:
        # Fetch feed
        feed = gh_svc.fetch_repo_feed(token, owner, repo)
        
        commits_cached = []
        for c in feed["commits"][:20]:
            commit_info = c.get("commit", {})
            commits_cached.append({
                "sha": c.get("sha", "")[:7],
                "message": commit_info.get("message", ""),
                "author": commit_info.get("author", {}).get("name", "Unknown"),
                "date": commit_info.get("author", {}).get("date", ""),
                "url": c.get("html_url", "")
            })
            
        prs_cached = []
        for pr in feed["prs"][:20]:
            prs_cached.append({
                "number": pr.get("number"),
                "title": pr.get("title"),
                "state": pr.get("state"),
                "author": pr.get("user", {}).get("login"),
                "url": pr.get("html_url")
            })
            
        issues_cached = []
        for i in feed["issues"][:30]:
            issues_cached.append({
                "number": i.get("number"),
                "title": i.get("title"),
                "state": i.get("state"),
                "author": i.get("user", {}).get("login"),
                "url": i.get("html_url")
            })
            
        repo_link.cached_commits = commits_cached
        repo_link.cached_prs = prs_cached
        repo_link.cached_issues = issues_cached
        repo_link.last_synced_at = utc_now()
        db.commit()
        
        # Broadcast refreshed
        import asyncio
        asyncio.run(ws_manager.broadcast(project_id, {
            "type": "github_refreshed",
            "event_id": str(uuid.uuid4()),
            "project_id": project_id,
            "actor_user_id": membership.user_id,
            "timestamp": utc_now().isoformat(),
            "payload": {}
        }))
        
        return GitHubSyncStatusOut(
            sync_status=GitHubSyncStatus(repo_link.sync_status),
            repo_full_name=repo_link.repo_full_name,
            repo_url=repo_link.repo_url,
            default_branch=repo_link.default_branch,
            cached_commits=repo_link.cached_commits,
            cached_prs=repo_link.cached_prs,
            cached_issues=repo_link.cached_issues,
            last_synced_at=repo_link.last_synced_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to refresh github repository link feed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update repository data feed."
        )


# ─── Webhook Receiver Endpoint ───

def resolve_task_references(message: str) -> List[int]:
    """Helper to parse commit/PR titles for task references like #42 or task 42."""
    import re
    task_ids = []
    # Match #123 or task-123 or task 123
    patterns = [r"#(\d+)", r"(?i)task[- ](\d+)"]
    for pattern in patterns:
        for match in re.finditer(pattern, message):
            task_ids.append(int(match.group(1)))
    return list(set(task_ids))


@router.post("/webhooks/github", status_code=status.HTTP_200_OK)
async def github_webhook_receiver(
    request: Request,
    db: Session = Depends(get_db)
):
    """Processes GitHub webhook pushes, PR merges, and issue events in real-time."""
    body_bytes = await request.body()
    signature_header = request.headers.get("X-Hub-Signature-256")
    event_type = request.headers.get("X-GitHub-Event")
    delivery_id = request.headers.get("X-GitHub-Delivery")
    
    if not delivery_id:
        raise HTTPException(status_code=400, detail="Missing delivery ID header.")
        
    # Idempotency check: verify if we already processed this delivery
    duplicate = db.query(ProjectActivity).filter(
        ProjectActivity.activity_type.in_(["github_push", "github_pr", "github_issue"]),
        ProjectActivity.extra_metadata["delivery_id"].astext == delivery_id
    ).first()
    
    if duplicate:
        # Already processed
        return {"status": "ignored", "reason": "Duplicate webhook delivery"}
        
    # Ingest payload json
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid json payload")
        
    repo_id = payload.get("repository", {}).get("id")
    if not repo_id:
        raise HTTPException(status_code=400, detail="Missing repository ID in payload")
        
    # Find linked project workspace
    repo_link = db.query(GitHubRepoLink).filter(
        GitHubRepoLink.github_repo_id == repo_id,
        GitHubRepoLink.sync_status == "ACTIVE_SYNC"
    ).first()
    
    if not repo_link:
        raise HTTPException(status_code=404, detail="Webhook repository not linked to any active workspace.")
        
    # Verify HMAC signature
    secret = decrypt_token(repo_link.webhook_secret)
    if not verify_github_signature(body_bytes, signature_header, secret):
        raise HTTPException(status_code=401, detail="Webhook signature mismatch verification failure.")
        
    project_id = repo_link.project_id
    
    # ─── Process Webhook Events ───
    
    if event_type == "push":
        ref = payload.get("ref", "")
        branch = ref.split("/")[-1] if "/" in ref else ref
        
        # Only process pushes to linked default branch
        if branch == repo_link.default_branch:
            pusher_name = payload.get("pusher", {}).get("name", "GitHub Actor")
            commits = payload.get("commits", [])
            
            # Update cache list
            current_commits = list(repo_link.cached_commits)
            new_commits = []
            
            for c in commits:
                commit_msg = c.get("message", "")
                author_name = c.get("author", {}).get("name", "Unknown")
                sha_short = c.get("id", "")[:7]
                
                commit_info = {
                    "sha": sha_short,
                    "message": commit_msg,
                    "author": author_name,
                    "date": c.get("timestamp", ""),
                    "url": c.get("url", "")
                }
                new_commits.append(commit_info)
                
                # Create push activity log
                log_msg = f"GitHub: {author_name} pushed commit '{commit_msg[:50]}' to {branch}"
                await log_activity(
                    db=db,
                    project_id=project_id,
                    activity_type="github_push",
                    actor_user_id=None,
                    actor_display_name=author_name,
                    summary=log_msg,
                    metadata={"sha": sha_short, "branch": branch, "delivery_id": delivery_id}
                )
                
                # Correlation: Auto-move tasks referenced in commit messages
                task_ids = resolve_task_references(commit_msg)
                for tid in task_ids:
                    # Lookup task by ID
                    task = db.query(ProjectTask).filter(
                        ProjectTask.id == tid,
                        ProjectTask.project_id == project_id
                    ).first()
                    if task and task.status != "DONE":
                        old_stat = task.status
                        # Move to IN_REVIEW
                        task.status = TaskStatus.IN_REVIEW.value
                        task.updated_at = utc_now()
                        
                        await log_activity(
                            db=db,
                            project_id=project_id,
                            activity_type="task_moved",
                            actor_user_id=None,
                            actor_display_name=author_name,
                            summary=f"Task '{task.title}' moved to IN_REVIEW via commit {sha_short}.",
                            metadata={"task_id": task.id, "old_status": old_stat, "new_status": "IN_REVIEW"}
                        )
            
            # Update cache queue: limit to 20
            merged_commits = new_commits + current_commits
            repo_link.cached_commits = merged_commits[:20]
            repo_link.last_synced_at = utc_now()
            db.commit()
            
    elif event_type == "pull_request":
        action = payload.get("action")
        pr_data = payload.get("pull_request", {})
        pr_number = pr_data.get("number")
        pr_title = pr_data.get("title", "")
        author = pr_data.get("user", {}).get("login", "Unknown")
        is_merged = pr_data.get("merged", False)
        
        if action in ["opened", "closed", "reopened"]:
            summary_msg = f"GitHub: PR #{pr_number} '{pr_title}' was {action} by {author}"
            await log_activity(
                db=db,
                project_id=project_id,
                activity_type="github_pr",
                actor_user_id=None,
                actor_display_name=author,
                summary=summary_msg,
                metadata={"pr_number": pr_number, "action": action, "delivery_id": delivery_id}
            )
            
            # On PR merge closure: Auto-complete referenced tasks
            if action == "closed" and is_merged:
                body_text = pr_data.get("body", "") or ""
                task_ids = resolve_task_references(pr_title + " " + body_text)
                for tid in task_ids:
                    task = db.query(ProjectTask).filter(
                        ProjectTask.id == tid,
                        ProjectTask.project_id == project_id
                    ).first()
                    if task and task.status != "DONE":
                        old_stat = task.status
                        task.status = TaskStatus.DONE.value
                        task.updated_at = utc_now()
                        
                        await log_activity(
                            db=db,
                            project_id=project_id,
                            activity_type="task_moved",
                            actor_user_id=None,
                            actor_display_name=author,
                            summary=f"Task '{task.title}' completed via PR #{pr_number} merge.",
                            metadata={"task_id": task.id, "old_status": old_stat, "new_status": "DONE"}
                        )
                        
            # Update cache list
            current_prs = [pr for pr in repo_link.cached_prs if pr.get("number") != pr_number]
            if pr_data.get("state") == "open":
                current_prs.insert(0, {
                    "number": pr_number,
                    "title": pr_title,
                    "state": "open",
                    "author": author,
                    "url": pr_data.get("html_url")
                })
            repo_link.cached_prs = current_prs[:20]
            repo_link.last_synced_at = utc_now()
            db.commit()
            
    elif event_type == "issues":
        action = payload.get("action")
        issue_data = payload.get("issue", {})
        issue_number = issue_data.get("number")
        issue_title = issue_data.get("title", "")
        author = issue_data.get("user", {}).get("login", "Unknown")
        
        if action in ["opened", "closed", "reopened"]:
            summary_msg = f"GitHub: Issue #{issue_number} '{issue_title}' was {action} by {author}"
            await log_activity(
                db=db,
                project_id=project_id,
                activity_type="github_issue",
                actor_user_id=None,
                actor_display_name=author,
                summary=summary_msg,
                metadata={"issue_number": issue_number, "action": action, "delivery_id": delivery_id}
            )
            
            # Update cached list
            current_issues = [i for i in repo_link.cached_issues if i.get("number") != issue_number]
            if issue_data.get("state") == "open":
                current_issues.insert(0, {
                    "number": issue_number,
                    "title": issue_title,
                    "state": "open",
                    "author": author,
                    "url": issue_data.get("html_url")
                })
            repo_link.cached_issues = current_issues[:30]
            repo_link.last_synced_at = utc_now()
            db.commit()
            
    elif event_type == "repository":
        action = payload.get("action")
        if action == "deleted":
            repo_link.sync_status = GitHubSyncStatus.REPO_DELETED.value
            repo_link.last_synced_at = utc_now()
            db.commit()
            
            # Broadcast deletion alert to room
            await ws_manager.broadcast(project_id, {
                "type": "github_repo_deleted",
                "event_id": str(uuid.uuid4()),
                "project_id": project_id,
                "actor_user_id": None,
                "timestamp": utc_now().isoformat(),
                "payload": {}
            })
            
    return {"status": "processed"}
