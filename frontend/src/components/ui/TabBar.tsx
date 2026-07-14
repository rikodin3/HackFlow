import React from 'react';
import { cn } from '@/lib/cn';

interface TabItem {
  id: string;
  label: string;
  icon?: React.ComponentType<{ className?: string }>;
}

interface TabBarProps {
  tabs: TabItem[];
  activeTab: string;
  onTabChange: (id: string) => void;
  className?: string;
}

export const TabBar: React.FC<TabBarProps> = ({ tabs, activeTab, onTabChange, className }) => {
  return (
    <div className={cn('flex border-b border-hf-border/50 overflow-x-auto scrollbar-none', className)}>
      {tabs.map((tab) => {
        const Icon = tab.icon;
        return (
          <button
            key={tab.id}
            type="button"
            onClick={() => onTabChange(tab.id)}
            className={cn(
              'flex items-center gap-2 px-5 py-3 text-xs font-semibold border-b-2 transition-all duration-200 focus:outline-none -mb-px shrink-0',
              activeTab === tab.id
                ? 'border-hf-accent-end text-hf-text-primary'
                : 'border-transparent text-hf-text-tertiary hover:text-hf-text-secondary'
            )}
          >
            {Icon && <Icon className="h-4 w-4" />}
            {tab.label}
          </button>
        );
      })}
    </div>
  );
};
