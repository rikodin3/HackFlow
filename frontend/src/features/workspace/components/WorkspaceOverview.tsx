import React, { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { Calendar, ShieldAlert, Clock, ArrowRight } from 'lucide-react';
import { projectsApi } from '@/api/projects';
import { useProjectStore } from '@/stores/projectStore';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Card } from '@/components/ui/Card';
import type { ProjectStatus } from '@/types/project';
import type { ApiError } from '@/api/client';

interface WorkspaceOverviewProps {
  isOwner: boolean;
}

export const WorkspaceOverview: React.FC<WorkspaceOverviewProps> = ({ isOwner }) => {
  const queryClient = useQueryClient();
  const { project, tasks } = useProjectStore();
  const [timeLeft, setTimeLeft] = useState<string>('');

  // Status transition mutation
  const transitionMutation = useMutation<any, ApiError, ProjectStatus>({
    mutationFn: (newStatus) => projectsApi.transitionProjectStatus(project!.id, newStatus),
    onSuccess: () => {
      toast.success(`Workspace transitioned to state.`);
      queryClient.invalidateQueries({ queryKey: ['project-details', project!.id] });
    },
    onError: (err) => {
      toast.error(err.message || 'Failed to transition status.');
    },
  });

  // Calculate countdown
  useEffect(() => {
    if (!project?.submission_deadline) return;

    const interval = setInterval(() => {
      const diff = new Date(project.submission_deadline!).getTime() - Date.now();
      if (diff <= 0) {
        setTimeLeft('Deadline Passed');
        clearInterval(interval);
        return;
      }

      const days = Math.floor(diff / (1000 * 60 * 60 * 24));
      const hours = Math.floor((diff / (1000 * 60 * 60)) % 24);
      const minutes = Math.floor((diff / 1000 / 60) % 60);

      setTimeLeft(`${days}d ${hours}h ${minutes}m remaining`);
    }, 60000);

    // Initial run
    const diff = new Date(project.submission_deadline!).getTime() - Date.now();
    if (diff > 0) {
      const days = Math.floor(diff / (1000 * 60 * 60 * 24));
      const hours = Math.floor((diff / (1000 * 60 * 60)) % 24);
      const minutes = Math.floor((diff / 1000 / 60) % 60);
      setTimeLeft(`${days}d ${hours}h ${minutes}m remaining`);
    } else {
      setTimeLeft('Deadline Passed');
    }

    return () => clearInterval(interval);
  }, [project?.submission_deadline]);

  if (!project) return null;

  // Next status determination
  const getNextStatus = (current: ProjectStatus): ProjectStatus | null => {
    switch (current) {
      case 'IDEATING':
        return 'PLANNING';
      case 'PLANNING':
        return 'BUILDING';
      case 'BUILDING':
        return 'SUBMITTED';
      case 'SUBMITTED':
        return 'ARCHIVED';
      default:
        return null;
    }
  };

  const nextStatus = getNextStatus(project.status);

  const getStatusDesc = (status: ProjectStatus) => {
    switch (status) {
      case 'IDEATING':
        return 'Team is brainstorming ideas and voting on the project theme.';
      case 'PLANNING':
        return 'Team is breaking down the timeline and assigning tasks from the Planner.';
      case 'BUILDING':
        return 'Team is links and pushing code to the repository.';
      case 'SUBMITTED':
        return 'The project is submitted! Pending judge reviews.';
      case 'ARCHIVED':
        return 'Project workspace has been archived.';
    }
  };

  const handleTransition = () => {
    if (!nextStatus) return;
    transitionMutation.mutate(nextStatus);
  };

  const doneTasks = tasks.filter((t) => t.status === 'DONE').length;
  const progressPercent = tasks.length > 0 ? Math.round((doneTasks / tasks.length) * 100) : 0;

  return (
    <div className="flex flex-col gap-6 select-none">
      
      {/* Upper Grid Card stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        
        {/* Project Status Info Card */}
        <Card padding="md" className="flex flex-col gap-3 justify-between border border-hf-border/30">
          <div className="flex flex-col gap-1">
            <span className="text-[9px] font-bold text-hf-text-tertiary uppercase tracking-wider">
              Project Status
            </span>
            <div className="flex items-center gap-2 mt-1">
              <Badge variant={project.status === 'BUILDING' ? 'success' : 'default'} size="md" className="font-extrabold px-3 py-1 text-[10px] tracking-wider uppercase">
                {project.status}
              </Badge>
            </div>
            <p className="text-xs text-hf-text-secondary font-semibold leading-relaxed mt-2">
              {getStatusDesc(project.status)}
            </p>
          </div>

          {isOwner && nextStatus && (
            <Button
              size="sm"
              onClick={handleTransition}
              isLoading={transitionMutation.isPending}
              rightIcon={<ArrowRight className="h-3.5 w-3.5" />}
              className="w-full text-xs font-bold py-2 mt-2"
            >
              Move to {nextStatus}
            </Button>
          )}
        </Card>

        {/* Deadline Countdown Card */}
        <Card padding="md" className="flex flex-col gap-2 justify-center items-center border border-hf-border/30">
          <Clock className="h-8 w-8 text-hf-accent-start mb-1 animate-pulse" />
          <span className="text-[9px] font-bold text-hf-text-tertiary uppercase tracking-wider">
            Submission Deadline
          </span>
          <span className="text-sm font-extrabold text-hf-text-primary text-center">
            {timeLeft || 'No deadline specified'}
          </span>
          {project.submission_deadline && (
            <span className="text-[9px] text-hf-text-tertiary font-bold flex items-center gap-1">
              <Calendar className="h-3 w-3" />
              {new Date(project.submission_deadline).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}
            </span>
          )}
        </Card>

        {/* Completion Progress Card */}
        <Card padding="md" className="flex flex-col gap-3 border border-hf-border/30 justify-between">
          <div className="flex flex-col gap-1">
            <span className="text-[9px] font-bold text-hf-text-tertiary uppercase tracking-wider">
              Tasks Completion
            </span>
            <span className="text-3xl font-extrabold text-hf-text-primary mt-1">
              {progressPercent}%
            </span>
            <span className="text-[10px] text-hf-text-secondary font-semibold">
              {doneTasks} of {tasks.length} tasks completed
            </span>
          </div>

          {/* Progress bar container */}
          <div className="w-full bg-hf-bg-tertiary/40 border border-hf-border/30 rounded-full h-2.5 overflow-hidden">
            <div
              className="bg-gradient-to-r from-hf-accent-start to-hf-accent-end h-full transition-all duration-300"
              style={{ width: `${progressPercent}%` }}
            />
          </div>
        </Card>

      </div>

      {/* Description Panel */}
      <Card padding="md" className="flex flex-col gap-2.5 border border-hf-border/30">
        <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
          Workspace Objective (Accepted Idea description)
        </span>
        <p className="text-xs text-hf-text-secondary font-medium leading-relaxed bg-hf-bg-secondary/40 p-4 rounded-xl border border-hf-border/20 min-h-[60px]">
          {project.description || 'No objective set yet. Propose ideas and accept a winner on the Ideas Board to set the workspace objective description.'}
        </p>
      </Card>

      {/* Roster requirements card */}
      {project.status === 'IDEATING' && (
        <div className="flex items-start gap-2.5 p-3 rounded-lg border border-hf-warning/20 bg-hf-warning/5 text-hf-warning text-[10px] font-semibold leading-relaxed">
          <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
          <span>
            Workspace is currently in brainstroming state. Have team members vote on the ideas board below, and mark the winning idea as accepted to unlock task board planning sweeps.
          </span>
        </div>
      )}

    </div>
  );
};
