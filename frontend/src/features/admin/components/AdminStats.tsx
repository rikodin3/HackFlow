import React from 'react';
import { Card } from '@/components/ui/Card';
import { Users, UserCheck, ShieldAlert, UserPlus } from 'lucide-react';

interface AdminStatsProps {
  totalUsers: number;
  activeUsers: number;
  adminCount: number;
  recentSignups: number;
}

export const AdminStats: React.FC<AdminStatsProps> = ({
  totalUsers,
  activeUsers,
  adminCount,
  recentSignups,
}) => {
  const stats = [
    {
      label: 'Total Accounts',
      value: totalUsers,
      description: 'Registered user credentials',
      icon: Users,
      color: 'text-hf-accent-end',
      bgGlow: 'bg-hf-accent-end/10',
    },
    {
      label: 'Active Hackers',
      value: activeUsers,
      description: 'Non-suspended credentials',
      icon: UserCheck,
      color: 'text-hf-success',
      bgGlow: 'bg-hf-success/10',
    },
    {
      label: 'Admins',
      value: adminCount,
      description: 'Administrative permissions',
      icon: ShieldAlert,
      color: 'text-hf-error',
      bgGlow: 'bg-hf-error/10',
    },
    {
      label: 'New Registrations',
      value: recentSignups,
      description: 'Users registered recently',
      icon: UserPlus,
      color: 'text-hf-warning',
      bgGlow: 'bg-hf-warning/10',
    },
  ];

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 md:gap-6 select-none animate-in fade-in duration-200">
      {stats.map((stat, i) => {
        const Icon = stat.icon;
        return (
          <Card key={i} glass hover padding="sm" className="flex items-center gap-4">
            {/* Icon Circle */}
            <div className={`h-11 w-11 rounded-xl flex items-center justify-center shrink-0 ${stat.bgGlow}`}>
              <Icon className={`h-5 w-5 ${stat.color}`} />
            </div>

            {/* Content Details */}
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
