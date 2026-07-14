import { create } from 'zustand';
import type { HackathonRulesInput, IdeaInput, TeamInput } from '@/types/planner';
import type { ProjectOut } from '@/types/project';

interface PlannerState {
  currentStep: number;  // 0=hackathon, 1=idea, 2=team

  hackathonRules: HackathonRulesInput;
  idea: IdeaInput;
  team: TeamInput;
  planOutput: any | null;  // Stores backend BlueprintResponse
  
  // V2 Integration States
  activeProject: ProjectOut | null;
  extractedContext: any | null;
  allocationOutput: any | null;
  chatSessionId: string;

  // Actions
  setStep: (step: number) => void;
  updateHackathon: (data: Partial<HackathonRulesInput>) => void;
  updateIdea: (data: Partial<IdeaInput>) => void;
  updateTeam: (data: Partial<TeamInput>) => void;
  setPlanOutput: (output: any | null) => void;
  
  setActiveProject: (project: ProjectOut | null) => void;
  setExtractedContext: (context: any | null) => void;
  setAllocationOutput: (allocation: any | null) => void;
  setChatSessionId: (id: string) => void;
  resetForm: () => void;
}

const initialHackathonRules: HackathonRulesInput = {
  name: '',
  url: '',
  brief: '',
  time_limit_hours: 36,
  team_size_limit: 4,
  allowed_tools: [],
  prohibited_tools: [],
  constraints: [],
  judging_criteria: [],
};

const initialIdea: IdeaInput = {
  name: '',
  one_liner: '',
  problem_statement: '',
  target_users: [],
  core_features: [],
  non_goals: [],
  success_criteria: [],
  constraints: [],
  assumptions: [],
  differentiators: [],
};

const initialTeam: TeamInput = {
  team_name: '',
  members: [],
};

const generateSessionId = () => {
  try {
    return crypto.randomUUID();
  } catch {
    return Math.random().toString(36).substring(2) + Date.now().toString(36);
  }
};

export const usePlannerStore = create<PlannerState>((set) => ({
  currentStep: 0,
  hackathonRules: initialHackathonRules,
  idea: initialIdea,
  team: initialTeam,
  planOutput: null,
  
  activeProject: null,
  extractedContext: null,
  allocationOutput: null,
  chatSessionId: generateSessionId(),

  setStep: (step) => set({ currentStep: step }),

  updateHackathon: (data) =>
    set((state) => ({
      hackathonRules: { ...state.hackathonRules, ...data },
    })),

  updateIdea: (data) =>
    set((state) => ({
      idea: { ...state.idea, ...data },
    })),

  updateTeam: (data) =>
    set((state) => ({
      team: { ...state.team, ...data },
    })),

  setPlanOutput: (output) => set({ planOutput: output }),
  
  setActiveProject: (activeProject) => set({ activeProject }),
  setExtractedContext: (extractedContext) => set({ extractedContext }),
  setAllocationOutput: (allocationOutput) => set({ allocationOutput }),
  setChatSessionId: (chatSessionId) => set({ chatSessionId }),

  resetForm: () =>
    set({
      currentStep: 0,
      hackathonRules: initialHackathonRules,
      idea: initialIdea,
      team: initialTeam,
      planOutput: null,
      extractedContext: null,
      allocationOutput: null,
      chatSessionId: generateSessionId(),
    }),
}));
