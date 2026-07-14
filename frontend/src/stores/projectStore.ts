import { create } from 'zustand';
import type {
  ProjectOut,
  TaskOut,
  IdeaOut,
  NotesOut,
  ActivityOut,
  GitHubSyncStatusOut,
  VoteValue,
} from '@/types/project';

interface ProjectState {
  project: ProjectOut | null;
  activeUsers: number[];
  tasks: TaskOut[];
  ideas: IdeaOut[];
  notes: NotesOut | null;
  activities: ActivityOut[];
  syncStatus: GitHubSyncStatusOut | null;
  isLoading: boolean;
  error: string | null;

  setProject: (project: ProjectOut | null) => void;
  setActiveUsers: (users: number[]) => void;
  setTasks: (tasks: TaskOut[]) => void;
  setIdeas: (ideas: IdeaOut[]) => void;
  setNotes: (notes: NotesOut | null) => void;
  setActivities: (activities: ActivityOut[]) => void;
  setSyncStatus: (status: GitHubSyncStatusOut | null) => void;
  
  // Real-time mutations (WebSocket handlers)
  addTask: (task: TaskOut) => void;
  updateTask: (task: TaskOut) => void;
  deleteTask: (taskId: number) => void;
  
  addIdea: (idea: IdeaOut) => void;
  updateIdea: (idea: IdeaOut) => void;
  deleteIdea: (ideaId: number) => void;
  updateIdeaVote: (ideaId: number, userId: number, vote: VoteValue, score: number) => void;
  
  updateNotes: (content: string, version: number, editedByDisplayName: string | null) => void;
  addActivity: (activity: ActivityOut) => void;
  
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  reset: () => void;
}

export const useProjectStore = create<ProjectState>((set) => ({
  project: null,
  activeUsers: [],
  tasks: [],
  ideas: [],
  notes: null,
  activities: [],
  syncStatus: null,
  isLoading: false,
  error: null,

  setProject: (project) => set({ project }),
  setActiveUsers: (activeUsers) => set({ activeUsers }),
  setTasks: (tasks) => set({ tasks }),
  setIdeas: (ideas) => set({ ideas }),
  setNotes: (notes) => set({ notes }),
  setActivities: (activities) => set({ activities }),
  setSyncStatus: (syncStatus) => set({ syncStatus }),

  addTask: (task) =>
    set((state) => ({
      tasks: [...state.tasks, task].sort((a, b) => a.sort_order - b.sort_order),
    })),

  updateTask: (updatedTask) =>
    set((state) => ({
      tasks: state.tasks
        .map((t) => (t.id === updatedTask.id ? updatedTask : t))
        .sort((a, b) => a.sort_order - b.sort_order),
    })),

  deleteTask: (taskId) =>
    set((state) => ({
      tasks: state.tasks.filter((t) => t.id !== taskId),
    })),

  addIdea: (idea) =>
    set((state) => ({
      ideas: [idea, ...state.ideas],
    })),

  updateIdea: (updatedIdea) =>
    set((state) => ({
      ideas: state.ideas.map((i) => (i.id === updatedIdea.id ? updatedIdea : i)),
    })),

  deleteIdea: (ideaId) =>
    set((state) => ({
      ideas: state.ideas.filter((i) => i.id !== ideaId),
    })),

  updateIdeaVote: (ideaId, userId, vote, score) =>
    set((state) => ({
      ideas: state.ideas.map((idea) => {
        if (idea.id !== ideaId) return idea;
        
        const votes = { ...idea.votes };
        const userIdStr = String(userId);
        if (vote === 'none') {
          delete votes[userIdStr];
        } else {
          votes[userIdStr] = vote === 'up';
        }
        
        return {
          ...idea,
          votes,
          vote_score: score,
        };
      }),
    })),

  updateNotes: (content, version, editedByDisplayName) =>
    set((state) => ({
      notes: state.notes
        ? {
            ...state.notes,
            content,
            version,
            edited_by_display_name: editedByDisplayName,
            created_at: new Date().toISOString(),
          }
        : null,
    })),

  addActivity: (activity) =>
    set((state) => ({
      activities: [activity, ...state.activities].slice(0, 100), // Keep latest 100 in feed
    })),

  setLoading: (isLoading) => set({ isLoading }),
  setError: (error) => set({ error }),
  
  reset: () =>
    set({
      project: null,
      activeUsers: [],
      tasks: [],
      ideas: [],
      notes: null,
      activities: [],
      syncStatus: null,
      isLoading: false,
      error: null,
    }),
}));
