import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { usePlannerStore } from '@/stores/plannerStore';
import { Input } from '@/components/ui/Input';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { X, User, ArrowRight, ArrowLeft, Check, Loader2 } from 'lucide-react';
import { toast } from 'sonner';
import { TagInput } from '@/components/ui/TagInput';
import { projectsApi } from '@/api/projects';
import { teamsApi } from '@/api/teams';

export const PlannerWizard: React.FC = () => {
  const {
    currentStep,
    hackathonRules,
    idea,
    team,
    setStep,
    updateHackathon,
    updateIdea,
    updateTeam,
    setPlanOutput,
    activeProject,
    setExtractedContext,
    setAllocationOutput,
  } = usePlannerStore();

  // Team member creation local variables
  const [memberName, setMemberName] = React.useState('');
  const [memberRole, setMemberRole] = React.useState('Fullstack Developer');
  const [memberSkills, setMemberSkills] = React.useState<string[]>([]);
  const [memberHours, setMemberHours] = React.useState(15);
  const [isExtracting, setIsExtracting] = React.useState(false);
  const [isGenerating, setIsGenerating] = React.useState(false);

  // Fetch team details to pre-populate roster
  const { data: teamDetails } = useQuery({
    queryKey: ['team-details-planner-wizard', activeProject?.team_id],
    queryFn: () => teamsApi.getTeam(activeProject!.team_id),
    enabled: !!activeProject?.team_id,
  });

  // Sync team details to store roster automatically
  React.useEffect(() => {
    if (teamDetails && team.members.length === 0) {
      const membersList = teamDetails.members.map((m: any) => ({
        name: m.display_name || m.user_email || 'Member',
        role: m.membership_role || 'contributor',
        skills: m.skills || [],
        availability_hours: 24, // default fallback
      }));
      updateTeam({
        team_name: teamDetails.name,
        members: membersList,
      });
    }
  }, [teamDetails, team.members.length, updateTeam]);

  const handleNext = () => {
    if (currentStep === 0) {
      if (!hackathonRules.name.trim()) {
        toast.error('Hackathon Name is required.');
        return;
      }
    } else if (currentStep === 1) {
      if (!idea.name.trim()) {
        toast.error('Project Name is required.');
        return;
      }
    }
    setStep(currentStep + 1);
  };

  const handleBack = () => {
    setStep(currentStep - 1);
  };

  // Team roster modifiers
  const handleAddTeamMember = () => {
    if (!memberName.trim()) {
      toast.error('Member name is required.');
      return;
    }
    const newMember = {
      name: memberName.trim(),
      role: memberRole,
      skills: memberSkills,
      availability_hours: Number(memberHours),
    };
    updateTeam({ members: [...team.members, newMember] });

    // Reset input fields
    setMemberName('');
    setMemberSkills([]);
    setMemberHours(15);
  };

  const handleRemoveMember = (idx: number) => {
    const updated = team.members.filter((_, i) => i !== idx);
    updateTeam({ members: updated });
  };

  // Crawl context extraction
  const handleExtractContext = async () => {
    if (!activeProject) {
      toast.error('Please select a project first.');
      return;
    }
    if (!hackathonRules.url.trim()) {
      toast.error('Please provide a hackathon URL.');
      return;
    }

    setIsExtracting(true);
    const toastId = toast.loading('Initiating Crawl4AI rule scraper... This might take up to 30s.');

    try {
      const context = await projectsApi.extractContext(activeProject.id, hackathonRules.url.trim());
      setExtractedContext(context);
      
      // Update rules in store with extracted details
      updateHackathon({
        name: context.hackathon_name || hackathonRules.name || 'Extracted Hackathon',
        time_limit_hours: context.time_limit_hours || hackathonRules.time_limit_hours,
        team_size_limit: context.eligibility?.team_size_max || hackathonRules.team_size_limit,
        allowed_tools: context.technology_constraints?.suggested_technologies || [],
        prohibited_tools: context.technology_constraints?.prohibited_technologies || [],
        judging_criteria: context.judging_criteria?.map((jc: any) => jc.criterion) || [],
      });
      
      toast.success('Successfully extracted hackathon constraints!', { id: toastId });
    } catch (err: any) {
      toast.error(err.message || 'Scrape failed. Please configure rules manually.', { id: toastId });
    } finally {
      setIsExtracting(false);
    }
  };

  // Blueprint generator submission
  const handleSubmit = async () => {
    if (!activeProject) {
      toast.error('Please select a project first.');
      return;
    }

    setIsGenerating(true);
    const toastId = toast.loading('Analyzing feasibility and generating dependency blueprint...');

    try {
      const projectIdeaPayload = {
        name: idea.name,
        one_liner: idea.one_liner,
        problem_statement: idea.problem_statement,
        target_users: idea.target_users,
        core_features: idea.core_features,
        non_goals: idea.non_goals || [],
        tech_stack_preference: hackathonRules.allowed_tools,
      };

      const blueprint = await projectsApi.generateBlueprint(activeProject.id, projectIdeaPayload);
      setPlanOutput(blueprint);
      
      // Clear allocation output since blueprint changed
      setAllocationOutput(null);

      toast.success('AI Project Blueprint generated successfully!', { id: toastId });
    } catch (err: any) {
      toast.error(err.message || 'Failed to generate blueprint.', { id: toastId });
    } finally {
      setIsGenerating(false);
    }
  };

  return (
    <div className="flex flex-col gap-6 select-none">
      
      {/* Step Header */}
      <div className="flex flex-col gap-1.5">
        <div className="flex items-center gap-1.5">
          <span className="text-[10px] font-bold text-hf-accent-end uppercase tracking-wider">
            AI Planner Wizard
          </span>
          <span className="text-[10px] text-hf-text-tertiary font-semibold">&bull;</span>
          <span className="text-[10px] text-hf-text-secondary font-semibold">
            Step {currentStep + 1} of 3
          </span>
        </div>
        <h3 className="text-xl font-bold tracking-tight text-hf-text-primary">
          {currentStep === 0 && 'Hackathon Rules'}
          {currentStep === 1 && 'Project Idea'}
          {currentStep === 2 && 'Team Roster'}
        </h3>
      </div>

      <div className="flex flex-col gap-5">
        {/* Step 1: Hackathon Rules */}
        {currentStep === 0 && (
          <div className="flex flex-col gap-4">
            <div className="flex flex-col gap-1.5">
              <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase">
                Hackathon Rules URL (Optional)
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="e.g. https://devpost.com/hackathons/ai-warfare"
                  value={hackathonRules.url}
                  onChange={(e) => updateHackathon({ url: e.target.value })}
                  className="flex-1 bg-hf-bg-tertiary/40 border border-hf-border text-sm text-hf-text-primary rounded-xl py-2 px-3.5 outline-none focus:border-hf-accent-start/50 transition-all duration-200"
                />
                <Button
                  type="button"
                  onClick={handleExtractContext}
                  disabled={isExtracting || !hackathonRules.url.trim()}
                  variant="secondary"
                  className="shrink-0 text-xs px-4"
                >
                  {isExtracting ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin mr-1.5" />
                      Scraping...
                    </>
                  ) : (
                    'Scrape Rules'
                  )}
                </Button>
              </div>
              <p className="text-[10px] text-hf-text-tertiary">
                Enter rules URL and click scrape to automatically populate parameters via Crawl4AI.
              </p>
            </div>

            <Input
              label="Hackathon Name *"
              placeholder="e.g. HackGlobal 2026"
              value={hackathonRules.name}
              onChange={(e) => updateHackathon({ name: e.target.value })}
            />

            <div className="grid grid-cols-2 gap-4">
              <Input
                label="Duration (Hours)"
                type="number"
                value={hackathonRules.time_limit_hours}
                onChange={(e) => updateHackathon({ time_limit_hours: Number(e.target.value) })}
              />
              <Input
                label="Max Team Size"
                type="number"
                value={hackathonRules.team_size_limit}
                onChange={(e) => updateHackathon({ team_size_limit: Number(e.target.value) })}
              />
            </div>

            {/* Allowed tools tag input */}
            <TagInput
              label="Allowed Tools / Libraries"
              placeholder="e.g. React, Tailwind, FastAPI..."
              tags={hackathonRules.allowed_tools}
              onChange={(tags) => updateHackathon({ allowed_tools: tags })}
            />

            {/* Prohibited tools tag input */}
            <TagInput
              label="Prohibited Tools / APIs"
              placeholder="e.g. ChatGPTOld, PlainHTML..."
              tags={hackathonRules.prohibited_tools}
              onChange={(tags) => updateHackathon({ prohibited_tools: tags })}
              variant="error"
            />

            {/* Judging criteria tag input */}
            <TagInput
              label="Judging Criteria"
              placeholder="e.g. Innovation, Design, Technical Rigor..."
              tags={hackathonRules.judging_criteria}
              onChange={(tags) => updateHackathon({ judging_criteria: tags })}
            />
          </div>
        )}

        {/* Step 2: Project Idea */}
        {currentStep === 1 && (
          <div className="flex flex-col gap-4">
            <Input
              label="Project Name *"
              placeholder="e.g. HackFlow Platform"
              value={idea.name}
              onChange={(e) => updateIdea({ name: e.target.value })}
            />

            <Input
              label="One-Liner description"
              placeholder="e.g. AI-driven task orchestration and team planner for hackathons"
              value={idea.one_liner}
              onChange={(e) => updateIdea({ one_liner: e.target.value })}
            />

            <div className="flex flex-col gap-1.5">
              <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase">
                Problem Statement
              </label>
              <textarea
                placeholder="What challenges are you aiming to solve?"
                rows={2}
                value={idea.problem_statement}
                onChange={(e) => updateIdea({ problem_statement: e.target.value })}
                className="w-full bg-hf-bg-tertiary/40 border border-hf-border text-sm text-hf-text-primary rounded-xl py-2 px-3.5 transition-all duration-200 outline-none placeholder:text-hf-text-tertiary/75 focus:border-hf-accent-start/50 focus:ring-2 focus:ring-hf-accent-start/10 resize-none"
              />
            </div>

            {/* Target users tag input */}
            <TagInput
              label="Target Users"
              placeholder="e.g. Hackers, Judges, Admins..."
              tags={idea.target_users}
              onChange={(tags) => updateIdea({ target_users: tags })}
            />

            {/* Core features tag input */}
            <TagInput
              label="Core Features"
              placeholder="e.g. Team Scoping, Gantt Timeline, Risk Matrix..."
              tags={idea.core_features}
              onChange={(tags) => updateIdea({ core_features: tags })}
            />
          </div>
        )}

        {/* Step 3: Team Members */}
        {currentStep === 2 && (
          <div className="flex flex-col gap-5">
            {/* Team details input */}
            <Input
              label="Team Name"
              placeholder="e.g. Code Gladiators"
              value={team.team_name}
              onChange={(e) => updateTeam({ team_name: e.target.value })}
            />

            {/* Add member form section */}
            <div className="p-4 rounded-xl border border-hf-border/60 bg-hf-bg-tertiary/10 flex flex-col gap-4">
              <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
                Add Team Member
              </span>

              <Input
                placeholder="Jane Doe"
                value={memberName}
                onChange={(e) => setMemberName(e.target.value)}
                className="py-2 px-3"
              />

              <div className="grid grid-cols-2 gap-3">
                <div className="flex flex-col gap-1.5">
                  <label className="text-[10px] font-semibold text-hf-text-secondary tracking-wider uppercase">
                    Role
                  </label>
                  <select
                    value={memberRole}
                    onChange={(e) => setMemberRole(e.target.value)}
                    className="w-full bg-hf-bg-tertiary/40 border border-hf-border text-xs text-hf-text-primary rounded-lg py-2.5 px-3 transition-all duration-200 outline-none focus:border-hf-accent-start/50 cursor-pointer appearance-none"
                  >
                    <option value="Frontend Developer" className="bg-hf-bg-secondary text-hf-text-primary">Frontend Developer</option>
                    <option value="Backend Developer" className="bg-hf-bg-secondary text-hf-text-primary">Backend Developer</option>
                    <option value="Fullstack Developer" className="bg-hf-bg-secondary text-hf-text-primary">Fullstack Developer</option>
                    <option value="AI Engineer" className="bg-hf-bg-secondary text-hf-text-primary">AI Engineer</option>
                    <option value="UI/UX Designer" className="bg-hf-bg-secondary text-hf-text-primary">UI/UX Designer</option>
                  </select>
                </div>

                <Input
                  label="Available Hours"
                  type="number"
                  value={memberHours}
                  onChange={(e) => setMemberHours(Number(e.target.value))}
                  className="py-2 px-3"
                />
              </div>

              {/* Skill tag inputs for member */}
              <TagInput
                label="Member Skills"
                placeholder="e.g. React, Docker..."
                tags={memberSkills}
                onChange={setMemberSkills}
              />

              <Button type="button" onClick={handleAddTeamMember} variant="secondary" className="self-end mt-1 py-2 text-xs">
                Add to Roster
              </Button>
            </div>

            {/* Members cards list */}
            {team.members.length > 0 && (
              <div className="flex flex-col gap-2">
                <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
                  Roster list ({team.members.length})
                </span>
                <div className="grid grid-cols-1 gap-3">
                  {team.members.map((m, idx) => (
                    <Card key={idx} padding="sm" className="flex justify-between items-center bg-hf-bg-tertiary/20">
                      <div className="flex items-center gap-3">
                        <div className="h-8 w-8 rounded-full bg-hf-accent-start/15 border border-hf-accent-start/20 flex items-center justify-center text-hf-accent-end shrink-0">
                          <User className="h-4 w-4" />
                        </div>
                        <div className="flex flex-col">
                          <span className="text-xs font-bold text-hf-text-primary leading-normal">
                            {m.name}
                          </span>
                          <span className="text-[10px] text-hf-text-secondary leading-none">
                            {m.role} &bull; {m.availability_hours} hours
                          </span>
                        </div>
                      </div>

                      <button
                        type="button"
                        onClick={() => handleRemoveMember(idx)}
                        className="p-1.5 rounded-lg border border-transparent text-hf-text-tertiary hover:text-hf-error hover:bg-hf-error/5 transition-colors duration-150"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </Card>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Button Row Navigation */}
      <div className="flex justify-between border-t border-hf-border/40 pt-4 mt-2">
        <Button
          variant="secondary"
          onClick={handleBack}
          disabled={currentStep === 0}
          leftIcon={<ArrowLeft className="h-4 w-4" />}
        >
          Back
        </Button>

        {currentStep < 2 ? (
          <Button onClick={handleNext} rightIcon={<ArrowRight className="h-4 w-4" />}>
            Next Step
          </Button>
        ) : (
          <Button
            onClick={handleSubmit}
            disabled={isGenerating}
            rightIcon={isGenerating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
          >
            {isGenerating ? 'Analyzing...' : 'Generate Plan'}
          </Button>
        )}
      </div>
    </div>
  );
};
