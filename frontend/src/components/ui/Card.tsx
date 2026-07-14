import React from 'react';
import { cn } from '@/lib/cn';

interface CardProps {
  children: React.ReactNode;
  className?: string;
  glass?: boolean;    // Enable glassmorphism
  hover?: boolean;    // Enable hover lift animation
  padding?: 'none' | 'sm' | 'md' | 'lg';
  onClick?: () => void;
}

export const Card: React.FC<CardProps> = ({
  children,
  className,
  glass = false,
  hover = false,
  padding = 'md',
  onClick,
}) => {
  return (
    <div
      onClick={onClick}
      className={cn(
        // Base styles
        'border border-hf-border rounded-2xl transition-all duration-200 ease-in-out',
        // Glass or standard background
        {
          'bg-white/75 backdrop-blur-md': glass,
          'bg-white': !glass,
        },
        // Hover effect
        {
          'hover:-translate-y-0.5 hover:border-hf-text-tertiary/40':
            hover,
        },
        // Padding
        {
          'p-5': padding === 'sm',
          'p-7': padding === 'md',
          'p-9': padding === 'lg',
          'p-0': padding === 'none',
        },
        className
      )}
    >
      {children}
    </div>
  );
};
