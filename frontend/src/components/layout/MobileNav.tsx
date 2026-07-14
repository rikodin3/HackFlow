import React from 'react';
import { NavLink } from 'react-router';
import {
  LayoutDashboard,
  Sparkles,
  ClipboardList,
  Users,
  UserCircle,
} from 'lucide-react';
import { cn } from '@/lib/cn';

export const MobileNav: React.FC = () => {
  const navItems = [
    { path: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { path: '/recommendations', label: 'Match', icon: Sparkles },
    { path: '/planner', label: 'Planner', icon: ClipboardList },
    { path: '/teams', label: 'Teams', icon: Users },
    { path: '/profile', label: 'Profile', icon: UserCircle },
  ];

  return (
    <nav className="md:hidden fixed bottom-0 inset-x-0 h-16 bg-hf-bg-secondary/80 backdrop-blur-xl border-t border-hf-border/60 flex items-center justify-around px-2 z-40 select-none pb-safe">
      {navItems.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.path}
            to={item.path}
            className={({ isActive }) =>
              cn(
                'flex flex-col items-center justify-center gap-1 flex-1 py-1 rounded-xl text-[10px] font-semibold transition-all duration-200',
                isActive
                  ? 'text-hf-accent-end bg-hf-accent-start/5'
                  : 'text-hf-text-secondary hover:text-hf-text-primary'
              )
            }
          >
            <Icon className="h-5 w-5 shrink-0" />
            <span className="text-[10px] tracking-tight">{item.label}</span>
          </NavLink>
        );
      })}
    </nav>
  );
};
