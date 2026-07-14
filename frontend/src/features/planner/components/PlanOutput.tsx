import React from 'react';
import { usePlannerStore } from '@/stores/plannerStore';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import {
  AlertOctagon, CheckCircle2, Clock, ShieldAlert,
  UserCheck, AlertTriangle, Loader2
} from 'lucide-react';
import { cn } from '@/lib/cn';
import { projectsApi } from '@/api/projects';
import { toast } from 'sonner';

export const PlanOutput: React.FC = () => {
  const {
    planOutput,
    activeProject,
    allocationOutput,
    setAllocationOutput,
  } = usePlannerStore();

  const [isAllocating, setIsAllocating] = React.useState(false);

  if (!planOutput) {
    return (
      <Card glass className="flex flex-col items-center justify-center p-12 text-center min-h-[450px] select-none">
        <div className="h-14 w-14 rounded-full bg-hf-bg-tertiary border border-hf-border flex items-center justify-center text-hf-text-tertiary mb-4 animate-pulse">
          <Clock className="h-7 w-7" />
        </div>
        <h4 className="text-base font-bold text-hf-text-primary tracking-tight">
          No Scope Plan Compiled
        </h4>
        <p className="text-xs text-hf-text-secondary leading-relaxed max-w-xs mt-2">
          Configure your hackathon constraints and project parameters in the wizard form to run scope analysis.
        </p>
      </Card>
    );
  }

  // Destructure BlueprintResponse fields from backend v2
  const {
    feasibility_score,
    feasibility_verdict,
    verdict_explanation,
    time_analysis,
    rule_violations = [],
    judging_alignment = [],
    scope_recommendations = {},
    tasks = [],
    risks = [],
    warnings = [],
  } = planOutput;

  const utilizationPercentage = Math.min(100, Math.round(time_analysis?.utilization_percent || 0));

  // Trigger task allocation (Module C)
  const handleAllocateTasks = async () => {
    if (!activeProject) return;
    setIsAllocating(true);
    const toastId = toast.loading('Calculating optimal task assignments and syncing Kanban board...');

    try {
      const res = await projectsApi.allocateTasks(activeProject.id);
      setAllocationOutput(res);
      toast.success('Optimized tasks allocated and synchronized to your Kanban board!', { id: toastId });
    } catch (err: any) {
      toast.error(err.message || 'Failed to allocate tasks.', { id: toastId });
    } finally {
      setIsAllocating(false);
    }
  };

  return (
    <div className="flex flex-col gap-6 select-none animate-in fade-in duration-200">
      
      {/* 1. Feasibility Summary Card */}
      <Card glass padding="md" className={cn(
        'border-l-4',
        feasibility_verdict === 'FEASIBLE' || feasibility_verdict === 'COMFORTABLE'
          ? 'border-l-hf-success'
          : 'border-l-hf-error'
      )}>
        <div className="flex flex-col gap-4">
          <div className="flex justify-between items-start gap-4">
            <div className="flex flex-col">
              <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
                Feasibility Verdict (Score: {Math.round(feasibility_score * 100)}%)
              </span>
              <h4 className="text-base font-bold text-hf-text-primary mt-0.5 leading-none">
                Scope Verdict: {feasibility_verdict}
              </h4>
            </div>

            <Badge
              variant={
                feasibility_verdict === 'FEASIBLE' || feasibility_verdict === 'COMFORTABLE'
                  ? 'success'
                  : 'error'
              }
              size="sm"
              className="font-bold uppercase tracking-wider shrink-0"
            >
              {feasibility_verdict}
            </Badge>
          </div>

          {/* Time analysis comparison */}
          {time_analysis && (
            <div className="flex flex-col gap-2">
              <div className="flex justify-between items-center text-xs font-semibold text-hf-text-secondary">
                <span>Timeline Capacity Utilization</span>
                <span className="font-bold text-hf-text-primary">
                  {time_analysis.total_estimated_hours}h / {time_analysis.total_available_hours}h available ({Math.round(time_analysis.utilization_percent)}%)
                </span>
              </div>
              <div className="w-full bg-hf-bg-tertiary h-2.5 rounded-full overflow-hidden">
                <div
                  className={cn(
                    'h-full rounded-full transition-all duration-500',
                    feasibility_verdict === 'FEASIBLE' || feasibility_verdict === 'COMFORTABLE'
                      ? 'bg-gradient-to-r from-hf-success to-hf-success/80'
                      : 'bg-gradient-to-r from-hf-error to-hf-warning'
                  )}
                  style={{ width: `${utilizationPercentage}%` }}
                />
              </div>
              <span className="text-[10px] text-hf-text-tertiary">
                Buffer hours remaining: {time_analysis.buffer_hours} hours.
              </span>
            </div>
          )}

          {/* Explanation */}
          <div className="flex items-start gap-2 text-xs leading-relaxed font-semibold text-hf-text-secondary bg-hf-bg-tertiary/20 p-3.5 border border-hf-border rounded-xl">
            <CheckCircle2 className="h-4 w-4 text-hf-success shrink-0 mt-0.5" />
            <p>{verdict_explanation}</p>
          </div>

          {/* Rule Violations */}
          {rule_violations.length > 0 && (
            <div className="flex flex-col gap-1.5 p-3.5 rounded-xl bg-hf-error/5 border border-hf-error/15 text-xs text-hf-error font-medium animate-in fade-in duration-200">
              <div className="flex items-center gap-1.5 font-bold mb-1">
                <AlertOctagon className="h-4 w-4" />
                <span>Rule Violations ({rule_violations.length})</span>
              </div>
              <ul className="list-disc pl-4 flex flex-col gap-1.5">
                {rule_violations.map((v: any, i: number) => (
                  <li key={i}>
                    <strong>{v.rule}</strong>: {v.violation} <br />
                    <span className="text-[10px] opacity-80 font-bold">Fix suggestion: {v.suggested_fix}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Warnings */}
          {warnings.length > 0 && (
            <div className="flex flex-col gap-1.5 p-3 bg-hf-warning/5 border border-hf-warning/15 text-xs text-hf-warning font-medium rounded-xl">
              <div className="flex items-center gap-1.5 font-bold">
                <AlertTriangle className="h-4 w-4" />
                <span>Blueprint Warnings</span>
              </div>
              <ul className="list-disc pl-4 flex flex-col gap-0.5">
                {warnings.map((w: string, i: number) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </Card>

      {/* 2. Workforce Allocation panel */}
      <Card glass padding="md" className="flex flex-col gap-4">
        <div className="flex justify-between items-start gap-4">
          <div className="flex flex-col gap-1">
            <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
              Module C: Allocations
            </span>
            <h4 className="text-base font-bold text-hf-text-primary flex items-center gap-2">
              <UserCheck className="h-4.5 w-4.5 text-hf-accent-end" />
              Workforce Allocation & Workloads
            </h4>
          </div>

          {!allocationOutput && (
            <Button
              onClick={handleAllocateTasks}
              disabled={isAllocating}
              size="sm"
              className="font-bold text-xs shrink-0"
            >
              {isAllocating ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin mr-1.5" />
                  Allocating...
                </>
              ) : (
                'Run Workforce Allocator'
              )}
            </Button>
          )}
        </div>

        {allocationOutput ? (
          <div className="flex flex-col gap-4 animate-in fade-in duration-200">
            {/* Workloads list */}
            {allocationOutput.member_workload && allocationOutput.member_workload.length > 0 && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                {allocationOutput.member_workload.map((mw: any, i: number) => (
                  <div key={i} className="p-3.5 rounded-xl border border-hf-border/40 bg-hf-bg-tertiary/10 flex flex-col gap-2">
                    <div className="flex justify-between items-center">
                      <span className="text-xs font-bold text-hf-text-primary">{mw.member_name}</span>
                      <Badge variant={mw.is_overloaded ? 'error' : 'success'} size="sm" className="font-extrabold uppercase text-[8px]">
                        {mw.is_overloaded ? 'Overloaded' : 'Healthy Load'}
                      </Badge>
                    </div>
                    <div className="flex flex-col gap-1 text-[10px] text-hf-text-secondary">
                      <div className="flex justify-between font-semibold">
                        <span>Assigned hours</span>
                        <span>{mw.total_assigned_hours}h / {mw.available_hours}h max ({Math.round(mw.utilization_percent)}%)</span>
                      </div>
                      <div className="w-full bg-hf-bg-tertiary h-1.5 rounded-full overflow-hidden">
                        <div
                          className={cn(
                            'h-full rounded-full transition-all duration-300',
                            mw.is_overloaded ? 'bg-hf-error' : 'bg-hf-success'
                          )}
                          style={{ width: `${Math.min(100, mw.utilization_percent)}%` }}
                        />
                      </div>
                    </div>
                    {mw.unmatched_skills_needed && mw.unmatched_skills_needed.length > 0 && (
                      <div className="text-[9px] font-bold text-hf-warning/80 mt-1">
                        Unmatched skills needed: {mw.unmatched_skills_needed.join(', ')}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}

            {/* Bottlenecks warnings */}
            {allocationOutput.bottlenecks && allocationOutput.bottlenecks.length > 0 && (
              <div className="flex flex-col gap-2 p-3.5 rounded-xl bg-hf-warning/5 border border-hf-warning/15 text-xs text-hf-warning">
                <span className="font-bold flex items-center gap-1.5">
                  <AlertTriangle className="h-4 w-4 shrink-0" />
                  Workload Bottlenecks Detected
                </span>
                <ul className="list-disc pl-4 flex flex-col gap-1 leading-relaxed">
                  {allocationOutput.bottlenecks.map((b: any, i: number) => (
                    <li key={i}>
                      {b.description} <br />
                      <span className="text-[10px] font-bold opacity-85">Recommendation: {b.suggestion}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Unassignable Tasks alert */}
            {allocationOutput.unassignable_tasks && allocationOutput.unassignable_tasks.length > 0 && (
              <div className="flex flex-col gap-2 p-3.5 rounded-xl bg-hf-error/5 border border-hf-error/15 text-xs text-hf-error">
                <span className="font-bold flex items-center gap-1.5">
                  <AlertOctagon className="h-4 w-4 shrink-0" />
                  Unassignable Tasks (Skill Deficits)
                </span>
                <ul className="list-disc pl-4 flex flex-col gap-1 leading-relaxed">
                  {allocationOutput.unassignable_tasks.map((u: any, i: number) => (
                    <li key={i}>
                      <strong>Task {u.task_id}</strong>: {u.reason} <br />
                      <span className="text-[10px] font-bold opacity-85">Recommendation: {u.suggestion}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Re-run button */}
            <div className="flex justify-between items-center text-xs font-semibold text-hf-text-tertiary">
              <span className="text-[10px]">Work Breakdown and Kanban synchronized.</span>
              <button
                onClick={handleAllocateTasks}
                disabled={isAllocating}
                className="text-[10px] font-bold text-hf-accent-end hover:underline"
              >
                Re-run allocations
              </button>
            </div>
          </div>
        ) : (
          <p className="text-xs text-hf-text-secondary leading-normal">
            Click the allocator button to distribute blueprint tasks to team members based on their skill sets and commit hours.
          </p>
        )}
      </Card>

      {/* 3. Scope Recommendations */}
      {scope_recommendations && (
        <Card glass padding="md" className="flex flex-col gap-4">
          <div className="flex flex-col gap-1">
            <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
              Module B: Scope Recommendations
            </span>
            <h4 className="text-base font-bold text-hf-text-primary">
              Feature Categorization & MVP Definition
            </h4>
          </div>

          <div className="text-xs leading-relaxed font-semibold text-hf-text-secondary bg-hf-bg-tertiary/20 p-3.5 border border-hf-border rounded-xl">
            <span className="font-bold text-hf-accent-end">MVP definition:</span> {scope_recommendations.mvp_definition}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-3.5 rounded-xl border border-hf-success/20 bg-hf-success/5 flex flex-col gap-2">
              <span className="text-[10px] font-bold text-hf-success uppercase tracking-wider">Must Keep (MVP)</span>
              <ul className="list-disc pl-4 text-[10px] text-hf-text-secondary leading-relaxed font-medium">
                {scope_recommendations.must_keep?.map((f: string, i: number) => <li key={i}>{f}</li>)}
              </ul>
            </div>
            
            <div className="p-3.5 rounded-xl border border-hf-warning/20 bg-hf-warning/5 flex flex-col gap-2">
              <span className="text-[10px] font-bold text-hf-warning uppercase tracking-wider">Nice To Have</span>
              <ul className="list-disc pl-4 text-[10px] text-hf-text-secondary leading-relaxed font-medium">
                {scope_recommendations.nice_to_have?.map((f: string, i: number) => <li key={i}>{f}</li>)}
              </ul>
            </div>

            <div className="p-3.5 rounded-xl border border-hf-error/20 bg-hf-error/5 flex flex-col gap-2">
              <span className="text-[10px] font-bold text-hf-error uppercase tracking-wider">Must Cut</span>
              <ul className="list-disc pl-4 text-[10px] text-hf-text-secondary leading-relaxed font-medium">
                {scope_recommendations.must_cut?.map((f: string, i: number) => <li key={i}>{f}</li>)}
              </ul>
            </div>
          </div>
        </Card>
      )}

      {/* 4. Sprint Task Board */}
      <Card glass padding="md" className="flex flex-col gap-4">
        <div className="flex flex-col gap-1">
          <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
            Dependency-Ordered tasks
          </span>
          <h4 className="text-base font-bold text-hf-text-primary">
            Sprint Task Board Plan
          </h4>
        </div>

        <div className="overflow-x-auto border border-hf-border/40 rounded-xl">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-hf-bg-tertiary/40 border-b border-hf-border/40 text-hf-text-tertiary font-bold select-none">
                <th className="p-3">ID</th>
                <th className="p-3">Task Details</th>
                <th className="p-3">Phase</th>
                <th className="p-3">Assigned To</th>
                <th className="p-3">Hours</th>
                <th className="p-3">Required Skills</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((task: any) => {
                const assignment = allocationOutput?.assignments?.find((a: any) => a.task_id === task.id);
                return (
                  <tr key={task.id} className="border-b border-hf-border/30 hover:bg-hf-bg-tertiary/10 transition-colors duration-150 text-hf-text-secondary">
                    <td className="p-3 font-bold text-hf-text-primary">{task.id}</td>
                    <td className="p-3">
                      <div className="flex flex-col gap-0.5">
                        <span className="font-semibold text-hf-text-primary leading-normal">{task.title}</span>
                        <span className="text-[10px] text-hf-text-tertiary leading-normal">{task.description}</span>
                        {task.deliverable && (
                          <span className="text-[9px] text-hf-accent-end leading-none mt-1">Deliverable: {task.deliverable}</span>
                        )}
                      </div>
                    </td>
                    <td className="p-3">
                      <Badge variant="info" size="sm" className="font-bold text-[9px]">
                        {task.phase}
                      </Badge>
                    </td>
                    <td className="p-3 font-bold text-hf-text-primary">
                      {assignment ? (
                        <div className="flex flex-col gap-0.5">
                          <span>{assignment.assigned_to}</span>
                          <span className="text-[8px] text-hf-text-tertiary font-normal max-w-xs leading-none">{assignment.rationale}</span>
                        </div>
                      ) : (
                        <span className="text-hf-text-tertiary italic">Unassigned</span>
                      )}
                    </td>
                    <td className="p-3 font-bold">{task.estimated_hours}h</td>
                    <td className="p-3 font-medium">
                      <div className="flex flex-wrap gap-1">
                        {task.required_skills?.map((sk: string, idx: number) => (
                          <span key={idx} className="text-[8px] px-1 py-0.5 rounded bg-hf-bg-tertiary border border-hf-border text-hf-text-secondary">
                            {sk}
                          </span>
                        ))}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      {/* 5. Judging Alignment */}
      {judging_alignment && judging_alignment.length > 0 && (
        <Card glass padding="md" className="flex flex-col gap-4">
          <div className="flex flex-col gap-1">
            <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
              Module B: Judging Alignment
            </span>
            <h4 className="text-base font-bold text-hf-text-primary">
              Judging Criteria & Alignment Scores
            </h4>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {judging_alignment.map((ja: any, i: number) => (
              <div key={i} className="p-4 rounded-xl border border-hf-border/40 bg-hf-bg-tertiary/10 flex flex-col gap-2.5">
                <div className="flex justify-between items-center">
                  <span className="text-xs font-bold text-hf-text-primary">{ja.criterion}</span>
                  <div className="flex gap-2">
                    {ja.weight_percent && (
                      <Badge variant="info" size="sm" className="font-extrabold text-[8px]">
                        Weight: {ja.weight_percent}%
                      </Badge>
                    )}
                    <Badge
                      variant={
                        ja.project_coverage === 'STRONG'
                          ? 'success'
                          : ja.project_coverage === 'MODERATE'
                          ? 'info'
                          : 'warning'
                      }
                      size="sm"
                      className="font-extrabold uppercase text-[8px]"
                    >
                      {ja.project_coverage}
                    </Badge>
                  </div>
                </div>
                <p className="text-[10px] text-hf-text-secondary leading-normal font-semibold">
                  Recommendation: {ja.recommendation}
                </p>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* 6. Risks matrix */}
      {risks.length > 0 && (
        <Card glass padding="md" className="flex flex-col gap-4">
          <div className="flex flex-col gap-1">
            <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
              Risk analysis
            </span>
            <h4 className="text-base font-bold text-hf-text-primary flex items-center gap-2">
              <ShieldAlert className="h-4.5 w-4.5 text-hf-text-tertiary" />
              AI Risk Mitigation Matrix
            </h4>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {risks.map((risk: any, i: number) => (
              <div
                key={i}
                className="p-4 rounded-xl border border-hf-border/40 bg-hf-bg-tertiary/10 flex flex-col gap-3 justify-between hover:border-hf-border-glow/30 transition-all duration-200"
              >
                <div className="flex flex-col gap-1.5">
                  <div className="flex justify-between items-center gap-2 flex-wrap">
                    <span className="text-xs font-bold text-hf-text-primary">
                      {risk.risk}
                    </span>
                    <div className="flex gap-1.5 shrink-0">
                      <Badge variant={risk.likelihood === 'HIGH' ? 'error' : 'warning'} size="sm" className="text-[8px] font-extrabold px-1.5 py-0">
                        L: {risk.likelihood}
                      </Badge>
                      <Badge variant={risk.impact === 'HIGH' ? 'error' : 'warning'} size="sm" className="text-[8px] font-extrabold px-1.5 py-0">
                        I: {risk.impact}
                      </Badge>
                    </div>
                  </div>
                  <p className="text-[10px] text-hf-text-secondary leading-normal font-medium">
                    {risk.description}
                  </p>
                </div>

                <div className="text-[10px] leading-relaxed font-semibold text-hf-text-secondary bg-hf-bg-tertiary/50 p-2.5 border border-hf-border rounded-lg mt-1">
                  <span className="font-bold text-hf-accent-end">Mitigation: </span>
                  {risk.mitigation}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

    </div>
  );
};
