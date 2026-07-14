import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import {
  GitBranch, RefreshCw, Unlink, Link2, Plus, AlertCircle,
  GitCommit, GitPullRequest, Loader2, ExternalLink
} from 'lucide-react';
import { useProjectStore } from '@/stores/projectStore';
import { githubApi } from '@/api/github';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import type { GitHubSyncStatusOut, GitHubUserStatusOut } from '@/types/project';
import type { ApiError } from '@/api/client';

interface GitHubPanelProps {
  isOwner: boolean;
}

export const GitHubPanel: React.FC<GitHubPanelProps> = ({ isOwner }) => {
  const queryClient = useQueryClient();
  const { project, syncStatus, setSyncStatus } = useProjectStore();

  const [activeTab, setActiveTab] = useState<'commits' | 'prs' | 'issues'>('commits');
  
  // Repo setup forms
  const [repoActionType, setRepoActionType] = useState<'link' | 'create' | null>(null);
  const [newRepoName, setNewRepoName] = useState('');
  const [newRepoDesc, setNewRepoDesc] = useState('');
  const [isPrivate, setIsPrivate] = useState(true);
  
  const [linkFullName, setLinkFullName] = useState('');
  const [linkRepoId, setLinkRepoId] = useState<number | undefined>(undefined);

  // 1. Fetch current user GitHub token status
  const { data: userGithub, isLoading: isTokenLoading } = useQuery<GitHubUserStatusOut, ApiError>({
    queryKey: ['github-user-status'],
    queryFn: () => githubApi.getGithubConnectionStatus(),
  });

  // 2. Fetch repo sync status for project
  const { data: currentSync, isLoading: isSyncLoading } = useQuery<GitHubSyncStatusOut, ApiError>({
    queryKey: ['project-github-sync', project?.id],
    queryFn: () => githubApi.getRepoSyncStatus(project!.id),
    enabled: !!project?.id,
  });

  // Sync store syncStatus when query data updates
  React.useEffect(() => {
    if (currentSync) {
      setSyncStatus(currentSync);
    }
  }, [currentSync, setSyncStatus]);

  // Connect GitHub profile redirect
  const connectMutation = useMutation<any, ApiError, string>({
    mutationFn: (state) => githubApi.connectGithub(state),
    onSuccess: (data) => {
      if (data.url) {
        window.location.href = data.url;
      }
    },
    onError: (err) => toast.error(err.message || 'Failed to initiate GitHub OAuth redirection.'),
  });

  const disconnectMutation = useMutation<void, ApiError, void>({
    mutationFn: () => githubApi.disconnectGithub(),
    onSuccess: () => {
      toast.success('GitHub disconnected.');
      queryClient.invalidateQueries({ queryKey: ['github-user-status'] });
    },
    onError: (err) => toast.error(err.message || 'Failed to disconnect account.'),
  });

  // Repo operations mutations
  const createRepoMutation = useMutation<GitHubSyncStatusOut, ApiError, void>({
    mutationFn: () =>
      githubApi.createProjectRepo(
        project!.id,
        newRepoName,
        isPrivate,
        true,
        'Python',
        newRepoDesc
      ),
    onSuccess: (statusData) => {
      toast.success('GitHub repository created and linked successfully.');
      setSyncStatus(statusData);
      setRepoActionType(null);
      queryClient.invalidateQueries({ queryKey: ['project-github-sync', project!.id] });
      queryClient.invalidateQueries({ queryKey: ['project-details', project!.id] });
    },
    onError: (err) => toast.error(err.message || 'Failed to create repository.'),
  });

  const linkRepoMutation = useMutation<GitHubSyncStatusOut, ApiError, void>({
    mutationFn: () =>
      githubApi.linkProjectRepo(project!.id, linkFullName, linkRepoId || 0, 'main'),
    onSuccess: (statusData) => {
      toast.success('Existing GitHub repository linked successfully.');
      setSyncStatus(statusData);
      setRepoActionType(null);
      queryClient.invalidateQueries({ queryKey: ['project-github-sync', project!.id] });
      queryClient.invalidateQueries({ queryKey: ['project-details', project!.id] });
    },
    onError: (err) => toast.error(err.message || 'Failed to link repository.'),
  });

  const unlinkMutation = useMutation<GitHubSyncStatusOut, ApiError, void>({
    mutationFn: () => githubApi.unlinkProjectRepo(project!.id),
    onSuccess: (statusData) => {
      toast.success('GitHub repository unlinked.');
      setSyncStatus(statusData);
      queryClient.invalidateQueries({ queryKey: ['project-github-sync', project!.id] });
      queryClient.invalidateQueries({ queryKey: ['project-details', project!.id] });
    },
    onError: (err) => toast.error(err.message || 'Failed to unlink repository.'),
  });

  const refreshMutation = useMutation<GitHubSyncStatusOut, ApiError, void>({
    mutationFn: () => githubApi.refreshRepoCache(project!.id),
    onSuccess: (statusData) => {
      toast.success('GitHub feed synchronized.');
      setSyncStatus(statusData);
      queryClient.invalidateQueries({ queryKey: ['project-github-sync', project!.id] });
      queryClient.invalidateQueries({ queryKey: ['project-tasks', project!.id] });
    },
    onError: (err) => toast.error(err.message || 'Sync refresh failed.'),
  });

  const handleConnect = () => {
    const randomState = Math.random().toString(36).substring(7);
    connectMutation.mutate(randomState);
  };

  if (isTokenLoading || isSyncLoading || !project) {
    return (
      <div className="flex flex-col items-center justify-center py-16 gap-3">
        <Loader2 className="h-7 w-7 text-hf-accent-start animate-spin" />
        <span className="text-xs text-hf-text-secondary font-bold">Querying Git Sync pipeline...</span>
      </div>
    );
  }

  // Check if repo is linked
  const isLinked = syncStatus && syncStatus.sync_status === 'ACTIVE_SYNC';

  return (
    <div className="flex flex-col gap-6 select-none">
      
      {/* Upper header */}
      <div className="flex justify-between items-center border-b border-hf-border/30 pb-4">
        <div className="flex flex-col gap-0.5">
          <h3 className="text-sm font-bold text-hf-text-primary flex items-center gap-2">
            <GitBranch className="h-4.5 w-4.5 text-hf-text-primary" />
            GitHub Workspace Linker
          </h3>
          <p className="text-[10px] text-hf-text-secondary leading-relaxed font-semibold">
            Bind repository actions, pull requests, and commit pushes directly to task moves.
          </p>
        </div>

        {userGithub?.connected ? (
          <div className="flex items-center gap-2.5">
            <span className="text-[10px] text-hf-text-tertiary font-bold">
              Connected: @{userGithub.github_username}
            </span>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => disconnectMutation.mutate()}
              className="text-[10px] font-bold py-1 px-2.5"
            >
              Disconnect
            </Button>
          </div>
        ) : (
          <Button
            size="sm"
            onClick={handleConnect}
            isLoading={connectMutation.isPending}
            leftIcon={<GitBranch className="h-4 w-4" />}
            className="text-xs font-bold py-1.5 px-3"
          >
            Connect GitHub
          </Button>
        )}
      </div>

      {/* Main panels */}
      {!userGithub?.connected ? (
        <Card padding="md" className="flex flex-col items-center justify-center py-12 gap-3 text-center border border-hf-border/30">
          <AlertCircle className="h-9 w-9 text-hf-text-tertiary" />
          <span className="text-xs font-bold text-hf-text-primary">GitHub Profile Connection Required</span>
          <p className="text-[10px] text-hf-text-secondary max-w-sm leading-relaxed font-semibold">
            Connect your developer profile to enable GitHub API integrations. Hackflow requests elevated scopes to manage repositories and build hook listeners.
          </p>
          <Button size="sm" onClick={handleConnect} className="mt-2">
            Authorize Account
          </Button>
        </Card>
      ) : !isLinked ? (
        // Roster connect flows
        <div className="flex flex-col gap-6">
          {repoActionType === null ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              
              {/* Option 1: Create new repo */}
              <Card padding="md" className="flex flex-col justify-between items-center text-center p-6 border border-hf-border/30 gap-4">
                <Plus className="h-10 w-10 text-hf-accent-start" />
                <div className="flex flex-col gap-1">
                  <h4 className="text-xs font-bold text-hf-text-primary">Create New Repository</h4>
                  <p className="text-[10px] text-hf-text-secondary leading-relaxed font-semibold">
                    Instantly provision a new repository on your GitHub account with automated webhook links.
                  </p>
                </div>
                <Button
                  size="sm"
                  disabled={!isOwner}
                  onClick={() => setRepoActionType('create')}
                  className="w-full text-xs font-bold py-2 mt-2"
                >
                  Create Repo
                </Button>
              </Card>

              {/* Option 2: Link existing repo */}
              <Card padding="md" className="flex flex-col justify-between items-center text-center p-6 border border-hf-border/30 gap-4">
                <Link2 className="h-10 w-10 text-hf-text-tertiary" />
                <div className="flex flex-col gap-1">
                  <h4 className="text-xs font-bold text-hf-text-primary">Link Existing Repository</h4>
                  <p className="text-[10px] text-hf-text-secondary leading-relaxed font-semibold">
                    Connect an already existing repository. Requires owner/admin access to install webhooks.
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!isOwner}
                  onClick={() => setRepoActionType('link')}
                  className="w-full text-xs font-bold py-2 mt-2"
                >
                  Link Existing
                </Button>
              </Card>

            </div>
          ) : repoActionType === 'create' ? (
            <Card padding="md" className="flex flex-col gap-4 border border-hf-border/30 text-xs">
              <h4 className="font-bold text-hf-text-primary">Create Repository on GitHub</h4>
              
              <Input
                label="Repository Name"
                placeholder="e.g. hackflow-scanner"
                value={newRepoName}
                onChange={(e) => setNewRepoName(e.target.value)}
              />

              <Input
                label="Description (Optional)"
                placeholder="e.g. AI-powered scanning application"
                value={newRepoDesc}
                onChange={(e) => setNewRepoDesc(e.target.value)}
              />

              <div className="flex items-center gap-2.5 p-3 rounded-xl border border-hf-border/30 bg-hf-bg-tertiary/20">
                <input
                  type="checkbox"
                  id="isPrivate"
                  checked={isPrivate}
                  onChange={(e) => setIsPrivate(e.target.checked)}
                  className="h-4 w-4 accent-hf-accent-start cursor-pointer"
                />
                <label htmlFor="isPrivate" className="font-bold text-hf-text-primary cursor-pointer">
                  Private Repository
                </label>
              </div>

              <div className="flex justify-end gap-3 mt-2 border-t border-hf-border/20 pt-4">
                <Button variant="secondary" onClick={() => setRepoActionType(null)}>
                  Cancel
                </Button>
                <Button
                  disabled={!newRepoName.trim() || createRepoMutation.isPending}
                  onClick={() => createRepoMutation.mutate()}
                >
                  Create & Link
                </Button>
              </div>
            </Card>
          ) : (
            <Card padding="md" className="flex flex-col gap-4 border border-hf-border/30 text-xs">
              <h4 className="font-bold text-hf-text-primary">Link Existing Repository</h4>
              
              <Input
                label="Repository Path (Owner/Name)"
                placeholder="e.g. octocat/hello-world"
                value={linkFullName}
                onChange={(e) => setLinkFullName(e.target.value)}
              />

              <Input
                label="GitHub Repository ID (Numeric)"
                placeholder="e.g. 1296269"
                type="number"
                value={linkRepoId || ''}
                onChange={(e) => setLinkRepoId(e.target.value ? Number(e.target.value) : undefined)}
              />

              <div className="flex justify-end gap-3 mt-2 border-t border-hf-border/20 pt-4">
                <Button variant="secondary" onClick={() => setRepoActionType(null)}>
                  Cancel
                </Button>
                <Button
                  disabled={!linkFullName.trim() || !linkRepoId || linkRepoMutation.isPending}
                  onClick={() => linkRepoMutation.mutate()}
                >
                  Link Repository
                </Button>
              </div>
            </Card>
          )}

          {!isOwner && (
            <div className="flex items-start gap-2.5 p-3 rounded-lg border border-hf-warning/20 bg-hf-warning/5 text-hf-warning text-[10px] font-semibold">
              <AlertCircle className="h-4.5 w-4.5 shrink-0" />
              <span>Only the team Owner can initialize repository links and authorize hooks.</span>
            </div>
          )}
        </div>
      ) : (
        // Connected Repository panel
        <div className="flex flex-col gap-6">
          
          {/* Metadata Card bar */}
          <Card padding="md" className="flex flex-col sm:flex-row justify-between items-start sm:items-center p-4 border border-hf-border/30 gap-4">
            <div className="flex items-center gap-3">
              <div className="p-2.5 bg-hf-accent-start/5 border border-hf-accent-start/20 rounded-xl text-hf-accent-end shrink-0">
                <GitBranch className="h-5 w-5" />
              </div>
              <div className="flex flex-col gap-0.5 min-w-0">
                <a
                  href={syncStatus?.repo_url || '#'}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs font-extrabold text-hf-text-primary flex items-center gap-1 hover:text-hf-accent-start transition-colors"
                >
                  {syncStatus?.repo_full_name}
                  <ExternalLink className="h-3 w-3 shrink-0" />
                </a>
                <span className="text-[10px] text-hf-text-tertiary font-bold flex items-center gap-1">
                  <GitBranch className="h-3.5 w-3.5" />
                  Default branch: {syncStatus?.default_branch}
                </span>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <Button
                variant="secondary"
                size="sm"
                disabled={refreshMutation.isPending}
                onClick={() => refreshMutation.mutate()}
                leftIcon={<RefreshCw className={`h-4 w-4 ${refreshMutation.isPending ? 'animate-spin' : ''}`} />}
                className="text-[10px] font-bold py-1 px-3 border-hf-border/40"
              >
                Sync
              </Button>
              {isOwner && (
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={unlinkMutation.isPending}
                  onClick={() => unlinkMutation.mutate()}
                  leftIcon={<Unlink className="h-4 w-4" />}
                  className="text-[10px] font-bold py-1 px-3 text-hf-error border-hf-border/40 hover:bg-hf-error/5 hover:border-hf-error/20"
                >
                  Unlink
                </Button>
              )}
            </div>
          </Card>

          {/* Activity Logs inside columns: Commits, PRs, Issues */}
          <div className="flex flex-col gap-4">
            
            {/* Tabs */}
            <div className="flex gap-2 border-b border-hf-border/30 pb-2">
              <button
                type="button"
                onClick={() => setActiveTab('commits')}
                className={`px-3 py-1.5 text-xs font-bold border-b-2 transition-all duration-150 flex items-center gap-1.5 ${
                  activeTab === 'commits'
                    ? 'border-hf-accent-start text-hf-text-primary'
                    : 'border-transparent text-hf-text-tertiary hover:text-hf-text-secondary'
                }`}
              >
                <GitCommit className="h-4 w-4" />
                Commits ({syncStatus?.cached_commits.length || 0})
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('prs')}
                className={`px-3 py-1.5 text-xs font-bold border-b-2 transition-all duration-150 flex items-center gap-1.5 ${
                  activeTab === 'prs'
                    ? 'border-hf-accent-start text-hf-text-primary'
                    : 'border-transparent text-hf-text-tertiary hover:text-hf-text-secondary'
                }`}
              >
                <GitPullRequest className="h-4 w-4" />
                PRs ({syncStatus?.cached_prs.length || 0})
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('issues')}
                className={`px-3 py-1.5 text-xs font-bold border-b-2 transition-all duration-150 flex items-center gap-1.5 ${
                  activeTab === 'issues'
                    ? 'border-hf-accent-start text-hf-text-primary'
                    : 'border-transparent text-hf-text-tertiary hover:text-hf-text-secondary'
                }`}
              >
                <AlertCircle className="h-4 w-4" />
                Issues ({syncStatus?.cached_issues.length || 0})
              </button>
            </div>

            {/* List */}
            <div className="flex flex-col gap-2 max-h-[300px] overflow-y-auto">
              {activeTab === 'commits' ? (
                !syncStatus?.cached_commits || syncStatus.cached_commits.length === 0 ? (
                  <span className="text-hf-text-tertiary text-xs font-semibold py-8 text-center">No push commits logged.</span>
                ) : (
                  syncStatus.cached_commits.map((c, idx) => (
                    <div key={idx} className="p-3 bg-hf-bg-tertiary/20 border border-hf-border/20 rounded-xl flex justify-between items-center gap-3 text-xs">
                      <div className="flex flex-col gap-1 min-w-0">
                        <span className="font-bold text-hf-text-primary truncate">{c.message}</span>
                        <span className="text-[10px] text-hf-text-tertiary font-medium">
                          by {c.author} • {new Date(c.date).toLocaleString()}
                        </span>
                      </div>
                      <a
                        href={c.url}
                        target="_blank"
                        rel="noreferrer"
                        className="font-mono text-[10px] text-hf-accent-end bg-hf-accent-start/5 px-2 py-0.5 border border-hf-accent-start/20 rounded-lg hover:bg-hf-accent-start/15 shrink-0"
                      >
                        {c.sha}
                      </a>
                    </div>
                  ))
                )
              ) : activeTab === 'prs' ? (
                !syncStatus?.cached_prs || syncStatus.cached_prs.length === 0 ? (
                  <span className="text-hf-text-tertiary text-xs font-semibold py-8 text-center">No pull requests found.</span>
                ) : (
                  syncStatus.cached_prs.map((pr, idx) => (
                    <div key={idx} className="p-3 bg-hf-bg-tertiary/20 border border-hf-border/20 rounded-xl flex justify-between items-center gap-3 text-xs">
                      <div className="flex flex-col gap-1 min-w-0">
                        <span className="font-bold text-hf-text-primary truncate">#{pr.number} {pr.title}</span>
                        <span className="text-[10px] text-hf-text-tertiary font-medium">
                          by {pr.author} • State: <span className="capitalize font-bold text-hf-success">{pr.state}</span>
                        </span>
                      </div>
                      <a
                        href={pr.url}
                        target="_blank"
                        rel="noreferrer"
                        className="p-1 rounded text-hf-text-tertiary hover:text-hf-text-primary hover:bg-hf-bg-tertiary/60 shrink-0"
                      >
                        <ExternalLink className="h-4 w-4" />
                      </a>
                    </div>
                  ))
                )
              ) : (
                !syncStatus?.cached_issues || syncStatus.cached_issues.length === 0 ? (
                  <span className="text-hf-text-tertiary text-xs font-semibold py-8 text-center">No open issues found.</span>
                ) : (
                  syncStatus.cached_issues.map((issue, idx) => (
                    <div key={idx} className="p-3 bg-hf-bg-tertiary/20 border border-hf-border/20 rounded-xl flex justify-between items-center gap-3 text-xs">
                      <div className="flex flex-col gap-1 min-w-0">
                        <span className="font-bold text-hf-text-primary truncate">#{issue.number} {issue.title}</span>
                        <span className="text-[10px] text-hf-text-tertiary font-medium">
                          by {issue.author} • State: <span className="capitalize font-bold text-hf-accent-end">{issue.state}</span>
                        </span>
                      </div>
                      <a
                        href={issue.url}
                        target="_blank"
                        rel="noreferrer"
                        className="p-1 rounded text-hf-text-tertiary hover:text-hf-text-primary hover:bg-hf-bg-tertiary/60 shrink-0"
                      >
                        <ExternalLink className="h-4 w-4" />
                      </a>
                    </div>
                  ))
                )
              )}
            </div>

          </div>

        </div>
      )}

    </div>
  );
};
