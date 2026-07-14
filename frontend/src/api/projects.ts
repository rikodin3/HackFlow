import { api } from './client';
import type {
  ProjectOut,
  ProjectCreate,
  ProjectUpdate,
  ProjectStatus,
  IdeaOut,
  IdeaCreate,
  VoteValue,
  IdeaStatus,
  TaskOut,
  TaskCreate,
  TaskUpdate,
  TaskStatus,
  TaskReorderItem,
  NotesOut,
  NotesVersionSummary,
  ActivityPage,
} from '@/types/project';

export const projectsApi = {
  createProject: (teamId: number, data: ProjectCreate) =>
    api.post<ProjectOut>(`/teams/${teamId}/projects`, data),
    
  listTeamProjects: (teamId: number) =>
    api.get<ProjectOut[]>(`/teams/${teamId}/projects`),
    
  getProject: (projectId: number) =>
    api.get<ProjectOut>(`/projects/${projectId}`),
    
  updateProject: (projectId: number, data: ProjectUpdate) =>
    api.patch<ProjectOut>(`/projects/${projectId}`, data),
    
  transitionProjectStatus: (projectId: number, newStatus: ProjectStatus) =>
    api.patch<ProjectOut>(`/projects/${projectId}/status`, { new_status: newStatus }),
    
  deleteProject: (projectId: number) =>
    api.delete<void>(`/projects/${projectId}`),
    
  listIdeas: (projectId: number) =>
    api.get<IdeaOut[]>(`/projects/${projectId}/ideas`),
    
  createIdea: (projectId: number, data: IdeaCreate) =>
    api.post<IdeaOut>(`/projects/${projectId}/ideas`, data),
    
  voteOnIdea: (projectId: number, ideaId: number, vote: VoteValue) =>
    api.post<IdeaOut>(`/projects/${projectId}/ideas/${ideaId}/vote`, { vote }),
    
  updateIdeaStatus: (projectId: number, ideaId: number, status: IdeaStatus) =>
    api.patch<IdeaOut>(`/projects/${projectId}/ideas/${ideaId}/status`, { status }),
    
  deleteIdea: (projectId: number, ideaId: number) =>
    api.delete<void>(`/projects/${projectId}/ideas/${ideaId}`),
    
  listTasks: (projectId: number) =>
    api.get<TaskOut[]>(`/projects/${projectId}/tasks`),
    
  createTask: (projectId: number, data: TaskCreate) =>
    api.post<TaskOut>(`/projects/${projectId}/tasks`, data),
    
  updateTask: (projectId: number, taskId: number, data: TaskUpdate) =>
    api.patch<TaskOut>(`/projects/${projectId}/tasks/${taskId}`, data),
    
  moveTask: (projectId: number, taskId: number, newStatus: TaskStatus) =>
    api.patch<TaskOut>(`/projects/${projectId}/tasks/${taskId}/move`, { new_status: newStatus }),
    
  deleteTask: (projectId: number, taskId: number) =>
    api.delete<void>(`/projects/${projectId}/tasks/${taskId}`),
    
  reorderTasks: (projectId: number, taskOrders: TaskReorderItem[]) =>
    api.patch<void>(`/projects/${projectId}/tasks/reorder`, { task_orders: taskOrders }),
    
  importPlanTasks: (projectId: number, tasks: any[], assignments: any[]) =>
    api.post<void>(`/projects/${projectId}/tasks/import-plan`, { tasks, assignments }),
    
  getNotes: (projectId: number) =>
    api.get<NotesOut>(`/projects/${projectId}/notes`),
    
  getNotesHistory: (projectId: number) =>
    api.get<NotesVersionSummary[]>(`/projects/${projectId}/notes/history`),
    
  updateNotes: (projectId: number, content: string, expectedVersion: number) =>
    api.patch<NotesOut>(`/projects/${projectId}/notes`, {
      content,
      expected_version: expectedVersion,
    }),
    
  getActivityFeed: (projectId: number, limit = 50, before?: number) => {
    let url = `/projects/${projectId}/activities?limit=${limit}`;
    if (before) url += `&before=${before}`;
    return api.get<ActivityPage>(url);
  },

  // --- V2 AI Planner, Scraper, Allocator, and Copilot Chat endpoints ---
  extractContext: (projectId: number, url: string, forceRescrape = false) =>
    api.post<any>(`/api/v2/projects/${projectId}/context`, { hackathon_url: url, force_rescrape: forceRescrape }),

  getContext: (projectId: number) =>
    api.get<any>(`/api/v2/projects/${projectId}/context`),

  generateBlueprint: (projectId: number, projectIdea: any) =>
    api.post<any>(`/api/v2/projects/${projectId}/blueprint`, { project_idea: projectIdea }),

  getBlueprint: (projectId: number) =>
    api.get<any>(`/api/v2/projects/${projectId}/blueprint`),

  allocateTasks: (projectId: number, teamProfileOverride?: any) =>
    api.post<any>(`/api/v2/projects/${projectId}/allocate`, { team_profile: teamProfileOverride }),

  sendCopilotMessage: (projectId: number, sessionId: string, message: string) =>
    api.post<any>(`/api/v2/projects/${projectId}/chat`, { session_id: sessionId, user_message: message }),

  guidedIdea: (projectId: number, message: string, history: any[] = []) =>
    api.post<any>(`/api/v2/projects/${projectId}/ideas/guided`, { message, history }),

  sendIdeaMessage: (projectId: number, ideaId: number, sessionId: string | null, message: string) =>
    api.post<any>(`/api/v2/projects/${projectId}/ideas/${ideaId}/chat`, { session_id: sessionId, message }),

  getIdeaChatHistory: (projectId: number, ideaId: number) =>
    api.get<any>(`/api/v2/projects/${projectId}/ideas/${ideaId}/chat/history`),

  proposeIdeaChange: (projectId: number, ideaId: number, message: string) =>
    api.post<any>(`/api/v2/projects/${projectId}/ideas/${ideaId}/changes`, { message }),

  applyIdeaChange: (projectId: number, ideaId: number, proposal: Record<string, unknown>) =>
    api.post<IdeaOut>(`/api/v2/projects/${projectId}/ideas/${ideaId}/changes/apply`, { proposal }),
};
