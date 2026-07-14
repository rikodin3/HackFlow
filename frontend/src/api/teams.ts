import { api } from './client';
import type {
  TeamOut,
  TeamCreate,
  TeamUpdate,
  TeamDiscoveryOut,
  InviteLinkOut,
  MembershipRole,
} from '@/types/team';

export const teamsApi = {
  listMyTeams: () => api.get<TeamOut[]>('/teams'),
  
  createTeam: (data: TeamCreate) => api.post<TeamOut>('/teams', data),
  
  getTeam: (teamId: number) => api.get<TeamOut>(`/teams/${teamId}`),
  
  updateTeam: (teamId: number, data: TeamUpdate) =>
    api.patch<TeamOut>(`/teams/${teamId}`, data),
    
  deleteTeam: (teamId: number) => api.delete<void>(`/teams/${teamId}`),
  
  transferOwnership: (teamId: number, newOwnerUserId: number) =>
    api.patch<TeamOut>(`/teams/${teamId}/transfer`, { new_owner_user_id: newOwnerUserId }),
    
  discoverTeams: (skill?: string) =>
    api.get<TeamDiscoveryOut[]>(`/teams/discover${skill ? `?skill=${encodeURIComponent(skill)}` : ''}`),
    
  inviteMember: (teamId: number, email: string, role: MembershipRole) =>
    api.post<TeamOut>(`/teams/${teamId}/members?email=${encodeURIComponent(email)}&role=${encodeURIComponent(role)}`),
    
  updateMemberRole: (teamId: number, userId: number, newRole: MembershipRole) =>
    api.patch<TeamOut>(`/teams/${teamId}/members/${userId}?new_role=${encodeURIComponent(newRole)}`, undefined),
    
  removeMember: (teamId: number, userId: number) =>
    api.delete<TeamOut>(`/teams/${teamId}/members/${userId}`),
    
  generateInviteLink: (teamId: number, maxUses?: number, defaultRole?: MembershipRole, expiresInHours?: number) =>
    api.post<InviteLinkOut>(`/teams/${teamId}/invite-link`, {
      max_uses: maxUses || null,
      default_role: defaultRole || 'contributor',
      expires_in_hours: expiresInHours || null,
    }),
    
  listInviteLinks: (teamId: number) =>
    api.get<InviteLinkOut[]>(`/teams/${teamId}/invite-links`),
    
  revokeInviteLink: (teamId: number, linkId: number) =>
    api.delete<void>(`/teams/${teamId}/invite-links/${linkId}`),
    
  joinTeamViaLink: (code: string) =>
    api.post<TeamOut>(`/teams/join/${code}`),
    
  requestToJoinPublicTeam: (teamId: number) =>
    api.post<TeamOut>(`/teams/${teamId}/join-request`),
};
