export type ProjectStatus = 'IDEATING' | 'PLANNING' | 'BUILDING' | 'SUBMITTED' | 'ARCHIVED';
export type TaskStatus = 'TODO' | 'IN_PROGRESS' | 'IN_REVIEW' | 'DONE';
export type IdeaSource = 'ai_generated' | 'manual';
export type IdeaStatus = 'proposed' | 'accepted' | 'rejected';
export type GitHubSyncStatus = 'UNLINKED' | 'REPO_CREATING' | 'ACTIVE_SYNC' | 'SYNC_ERROR' | 'REPO_DELETED' | 'ARCHIVED';
export type VoteValue = 'up' | 'down' | 'none';

export interface ProjectOut {
  id: number;
  team_id: number;
  title: string;
  description: string | null;
  status: ProjectStatus;
  hackathon_url: string;
  hackathon_name: string | null;
  submission_deadline: string | null;
  github_linked: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProjectCreate {
  title: string;
  description?: string;
  hackathon_url: string;
  hackathon_name?: string;
  submission_deadline?: string;
}

export interface ProjectUpdate {
  title?: string;
  description?: string;
}

export interface IdeaOut {
  id: number;
  project_id: number;
  title: string;
  description: string | null;
  target_users: string[];
  mvp_features: string[];
  source: IdeaSource;
  status: IdeaStatus;
  votes: Record<string, boolean>; // { user_id_str: true/false }
  vote_score: number;
  metadata: Record<string, unknown>;
  feasibility: Record<string, any>;
  is_locked: boolean;
  created_by_user_id: number | null;
  created_at: string;
}

export interface IdeaCreate {
  title: string;
  description?: string;
  target_users?: string[];
  mvp_features?: string[];
  source?: IdeaSource;
  metadata?: Record<string, unknown>;
}

export interface TaskOut {
  id: number;
  project_id: number;
  planner_task_id: string | null;
  title: string;
  description: string | null;
  status: TaskStatus;
  assigned_to_user_id: number | null;
  assignee_display_name: string | null;
  estimated_hours: number | null;
  is_mvp: boolean;
  phase: string | null;
  sort_order: number;
  depends_on: number[]; // task IDs
  created_at: string;
  updated_at: string;
}

export interface TaskCreate {
  title: string;
  description?: string;
  assigned_to_user_id?: number;
  estimated_hours?: number;
  is_mvp?: boolean;
  phase?: string;
  depends_on?: number[];
}

export interface TaskUpdate {
  title?: string;
  description?: string;
  assigned_to_user_id?: number | null;
  estimated_hours?: number | null;
  is_mvp?: boolean;
}

export interface TaskReorderItem {
  task_id: number;
  sort_order: number;
  status: TaskStatus;
}

export interface NotesOut {
  project_id: number;
  version: number;
  content: string;
  edited_by_user_id: number | null;
  edited_by_display_name: string | null;
  created_at: string;
}

export interface NotesVersionSummary {
  version: number;
  edited_by_display_name: string | null;
  created_at: string;
  preview: string;
}

export interface GitHubSyncStatusOut {
  sync_status: GitHubSyncStatus;
  repo_full_name: string | null;
  repo_url: string | null;
  default_branch: string | null;
  cached_commits: GitHubCommitSummary[];
  cached_prs: GitHubPullSummary[];
  cached_issues: GitHubIssueSummary[];
  last_synced_at: string | null;
}

export interface GitHubCommitSummary {
  sha: string;
  message: string;
  author: string;
  date: string;
  url: string;
}

export interface GitHubPullSummary {
  number: number;
  title: string;
  state: string;
  author: string;
  url: string;
}

export interface GitHubIssueSummary {
  number: number;
  title: string;
  state: string;
  author: string;
  url: string;
}

export interface GitHubUserStatusOut {
  connected: boolean;
  github_username: string | null;
  scopes: string[];
  granted_at: string | null;
}

export interface ActivityOut {
  id: number;
  project_id: number;
  activity_type: string;
  actor_user_id: number | null;
  actor_display_name: string | null;
  summary: string;
  metadata: Record<string, any> | null;
  created_at: string;
}

export interface ActivityPage {
  items: ActivityOut[];
  has_more: boolean;
  next_cursor: number | null;
}
