import React from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { toast } from 'sonner';
import { MapPin, Globe, AlignLeft, Plus, X, Award, Briefcase } from 'lucide-react';
import { api, ApiError } from '@/api/client';
import type { UserProfileOut } from '@/types/user';
import { Input } from '@/components/ui/Input';
import { Button } from '@/components/ui/Button';

const profileSchema = z.object({
  full_name: z.string().min(1, 'Full name is required'),
  display_name: z.string().min(1, 'Display name is required'),
  bio: z.string(),
  location: z.string(),
  timezone: z.string(),
});

type ProfileSchema = z.infer<typeof profileSchema>;

interface ProfileEditFormProps {
  profile: UserProfileOut;
  onUpdateSuccess: () => void;
}

export const ProfileEditForm: React.FC<ProfileEditFormProps> = ({
  profile,
  onUpdateSuccess,
}) => {
  const [loading, setLoading] = React.useState(false);

  // Manage tags in local state for modularity
  const [skills, setSkills] = React.useState<string[]>(profile.skills || []);
  const [domains, setDomains] = React.useState<string[]>(profile.domains || []);
  const [newSkill, setNewSkill] = React.useState('');
  const [newDomain, setNewDomain] = React.useState('');

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ProfileSchema>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      full_name: profile.full_name || '',
      display_name: profile.display_name || '',
      bio: profile.bio || '',
      location: profile.location || '',
      timezone: profile.timezone || 'UTC',
    },
  });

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

  const onSubmit = async (data: ProfileSchema) => {
    setLoading(true);
    try {
      await api.patch('/users/me', {
        ...data,
        skills,
        domains,
      });
      toast.success('Profile updated successfully!');
      onUpdateSuccess();
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        toast.error(err.message || 'Failed to update profile.');
      } else {
        toast.error('Connection issue. Please retry.');
      }
    } finally {
      setLoading(false);
    }
  };

  // Skill tag modifiers
  const handleAddSkill = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = newSkill.trim();
    if (trimmed && !skills.includes(trimmed)) {
      setSkills([...skills, trimmed]);
      setNewSkill('');
    }
  };

  const handleRemoveSkill = (skill: string) => {
    setSkills(skills.filter((s) => s !== skill));
  };

  // Domain tag modifiers
  const handleAddDomain = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = newDomain.trim();
    if (trimmed && !domains.includes(trimmed)) {
      setDomains([...domains, trimmed]);
      setNewDomain('');
    }
  };

  const handleRemoveDomain = (domain: string) => {
    setDomains(domains.filter((d) => d !== domain));
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-6 select-none">
      
      {/* Profile Details Block */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Input
          label="Full Name"
          placeholder="Jane Doe"
          error={errors.full_name?.message}
          {...register('full_name')}
        />

        <Input
          label="Display Name"
          placeholder="janedoe"
          error={errors.display_name?.message}
          {...register('display_name')}
        />
      </div>

      {/* Short Bio */}
      <div className="flex flex-col gap-1.5 w-full">
        <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase flex items-center gap-1.5">
          <AlignLeft className="h-3.5 w-3.5 text-hf-text-tertiary" />
          Short Bio
        </label>
        <textarea
          placeholder="Write a brief overview of your skills or goals..."
          rows={3}
          {...register('bio')}
          className="w-full bg-hf-bg-tertiary/40 border border-hf-border text-sm text-hf-text-primary rounded-xl py-3 px-4 transition-all duration-200 outline-none placeholder:text-hf-text-tertiary/70 focus:border-hf-accent-start/50 focus:ring-2 focus:ring-hf-accent-start/10 resize-none"
        />
      </div>

      {/* Location + Timezone */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Input
          label="Location"
          placeholder="London, UK"
          leftIcon={<MapPin className="h-4 w-4" />}
          {...register('location')}
        />

        <div className="flex flex-col gap-1.5 w-full">
          <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase flex items-center gap-1.5">
            <Globe className="h-3.5 w-3.5 text-hf-text-tertiary" />
            Timezone
          </label>
          <select
            {...register('timezone')}
            className="w-full bg-hf-bg-tertiary/40 border border-hf-border text-sm text-hf-text-primary rounded-xl py-3 px-4 transition-all duration-200 outline-none focus:border-hf-accent-start/50 focus:ring-2 focus:ring-hf-accent-start/10 cursor-pointer appearance-none"
          >
            {timezones.map((tz) => (
              <option key={tz.value} value={tz.value} className="bg-hf-bg-secondary text-hf-text-primary">
                {tz.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Skills Management */}
      <div className="flex flex-col gap-3 pt-2">
        <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase flex items-center gap-1.5">
          <Award className="h-3.5 w-3.5 text-hf-text-tertiary" />
          Technical Stack
        </label>
        
        {/* Custom skill adder */}
        <div className="flex gap-2">
          <Input
            placeholder="Add a new skill (e.g. Rust, PyTorch)..."
            value={newSkill}
            onChange={(e) => setNewSkill(e.target.value)}
            className="py-2 px-3.5"
          />
          <Button type="button" onClick={handleAddSkill} variant="secondary" className="shrink-0">
            <Plus className="h-4.5 w-4.5" />
          </Button>
        </div>

        {/* Existing skill chips */}
        <div className="flex flex-wrap gap-2 mt-1">
          {skills.length === 0 ? (
            <span className="text-xs text-hf-text-tertiary font-medium py-1 px-0.5">No skills added yet.</span>
          ) : (
            skills.map((skill) => (
              <span
                key={skill}
                className="inline-flex items-center gap-1 px-3 py-1 text-xs font-semibold rounded-full bg-hf-bg-tertiary/70 border border-hf-border text-hf-text-secondary"
              >
                {skill}
                <button
                  type="button"
                  onClick={() => handleRemoveSkill(skill)}
                  className="p-0.5 rounded-full hover:bg-hf-bg-tertiary text-hf-text-secondary hover:text-hf-text-primary transition-colors duration-150"
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))
          )}
        </div>
      </div>

      {/* Domains Management */}
      <div className="flex flex-col gap-3 pt-2">
        <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase flex items-center gap-1.5">
          <Briefcase className="h-3.5 w-3.5 text-hf-text-tertiary" />
          Interests / Categories
        </label>

        {/* Custom domain adder */}
        <div className="flex gap-2">
          <Input
            placeholder="Add a domain (e.g. CleanTech, BioTech)..."
            value={newDomain}
            onChange={(e) => setNewDomain(e.target.value)}
            className="py-2 px-3.5"
          />
          <Button type="button" onClick={handleAddDomain} variant="secondary" className="shrink-0">
            <Plus className="h-4.5 w-4.5" />
          </Button>
        </div>

        {/* Existing domain chips */}
        <div className="flex flex-wrap gap-2 mt-1">
          {domains.length === 0 ? (
            <span className="text-xs text-hf-text-tertiary font-medium py-1 px-0.5">No domains added yet.</span>
          ) : (
            domains.map((domain) => (
              <span
                key={domain}
                className="inline-flex items-center gap-1 px-3 py-1 text-xs font-semibold rounded-full bg-hf-bg-tertiary/70 border border-hf-border text-hf-text-secondary"
              >
                {domain}
                <button
                  type="button"
                  onClick={() => handleRemoveDomain(domain)}
                  className="p-0.5 rounded-full hover:bg-hf-bg-tertiary text-hf-text-secondary hover:text-hf-text-primary transition-colors duration-150"
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))
          )}
        </div>
      </div>

      {/* Submit Trigger */}
      <div className="flex justify-end border-t border-hf-border/40 pt-4 mt-2">
        <Button type="submit" isLoading={loading}>
          Save Settings
        </Button>
      </div>

    </form>
  );
};
