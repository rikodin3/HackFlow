import React from 'react';
import { Card } from '@/components/ui/Card';
import { Sparkles, Calendar, Flame, Users2 } from 'lucide-react';

interface QuickStatsProps {
  totalRecommendations: number;
  activeRecommendations: number;
  teamCount: number;
  accountAgeDays: number;
}

export const QuickStats: React.FC<QuickStatsProps> = ({
  totalRecommendations,
  activeRecommendations,
  teamCount,
  accountAgeDays,
}) => {
  const stats = [
    {
      label: 'Personal Matches',
      value: totalRecommendations,
      description: 'Pre-computed recommendation runs',
      icon: Sparkles,
      color: 'text-hf-accent-end',
      bgGlow: 'bg-hf-accent-end/10',
    },
    {
      label: 'Recommended Apply',
      value: activeRecommendations,
      description: 'Hackathons matching criteria',
      icon: Flame,
      color: 'text-hf-success',
      bgGlow: 'bg-hf-success/10',
    },
    {
      label: 'Active Teams',
      value: teamCount,
      description: 'Hackathon teams joined/owned',
      icon: Users2,
      color: 'text-hf-accent-start',
      bgGlow: 'bg-hf-accent-start/10',
    },
    {
      label: 'Account Age',
      value: `${accountAgeDays}d`,
      description: 'Days registered on platform',
      icon: Calendar,
      color: 'text-hf-warning',
      bgGlow: 'bg-hf-warning/10',
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 md:gap-6 select-none">
      {stats.map((stat, i) => {
        const Icon = stat.icon;
        return (
          <Card key={i} glass hover padding="sm" className="flex items-center gap-4">
            {/* Icon Wrapper */}
            <div className={`h-11 w-11 rounded-xl flex items-center justify-center shrink-0 ${stat.bgGlow}`}>
              <Icon className={`h-5 w-5 ${stat.color}`} />
            </div>

            {/* Content */}
            <div className="flex flex-col min-w-0">
              <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
                {stat.label}
              </span>
              <span className="text-xl md:text-2xl font-bold tracking-tight text-hf-text-primary mt-0.5 leading-none">
                {stat.value}
              </span>
              <span className="text-[9px] text-hf-text-secondary truncate mt-1 leading-none">
                {stat.description}
              </span>
            </div>
          </Card>
        );
      })}
    </div>
  );
};
