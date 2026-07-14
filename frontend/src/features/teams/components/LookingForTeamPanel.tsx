import React, { useState, useEffect } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { Users, CheckCircle } from 'lucide-react';
import { matchingApi } from '@/api/matching';
import { ApiError } from '@/api/client';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import { TagInput } from '@/components/ui/TagInput';

interface LookingForTeamPanelProps {
  defaultHackathonKey?: string;
  onSaveSuccess?: (hackathonKey: string) => void;
}

const PREDEFINED_ROLES = [
  'AI Engineer',
  'Backend Engineer',
  'Frontend Engineer',
  'Cloud Architect',
  'Data Engineer',
  'Product Manager',
  'UI/UX Designer',
  'Pitch Lead',
];

export const LookingForTeamPanel: React.FC<LookingForTeamPanelProps> = ({
  defaultHackathonKey = '',
  onSaveSuccess,
}) => {
  const queryClient = useQueryClient();
  const [hackathonKey, setHackathonKey] = useState(defaultHackathonKey);
  const [lookingForTeam, setLookingForTeam] = useState(false);
  const [preferredRoles, setPreferredRoles] = useState<string[]>([]);
  const [availabilityHours, setAvailabilityHours] = useState(10);

  // Sync defaultHackathonKey prop to state
  useEffect(() => {
    if (defaultHackathonKey) {
      setHackathonKey(defaultHackathonKey);
    }
  }, [defaultHackathonKey]);

  const mutation = useMutation<any, ApiError, any>({
    mutationFn: (payload) => matchingApi.setLookingForTeam(payload),
    onSuccess: () => {
      toast.success('Team availability updated.');
      // Invalidate matchmaking feed query to refresh matching teams list
      queryClient.invalidateQueries({ queryKey: ['teams-that-need-me'] });
      if (onSaveSuccess) {
        onSaveSuccess(hackathonKey);
      }
    },
    onError: (err) => {
      toast.error(err.message || 'Failed to update team availability.');
    },
  });

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    if (!hackathonKey.trim()) {
      toast.error('Hackathon Key is required.');
      return;
    }
    mutation.mutate({
      hackathon_key: hackathonKey.trim(),
      looking_for_team: lookingForTeam,
      preferred_roles: preferredRoles,
      availability_hours: availabilityHours,
    });
  };

  return (
    <Card glass padding="md" className="border border-hf-border/30 w-full select-none text-xs">
      <form onSubmit={handleSave} className="flex flex-col gap-4">
        
        {/* Panel Header */}
        <div className="flex items-center gap-2 border-b border-hf-border/20 pb-3">
          <Users className="h-4.5 w-4.5 text-hf-accent-start" />
          <h3 className="text-sm font-extrabold text-hf-text-primary">
            Matchmaking & Availability Settings
          </h3>
        </div>

        {/* Inputs row */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-start">
          {/* Hackathon Key */}
          <Input
            label="Hackathon Key"
            placeholder="e.g. google-ai-ultra"
            value={hackathonKey}
            onChange={(e) => setHackathonKey(e.target.value)}
            required
            className="w-full"
          />

          {/* Availability Hours */}
          <Input
            label="Weekly Availability (Hours)"
            type="number"
            min={1}
            max={168}
            value={availabilityHours}
            onChange={(e) => setAvailabilityHours(Number(e.target.value))}
            required
            className="w-full"
          />

          {/* Looking for Team Status checkbox */}
          <div className="flex flex-col gap-1.5 h-full justify-end">
            <label className="text-[10px] font-semibold text-hf-text-secondary tracking-wider uppercase">
              Recruitment Status
            </label>
            <label className="flex items-center gap-2.5 bg-hf-bg-tertiary/20 border border-hf-border/30 hover:border-hf-accent-start/20 rounded-xl p-2.5 cursor-pointer h-10 select-none transition-all duration-200">
              <input
                type="checkbox"
                checked={lookingForTeam}
                onChange={(e) => setLookingForTeam(e.target.checked)}
                className="accent-hf-accent-end h-4 w-4 rounded border-hf-border focus:ring-0 cursor-pointer"
              />
              <span className="text-[11px] font-bold text-hf-text-secondary">
                {lookingForTeam ? 'Active Free Agent (Open to invites)' : 'Not looking for team'}
              </span>
            </label>
          </div>
        </div>

        {/* Role tags select */}
        <div className="flex flex-col gap-1">
          <TagInput
            label="Preferred Matchmaking Roles"
            placeholder="Search or type a role..."
            tags={preferredRoles}
            onChange={(tags) => setPreferredRoles(tags)}
            predefined={PREDEFINED_ROLES}
          />
        </div>

        {/* Submit Actions */}
        <div className="flex justify-end pt-2 border-t border-hf-border/10">
          <Button
            type="submit"
            isLoading={mutation.isPending}
            leftIcon={<CheckCircle className="h-4 w-4" />}
            size="sm"
            className="text-xs font-bold py-1.5 px-4"
          >
            Save Availability
          </Button>
        </div>
      </form>
    </Card>
  );
};
