import React, { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { ClipboardList, Plus, Clock, User, FileUp, Sparkles } from 'lucide-react';
import { useProjectStore } from '@/stores/projectStore';
import { projectsApi } from '@/api/projects';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Input } from '@/components/ui/Input';
import { Modal } from '@/components/ui/Modal';
import type { TaskOut, TaskStatus } from '@/types/project';
import type { TeamMemberOut } from '@/types/team';
import type { ApiError } from '@/api/client';

interface TaskBoardProps {
  isOwnerOrContributor: boolean;
  members: TeamMemberOut[];
}

export const TaskBoard: React.FC<TaskBoardProps> = ({ isOwnerOrContributor, members }) => {
  const queryClient = useQueryClient();
  const { project, tasks } = useProjectStore();

  const [addModalOpen, setAddModalOpen] = useState(false);
  const [importModalOpen, setImportModalOpen] = useState(false);
  
  // Create task state
  const [title, setTitle] = useState('');
  const [desc, setDesc] = useState('');
  const [assigneeId, setAssigneeId] = useState<number | undefined>(undefined);
  const [estHours, setEstHours] = useState<number | undefined>(undefined);
  const [isMvp, setIsMvp] = useState(true);
  const [phase, setPhase] = useState('Build');

  // Paste plan state
  const [pastedPlan, setPastedPlan] = useState('');

  // Mutations
  const createTaskMutation = useMutation<TaskOut, ApiError, any>({
    mutationFn: (data) => projectsApi.createTask(project!.id, data),
    onSuccess: () => {
      toast.success('Task added to board.');
      queryClient.invalidateQueries({ queryKey: ['project-tasks', project!.id] });
      resetForm();
      setAddModalOpen(false);
    },
    onError: (err) => toast.error(err.message || 'Failed to create task.'),
  });

  const moveTaskMutation = useMutation<TaskOut, ApiError, { taskId: number; status: TaskStatus }>({
    mutationFn: ({ taskId, status }) => projectsApi.moveTask(project!.id, taskId, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['project-tasks', project!.id] });
    },
    onError: (err) => toast.error(err.message || 'Failed to move task.'),
  });

  const importPlanMutation = useMutation<void, ApiError, any>({
    mutationFn: (data) => projectsApi.importPlanTasks(project!.id, data.tasks, data.assignments),
    onSuccess: () => {
      toast.success('Planner tasks imported successfully!');
      queryClient.invalidateQueries({ queryKey: ['project-tasks', project!.id] });
      setImportModalOpen(false);
      setPastedPlan('');
    },
    onError: (err) => toast.error(err.message || 'Failed to import plan.'),
  });

  const resetForm = () => {
    setTitle('');
    setDesc('');
    setAssigneeId(undefined);
    setEstHours(undefined);
    setIsMvp(true);
    setPhase('Build');
  };

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      toast.error('Title is required');
      return;
    }
    createTaskMutation.mutate({
      title,
      description: desc || null,
      assigned_to_user_id: assigneeId,
      estimated_hours: estHours,
      is_mvp: isMvp,
      phase,
    });
  };

  const handleImportPlan = (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const parsed = JSON.parse(pastedPlan);
      // Validate structure
      if (!parsed.tasks || !Array.isArray(parsed.tasks)) {
        toast.error('Plan must contain a "tasks" array.');
        return;
      }
      importPlanMutation.mutate({
        tasks: parsed.tasks,
        assignments: parsed.assignments || [],
      });
    } catch (err) {
      toast.error('Invalid JSON format. Please paste a valid PlannerOutput JSON.');
    }
  };

  // Native HTML5 Drag and Drop handlers
  const handleDragStart = (e: React.DragEvent, taskId: number) => {
    e.dataTransfer.setData('text/plain', String(taskId));
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault(); // Required to allow dropping
  };

  const handleDrop = (e: React.DragEvent, targetStatus: TaskStatus) => {
    e.preventDefault();
    const taskId = Number(e.dataTransfer.getData('text/plain'));
    if (isNaN(taskId)) return;
    
    // Find task
    const task = tasks.find((t) => t.id === taskId);
    if (task && task.status !== targetStatus) {
      moveTaskMutation.mutate({ taskId, status: targetStatus });
    }
  };

  if (!project) return null;

  const columns: { label: string; status: TaskStatus; bg: string }[] = [
    { label: 'To Do', status: 'TODO', bg: 'bg-hf-bg-secondary/40 border-t-2 border-hf-text-tertiary/60' },
    { label: 'In Progress', status: 'IN_PROGRESS', bg: 'bg-hf-bg-secondary/40 border-t-2 border-hf-accent-start/60' },
    { label: 'In Review', status: 'IN_REVIEW', bg: 'bg-hf-bg-secondary/40 border-t-2 border-hf-warning/60' },
    { label: 'Done', status: 'DONE', bg: 'bg-hf-bg-secondary/40 border-t-2 border-hf-success/60' },
  ];

  return (
    <div className="flex flex-col gap-6 select-none h-full">
      
      {/* Header row */}
      <div className="flex justify-between items-center border-b border-hf-border/30 pb-4">
        <div className="flex flex-col gap-0.5">
          <h3 className="text-sm font-bold text-hf-text-primary flex items-center gap-2">
            <ClipboardList className="h-4.5 w-4.5 text-hf-accent-start" />
            Workspace Kanban Board
          </h3>
          <p className="text-[10px] text-hf-text-secondary leading-relaxed font-semibold">
            Track implementation progress. Drag and drop task cards to update columns.
          </p>
        </div>

        {isOwnerOrContributor && (
          <div className="flex items-center gap-3">
            {tasks.length === 0 && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setImportModalOpen(true)}
                leftIcon={<FileUp className="h-4 w-4" />}
                className="text-xs font-bold py-1.5 px-3"
              >
                Import AI Plan
              </Button>
            )}
            <Button
              size="sm"
              onClick={() => setAddModalOpen(true)}
              leftIcon={<Plus className="h-4 w-4" />}
              className="text-xs font-bold py-1.5 px-3"
            >
              New Task
            </Button>
          </div>
        )}
      </div>

      {/* Kanban Board Container */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6 h-full items-start overflow-x-auto min-h-[500px] pb-6">
        {columns.map((col) => {
          const colTasks = tasks.filter((t) => t.status === col.status);
          return (
            <div
              key={col.status}
              onDragOver={handleDragOver}
              onDrop={(e) => handleDrop(e, col.status)}
              className={`flex flex-col gap-4 p-3.5 rounded-2xl border border-hf-border/30 min-h-[450px] ${col.bg}`}
            >
              {/* Header column title */}
              <div className="flex justify-between items-center">
                <span className="text-xs font-extrabold text-hf-text-primary uppercase tracking-wider">
                  {col.label}
                </span>
                <Badge variant="default" size="sm" className="font-extrabold text-[9px] px-2 bg-hf-bg-tertiary/80 text-hf-text-secondary">
                  {colTasks.length}
                </Badge>
              </div>

              {/* Task cards list */}
              <div className="flex flex-col gap-3 h-full overflow-y-auto">
                {colTasks.length === 0 ? (
                  <div className="flex flex-col items-center justify-center py-12 border border-dashed border-hf-border/20 rounded-xl bg-hf-bg-tertiary/10 text-[10px] text-hf-text-tertiary font-bold">
                    Drop tasks here
                  </div>
                ) : (
                  colTasks.map((task) => (
                    <div
                      key={task.id}
                      draggable={isOwnerOrContributor}
                      onDragStart={(e) => handleDragStart(e, task.id)}
                      className={`p-3 bg-hf-bg-secondary border border-hf-border/30 rounded-xl shadow-sm flex flex-col gap-3 relative transition-all duration-150 ${
                        isOwnerOrContributor ? 'cursor-grab active:cursor-grabbing hover:border-hf-accent-start/30' : ''
                      }`}
                    >
                      {/* Task title */}
                      <div className="flex flex-col gap-0.5">
                        <span className="text-xs font-bold text-hf-text-primary leading-snug">
                          {task.title}
                        </span>
                        {task.phase && (
                          <span className="text-[8px] text-hf-text-tertiary font-extrabold uppercase tracking-widest">
                            {task.phase}
                          </span>
                        )}
                      </div>

                      {/* Description */}
                      {task.description && (
                        <p className="text-[10px] text-hf-text-secondary leading-relaxed font-semibold line-clamp-2">
                          {task.description}
                        </p>
                      )}

                      {/* Bottom metrics & Assignee */}
                      <div className="flex items-center justify-between pt-2 border-t border-hf-border/20 mt-auto">
                        <div className="flex items-center gap-2">
                          {task.is_mvp && (
                            <Badge variant="success" size="sm" className="font-extrabold text-[7px] uppercase tracking-wider px-1 px-1.5 bg-hf-success/15 border border-hf-success/30 text-hf-success">
                              MVP
                            </Badge>
                          )}
                          {task.estimated_hours && (
                            <span className="text-[8px] font-bold text-hf-text-tertiary flex items-center gap-0.5">
                              <Clock className="h-2.5 w-2.5" />
                              {task.estimated_hours}h
                            </span>
                          )}
                        </div>

                        {/* Assignee Avatar */}
                        <div className="flex items-center gap-1 bg-hf-bg-tertiary/60 border border-hf-border/30 rounded-full px-2 py-0.5 max-w-[90px] truncate">
                          <User className="h-2.5 w-2.5 text-hf-text-tertiary" />
                          <span className="text-[8px] font-extrabold text-hf-text-secondary truncate">
                            {task.assignee_display_name || 'Unassigned'}
                          </span>
                        </div>
                      </div>

                    </div>
                  ))
                )}
              </div>

            </div>
          );
        })}
      </div>

      {/* Create Task Modal */}
      <Modal
        isOpen={addModalOpen}
        onClose={() => {
          resetForm();
          setAddModalOpen(false);
        }}
        title="Create Workspace Task"
        size="sm"
      >
        <form onSubmit={handleCreate} className="flex flex-col gap-4 text-xs select-none">
          
          <Input
            label="Task Name"
            placeholder="e.g. Build authentication router"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />

          <div className="flex flex-col gap-1 w-full">
            <label className="font-semibold text-hf-text-secondary uppercase tracking-wider text-[10px]">
              Task Description
            </label>
            <textarea
              placeholder="Detail the acceptance criteria or developer requirements..."
              rows={3}
              value={desc}
              onChange={(e) => setDesc(e.target.value)}
              className="w-full bg-hf-bg-tertiary/40 border border-hf-border text-xs text-hf-text-primary rounded-xl py-2 px-3 transition-all duration-200 outline-none focus:border-hf-accent-start/50 resize-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="flex flex-col gap-1.5">
              <label className="font-semibold text-hf-text-secondary uppercase tracking-wider text-[10px]">Assignee</label>
              <select
                value={assigneeId || ''}
                onChange={(e) => setAssigneeId(e.target.value ? Number(e.target.value) : undefined)}
                className="bg-hf-bg-tertiary/40 border border-hf-border text-xs text-hf-text-primary rounded-xl py-2.5 px-3 outline-none"
              >
                <option value="">Unassigned</option>
                {members
                  .filter((m) => m.status === 'active')
                  .map((m) => (
                    <option key={m.user_id} value={m.user_id}>
                      {m.email}
                    </option>
                  ))}
              </select>
            </div>

            <Input
              label="Estimated Hours"
              placeholder="e.g. 4"
              type="number"
              value={estHours || ''}
              onChange={(e) => setEstHours(e.target.value ? Number(e.target.value) : undefined)}
            />
          </div>

          <div className="grid grid-cols-2 gap-4 items-center mt-2 bg-hf-bg-tertiary/20 p-3.5 rounded-xl border border-hf-border/30">
            <div className="flex items-center gap-2">
              <input
                type="checkbox"
                id="isMvp"
                checked={isMvp}
                onChange={(e) => setIsMvp(e.target.checked)}
                className="h-4 w-4 cursor-pointer accent-hf-accent-start"
              />
              <label htmlFor="isMvp" className="font-bold text-hf-text-primary cursor-pointer">
                Is MVP Task
              </label>
            </div>

            <Input
              label="Phase"
              placeholder="e.g. Frontend, DB, API"
              value={phase}
              onChange={(e) => setPhase(e.target.value)}
            />
          </div>

          <div className="flex gap-3 justify-end mt-4 pt-4 border-t border-hf-border/30">
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                resetForm();
                setAddModalOpen(false);
              }}
            >
              Cancel
            </Button>
            <Button type="submit" isLoading={createTaskMutation.isPending}>
              Create Task
            </Button>
          </div>

        </form>
      </Modal>

      {/* Import AI Plan Modal */}
      <Modal
        isOpen={importModalOpen}
        onClose={() => {
          setPastedPlan('');
          setImportModalOpen(false);
        }}
        title="Import AI Planner Output"
        size="sm"
      >
        <form onSubmit={handleImportPlan} className="flex flex-col gap-4 text-xs select-none">
          <p className="text-hf-text-secondary leading-relaxed font-semibold">
            Paste the PlannerOutput JSON payload generated by the AI Planner Agent. The board will parse tasks and automatically assign them to matching roster skills.
          </p>
          
          <div className="flex flex-col gap-1 w-full">
            <textarea
              placeholder='{ "tasks": [ { "id": "t1", "title": "Setup db schemas", "estimated_hours": 3, "is_mvp": true, "phase": "DB", "depends_on": [] } ], "assignments": [ { "task_id": "t1", "assignee": "React" } ] }'
              rows={8}
              value={pastedPlan}
              onChange={(e) => setPastedPlan(e.target.value)}
              className="w-full bg-hf-bg-tertiary/40 border border-hf-border text-xs font-mono text-hf-text-primary rounded-xl p-3.5 transition-all duration-200 outline-none focus:border-hf-accent-start/50 resize-none"
            />
          </div>

          <div className="flex gap-3 justify-end mt-4 pt-4 border-t border-hf-border/30">
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setPastedPlan('');
                setImportModalOpen(false);
              }}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={!pastedPlan.trim() || importPlanMutation.isPending}
              leftIcon={<Sparkles className="h-4 w-4" />}
            >
              Import Plan
            </Button>
          </div>
        </form>
      </Modal>

    </div>
  );
};
