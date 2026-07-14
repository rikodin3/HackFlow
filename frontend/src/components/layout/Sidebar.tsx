import React from 'react';
import { NavLink } from 'react-router';
import {
  LayoutDashboard,
  Sparkles,
  Users,
  UserCircle,
  Shield,
} from 'lucide-react';
import { cn } from '@/lib/cn';
import { Logo } from '@/components/ui/Logo';

interface SidebarProps {
  expanded: boolean;
  userRole: 'USER' | 'ADMIN';
}

export const Sidebar: React.FC<SidebarProps> = ({
  expanded,
  userRole,
}) => {
  const navItems = [
    { path: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { path: '/recommendations', label: 'Recommendations', icon: Sparkles },
    { path: '/teams', label: 'Teams', icon: Users },
    { path: '/profile', label: 'Profile', icon: UserCircle },
  ];

  // Admin link (only for ADMIN role)
  if (userRole === 'ADMIN') {
    navItems.push({ path: '/admin', label: 'Admin Panel', icon: Shield });
  }

  return (
    <aside
      className={cn(
        'flex flex-col h-full bg-white/55 backdrop-blur-xl border-r border-white/70 transition-all duration-300 ease-in-out select-none',
        expanded ? 'w-60' : 'w-16'
      )}
    >
      {/* Brand Header */}
      <div className="flex items-center h-20 px-5 border-b border-white/60 overflow-hidden shrink-0">
        <Logo size="sm" showText={expanded} />
      </div>

      {/* Nav Items */}
      <nav className="flex-1 py-5 px-3 flex flex-col gap-1 overflow-y-auto">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-200 group relative',
                  isActive
                    ? 'bg-emerald-100/70 text-hf-accent-start font-semibold'
                    : 'text-hf-text-secondary hover:text-hf-text-primary hover:bg-white/60'
                )
              }
            >
              <Icon className="h-5 w-5 shrink-0" />
              <span
                className={cn(
                  'transition-all duration-300 whitespace-nowrap',
                  expanded ? 'opacity-100 translate-x-0' : 'opacity-0 -translate-x-2 pointer-events-none absolute left-14'
                )}
              >
                {item.label}
              </span>

              {/* Tooltip for collapsed mode */}
              {!expanded && (
                <div className="absolute left-14 px-2 py-1 rounded bg-white border border-hf-border text-[10px] text-hf-text-primary opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity duration-150 z-50 shadow-sm whitespace-nowrap">
                  {item.label}
                </div>
              )}
            </NavLink>
          );
        })}
      </nav>
    </aside>
  );
};
