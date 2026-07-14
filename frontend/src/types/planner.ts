export interface HackathonRulesInput {
  name: string;
  url: string;
  brief?: string;
  time_limit_hours: number;
  team_size_limit: number;
  allowed_tools: string[];
  prohibited_tools: string[];
  constraints: string[];
  judging_criteria: string[];
}

export interface IdeaInput {
  name: string;
  one_liner: string;
  problem_statement: string;
  target_users: string[];
  core_features: string[];
  non_goals: string[];
  success_criteria: string[];
  constraints: string[];
  assumptions: string[];
  differentiators: string[];
}

export interface TeamMemberInput {
  name: string;
  role: string;
  skills: string[];
  availability_hours: number;
  notes?: string;
}

export interface TeamInput {
  team_name: string;
  members: TeamMemberInput[];
}

export interface PlannerFormData {
  hackathon: HackathonRulesInput;
  idea: IdeaInput;
  team: TeamInput;
}

export interface ScopeCheck {
  is_feasible: boolean;
  time_required_hours: number;
  time_available_hours: number;
  rule_violations: string[];
  report: string;
  mvp_focus: boolean;
  recommendation: string;
  warnings: string[];
}

export interface PlanTask {
  id: string;
  name: string;
  description: string;
  estimated_hours: number;
  owner_role: string;
  is_mvp: boolean;
  phase: string;
}

export interface PlanDependency {
  task_id: string;
  depends_on_task_id: string;
  reason: string;
}

export interface PlanAssignment {
  task_id: string;
  task_name: string;
  member_name: string;
  member_role: string;
  estimated_hours: number;
  rationale: string;
}

export interface TimelineItem {
  time_offset_hours: number;
  title: string;
  details: string;
  task_ids: string[];
  member_names: string[];
}

export interface RiskItem {
  name: string;
  description: string;
  likelihood: string;
  impact: string;
  mitigation: string;
  owner: string;
}

export interface PlannerOutput {
  scope_check: ScopeCheck;
  tasks: PlanTask[];
  dependencies: PlanDependency[];
  assignments: PlanAssignment[];
  timeline: TimelineItem[];
  schedule: Array<{
    member_name: string;
    tasks_timeline: string[];
    time_window: string;
    notes: string[];
  }>;
  risks: RiskItem[];
  warnings: string[];
}
