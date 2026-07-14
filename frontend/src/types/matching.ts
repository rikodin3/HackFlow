export interface SkillEvidenceOut {
  id: number;
  source_type: string;
  source_ref: string;
  raw_skill: string;
  category: string;
  concept: string;
  tools: string[];
  confidence: number;
  recency_weight: number;
  weighted_score: number;
  observed_at: string | null;
}

export interface SkillVectorOut {
  id: number;
  vector_type: 'GLOBAL' | 'SUB_VECTOR' | string;
  skill_cluster_label: string;
  category: string | null;
  concept: string | null;
  weighted_score: number;
  last_observed_at: string | null;
}

export interface NormalizedSkill {
  category: string;
  concept: string;
  tools: string[];
  weighted_score: number;
  evidence_count: number;
  last_observed_at: string | null;
}

export interface SkillCluster {
  label: string;
  category: string;
  concept: string;
  tools: string[];
  weighted_score: number;
  last_observed_at: string | null;
  embedding_text: string;
}

export interface SemanticProfileOut {
  user_id: number;
  normalized_skills: NormalizedSkill[];
  global_embedding_text: string;
  skill_clusters: SkillCluster[];
  evidence: SkillEvidenceOut[];
  vectors: SkillVectorOut[];
}

export interface SemanticProfileRefreshRequest {
  include_github: boolean;
  max_repositories: number;
}

export interface LookingForTeamRequest {
  hackathon_key: string;
  looking_for_team: boolean;
  preferred_roles: string[];
  availability_hours: number;
}

export interface LookingForTeamResponse {
  user_id: number;
  hackathon_key: string;
  looking_for_team: boolean;
  preferred_roles: string[];
  availability_hours: number;
}

export interface TeamRoleGapOut {
  role_key: string;
  role_name: string;
  status: 'FILLED' | 'UNFILLED' | string;
  best_user_id: number | null;
  best_score: number;
  minimum_fit_score: number;
  reasons: string[];
}

export interface FreeAgentMatchOut {
  user_id: number;
  display_name: string;
  suggested_role: string;
  fit_score: number;
  reasons: string[];
  evidence: string[];
}

export interface TeamNeedMatchOut {
  team_id: number;
  team_name: string;
  missing_role: string;
  fit_score: number;
  reason: string;
}
