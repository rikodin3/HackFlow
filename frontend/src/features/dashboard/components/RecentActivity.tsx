import React from 'react';
import { Card } from '@/components/ui/Card';
import { LogIn, User, Sparkles, Shield, RefreshCw, KeyRound, UserCheck } from 'lucide-react';
import { cn } from '@/lib/cn';

interface ActivityItem {
  action: string;
  target_type: string;
  created_at: string;
  ip_address?: string | null;
  details?: Record<string, any> | null;
}

interface RecentActivityProps {
  activities: ActivityItem[];
}

export const RecentActivity: React.FC<RecentActivityProps> = ({ activities }) => {
  // Helper to format timestamps to relative time strings
  const getRelativeTime = (isoString: string) => {
    const date = new Date(isoString);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.max(1, Math.floor(diffMs / (1000 * 60)));
    const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    return `${diffDays}d ago`;
  };

  // Helper to resolve icon based on action name
  const getActivityIcon = (action: string) => {
    const normalized = action.toLowerCase();
    if (normalized.includes('login')) return { icon: LogIn, color: 'text-hf-success bg-hf-success/10' };
    if (normalized.includes('profile')) return { icon: User, color: 'text-hf-accent-end bg-hf-accent-end/10' };
    if (normalized.includes('onboarding')) return { icon: UserCheck, color: 'text-hf-accent-start bg-hf-accent-start/10' };
    if (normalized.includes('recommend') || normalized.includes('match')) return { icon: Sparkles, color: 'text-hf-warning bg-hf-warning/10' };
    if (normalized.includes('password') || normalized.includes('security')) return { icon: KeyRound, color: 'text-hf-error bg-hf-error/10' };
    if (normalized.includes('refresh')) return { icon: RefreshCw, color: 'text-hf-info bg-hf-info/10' };
    return { icon: Shield, color: 'text-hf-text-secondary bg-hf-bg-tertiary' };
  };

  // Helper to generate friendly action descriptions
  const getActionDescription = (item: ActivityItem) => {
    const act = item.action.toLowerCase();
    if (act === 'login') return 'Signed in to HackFlow';
    if (act === 'signup') return 'Created HackFlow account';
    if (act === 'update_profile') return 'Updated personal profile settings';
    if (act === 'upload_avatar') return 'Uploaded new profile picture';
    if (act === 'delete_account_soft') return 'Requested account deactivation';
    if (act === 'verify_email') return 'Verified email address successfully';
    if (act === 'reset_password') return 'Updated password credentials';
    if (act === 'run_recommendations' || act === 'recommendations_latest') return 'Generated personalized hackathon matches';
    return item.action.replace(/_/g, ' ');
  };

  return (
    <Card glass padding="md" className="flex flex-col gap-5 select-none h-full">
      <div className="flex flex-col gap-1">
        <h4 className="text-base font-bold tracking-tight text-hf-text-primary">
          Recent Activity
        </h4>
        <p className="text-xs text-hf-text-secondary leading-normal">
          Logs of security events and personalization runs.
        </p>
      </div>

      {activities.length === 0 ? (
        <div className="flex-grow flex items-center justify-center py-10 border border-dashed border-hf-border/50 rounded-xl">
          <span className="text-xs text-hf-text-tertiary font-medium">No recent logs recorded</span>
        </div>
      ) : (
        <div className="relative pl-6 flex flex-col gap-6">
          {/* Vertical timeline connector */}
          <div className="absolute left-3 top-2 bottom-2 w-0.5 bg-hf-border/50" />

          {activities.slice(0, 5).map((item, idx) => {
            const config = getActivityIcon(item.action);
            const Icon = config.icon;
            return (
              <div key={idx} className="relative flex items-start gap-4">
                {/* Timeline Dot Icon */}
                <div className={cn(
                  'absolute -left-6 top-0.5 h-6.5 w-6.5 rounded-full flex items-center justify-center border-2 border-hf-bg-secondary shrink-0 z-10',
                  config.color
                )}>
                  <Icon className="h-3 w-3" />
                </div>

                {/* Content Block */}
                <div className="flex-1 flex flex-col min-w-0">
                  <div className="flex items-center justify-between gap-4">
                    <span className="text-xs font-semibold text-hf-text-primary leading-normal capitalize">
                      {getActionDescription(item)}
                    </span>
                    <span className="text-[10px] text-hf-text-tertiary font-bold shrink-0">
                      {getRelativeTime(item.created_at)}
                    </span>
                  </div>
                  <span className="text-[10px] text-hf-text-tertiary font-semibold mt-0.5 truncate uppercase tracking-wider">
                    {item.ip_address ? `IP: ${item.ip_address}` : 'System Action'}{' '}
                    &bull; {item.target_type} log
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
};
