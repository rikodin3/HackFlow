import secrets
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from src.web.database import get_db
from src.web.auth.router import get_current_user
from src.web.models import User, Team, TeamMembership, TeamInviteLink, Project
from src.web.schemas import (
    TeamCreateV2, TeamUpdate, TeamOutV2, TeamMemberOutV2,
    InviteLinkCreate, InviteLinkOut, TeamDiscoveryOut,
    OwnershipTransfer, MembershipRole, TeamVisibility
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/teams", tags=["Teams"])


def utc_now():
    return datetime.now(timezone.utc)


# ─── Auth Dependencies ───

def get_active_membership(
    team_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> TeamMembership:
    """Verifies that the user is an active member of the team."""
    membership = db.query(TeamMembership).filter(
        TeamMembership.team_id == team_id,
        TeamMembership.user_id == current_user.id,
        TeamMembership.status == "active"
    ).first()
    
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You are not an active member of this team."
        )
    return membership


def require_role(allowed_roles: List[str]):
    """Helper to restrict team routes to specific roles (owner, contributor, viewer)."""
    def dependency(membership: TeamMembership = Depends(get_active_membership)) -> TeamMembership:
        if membership.membership_role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Action requires one of the roles: {', '.join(allowed_roles)}"
            )
        return membership
    return dependency


def serialize_team(team: Team, db: Session) -> TeamOutV2:
    member_count = db.query(func.count(TeamMembership.user_id)).filter(
        TeamMembership.team_id == team.id,
        TeamMembership.status == "active"
    ).scalar()
    
    members_out = []
    for m in team.memberships:
        members_out.append(TeamMemberOutV2(
            user_id=m.user.id,
            email=m.user.email,
            display_name=m.user.profile.display_name if m.user.profile else None,
            role=MembershipRole(m.membership_role),
            status=m.status,
            joined_at=m.joined_at
        ))
        
    active_project = db.query(Project).filter(Project.team_id == team.id).first()
    project_id = active_project.id if active_project else None
    
    return TeamOutV2(
        id=team.id,
        name=team.name,
        description=team.description,
        owner_user_id=team.owner_user_id,
        visibility=TeamVisibility(team.visibility),
        looking_for_members=team.looking_for_members,
        required_skills=team.required_skills,
        max_members=team.max_members,
        member_count=member_count,
        members=members_out,
        project_id=project_id,
        created_at=team.created_at
    )


# ─── CRUD Endpoints ───

@router.get("", response_model=List[TeamOutV2])
def list_my_teams(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lists all teams that the user belongs to (as owner or active member)."""
    # Fetch team ids where user has active membership
    memberships = db.query(TeamMembership).filter(
        TeamMembership.user_id == current_user.id,
        TeamMembership.status == "active"
    ).all()
    
    team_ids = [m.team_id for m in memberships]
    if not team_ids:
        return []
        
    teams = db.query(Team).filter(Team.id.in_(team_ids)).all()
    
    out = []
    for team in teams:
        out.append(serialize_team(team, db))
    return out


@router.post("", response_model=TeamOutV2, status_code=status.HTTP_201_CREATED)
def create_team(
    payload: TeamCreateV2,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Creates a new team and assigns the creator as the Owner."""
    try:
        new_team = Team(
            name=payload.name,
            description=payload.description,
            owner_user_id=current_user.id,
            visibility=payload.visibility.value,
            looking_for_members=payload.looking_for_members,
            required_skills=payload.required_skills,
            max_members=payload.max_members,
            created_at=utc_now(),
            updated_at=utc_now()
        )
        db.add(new_team)
        db.flush()  # Generate team ID
        
        # Creator is Owner
        membership = TeamMembership(
            team_id=new_team.id,
            user_id=current_user.id,
            membership_role=MembershipRole.OWNER.value,
            status="active",
            joined_at=utc_now()
        )
        db.add(membership)
        db.commit()
        db.refresh(new_team)
        
        return serialize_team(new_team, db)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create team: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create team workspace. Database rollback triggered."
        )


@router.get("/discover", response_model=List[TeamDiscoveryOut])
def discover_teams(
    skill: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lists public teams looking for members, optionally filtered by skill."""
    # Fetch team IDs where current user is already a member (active or pending)
    user_memberships = db.query(TeamMembership.team_id).filter(
        TeamMembership.user_id == current_user.id
    ).all()
    exclude_team_ids = [m.team_id for m in user_memberships]

    query = db.query(Team).filter(
        Team.visibility == TeamVisibility.PUBLIC.value,
        Team.looking_for_members == True
    )
    if exclude_team_ids:
        query = query.filter(~Team.id.in_(exclude_team_ids))
    
    teams = query.all()
    out = []
    
    for team in teams:
        # Check capacity
        member_count = db.query(func.count(TeamMembership.user_id)).filter(
            TeamMembership.team_id == team.id,
            TeamMembership.status == "active"
        ).scalar()
        
        # Enforce cap filter: don't show full teams
        if member_count >= team.max_members:
            continue
            
        # Skill filter
        if skill and skill.lower() not in [s.lower() for s in team.required_skills]:
            continue
            
        # Get active project name if linked
        active_project = db.query(Project).filter(Project.team_id == team.id).first()
        hackathon_name = active_project.hackathon_name if active_project else None
        
        # Owner profile name
        owner_name = None
        owner = db.query(User).filter(User.id == team.owner_user_id).first()
        if owner and owner.profile:
            owner_name = owner.profile.display_name
            
        out.append(TeamDiscoveryOut(
            id=team.id,
            name=team.name,
            description=team.description,
            required_skills=team.required_skills,
            member_count=member_count,
            max_members=team.max_members,
            hackathon_name=hackathon_name,
            owner_display_name=owner_name
        ))
        
    return out


@router.get("/{team_id}", response_model=TeamOutV2)
def get_team(
    team_id: int,
    membership: TeamMembership = Depends(get_active_membership),
    db: Session = Depends(get_db)
):
    """Retrieves detailed information about a team. Restricted to active team members."""
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )
        
    return serialize_team(team, db)


@router.patch("/{team_id}", response_model=TeamOutV2)
def update_team(
    team_id: int,
    payload: TeamUpdate,
    membership: TeamMembership = Depends(require_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Updates team settings. restricted to Team Owner."""
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )
        
    try:
        if payload.name is not None:
            team.name = payload.name
        if payload.description is not None:
            team.description = payload.description
        if payload.visibility is not None:
            team.visibility = payload.visibility.value
        if payload.looking_for_members is not None:
            team.looking_for_members = payload.looking_for_members
        if payload.required_skills is not None:
            team.required_skills = payload.required_skills
        if payload.max_members is not None:
            # Prevent lowering max_members below current active member count
            member_count = db.query(func.count(TeamMembership.user_id)).filter(
                TeamMembership.team_id == team.id,
                TeamMembership.status == "active"
            ).scalar()
            if payload.max_members < member_count:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot reduce capacity below current member count ({member_count})."
                )
            team.max_members = payload.max_members
            
        team.updated_at = utc_now()
        db.commit()
        db.refresh(team)
        
        return serialize_team(team, db)
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update team: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update team settings"
        )


@router.delete("/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_team(
    team_id: int,
    membership: TeamMembership = Depends(require_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Deletes the team workspace. restricted to Owner."""
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )
    try:
        db.delete(team)
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete team {team_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete team roster. Database rollback triggered."
        )


# ─── Membership Management ───

@router.patch("/{team_id}/transfer", response_model=TeamOutV2)
def transfer_ownership(
    team_id: int,
    payload: OwnershipTransfer,
    membership: TeamMembership = Depends(require_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Transfers team ownership to another active team Contributor."""
    if payload.new_owner_user_id == membership.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You are already the owner of this team."
        )
        
    team = db.query(Team).filter(Team.id == team_id).first()
    
    # Verify new owner is active contributor
    target_membership = db.query(TeamMembership).filter(
        TeamMembership.team_id == team_id,
        TeamMembership.user_id == payload.new_owner_user_id,
        TeamMembership.status == "active",
        TeamMembership.membership_role == MembershipRole.CONTRIBUTOR.value
    ).first()
    
    if not target_membership:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ownership can only be transferred to an active team Contributor."
        )
        
    try:
        # Update roles
        membership.membership_role = MembershipRole.CONTRIBUTOR.value
        target_membership.membership_role = MembershipRole.OWNER.value
        team.owner_user_id = payload.new_owner_user_id
        team.updated_at = utc_now()
        db.commit()
        db.refresh(team)
        
        return serialize_team(team, db)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to transfer team ownership: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to transfer team ownership."
        )


@router.post("/{team_id}/members", response_model=TeamOutV2)
def invite_member_by_email(
    team_id: int,
    email: str,
    role: MembershipRole = MembershipRole.CONTRIBUTOR,
    membership: TeamMembership = Depends(require_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Invites a new member by email (adds to roster with 'pending' status). Owner control."""
    team = db.query(Team).filter(Team.id == team_id).first()
    
    # 1. Capacity Check
    member_count = db.query(func.count(TeamMembership.user_id)).filter(
        TeamMembership.team_id == team_id,
        TeamMembership.status == "active"
    ).scalar()
    
    if member_count >= team.max_members:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Team is at capacity."
        )
        
    # 2. Find User
    target_user = db.query(User).filter(User.email == email.strip().lower()).first()
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found with this email. They must sign up first."
        )
        
    # 3. Check existing membership
    existing = db.query(TeamMembership).filter(
        TeamMembership.team_id == team_id,
        TeamMembership.user_id == target_user.id
    ).first()
    
    if existing:
        if existing.status == "active":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is already a member of this team."
            )
        # Reactivate or update pending status
        existing.status = "pending"
        existing.membership_role = role.value
        existing.invited_by_user_id = membership.user_id
        existing.joined_at = utc_now()
    else:
        new_membership = TeamMembership(
            team_id=team_id,
            user_id=target_user.id,
            membership_role=role.value,
            status="pending",
            invited_by_user_id=membership.user_id,
            joined_at=utc_now()
        )
        db.add(new_membership)
        
    try:
        db.commit()
        db.refresh(team)
        
        return serialize_team(team, db)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to invite member: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to record team invite."
        )


@router.patch("/{team_id}/members/{user_id}", response_model=TeamOutV2)
def update_member_role(
    team_id: int,
    user_id: int,
    new_role: MembershipRole,
    membership: TeamMembership = Depends(require_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Updates team member role (Contributor <-> Viewer). Owner control."""
    if user_id == membership.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Owner role cannot be changed. Transfer team ownership instead."
        )
        
    target_membership = db.query(TeamMembership).filter(
        TeamMembership.team_id == team_id,
        TeamMembership.user_id == user_id,
        TeamMembership.status == "active"
    ).first()
    
    if not target_membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active member not found on this team."
        )
        
    if new_role == MembershipRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Directly setting Owner is prohibited. Use ownership transfer endpoint instead."
        )
        
    try:
        target_membership.membership_role = new_role.value
        db.commit()
        
        team = db.query(Team).filter(Team.id == team_id).first()
        member_count = db.query(func.count(TeamMembership.user_id)).filter(
            TeamMembership.team_id == team_id,
            TeamMembership.status == "active"
        ).scalar()
        
        return serialize_team(team, db)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update member role: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update member role settings"
        )


@router.delete("/{team_id}/members/{user_id}", response_model=TeamOutV2)
def remove_member(
    team_id: int,
    user_id: int,
    membership: TeamMembership = Depends(get_active_membership),
    db: Session = Depends(get_db)
):
    """Removes a member from the team. Can be triggered by Owner (to remove others) or self (to leave)."""
    # Verify permission: either Owner is removing, or user is self-leaving
    is_owner = (membership.membership_role == MembershipRole.OWNER.value)
    is_self = (membership.user_id == user_id)
    
    if not is_owner and not is_self:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Only team Owner can remove members, or you can remove yourself."
        )
        
    if is_self and is_owner:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Owners cannot leave the team. Transfer ownership first."
        )
        
    target_membership = db.query(TeamMembership).filter(
        TeamMembership.team_id == team_id,
        TeamMembership.user_id == user_id
    ).first()
    
    if not target_membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member record not found on this team."
        )
        
    try:
        db.delete(target_membership)
        db.commit()
        
        team = db.query(Team).filter(Team.id == team_id).first()
        member_count = db.query(func.count(TeamMembership.user_id)).filter(
            TeamMembership.team_id == team_id,
            TeamMembership.status == "active"
        ).scalar()
        
        return serialize_team(team, db)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to remove team member: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to remove team member"
        )


# ─── Shareable Invite Links ───

@router.post("/{team_id}/invite-link", response_model=InviteLinkOut)
def generate_invite_link(
    team_id: int,
    payload: InviteLinkCreate,
    membership: TeamMembership = Depends(require_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Generates a cryptographically random, shareable invite link code. Owner control."""
    code = secrets.token_urlsafe(18)  # 24 chars URL-safe
    
    expires_at = None
    if payload.expires_in_hours is not None:
        expires_at = utc_now() + timedelta(hours=payload.expires_in_hours)
        
    try:
        new_link = TeamInviteLink(
            team_id=team_id,
            code=code,
            created_by_user_id=membership.user_id,
            max_uses=payload.max_uses,
            use_count=0,
            default_role=payload.default_role.value,
            expires_at=expires_at,
            created_at=utc_now()
        )
        db.add(new_link)
        db.commit()
        db.refresh(new_link)
        
        # Build full mock URL
        url = f"https://hackflow.dev/join/{code}"
        
        return InviteLinkOut(
            id=new_link.id,
            code=new_link.code,
            url=url,
            max_uses=new_link.max_uses,
            use_count=new_link.use_count,
            default_role=MembershipRole(new_link.default_role),
            expires_at=new_link.expires_at,
            created_at=new_link.created_at
        )
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to generate invite link: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create invite link."
        )


@router.get("/{team_id}/invite-links", response_model=List[InviteLinkOut])
def list_invite_links(
    team_id: int,
    membership: TeamMembership = Depends(require_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Lists all active, unrevoked invite links for the team. Owner control."""
    links = db.query(TeamInviteLink).filter(
        TeamInviteLink.team_id == team_id,
        TeamInviteLink.revoked_at == None
    ).all()
    
    out = []
    for link in links:
        url = f"https://hackflow.dev/join/{link.code}"
        out.append(InviteLinkOut(
            id=link.id,
            code=link.code,
            url=url,
            max_uses=link.max_uses,
            use_count=link.use_count,
            default_role=MembershipRole(link.default_role),
            expires_at=link.expires_at,
            created_at=link.created_at
        ))
    return out


@router.delete("/{team_id}/invite-links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_invite_link(
    team_id: int,
    link_id: int,
    membership: TeamMembership = Depends(require_role([MembershipRole.OWNER])),
    db: Session = Depends(get_db)
):
    """Revokes a shareable invite link. Owner control."""
    link = db.query(TeamInviteLink).filter(
        TeamInviteLink.id == link_id,
        TeamInviteLink.team_id == team_id
    ).first()
    
    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invite link not found."
        )
        
    try:
        link.revoked_at = utc_now()
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to revoke invite link {link_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to revoke invite link"
        )


@router.post("/join/{invite_code}", response_model=TeamOutV2)
def join_team_via_link(
    invite_code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Allows any authenticated user to join a team via a shareable invite link."""
    # Find link with serializable locking to prevent race conditions on capacity
    link = db.query(TeamInviteLink).filter(
        TeamInviteLink.code == invite_code,
        TeamInviteLink.revoked_at == None
    ).first()
    
    if not link:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This invite link has expired, been revoked, or is invalid."
        )
        
    # Check expiry
    if link.expires_at and link.expires_at < utc_now():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This invite link has expired."
        )
        
    # Check max uses
    if link.max_uses is not None and link.use_count >= link.max_uses:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This invite link has already been used to its capacity limit."
        )
        
    # Lock team for update to prevent capacity race conditions
    team = db.query(Team).filter(Team.id == link.team_id).with_for_update().first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team workspace no longer exists."
        )
        
    # Check if already a member
    existing = db.query(TeamMembership).filter(
        TeamMembership.team_id == team.id,
        TeamMembership.user_id == current_user.id
    ).first()
    
    if existing:
        if existing.status == "active":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You are already an active member of this team."
            )
        # Reactivate user membership
        existing.status = "active"
        existing.membership_role = link.default_role
        existing.joined_at = utc_now()
    else:
        # Enforce capacity checks
        member_count = db.query(func.count(TeamMembership.user_id)).filter(
            TeamMembership.team_id == team.id,
            TeamMembership.status == "active"
        ).scalar()
        
        if member_count >= team.max_members:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Team is at capacity."
            )
            
        new_membership = TeamMembership(
            team_id=team.id,
            user_id=current_user.id,
            membership_role=link.default_role,
            status="active",
            joined_at=utc_now()
        )
        db.add(new_membership)
        
    try:
        # Increment use count
        link.use_count += 1
        db.commit()
        db.refresh(team)
        
        return serialize_team(team, db)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to join team via invite: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process team join request."
        )


@router.post("/{team_id}/join-request", response_model=TeamOutV2)
def request_to_join_public_team(
    team_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Allows a user to request to join a public team looking for members."""
    # lock team for update
    team = db.query(Team).filter(Team.id == team_id).with_for_update().first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )
        
    if team.visibility != TeamVisibility.PUBLIC.value or not team.looking_for_members:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This team is not open to public join requests."
        )
        
    # Check capacity
    member_count = db.query(func.count(TeamMembership.user_id)).filter(
        TeamMembership.team_id == team_id,
        TeamMembership.status == "active"
    ).scalar()
    
    if member_count >= team.max_members:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Team is already at maximum capacity."
        )
        
    # Check existing membership status
    existing = db.query(TeamMembership).filter(
        TeamMembership.team_id == team_id,
        TeamMembership.user_id == current_user.id
    ).first()
    
    if existing:
        if existing.status == "active":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You are already a member of this team."
            )
        elif existing.status == "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Your request to join this team is already pending."
            )
        existing.status = "pending"
        existing.joined_at = utc_now()
    else:
        new_request = TeamMembership(
            team_id=team_id,
            user_id=current_user.id,
            membership_role=MembershipRole.CONTRIBUTOR.value,
            status="pending",
            joined_at=utc_now()
        )
        db.add(new_request)
        
    try:
        db.commit()
        db.refresh(team)
        
        return serialize_team(team, db)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to submit join request: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit team join request."
        )
