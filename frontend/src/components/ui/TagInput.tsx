import React from 'react';
import { Input } from './Input';
import { Button } from './Button';
import { X } from 'lucide-react';
import { cn } from '@/lib/cn';

interface TagInputProps {
  label?: string;
  placeholder?: string;
  tags: string[];
  onChange: (tags: string[]) => void;
  predefined?: string[];
  variant?: 'default' | 'error';
  className?: string;
}

export const TagInput: React.FC<TagInputProps> = ({
  label,
  placeholder = 'Type and press Enter...',
  tags,
  onChange,
  predefined,
  variant = 'default',
  className,
}) => {
  const [value, setValue] = React.useState('');

  const handleAdd = () => {
    const trimmed = value.trim();
    if (trimmed && !tags.includes(trimmed)) {
      onChange([...tags, trimmed]);
      setValue('');
    }
  };

  const handleRemove = (tag: string) => {
    onChange(tags.filter((t) => t !== tag));
  };

  const handleToggle = (tag: string) => {
    if (tags.includes(tag)) {
      handleRemove(tag);
    } else {
      onChange([...tags, tag]);
    }
  };

  const tagColorClass =
    variant === 'error'
      ? 'bg-hf-error/10 border-hf-error/20 text-hf-error'
      : 'bg-hf-bg-tertiary/60 border-hf-border text-hf-text-secondary';

  return (
    <div className={cn('flex flex-col gap-2', className)}>
      {label && (
        <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase">
          {label}
        </label>
      )}

      {predefined && (
        <div className="flex flex-wrap gap-2">
          {predefined.map((item) => {
            const isSelected = tags.includes(item);
            return (
              <button
                key={item}
                type="button"
                onClick={() => handleToggle(item)}
                className={cn(
                  'px-3.5 py-2 text-xs font-semibold rounded-xl border transition-all duration-200',
                  isSelected
                    ? 'bg-gradient-to-r from-hf-accent-start/15 to-hf-accent-end/15 text-hf-text-primary border-hf-accent-start shadow-sm shadow-hf-accent-start/10'
                    : 'bg-hf-bg-tertiary/40 text-hf-text-secondary border-hf-border hover:bg-hf-bg-tertiary/80 hover:text-hf-text-primary'
                )}
              >
                {item}
              </button>
            );
          })}
        </div>
      )}

      <div className="flex gap-2">
        <Input
          placeholder={placeholder}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              handleAdd();
            }
          }}
        />
        <Button type="button" onClick={handleAdd} variant="secondary">
          Add
        </Button>
      </div>

      {tags.length > 0 && (
        <div className="flex flex-wrap gap-1.5 mt-1">
          {tags.map((tag) => (
            <span
              key={tag}
              className={cn(
                'inline-flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded',
                tagColorClass
              )}
            >
              {tag}
              <button type="button" onClick={() => handleRemove(tag)}>
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
};
