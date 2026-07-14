import { api } from './client';
import type {
  FreeAgentMatchOut,
  LookingForTeamRequest,
  LookingForTeamResponse,
  SemanticProfileOut,
  SemanticProfileRefreshRequest,
  TeamNeedMatchOut,
  TeamRoleGapOut,
} from '@/types/matching';

export const matchingApi = {
  getSemanticProfile: () =>
    api.get<SemanticProfileOut>('/api/v2/matching/profile'),

  refreshSemanticProfile: (data: SemanticProfileRefreshRequest) =>
    api.post<SemanticProfileOut>('/api/v2/matching/profile/refresh', data),

  setLookingForTeam: (data: LookingForTeamRequest) =>
    api.put<LookingForTeamResponse>('/api/v2/matching/looking-for-team', data),

  getTeamsThatNeedMe: (hackathonKey?: string, limit = 10) => {
    const params = new URLSearchParams();
    if (hackathonKey) params.set('hackathon_key', hackathonKey);
    params.set('limit', String(limit));
    return api.get<TeamNeedMatchOut[]>(`/api/v2/matching/teams-that-need-me?${params.toString()}`);
  },

  analyzeTeamRoleGaps: (teamId: number, hackathonKey?: string) => {
    const suffix = hackathonKey ? `?hackathon_key=${encodeURIComponent(hackathonKey)}` : '';
    return api.post<TeamRoleGapOut[]>(`/api/v2/matching/teams/${teamId}/role-gaps${suffix}`);
  },

  suggestFreeAgents: (teamId: number, roleKey?: string, hackathonKey?: string, limit = 10) => {
    const params = new URLSearchParams();
    if (roleKey) params.set('role_key', roleKey);
    if (hackathonKey) params.set('hackathon_key', hackathonKey);
    params.set('limit', String(limit));
    return api.get<FreeAgentMatchOut[]>(`/api/v2/matching/teams/${teamId}/free-agents?${params.toString()}`);
  },
};
