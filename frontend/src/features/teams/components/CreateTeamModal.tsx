import React from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { Modal } from '@/components/ui/Modal';
import { Input } from '@/components/ui/Input';
import { Button } from '@/components/ui/Button';
import { api, ApiError } from '@/api/client';
import type { TeamOut } from '@/types/team';

const teamCreateSchema = z.object({
  name: z.string().min(1, 'Team name is required'),
  description: z.string(),
  visibility: z.enum(['private', 'public']),
});

type TeamCreateSchema = z.infer<typeof teamCreateSchema>;

interface CreateTeamModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const CreateTeamModal: React.FC<CreateTeamModalProps> = ({
  isOpen,
  onClose,
}) => {
  const queryClient = useQueryClient();

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<TeamCreateSchema>({
    resolver: zodResolver(teamCreateSchema),
    defaultValues: { name: '', description: '', visibility: 'private' },
  });

  const createTeamMutation = useMutation<TeamOut, ApiError, any>({
    mutationFn: (data) => api.post<TeamOut>('/teams', data),
    onSuccess: (newTeam) => {
      toast.success(`Team "${newTeam.name}" created successfully!`);
      queryClient.invalidateQueries({ queryKey: ['teams'] });
      reset({ name: '', description: '', visibility: 'private' });
      onClose();
    },
    onError: (err) => {
      toast.error(err.message || 'Failed to create team.');
    },
  });

  const onSubmit = (data: TeamCreateSchema) => {
    createTeamMutation.mutate({
      name: data.name,
      description: data.description,
      visibility: data.visibility,
      looking_for_members: data.visibility === 'public',
    });
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={() => {
        reset({ name: '', description: '', visibility: 'private' });
        onClose();
      }}
      title="Create New Team"
      size="sm"
    >
      <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4 select-none">
        
        {/* Name Input */}
        <Input
          label="Team Name"
          placeholder="e.g. Lambda Hackers"
          error={errors.name?.message}
          {...register('name')}
        />

        {/* Visibility Selector */}
        <div className="flex flex-col gap-1.5 w-full">
          <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase">
            Visibility
          </label>
          <select
            {...register('visibility')}
            className="w-full bg-hf-bg-tertiary/40 border border-hf-border text-sm text-hf-text-primary rounded-xl py-2 px-3.5 outline-none transition-all duration-200 cursor-pointer placeholder:text-hf-text-tertiary/70 focus:border-hf-accent-start/50 focus:ring-2 focus:ring-hf-accent-start/10"
          >
            <option value="private">Private (Invite only)</option>
            <option value="public">Public (Visible in Team Discovery)</option>
          </select>
          <span className="text-[10px] text-hf-text-tertiary leading-normal mt-0.5">
            Public teams are listed in Team Discovery and other users can request to join.
          </span>
        </div>

        {/* Description Input */}
        <div className="flex flex-col gap-1.5 w-full">
          <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase">
            Description
          </label>
          <textarea
            placeholder="What is your team project theme or stack goals?"
            rows={3}
            {...register('description')}
            className="w-full bg-hf-bg-tertiary/40 border border-hf-border text-sm text-hf-text-primary rounded-xl py-2 px-3.5 transition-all duration-200 outline-none placeholder:text-hf-text-tertiary/70 focus:border-hf-accent-start/50 focus:ring-2 focus:ring-hf-accent-start/10 resize-none"
          />
        </div>

        {/* Actions Button Bar */}
        <div className="flex items-center gap-3 justify-end w-full mt-4 pt-4 border-t border-hf-border/50">
          <Button
            type="button"
            variant="secondary"
            onClick={() => {
              reset({ name: '', description: '', visibility: 'private' });
              onClose();
            }}
          >
            Cancel
          </Button>
          <Button type="submit" isLoading={createTeamMutation.isPending}>
            Create Team
          </Button>
        </div>

      </form>
    </Modal>
  );
};
