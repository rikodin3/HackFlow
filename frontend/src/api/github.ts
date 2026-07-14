import { api } from './client';
import type {
  GitHubSyncStatusOut,
  GitHubUserStatusOut,
} from '@/types/project';

export const githubApi = {
  connectGithub: (state: string) =>
    api.get<{ url: string }>(`/auth/oauth/github/connect-repos?state=${encodeURIComponent(state)}`),
    
  getGithubConnectionStatus: () =>
    api.get<GitHubUserStatusOut>('/github/status'),
    
  disconnectGithub: () =>
    api.delete<void>('/github/disconnect'),
    
  createProjectRepo: (
    projectId: number,
    name: string,
    isPrivate = true,
    autoInit = true,
    gitignoreTemplate?: string,
    description?: string
  ) =>
    api.post<GitHubSyncStatusOut>(`/projects/${projectId}/github/create-repo`, {
      name,
      private: isPrivate,
      auto_init: autoInit,
      gitignore_template: gitignoreTemplate || null,
      description: description || null,
    }),
    
  linkProjectRepo: (projectId: number, repoFullName: string, repoId: number, defaultBranch = 'main') =>
    api.post<GitHubSyncStatusOut>(`/projects/${projectId}/github/link-repo`, {
      repo_full_name: repoFullName,
      repo_id: repoId,
      default_branch: defaultBranch,
    }),
    
  unlinkProjectRepo: (projectId: number) =>
    api.delete<GitHubSyncStatusOut>(`/projects/${projectId}/github/unlink`),
    
  getRepoSyncStatus: (projectId: number) =>
    api.get<GitHubSyncStatusOut>(`/projects/${projectId}/github/sync-status`),
    
  refreshRepoCache: (projectId: number) =>
    api.post<GitHubSyncStatusOut>(`/projects/${projectId}/github/refresh`),
};
