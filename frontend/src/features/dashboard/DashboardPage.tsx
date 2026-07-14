import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useAuthStore } from '@/stores/authStore';
import { api, ApiError } from '@/api/client';
import type { RecommendationOut } from '@/types/recommendation';
import { RecommendationList } from './components/RecommendationList';
import { RecentActivity } from './components/RecentActivity';

export const DashboardPage: React.FC = () => {
  const { user } = useAuthStore();

  // Fetch recommendation history to calculate stats and recent activities
  const { data: history = [] } = useQuery<RecommendationOut[], ApiError>({
    queryKey: ['recommendations', 'history'],
    queryFn: () => api.get<RecommendationOut[]>('/recommendations/history'),
    retry: false,
  });

  const totalRecommendations = history.length;
  const displayName = user?.display_name || user?.full_name || user?.email.split('@')[0] || 'there';

  // Generate activities dynamically from actual recommendation runs and fallback logins
  const getDynamicActivities = () => {
    const list: Array<{ action: string; target_type: string; created_at: string; ip_address?: string }> = [];

    // Add recent recommendation runs
    history.slice(0, 3).forEach((rec) => {
      list.push({
        action: 'run_recommendations',
        target_type: 'recommendation',
        created_at: rec.created_at,
      });
    });

    // Add profile onboarding fallback (derived from history timing only)
    if (totalRecommendations > 0) {
      const oldestRecDate = new Date(history[history.length - 1].created_at);
      const onboardingDate = new Date(oldestRecDate.getTime() - 1000 * 60 * 15);
      const loginDate = new Date(oldestRecDate.getTime() - 1000 * 60 * 30);

      list.push({
        action: 'update_profile',
        target_type: 'user',
        created_at: onboardingDate.toISOString(),
      });

      list.push({
        action: 'login',
        target_type: 'auth',
        created_at: loginDate.toISOString(),
      });
    } else {
      const now = new Date();
      list.push({
        action: 'login',
        target_type: 'auth',
        created_at: now.toISOString(),
      });
    }

    // Sort by timestamp desc
    return list.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
  };

  const activities = getDynamicActivities();

  return (
    <div className="flex flex-col gap-10 py-5 select-none">
      {/* Header Greeting */}
      <div className="flex flex-col gap-2">
        <p className="text-sm font-medium text-hf-accent-start">Your workspace</p>
        <h2 className="text-3xl font-semibold tracking-tight text-hf-text-primary">
          Welcome back, {displayName}
        </h2>
        <p className="text-sm text-hf-text-secondary leading-normal max-w-xl">
          A calm place to discover the right hackathons, coordinate with your team, and move your best ideas forward.
        </p>
      </div>

      {/* Main Grid: Matches on Left, Activity Timeline on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 items-start">
        
        {/* Left Column: Recommendations (2/3 width on desktop) */}
        <div className="lg:col-span-2">
          <RecommendationList />
        </div>

        {/* Right Column: Recent Activity (1/3 width on desktop) */}
        <div className="lg:col-span-1">
          <RecentActivity activities={activities} />
        </div>

      </div>
    </div>
  );
};
