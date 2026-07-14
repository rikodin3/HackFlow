import React from 'react';
import { cn } from '@/lib/cn';

interface LogoProps {
  className?: string;
  size?: 'sm' | 'md' | 'lg';
  showText?: boolean;
}

export const Logo: React.FC<LogoProps> = ({
  className,
  size = 'md',
  showText = true,
}) => {
  const isSm = size === 'sm';
  const isLg = size === 'lg';

  return (
    <div className={cn('flex items-center gap-2.5 select-none', className)}>
      <div
        className={cn(
          'flex items-center justify-center bg-hf-accent-start text-white font-extrabold shrink-0',
          isSm && 'h-8 w-8 text-base rounded-xl',
          size === 'md' && 'h-10 w-10 text-lg rounded-2xl',
          isLg && 'h-12 w-12 text-2xl rounded-2xl'
        )}
      >
        H
      </div>
      {showText && (
        <span
          className={cn(
            'font-extrabold tracking-tight text-hf-text-primary whitespace-nowrap transition-all duration-300',
            isSm && 'text-sm',
            size === 'md' && 'text-base',
            isLg && 'text-lg md:text-xl'
          )}
        >
          HackFlow
        </span>
      )}
    </div>
  );
};
