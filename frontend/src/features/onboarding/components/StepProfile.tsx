import React from 'react';
import type { UserProfileUpdate } from '@/types/user';
import { Input } from '@/components/ui/Input';
import { MapPin, Globe, AlignLeft } from 'lucide-react';

interface StepProps {
  data: Partial<UserProfileUpdate>;
  onChange: (data: Partial<UserProfileUpdate>) => void;
  errors?: Record<string, string>;
}

export const StepProfile: React.FC<StepProps> = ({ data, onChange, errors }) => {
  const timezones = [
    { value: 'UTC', label: 'UTC (GMT+0)' },
    { value: 'America/New_York', label: 'America/New_York (EST/EDT)' },
    { value: 'America/Chicago', label: 'America/Chicago (CST/CDT)' },
    { value: 'America/Los_Angeles', label: 'America/Los_Angeles (PST/PDT)' },
    { value: 'Europe/London', label: 'Europe/London (GMT/BST)' },
    { value: 'Europe/Paris', label: 'Europe/Paris (CET/CEST)' },
    { value: 'Asia/Kolkata', label: 'Asia/Kolkata (IST)' },
    { value: 'Asia/Tokyo', label: 'Asia/Tokyo (JST)' },
    { value: 'Australia/Sydney', label: 'Australia/Sydney (AEST/AEDT)' },
  ];

  const handleFieldChange = (
    field: keyof UserProfileUpdate,
    value: string | Record<string, string> | string[]
  ) => {
    onChange({ [field]: value });
  };

  return (
    <div className="flex flex-col gap-5 select-none">
      <div className="flex flex-col gap-1.5">
        <h3 className="text-lg font-bold tracking-tight text-hf-text-primary">
          Profile Details
        </h3>
        <p className="text-xs text-hf-text-secondary">
          Let other hackers know who you are and where you are located.
        </p>
      </div>

      <div className="flex flex-col gap-4">
        {/* Full Name */}
        <Input
          label="Full Name *"
          placeholder="Jane Doe"
          value={data.full_name || ''}
          error={errors?.full_name}
          onChange={(e) => handleFieldChange('full_name', e.target.value)}
        />

        {/* Display Name */}
        <Input
          label="Display Name *"
          placeholder="janedoe"
          value={data.display_name || ''}
          error={errors?.display_name}
          onChange={(e) => handleFieldChange('display_name', e.target.value)}
        />

        {/* Bio */}
        <div className="flex flex-col gap-1.5 w-full">
          <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase flex items-center gap-1.5">
            <AlignLeft className="h-3.5 w-3.5 text-hf-text-tertiary" />
            Short Bio
          </label>
          <textarea
            placeholder="Tell us about yourself, your hacker experience, or what you want to build..."
            rows={3}
            value={data.bio || ''}
            onChange={(e) => handleFieldChange('bio', e.target.value)}
            className="w-full bg-hf-bg-tertiary/75 border border-hf-border text-sm text-hf-text-primary rounded-xl py-3 px-4 transition-all duration-200 outline-none placeholder:text-hf-text-tertiary/70 focus:border-hf-accent-start/50 focus:ring-2 focus:ring-hf-accent-start/10 resize-none"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {/* Location */}
          <Input
            label="Location"
            placeholder="Berlin, Germany"
            leftIcon={<MapPin className="h-4 w-4" />}
            value={data.location || ''}
            onChange={(e) => handleFieldChange('location', e.target.value)}
          />

          {/* Timezone */}
          <div className="flex flex-col gap-1.5 w-full">
            <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase flex items-center gap-1.5">
              <Globe className="h-3.5 w-3.5 text-hf-text-tertiary" />
              Timezone
            </label>
            <select
              value={data.timezone || 'UTC'}
              onChange={(e) => handleFieldChange('timezone', e.target.value)}
              className="w-full bg-hf-bg-tertiary/75 border border-hf-border text-sm text-hf-text-primary rounded-xl py-3 px-4 transition-all duration-200 outline-none focus:border-hf-accent-start/50 focus:ring-2 focus:ring-hf-accent-start/10 cursor-pointer appearance-none"
            >
              {timezones.map((tz) => (
                <option key={tz.value} value={tz.value} className="bg-hf-bg-secondary text-hf-text-primary">
                  {tz.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>
    </div>
  );
};
