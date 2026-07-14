import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { PlannerWizard } from './components/PlannerWizard';
import { PlanOutput } from './components/PlanOutput';
import { PlannerChat } from './components/PlannerChat';
import { ClipboardList, Sparkles, LayoutDashboard, Layers, FolderDot } from 'lucide-react';
import { TabBar } from '@/components/ui/TabBar';
import { useProjectStore } from '@/stores/projectStore';
import { usePlannerStore } from '@/stores/plannerStore';
import { teamsApi } from '@/api/teams';
import { projectsApi } from '@/api/projects';
import { projectsApi as projectsApiV2 } from '@/api/projects';

type MobileTab = 'form' | 'plan' | 'chat';
type DesktopLeftTab = 'form' | 'chat';

export const PlannerPage: React.FC = () => {
  const [mobileTab, setMobileTab] = React.useState<MobileTab>('form');
  const [desktopLeftTab, setDesktopLeftTab] = React.useState<DesktopLeftTab>('form');

  const { project: storeProject } = useProjectStore();
  const { activeProject, setActiveProject, setPlanOutput, setExtractedContext, setAllocationOutput } = usePlannerStore();

  const [selectedTeamId, setSelectedTeamId] = React.useState<number | null>(null);

  // Load user's teams
  const { data: teams } = useQuery({
    queryKey: ['my-teams-planner'],
    queryFn: () => teamsApi.listMyTeams(),
  });

  // Load team projects when selected
  const { data: teamProjects, isLoading: isLoadingProjects } = useQuery({
    queryKey: ['team-projects-planner', selectedTeamId],
    queryFn: () => projectsApi.listTeamProjects(selectedTeamId!),
    enabled: !!selectedTeamId,
  });

  // Sync selected project from ProjectStore on load
  React.useEffect(() => {
    if (storeProject && !activeProject) {
      setActiveProject(storeProject);
    }
  }, [storeProject, activeProject, setActiveProject]);

  // Load existing blueprint / context / allocation when active project is resolved
  React.useEffect(() => {
    if (activeProject) {
      // Clear plan outputs first
      setPlanOutput(null);
      setExtractedContext(null);
      setAllocationOutput(null);

      // Load blueprint
      projectsApiV2.getBlueprint(activeProject.id)
        .then((bp) => {
          setPlanOutput(bp);
          // If blueprint has tasks and assignments, store allocation too
          if (bp.tasks && bp.assignments && bp.assignments.length > 0) {
            setAllocationOutput({
              assignments: bp.assignments,
              member_workload: bp.member_workload || [],
              bottlenecks: bp.bottlenecks || [],
              unassignable_tasks: bp.unassignable_tasks || [],
            });
          }
        })
        .catch(() => {
          // No blueprint generated yet
        });

      // Load context
      projectsApiV2.getContext(activeProject.id)
        .then((ctx) => {
          setExtractedContext(ctx);
        })
        .catch(() => {
          // No context extracted yet
        });
    }
  }, [activeProject, setPlanOutput, setExtractedContext, setAllocationOutput]);

  const handleProjectSelect = (proj: any) => {
    setActiveProject(proj);
  };

  return (
    <div className="flex flex-col gap-6 py-2 select-none">
      
      {/* Title Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex flex-col gap-1.5">
          <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
            AI Scope Planner
          </h2>
          <p className="text-xs text-hf-text-secondary leading-normal">
            Validate your hackathon project feasibility, generate task boards, and consult with our scope bot.
          </p>
        </div>

        {/* Selected Project Status / Selector */}
        <div className="flex items-center gap-3 shrink-0">
          {activeProject ? (
            <div className="flex items-center gap-3 bg-hf-bg-tertiary/60 border border-hf-border/50 rounded-xl px-4 py-2.5">
              <FolderDot className="h-4.5 w-4.5 text-hf-accent-end shrink-0" />
              <div className="flex flex-col text-left">
                <span className="text-[9px] font-bold text-hf-text-tertiary uppercase leading-none">
                  Project Workspace
                </span>
                <span className="text-xs font-bold text-hf-text-primary mt-1">
                  {activeProject.title}
                </span>
              </div>
              <Button
                variant="ghost"
                size="sm"
                className="text-[10px] h-7 px-2.5 font-bold hover:bg-hf-bg-tertiary ml-2 shrink-0 border border-hf-border/40"
                onClick={() => setActiveProject(null)}
              >
                Change Workspace
              </Button>
            </div>
          ) : (
            <div className="flex items-center gap-2 flex-wrap bg-hf-bg-tertiary/20 p-2 border border-hf-border/50 rounded-xl">
              <select
                className="text-xs bg-hf-bg-secondary border border-hf-border rounded-lg px-2.5 py-1.5 font-semibold text-hf-text-primary focus:outline-none"
                value={selectedTeamId || ''}
                onChange={(e) => {
                  setSelectedTeamId(e.target.value ? Number(e.target.value) : null);
                  setActiveProject(null);
                }}
              >
                <option value="">Select Team...</option>
                {teams?.map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </select>

              <select
                className="text-xs bg-hf-bg-secondary border border-hf-border rounded-lg px-2.5 py-1.5 font-semibold text-hf-text-primary focus:outline-none"
                disabled={!selectedTeamId || isLoadingProjects}
                onChange={(e) => {
                  const proj = teamProjects?.find((p) => p.id === Number(e.target.value));
                  if (proj) handleProjectSelect(proj);
                }}
                defaultValue=""
              >
                <option value="">Select Project...</option>
                {teamProjects?.map((p) => (
                  <option key={p.id} value={p.id}>{p.title}</option>
                ))}
              </select>
            </div>
          )}
        </div>
      </div>

      {!activeProject ? (
        <Card glass className="flex flex-col items-center justify-center p-12 text-center min-h-[400px]">
          <Layers className="h-10 w-10 text-hf-text-tertiary mb-3 animate-pulse" />
          <h4 className="text-base font-bold text-hf-text-primary tracking-tight">
            No Project Workspace Active
          </h4>
          <p className="text-xs text-hf-text-secondary leading-relaxed max-w-xs mt-2">
            Choose a team and select your project workspace from the dropdown selectors at the top right to start planning.
          </p>
        </Card>
      ) : (
        <>
          {/* MOBILE ONLY TAB BAR */}
          <TabBar
            tabs={[
              { id: 'form', label: 'Form', icon: ClipboardList },
              { id: 'plan', label: 'Plan', icon: LayoutDashboard },
              { id: 'chat', label: 'Chat', icon: Sparkles },
            ]}
            activeTab={mobileTab}
            onTabChange={(id) => setMobileTab(id as MobileTab)}
            className="lg:hidden"
          />

          {/* MOBILE DISPLAY CONTROLLER */}
          <div className="block lg:hidden">
            {mobileTab === 'form' && (
              <Card glass padding="lg" className="shadow-lg">
                <PlannerWizard />
              </Card>
            )}
            {mobileTab === 'plan' && <PlanOutput />}
            {mobileTab === 'chat' && <PlannerChat />}
          </div>

          {/* DESKTOP DISPLAY LAYOUT (Split Screen 5/7) */}
          <div className="hidden lg:grid grid-cols-12 gap-6 items-start animate-in fade-in duration-200">
            
            {/* Left Column: Form / Chat Toggle (5 cols) */}
            <div className="col-span-5 flex flex-col gap-4">
              {/* Sub Tab Switcher */}
              <TabBar
                tabs={[
                  { id: 'form', label: 'Parameters Wizard', icon: ClipboardList },
                  { id: 'chat', label: 'AI Assistant Chat', icon: Sparkles },
                ]}
                activeTab={desktopLeftTab}
                onTabChange={(id) => setDesktopLeftTab(id as DesktopLeftTab)}
              />

              {/* Left panel card */}
              {desktopLeftTab === 'form' ? (
                <Card glass padding="lg" className="shadow-lg min-h-[480px] flex flex-col justify-between">
                  <PlannerWizard />
                </Card>
              ) : (
                <PlannerChat />
              )}
            </div>

            {/* Right Column: Feasibility Plan Output (7 cols) */}
            <div className="col-span-7">
              <PlanOutput />
            </div>

          </div>
        </>
      )}

    </div>
  );
};
