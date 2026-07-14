export type MembershipRole = 'owner' | 'contributor' | 'viewer';
export type TeamVisibility = 'private' | 'public';

export interface TeamMemberOut {
  user_id: number;
  email: string;
  display_name: string | null;
  role: MembershipRole;
  status: string; // 'active' | 'pending'
  joined_at: string;
}

export interface TeamOut {
  id: number;
  name: string;
  description: string | null;
  owner_user_id: number;
  visibility: TeamVisibility;
  looking_for_members: boolean;
  required_skills: string[];
  max_members: number;
  member_count: number;
  members: TeamMemberOut[];
  project_id?: number;
  created_at: string;
}

export interface TeamCreate {
  name: string;
  description?: string;
  visibility?: TeamVisibility;
  looking_for_members?: boolean;
  required_skills?: string[];
  max_members?: number;
}

export interface TeamUpdate {
  name?: string;
  description?: string;
  visibility?: TeamVisibility;
  looking_for_members?: boolean;
  required_skills?: string[];
  max_members?: number;
}

export interface TeamDiscoveryOut {
  id: number;
  name: string;
  description: string | null;
  required_skills: string[];
  member_count: number;
  max_members: number;
  hackathon_name: string | null;
  owner_display_name: string | null;
}

export interface InviteLinkOut {
  id: number;
  code: string;
  url: string;
  max_uses: number | null;
  use_count: number;
  default_role: MembershipRole;
  expires_at: string | null;
  created_at: string;
}
