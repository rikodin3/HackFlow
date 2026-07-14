import React, { useEffect, useState } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import {
  Sparkles, ShieldAlert, Kanban, Lightbulb, FileText, GitBranch,
  Activity, Layers, ArrowLeft, Plus, Calendar, ArrowRight
} from 'lucide-react';
import { teamsApi } from '@/api/teams';
import { projectsApi } from '@/api/projects';
import { githubApi } from '@/api/github';
import { useProjectStore } from '@/stores/projectStore';
import { useAuthStore } from '@/stores/authStore';
import { useWebSocket } from '@/hooks/useWebSocket';
import { Button } from '@/components/ui/Button';
import { Skeleton } from '@/components/ui/Skeleton';
import { Card } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';

// Workspace subcomponents
import { WorkspaceOverview } from './components/WorkspaceOverview';
import { IdeasBoard } from './components/IdeasBoard';
import { TaskBoard } from './components/TaskBoard';
import { TeamNotes } from './components/TeamNotes';
import { GitHubPanel } from './components/GitHubPanel';
import { ActivityFeed } from './components/ActivityFeed';
import { PresenceIndicator } from './components/PresenceIndicator';
import type { TeamOut } from '@/types/team';
import type { ProjectOut } from '@/types/project';
import type { ApiError } from '@/api/client';

type TabType = 'overview' | 'ideas' | 'tasks' | 'notes' | 'github' | 'activity';

export const WorkspacePage: React.FC = () => {
  const { teamId } = useParams<{ teamId: string }>();
  const tId = Number(teamId);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user } = useAuthStore();

  const [searchParams, setSearchParams] = useSearchParams();
  const selectedProjectIdStr = searchParams.get('projectId');
  const selectedProjectId = selectedProjectIdStr ? Number(selectedProjectIdStr) : null;

  const [activeTab, setActiveTab] = useState<TabType>('overview');
  const [isCreatingNew, setIsCreatingNew] = useState(false);

  const {
    project,
    setProject,
    setTasks,
    setIdeas,
    setNotes,
    setSyncStatus,
    reset,
  } = useProjectStore();

  // 1. Fetch team information
  const { data: team, isLoading: isTeamLoading } = useQuery<TeamOut, ApiError>({
    queryKey: ['team-details', tId],
    queryFn: () => teamsApi.getTeam(tId),
    enabled: !isNaN(tId),
  });

  const isOwner = team?.owner_user_id === user?.id;
  const isContributor = team?.members.some(
    (m) => m.user_id === user?.id && (m.role === 'owner' || m.role === 'contributor') && m.status === 'active'
  ) || false;

  // Query all project workspaces for this team
  const { data: teamProjects, isLoading: isProjectsListLoading } = useQuery<ProjectOut[], ApiError>({
    queryKey: ['team-projects', tId],
    queryFn: () => projectsApi.listTeamProjects(tId),
    enabled: !!team?.id,
  });

  // Query selected project workspace details
  const { data: projectData, isLoading: isProjectLoading } = useQuery<ProjectOut, ApiError>({
    queryKey: ['project-details', selectedProjectId],
    queryFn: () => projectsApi.getProject(selectedProjectId!),
    enabled: !!selectedProjectId,
    retry: false,
  });

  // Sync store project details when query updates
  useEffect(() => {
    if (projectData) {
      setProject(projectData);
      
      // Fetch dependent project boards data
      projectsApi.listTasks(projectData.id).then(setTasks);
      projectsApi.listIdeas(projectData.id).then(setIdeas);
      projectsApi.getNotes(projectData.id).then(setNotes);
      githubApi.getRepoSyncStatus(projectData.id).then(setSyncStatus);
    }
    return () => {
      reset();
    };
  }, [projectData, setProject, setTasks, setIdeas, setNotes, setSyncStatus, reset]);

  // Connect WebSocket real-time updates
  const { isConnected } = useWebSocket(project ? project.id : null);

  // Mutation to initialize Project Workspace
  const createProjectMutation = useMutation<ProjectOut, ApiError, any>({
    mutationFn: (payload: any) => projectsApi.createProject(tId, payload),
    onSuccess: (newProject) => {
      toast.success('Project workspace initialized successfully.');
      queryClient.invalidateQueries({ queryKey: ['team-projects', tId] });
      setSearchParams({ projectId: String(newProject.id) });
      setIsCreatingNew(false);
    },
    onError: (err: ApiError) => toast.error(err.message || 'Failed to initialize project workspace.'),
  });

  const [initTitle, setInitTitle] = useState('');
  const [initDesc, setInitDesc] = useState('');
  const [hackUrl, setHackUrl] = useState('');
  const [hackName, setHackName] = useState('');
  const [deadline, setDeadline] = useState('');

  const handleInitializeWorkspace = (e: React.FormEvent) => {
    e.preventDefault();
    if (!initTitle.trim() || !hackUrl.trim()) {
      toast.error('Project title and official Devpost URL are required');
      return;
    }
    createProjectMutation.mutate({
      title: initTitle,
      description: initDesc || null,
      hackathon_url: hackUrl,
      hackathon_name: hackName || null,
      submission_deadline: deadline || null,
    });
  };

  if (isTeamLoading || isProjectsListLoading || (isProjectLoading && selectedProjectId)) {
    return (
      <div className="flex flex-col gap-6 py-6">
        <Skeleton className="h-10 w-48 rounded" />
        <Skeleton className="h-64 w-full rounded-2xl" />
      </div>
    );
  }

  if (!team) {
    return (
      <div className="flex flex-col items-center justify-center py-20 gap-4">
        <ShieldAlert className="h-12 w-12 text-hf-error animate-bounce" />
        <span className="text-sm font-bold text-hf-text-secondary">Workspace Roster Not Found</span>
        <Button onClick={() => navigate('/teams')}>Back to Teams</Button>
      </div>
    );
  }

  // Check if active user is on team roster
  const isOnRoster = team.members.some((m) => m.user_id === user?.id && m.status === 'active');
  if (!isOnRoster) {
    return (
      <div className="flex flex-col items-center justify-center py-20 gap-4 text-center max-w-sm mx-auto">
        <ShieldAlert className="h-12 w-12 text-hf-error" />
        <span className="text-base font-extrabold text-hf-text-primary">Access Denied</span>
        <p className="text-xs text-hf-text-secondary leading-relaxed font-semibold">
          You are not an active member of this team roster. Ask the owner to approve your join request or invite you.
        </p>
        <Button onClick={() => navigate('/teams')} className="mt-2">Back to Teams</Button>
      </div>
    );
  }

  // 1. Selector view if no project selected and we have workspaces
  if (!selectedProjectId && !isCreatingNew && teamProjects && teamProjects.length > 0) {
    return (
      <div className="flex flex-col gap-10 py-6 select-none max-w-5xl mx-auto">
        <div className="flex justify-between items-center pb-2">
          <div className="flex items-center gap-3">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => navigate('/teams')}
              leftIcon={<ArrowLeft className="h-4 w-4" />}
              className="px-2.5 py-1.5"
            >
              Back to Teams
            </Button>
            <div className="flex flex-col gap-1">
              <h2 className="text-2xl font-semibold tracking-tight text-hf-text-primary">
                Workspaces
              </h2>
              <p className="text-sm text-hf-text-secondary">
                Team · <span className="font-medium text-hf-text-primary">{team.name}</span>
              </p>
            </div>
          </div>
          {isContributor && (
            <Button
              onClick={() => {
                setInitTitle('');
                setInitDesc('');
                setHackUrl('');
                setHackName('');
                setDeadline('');
                setIsCreatingNew(true);
              }}
              leftIcon={<Plus className="h-4 w-4" />}
              size="sm"
            >
              New Workspace
            </Button>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {teamProjects.map((p) => (
            <Card
              key={p.id}
              padding="md"
              className="border-hf-border cursor-pointer flex flex-col gap-6 justify-between hover:border-hf-text-tertiary/50"
              onClick={() => setSearchParams({ projectId: String(p.id) })}
            >
              <div className="flex flex-col gap-1.5">
                <div className="flex justify-between items-start">
                  <h3 className="text-base font-semibold text-hf-text-primary transition-colors">
                    {p.title}
                  </h3>
                  <span className={`text-[10px] font-semibold px-2.5 py-1 rounded-full shrink-0 ${
                    p.status === 'BUILDING' ? 'bg-[#eaf4ed] text-[#356548]' :
                    p.status === 'PLANNING' ? 'bg-[#eef2f5] text-[#526777]' :
                    p.status === 'IDEATING' ? 'bg-[#eeeeeb] text-[#555552]' :
                    p.status === 'SUBMITTED' ? 'bg-[#f8f0df] text-[#7a602d]' :
                    'bg-hf-bg-tertiary text-hf-text-secondary'
                  }`}>
                    {p.status}
                  </span>
                </div>
                {p.description && (
                  <p className="text-xs text-hf-text-secondary line-clamp-2 leading-relaxed">
                    {p.description}
                  </p>
                )}
              </div>

              <div className="flex flex-col gap-2 border-t border-hf-border pt-4 text-[11px] text-hf-text-tertiary">
                {p.hackathon_name && (
                  <div className="flex items-center gap-1.5">
                    <span className="font-semibold text-hf-text-secondary">Hackathon:</span>
                    <span>{p.hackathon_name}</span>
                  </div>
                )}
                <div className="flex justify-between items-center mt-1">
                  <div className="flex items-center gap-1">
                    <Calendar className="h-3 w-3" />
                    <span>Created {new Date(p.created_at).toLocaleDateString()}</span>
                  </div>
                  <span className="text-hf-text-primary font-medium flex items-center gap-0.5 hover:underline underline-offset-4">
                    Enter Workspace <ArrowRight className="h-3 w-3" />
                  </span>
                </div>
              </div>
            </Card>
          ))}

          {isContributor && (
            <div
              onClick={() => {
                setInitTitle('');
                setInitDesc('');
                setHackUrl('');
                setHackName('');
                setDeadline('');
                setIsCreatingNew(true);
              }}
              className="bg-hf-bg-tertiary/65 hover:bg-hf-bg-tertiary rounded-xl p-7 flex flex-col items-center justify-center gap-3 cursor-pointer transition-colors min-h-[180px]"
            >
              <div className="h-9 w-9 rounded-full bg-white flex items-center justify-center text-hf-text-primary border border-hf-border">
                <Plus className="h-5 w-5" />
              </div>
              <span className="text-sm font-medium text-hf-text-secondary">Initialize New Workspace</span>
            </div>
          )}
        </div>
      </div>
    );
  }

  // Display "Initialize Workspace" page if no project is active
  const hasWorkspace = !!project;
  if (!hasWorkspace) {
    const showCancel = teamProjects && teamProjects.length > 0;
    return (
      <div className="flex flex-col gap-6 py-4 select-none max-w-xl mx-auto">
        <div className="flex items-center gap-3">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              if (showCancel) {
                setIsCreatingNew(false);
              } else {
                navigate('/teams');
              }
            }}
            leftIcon={<ArrowLeft className="h-4 w-4" />}
            className="px-2.5 py-1.5"
          >
            {showCancel ? 'Cancel' : 'Back'}
          </Button>
          <h2 className="text-xl font-extrabold text-hf-text-primary">Initialize Project Workspace</h2>
        </div>

        <Card padding="md" className="border border-hf-border/30 mt-2">
          <form onSubmit={handleInitializeWorkspace} className="flex flex-col gap-4 text-xs">
            <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
              Workspace Settings
            </span>
            <p className="text-[11px] text-hf-text-secondary leading-relaxed font-medium">
              Create a workspace to collaborate in real-time. This sets up the whiteboard notes, ideas board, and Kanban lists.
            </p>

            <Input
              label="Project Workspace Title"
              placeholder="e.g. HealthTracker App"
              value={initTitle}
              onChange={(e: any) => setInitTitle(e.target.value)}
              required
            />

            <div className="flex flex-col gap-1 w-full">
              <label className="font-semibold text-hf-text-secondary uppercase tracking-wider text-[10px]">
                Initial Description
              </label>
              <textarea
                placeholder="A short overview of what your team plans to build..."
                rows={3}
                value={initDesc}
                onChange={(e: any) => setInitDesc(e.target.value)}
                className="w-full bg-hf-bg-tertiary/40 border border-hf-border text-xs text-hf-text-primary rounded-xl py-2.5 px-3 outline-none resize-none transition-all duration-200 focus:border-hf-accent-start/50"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Hackathon Name (Optional)"
                placeholder="e.g. Global Hack 2026"
                value={hackName}
                onChange={(e: any) => setHackName(e.target.value)}
              />

              <Input
                label="Official Devpost URL"
                placeholder="https://example.devpost.com"
                value={hackUrl}
                onChange={(e: any) => setHackUrl(e.target.value)}
                required
              />
            </div>

            <Input
              label="Submission Deadline (Optional)"
              type="datetime-local"
              value={deadline}
              onChange={(e: any) => setDeadline(e.target.value)}
            />

            <Button
              type="submit"
              disabled={!isContributor || createProjectMutation.isPending}
              isLoading={createProjectMutation.isPending}
              leftIcon={<Sparkles className="h-4 w-4" />}
              className="w-full text-xs font-bold py-2.5 mt-2"
            >
              Initialize Workspace
            </Button>
          </form>
        </Card>
      </div>
    );
  }

  const tabs: { key: TabType; label: string; icon: React.ReactNode }[] = [
    { key: 'overview', label: 'Overview', icon: <Layers className="h-4 w-4" /> },
    { key: 'ideas', label: 'Ideas Board', icon: <Lightbulb className="h-4 w-4" /> },
    { key: 'tasks', label: 'Task Board', icon: <Kanban className="h-4 w-4" /> },
    { key: 'notes', label: 'Collaborative Notes', icon: <FileText className="h-4 w-4" /> },
    { key: 'github', label: 'GitHub Linker', icon: <GitBranch className="h-4 w-4" /> },
    { key: 'activity', label: 'Activity Timeline', icon: <Activity className="h-4 w-4" /> },
  ];

  return (
      <div className="flex flex-col gap-8 py-6 select-none h-full">
      
      {/* Top Banner Row */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-5 pb-2">
        <div className="flex items-center gap-3">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setSearchParams({})}
            leftIcon={<ArrowLeft className="h-4 w-4" />}
            className="px-2.5 py-1.5"
          >
            Switch Workspace
          </Button>
          <div className="flex flex-col gap-0.5">
            <h2 className="text-2xl font-semibold tracking-tight text-hf-text-primary flex items-center gap-2">
              {project.title}
              <span className={`h-2.5 w-2.5 rounded-full shrink-0 ${isConnected ? 'bg-hf-success animate-pulse' : 'bg-hf-error'}`} title={isConnected ? 'Real-time connected' : 'Sync offline'} />
            </h2>
            <p className="text-xs text-hf-text-secondary leading-normal">
              Team: <span className="font-bold">{team.name}</span>
            </p>
          </div>
        </div>

        {/* Presence of online users indicator */}
        <PresenceIndicator members={team.members} />
      </div>

      {/* Tab Switcher Grid */}
      <div className="flex gap-1.5 bg-white border border-hf-border rounded-xl p-1.5 overflow-x-auto self-start">
        {tabs.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`px-3.5 py-2 text-xs font-medium rounded-lg flex items-center gap-2 transition-all duration-150 shrink-0 ${
              activeTab === tab.key
                ? 'bg-hf-bg-tertiary text-hf-text-primary font-semibold'
                : 'text-hf-text-secondary hover:text-hf-text-primary hover:bg-hf-bg-tertiary/70'
            }`}
          >
            {tab.icon}
            {tab.label}
          </button>
        ))}
      </div>

      {/* Workspace Active Tab View Panel */}
      <div className="flex-1 min-h-[500px]">
        {activeTab === 'overview' && (
          <WorkspaceOverview isOwner={isOwner} />
        )}
        {activeTab === 'ideas' && (
          <IdeasBoard isOwnerOrContributor={isContributor} />
        )}
        {activeTab === 'tasks' && (
          <TaskBoard isOwnerOrContributor={isContributor} members={team.members} />
        )}
        {activeTab === 'notes' && (
          <TeamNotes isOwnerOrContributor={isContributor} />
        )}
        {activeTab === 'github' && (
          <GitHubPanel isOwner={isOwner} />
        )}
        {activeTab === 'activity' && (
          <ActivityFeed />
        )}
      </div>

    </div>
  );
};
