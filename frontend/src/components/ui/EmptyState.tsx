import React from 'react';
import { Card } from './Card';
import { cn } from '@/lib/cn';

interface EmptyStateProps {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
  action?: React.ReactNode;
  className?: string;
  glass?: boolean;
  minHeight?: string;
  iconGlow?: boolean;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  icon: Icon,
  title,
  description,
  action,
  className,
  glass = true,
  minHeight = 'min-h-[300px]',
  iconGlow = false,
}) => {
  return (
    <Card
      glass={glass}
      className={cn(
        'flex flex-col items-center justify-center p-12 text-center select-none border border-dashed border-hf-border',
        minHeight,
        className
      )}
    >
      <div
        className={cn(
          'h-14 w-14 rounded-full flex items-center justify-center mb-4',
          iconGlow
            ? 'bg-hf-accent-start/10 text-hf-accent-end animate-pulse'
            : 'bg-hf-bg-tertiary border border-hf-border text-hf-text-tertiary'
        )}
      >
        <Icon className="h-7 w-7" />
      </div>
      <h4 className="text-base font-bold text-hf-text-primary tracking-tight">
        {title}
      </h4>
      <p className="text-xs text-hf-text-secondary leading-relaxed max-w-sm mt-2">
        {description}
      </p>
      {action && <div className="mt-6 w-full flex justify-center">{action}</div>}
    </Card>
  );
};
