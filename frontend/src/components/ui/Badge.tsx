import React from 'react';
import { cn } from '@/lib/cn';

interface BadgeProps {
  children: React.ReactNode;
  variant?: 'default' | 'success' | 'warning' | 'error' | 'info';
  size?: 'sm' | 'md';
  className?: string;
}

export const Badge: React.FC<BadgeProps> = ({
  children,
  variant = 'default',
  size = 'md',
  className,
}) => {
  return (
    <span
      className={cn(
        // Base styles
        'inline-flex items-center justify-center font-semibold rounded-full tracking-tight transition-colors duration-150',
        // Sizes
        {
          'px-2 py-0.5 text-[10px]': size === 'sm',
          'px-2.5 py-1 text-xs': size === 'md',
        },
        // Variants
        {
          'bg-hf-bg-tertiary text-hf-text-secondary border border-hf-border/50':
            variant === 'default',
          'bg-hf-success/10 text-hf-success border border-hf-success/20':
            variant === 'success',
          'bg-hf-warning/10 text-hf-warning border border-hf-warning/20':
            variant === 'warning',
          'bg-hf-error/10 text-hf-error border border-hf-error/20':
            variant === 'error',
          'bg-hf-info/10 text-hf-info border border-hf-info/20':
            variant === 'info',
        },
        className
      )}
    >
      {children}
    </span>
  );
};
