export interface UserOut {
  id: number;
  email: string;
  role: 'USER' | 'ADMIN';
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface UserProfileOut {
  user_id: number;
  full_name: string;
  display_name: string;
  bio: string | null;
  links: Record<string, string>;
  skills: string[];
  domains: string[];
  location: string | null;
  timezone: string | null;
  onboarding_complete: boolean;
  avatar_url: string | null;
  role: 'USER' | 'ADMIN';
  linked_providers?: string[];
}

export interface UserProfileUpdate {
  full_name?: string;
  display_name?: string;
  bio?: string;
  links?: Record<string, string>;
  skills?: string[];
  domains?: string[];
  location?: string;
  timezone?: string;
}
