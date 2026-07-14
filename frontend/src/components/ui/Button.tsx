import React from 'react';
import { Loader2 } from 'lucide-react';
import { cn } from '@/lib/cn';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  isLoading?: boolean;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      children,
      className,
      variant = 'primary',
      size = 'md',
      isLoading = false,
      leftIcon,
      rightIcon,
      disabled,
      type = 'button',
      ...props
    },
    ref
  ) => {
    return (
      <button
        ref={ref}
        type={type}
        disabled={disabled || isLoading}
        className={cn(
          // Base styles
          'inline-flex items-center justify-center font-semibold rounded-full tracking-tight transition-all duration-200 ease-in-out',
          'active:scale-[0.98] disabled:opacity-50 disabled:pointer-events-none',
          // Mobile full-width, sm screen auto
          'w-full sm:w-auto',
          // Sizes
          {
            'px-3 py-1.5 text-xs gap-1.5': size === 'sm',
            'px-5 py-2.5 text-sm gap-2': size === 'md',
            'px-6 py-3.5 text-base gap-2.5': size === 'lg',
          },
          // Variants
          {
            'bg-hf-accent-start hover:bg-hf-accent-hover text-white shadow-none':
              variant === 'primary',
            'bg-white hover:bg-hf-bg-tertiary text-hf-text-primary border border-hf-border':
              variant === 'secondary',
            'hover:bg-hf-bg-tertiary text-hf-text-secondary hover:text-hf-text-primary border border-transparent':
              variant === 'ghost',
            'bg-hf-error/10 hover:bg-hf-error/20 text-hf-error border border-hf-error/25 shadow-sm shadow-hf-error/5':
              variant === 'danger',
          },
          className
        )}
        {...props}
      >
        {isLoading && (
          <Loader2 className="h-4 w-4 animate-spin text-current shrink-0" />
        )}
        {!isLoading && leftIcon && (
          <span className="inline-flex shrink-0">{leftIcon}</span>
        )}
        <span>{children}</span>
        {!isLoading && rightIcon && (
          <span className="inline-flex shrink-0">{rightIcon}</span>
        )}
      </button>
    );
  }
);

Button.displayName = 'Button';
