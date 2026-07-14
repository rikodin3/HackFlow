import React from 'react';
import type { UserProfileUpdate } from '@/types/user';
import { TagInput } from '@/components/ui/TagInput';

interface StepProps {
  data: Partial<UserProfileUpdate>;
  onChange: (data: Partial<UserProfileUpdate>) => void;
  errors?: Record<string, string>;
}

export const StepSkills: React.FC<StepProps> = ({ data, onChange, errors }) => {
  const currentSkills = data.skills || [];

  const predefinedSkills = [
    'React',
    'TypeScript',
    'Node.js',
    'Python',
    'FastAPI',
    'AI/ML',
    'PyTorch',
    'TensorFlow',
    'SQL',
    'Docker',
    'Tailwind CSS',
    'Next.js',
    'Framer Motion',
  ];

  return (
    <div className="flex flex-col gap-5 select-none">
      <div className="flex flex-col gap-1.5">
        <h3 className="text-lg font-bold tracking-tight text-hf-text-primary">
          Technical Skills *
        </h3>
        <p className="text-xs text-hf-text-secondary">
          Select or add your technical stack, programming languages, and framework experience.
        </p>
      </div>

      <TagInput
        tags={currentSkills}
        onChange={(tags) => onChange({ skills: tags })}
        predefined={predefinedSkills}
        variant={errors?.skills ? 'error' : 'default'}
      />
      {errors?.skills && (
        <div className="text-xs text-hf-error font-medium px-1 -mt-2">
          {errors.skills}
        </div>
      )}
    </div>
  );
};
