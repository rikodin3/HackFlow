import React from 'react';
import { cn } from '@/lib/cn';

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  hint?: string;
  leftIcon?: React.ReactNode;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, type = 'text', label, error, hint, leftIcon, id, ...props }, ref) => {
    const generatedId = React.useId();
    const inputId = id || generatedId;

    return (
      <div className="flex flex-col gap-1.5 w-full">
        {label && (
          <label
            htmlFor={inputId}
            className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase mb-0.5"
          >
            {label}
          </label>
        )}
        <div className="relative flex items-center">
          {leftIcon && (
            <div className="absolute left-3.5 text-hf-text-tertiary flex items-center justify-center pointer-events-none">
              {leftIcon}
            </div>
          )}
          <input
            id={inputId}
            type={type}
            ref={ref}
            className={cn(
              // Base Input Styles
              'w-full bg-hf-bg-tertiary border border-hf-border text-sm text-hf-text-primary rounded-xl py-3 px-4 transition-all duration-200 outline-none placeholder:text-hf-text-tertiary/70',
              // Icon padding
              {
                'pl-10': leftIcon,
              },
              // Focus styles
              'focus:border-hf-accent-start focus:ring-2 focus:ring-hf-accent-start/10',
              // Error styles
              {
                'border-hf-error focus:border-hf-error focus:ring-hf-error/10': error,
              },
              className
            )}
            {...props}
          />
        </div>
        {error && (
          <span className="text-xs text-hf-error font-medium mt-1 leading-none">
            {error}
          </span>
        )}
        {!error && hint && (
          <span className="text-xs text-hf-text-tertiary mt-1 leading-none">
            {hint}
          </span>
        )}
      </div>
    );
  }
);

Input.displayName = 'Input';
