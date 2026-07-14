import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { Search, Tag, Users, ShieldAlert, BadgePlus, ArrowLeft, Loader2, Sparkles, BrainCircuit, Activity } from 'lucide-react';
import { useNavigate } from 'react-router';
import { teamsApi } from '@/api/teams';
import { matchingApi } from '@/api/matching';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Input } from '@/components/ui/Input';
import { EmptyState } from '@/components/ui/EmptyState';
import { Skeleton } from '@/components/ui/Skeleton';
import { LookingForTeamPanel } from './components/LookingForTeamPanel';
import type { TeamDiscoveryOut } from '@/types/team';
import type { TeamNeedMatchOut } from '@/types/matching';
import type { ApiError } from '@/api/client';

export const TeamDiscoveryPage: React.FC = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [skillFilter, setSkillFilter] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [hackathonKey, setHackathonKey] = useState('google-ai-ultra');

  // Fetch Public recruiting teams
  const { data: teams = [], isLoading } = useQuery<TeamDiscoveryOut[], ApiError>({
    queryKey: ['teams-discovery', skillFilter],
    queryFn: () => teamsApi.discoverTeams(skillFilter || undefined),
  });

  // Fetch matched teams (Teams That Need You)
  const { data: matchedTeams = [], isLoading: isMatchedLoading } = useQuery<TeamNeedMatchOut[], ApiError>({
    queryKey: ['teams-that-need-me', hackathonKey],
    queryFn: () => matchingApi.getTeamsThatNeedMe(hackathonKey || undefined, 10),
    enabled: Boolean(hackathonKey),
  });

  // Join request mutation
  const requestJoinMutation = useMutation<any, ApiError, number>({
    mutationFn: (teamId) => teamsApi.requestToJoinPublicTeam(teamId),
    onSuccess: () => {
      toast.success('Your request to join this team has been submitted to the Owner.');
      queryClient.invalidateQueries({ queryKey: ['teams-discovery'] });
    },
    onError: (err) => {
      toast.error(err.message || 'Failed to submit join request.');
    },
  });

  const handleRequestJoin = (teamId: number) => {
    requestJoinMutation.mutate(teamId);
  };

  // Filter teams locally on search bar query
  const filteredTeams = teams.filter((t) => {
    const matchesSearch =
      t.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (t.description && t.description.toLowerCase().includes(searchQuery.toLowerCase()));
    return matchesSearch;
  });

  return (
    <div className="flex flex-col gap-6 py-4 select-none">
      
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 border-b border-hf-border/30 pb-4">
        <div className="flex items-center gap-3">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => navigate('/teams')}
            leftIcon={<ArrowLeft className="h-4 w-4" />}
            className="px-2.5 py-1.5"
          >
            Back
          </Button>
          <div className="flex flex-col gap-0.5">
            <h2 className="text-xl font-extrabold tracking-tight text-hf-text-primary flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-hf-accent-start animate-pulse" />
              Discover Teams
            </h2>
            <p className="text-xs text-hf-text-secondary leading-normal">
              Find and join public hackathon teams currently recruiting developers and designers.
            </p>
          </div>
        </div>
      </div>

      {/* Looking for Team Settings */}
      <LookingForTeamPanel
        defaultHackathonKey={hackathonKey}
        onSaveSuccess={(key) => setHackathonKey(key)}
      />

      {/* Filters & Search Row */}
      <div className="flex flex-col md:flex-row gap-4 items-center bg-hf-bg-secondary/40 p-4 rounded-2xl border border-hf-border/30">
        <div className="relative w-full md:flex-1">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-hf-text-tertiary" />
          <Input
            placeholder="Search teams by name or description..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-10 w-full"
          />
        </div>

        <div className="relative w-full md:w-64">
          <Tag className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-hf-text-tertiary" />
          <Input
            placeholder="Filter by skill (e.g. React)..."
            value={skillFilter}
            onChange={(e) => setSkillFilter(e.target.value)}
            className="pl-10 w-full"
          />
        </div>
      </div>

      {/* Teams That Need You Section */}
      <div className="flex flex-col gap-4 mt-2">
        <div className="flex flex-col gap-0.5">
          <h3 className="text-sm font-extrabold text-hf-text-primary flex items-center gap-2">
            <BrainCircuit className="h-4.5 w-4.5 text-hf-accent-start animate-pulse" />
            Teams That Need You
          </h3>
          <p className="text-[11px] text-hf-text-secondary leading-normal">
            Semantic matches looking for an active free agent with your skillset.
          </p>
        </div>

        {isMatchedLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Card className="p-4 flex flex-col gap-3">
              <Skeleton className="h-4 w-32" />
              <Skeleton className="h-3 w-48" />
              <Skeleton className="h-10 w-full" />
            </Card>
            <Card className="p-4 flex flex-col gap-3">
              <Skeleton className="h-4 w-32" />
              <Skeleton className="h-3 w-48" />
              <Skeleton className="h-10 w-full" />
            </Card>
          </div>
        ) : matchedTeams.length === 0 ? (
          <EmptyState
            icon={BrainCircuit}
            title="No semantic matches yet"
            description="Refresh your semantic profile or toggle Looking for Team for a hackathon to populate this feed."
            minHeight="min-h-[160px]"
            glass={false}
            className="border border-dashed border-hf-border/40 py-6"
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {matchedTeams.map((match) => (
              <Card
                key={match.team_id}
                hover
                padding="sm"
                className="flex flex-col gap-3 border border-hf-border/30"
              >
                <div className="flex justify-between items-start gap-4">
                  <div className="flex flex-col gap-0.5 min-w-0">
                    <h4 className="text-xs font-extrabold text-hf-text-primary truncate">
                      {match.team_name}
                    </h4>
                    <span className="text-[10px] text-hf-text-tertiary font-bold flex items-center gap-1.5">
                      Role Gap:
                      <Badge variant="warning" size="sm" className="px-1.5 py-0.5 text-[8px] font-bold">
                        {match.missing_role}
                      </Badge>
                    </span>
                  </div>
                  
                  <Badge variant="success" size="sm" className="font-extrabold text-[9px] px-2 py-0.5 shrink-0 flex items-center gap-1 bg-hf-success/15 border-hf-success/30 text-hf-success">
                    <Activity className="h-2.5 w-2.5 animate-pulse" />
                    {Math.round(match.fit_score * 100)}% Match
                  </Badge>
                </div>

                <p className="text-[11px] text-hf-text-secondary leading-relaxed font-semibold">
                  {match.reason}
                </p>

                <div className="flex justify-end mt-auto pt-2 border-t border-hf-border/10">
                  <Button
                    size="sm"
                    disabled={requestJoinMutation.isPending}
                    onClick={() => handleRequestJoin(match.team_id)}
                    leftIcon={<BadgePlus className="h-3.5 w-3.5" />}
                    className="text-[10px] font-bold py-1 px-3"
                  >
                    Apply to Join
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>

      <div className="border-t border-hf-border/20 my-2" />

      {/* Main Content Grid Header */}
      <div className="flex flex-col gap-0.5">
        <h3 className="text-sm font-extrabold text-hf-text-primary">
          All Recruiting Teams
        </h3>
        <p className="text-[11px] text-hf-text-tertiary">
          Browse the full list of open public rosters.
        </p>
      </div>

      {/* Main Content Grid */}
      {isLoading ? (
        <div className="flex flex-col items-center justify-center py-20 gap-3">
          <Loader2 className="h-8 w-8 text-hf-accent-start animate-spin" />
          <span className="text-xs text-hf-text-secondary font-bold">Scanning for recruiting rosters...</span>
        </div>
      ) : filteredTeams.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No Recruiting Teams Found"
          description={
            searchQuery || skillFilter
              ? "No recruiting teams matched your search criteria. Try modifying your filters."
              : "There are currently no public teams recruiting teammates. Check back later!"
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredTeams.map((team) => {
            const isFull = team.member_count >= team.max_members;
            return (
              <Card
                key={team.id}
                hover
                padding="md"
                className="flex flex-col gap-4 border border-hf-border/30 relative"
              >
                {/* Header info */}
                <div className="flex justify-between items-start gap-4">
                  <div className="flex flex-col gap-0.5 min-w-0">
                    <h4 className="text-base font-extrabold text-hf-text-primary leading-snug truncate">
                      {team.name}
                    </h4>
                    <span className="text-[10px] text-hf-text-tertiary font-bold">
                      Created by {team.owner_display_name || 'Owner'}
                    </span>
                  </div>

                  <Badge variant={isFull ? 'error' : 'default'} size="sm" className="font-bold text-[8px] uppercase tracking-wider px-2 py-0.5 shrink-0">
                    {team.member_count} / {team.max_members} spots
                  </Badge>
                </div>

                {/* Hackathon linked tag */}
                {team.hackathon_name && (
                  <div className="bg-hf-accent-start/5 border border-hf-accent-start/20 rounded-lg px-2.5 py-1.5 flex items-center gap-1.5 w-fit">
                    <span className="text-[9px] font-bold text-hf-accent-end uppercase tracking-wider">
                      Hackathon:
                    </span>
                    <span className="text-[10px] font-bold text-hf-text-primary truncate max-w-[180px]">
                      {team.hackathon_name}
                    </span>
                  </div>
                )}

                {/* Description */}
                <p className="text-xs text-hf-text-secondary leading-relaxed font-medium min-h-[40px] line-clamp-2">
                  {team.description || 'No description provided for this recruiting team.'}
                </p>

                {/* Skills section */}
                {team.required_skills.length > 0 && (
                  <div className="flex flex-col gap-1.5">
                    <span className="text-[9px] font-bold text-hf-text-tertiary uppercase tracking-wider">
                      Required Stack
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {team.required_skills.map((skill, idx) => (
                        <Badge key={idx} variant="default" size="sm" className="text-[9px] font-bold px-2 py-0.5 bg-hf-bg-tertiary/40 text-hf-text-secondary border border-hf-border/30">
                          {skill}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}

                {/* Request join action */}
                <div className="flex items-center justify-between pt-3 border-t border-hf-border/30 mt-auto">
                  <span className="text-[10px] font-bold text-hf-text-tertiary">
                    {team.max_members - team.member_count} vacancy available
                  </span>
                  
                  <Button
                    size="sm"
                    disabled={isFull || requestJoinMutation.isPending}
                    onClick={() => handleRequestJoin(team.id)}
                    leftIcon={<BadgePlus className="h-4 w-4" />}
                    className="text-xs font-bold py-1.5 px-3"
                  >
                    {isFull ? 'Full capacity' : 'Apply to Join'}
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* Roster alerts */}
      <div className="flex items-start gap-3 p-4 rounded-xl border border-hf-warning/20 bg-hf-warning/5 text-hf-warning text-xs font-semibold leading-relaxed mt-4">
        <ShieldAlert className="h-5 w-5 shrink-0 mt-0.5 text-hf-warning" />
        <div className="flex flex-col gap-0.5">
          <span>Apply to teams matching your onboarding profile skills!</span>
          <span className="text-[10px] text-hf-warning/80">
            Owners will review and approve requests from their settings roster portal.
          </span>
        </div>
      </div>

    </div>
  );
};
