import { create } from 'zustand';
import { api } from '@/api/client';

import type { UserProfileOut } from '@/types/user';

export interface AuthUser {
  id: number;
  email: string;
  role: 'USER' | 'ADMIN';
  onboarding_complete?: boolean;
  display_name?: string;
  full_name?: string;
  avatar_url?: string | null;
}

interface AuthState {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  setUser: (user: AuthUser | null) => void;
  checkSession: () => Promise<void>;
  logout: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: false,
  isLoading: true,

  setUser: (user) => set({ user, isAuthenticated: !!user, isLoading: false }),

  checkSession: async () => {
    try {
      set({ isLoading: true });
      const profile = await api.get<UserProfileOut>('/users/me');
      set({
        user: {
          id: profile.user_id,
          email: '', 
          role: profile.role,
          onboarding_complete: profile.onboarding_complete,
          display_name: profile.display_name,
          full_name: profile.full_name,
          avatar_url: profile.avatar_url,
        },
        isAuthenticated: true,
      });
    } catch (err: any) {
      if (err && err.status === 404) {
        // Authenticated but onboarding incomplete
        set({
          user: {
            id: -1, 
            email: '',
            role: 'USER',
            onboarding_complete: false,
            display_name: '',
          },
          isAuthenticated: true,
        });
      } else {
        set({ user: null, isAuthenticated: false });
      }
    } finally {
      set({ isLoading: false });
    }
  },

  logout: async () => {
    try {
      await api.post('/auth/logout');
    } catch (e) {
      console.error('Logout request failed:', e);
    } finally {
      set({ user: null, isAuthenticated: false });
    }
  },
}));
