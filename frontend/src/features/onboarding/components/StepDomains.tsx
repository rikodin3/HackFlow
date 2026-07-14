import React from 'react';
import type { UserProfileUpdate } from '@/types/user';
import { TagInput } from '@/components/ui/TagInput';

interface StepProps {
  data: Partial<UserProfileUpdate>;
  onChange: (data: Partial<UserProfileUpdate>) => void;
  errors?: Record<string, string>;
}

export const StepDomains: React.FC<StepProps> = ({ data, onChange, errors }) => {
  const currentDomains = data.domains || [];

  const predefinedDomains = [
    'HealthTech',
    'FinTech',
    'EdTech',
    'Web3',
    'AI/SaaS',
    'CyberSecurity',
    'Gaming',
    'AR/VR',
    'CleanTech',
    'E-Commerce',
    'SaaS',
    'Developer Tools',
  ];

  return (
    <div className="flex flex-col gap-5 select-none">
      <div className="flex flex-col gap-1.5">
        <h3 className="text-lg font-bold tracking-tight text-hf-text-primary">
          Interested Domains
        </h3>
        <p className="text-xs text-hf-text-secondary">
          Select or add hackathon categories, project themes, or business domains you are interested in.
        </p>
      </div>

      <TagInput
        tags={currentDomains}
        onChange={(tags) => onChange({ domains: tags })}
        predefined={predefinedDomains}
        variant={errors?.domains ? 'error' : 'default'}
      />
      {errors?.domains && (
        <div className="text-xs text-hf-error font-medium px-1 -mt-2">
          {errors.domains}
        </div>
      )}
    </div>
  );
};
