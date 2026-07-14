import React from 'react';
import { useNavigate } from 'react-router';
import { toast } from 'sonner';
import { Crown, Users, Users2, ShieldAlert, Plus, Shield, User, X, Sparkles } from 'lucide-react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useAuthStore } from '@/stores/authStore';
import { api, ApiError } from '@/api/client';
import type { TeamOut } from '@/types/team';
import { TeamCard } from './components/TeamCard';
import { CreateTeamModal } from './components/CreateTeamModal';
import { Modal } from '@/components/ui/Modal';
import { Input } from '@/components/ui/Input';
import { Button } from '@/components/ui/Button';
import { Skeleton } from '@/components/ui/Skeleton';
import { EmptyState } from '@/components/ui/EmptyState';

export const TeamsPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuthStore();
  const queryClient = useQueryClient();
  const [createModalOpen, setCreateModalOpen] = React.useState(false);
  const [selectedTeamId, setSelectedTeamId] = React.useState<number | null>(null);

  // Roster addition state
  const [newMemberEmail, setNewMemberEmail] = React.useState('');
  const [newMemberRole, setNewMemberRole] = React.useState('Frontend Developer');

  // React Query Fetch Teams
  const { data: teams = [], isLoading } = useQuery<TeamOut[], ApiError>({
    queryKey: ['teams'],
    queryFn: () => api.get<TeamOut[]>('/teams'),
    retry: false,
  });

  const selectedTeam = teams.find((t) => t.id === selectedTeamId) || null;

  // Invite member mutation
  const inviteMemberMutation = useMutation<TeamOut, ApiError, { email: string; role: string }>({
    mutationFn: (data) => api.post<TeamOut>(`/teams/${selectedTeamId}/members`, data),
    onSuccess: () => {
      toast.success('Member added to roster.');
      queryClient.invalidateQueries({ queryKey: ['teams'] });
      setNewMemberEmail('');
    },
    onError: (err) => {
      toast.error(err.message || 'Failed to add member.');
    },
  });

  // Remove member mutation
  const removeMemberMutation = useMutation<TeamOut, ApiError, { memberUserId: number }>({
    mutationFn: ({ memberUserId }) =>
      api.delete<TeamOut>(`/teams/${selectedTeamId}/members/${memberUserId}`),
    onSuccess: () => {
      toast.success('Member removed from roster.');
      queryClient.invalidateQueries({ queryKey: ['teams'] });
    },
    onError: (err) => {
      toast.error(err.message || 'Failed to remove member.');
    },
  });

  const handleAddMember = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTeam) return;

    const email = newMemberEmail.trim();
    if (!email) {
      toast.error('Email is required.');
      return;
    }

    // Check duplicate member
    if (selectedTeam.members.some((m) => m.email.toLowerCase() === email.toLowerCase())) {
      toast.error('Member is already on the team.');
      return;
    }

    inviteMemberMutation.mutate({ email, role: newMemberRole });
  };

  const handleRemoveMember = (memberUserId: number) => {
    if (!selectedTeam) return;

    // Do not allow removing the owner
    const memberToRemove = selectedTeam.members.find((m) => m.user_id === memberUserId);
    if (memberToRemove && memberToRemove.user_id === selectedTeam.owner_user_id) {
      toast.error('Cannot remove the team owner.');
      return;
    }

    removeMemberMutation.mutate({ memberUserId });
  };

  const formatDate = (isoString: string) => {
    const d = new Date(isoString);
    return d.toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  };

  return (
    <div className="flex flex-col gap-6 py-2 select-none">
      
      {/* Header section with Create Button */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div className="flex flex-col gap-1.5">
          <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
            Team Scopes
          </h2>
          <p className="text-xs text-hf-text-secondary leading-normal">
            Manage your hackathon teams, edit member lists, and check collaboration details.
          </p>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <Button
            variant="secondary"
            onClick={() => navigate('/teams/discover')}
            leftIcon={<Sparkles className="h-4 w-4" />}
          >
            Discover Teams
          </Button>
          <Button
            onClick={() => setCreateModalOpen(true)}
            leftIcon={<Plus className="h-4.5 w-4.5" />}
          >
            Create Team
          </Button>
        </div>
      </div>

      {/* Main Grid View */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          <Skeleton className="h-[200px] w-full rounded-2xl" />
          <Skeleton className="h-[200px] w-full rounded-2xl" />
          <Skeleton className="h-[200px] w-full rounded-2xl" />
        </div>
      ) : teams.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No Teams Formed"
          description="You are not currently registered to any hackathon teams. Form a new team to collaborate."
          action={
            <Button onClick={() => setCreateModalOpen(true)}>
              Create Your Team
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {teams.map((team) => {
            const isOwner = team.owner_user_id === user?.id;
            return (
              <TeamCard
                key={team.id}
                team={team}
                isOwner={isOwner}
                onView={() => setSelectedTeamId(team.id)}
              />
            );
          })}
        </div>
      )}

      {/* Create Team Modal */}
      <CreateTeamModal
        isOpen={createModalOpen}
        onClose={() => setCreateModalOpen(false)}
      />

      {/* View Team Details Dialog */}
      <Modal
        isOpen={!!selectedTeam}
        onClose={() => setSelectedTeamId(null)}
        title={selectedTeam?.name || 'Team Details'}
        size="md"
      >
        {selectedTeam && (
          <div className="flex flex-col gap-6 select-none">
            
            {/* Description */}
            <div className="flex flex-col gap-1.5">
              <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
                Description
              </span>
              <p className="text-xs text-hf-text-secondary leading-relaxed font-semibold">
                {selectedTeam.description || 'No description provided.'}
              </p>
            </div>

            {/* Roster table */}
            <div className="flex flex-col gap-2.5">
              <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider flex items-center gap-1.5">
                <Users2 className="h-4 w-4 text-hf-text-tertiary" />
                Team Roster ({selectedTeam.members.length})
              </span>

              <div className="overflow-x-auto border border-hf-border/40 rounded-xl">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="bg-hf-bg-tertiary/40 border-b border-hf-border/40 text-hf-text-tertiary font-bold">
                      <th className="p-3">Member</th>
                      <th className="p-3">Role</th>
                      <th className="p-3">Joined Date</th>
                      {selectedTeam.owner_user_id === user?.id && <th className="p-3 text-right">Action</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {selectedTeam.members.map((member) => {
                      const isMemberOwner = member.user_id === selectedTeam.owner_user_id;
                      return (
                        <tr key={member.user_id} className="border-b border-hf-border/30 hover:bg-hf-bg-tertiary/10 transition-colors duration-150 text-hf-text-secondary">
                          <td className="p-3">
                            <div className="flex items-center gap-2">
                              {isMemberOwner ? (
                                <Crown className="h-3.5 w-3.5 text-hf-success shrink-0" />
                              ) : (
                                <User className="h-3.5 w-3.5 text-hf-text-tertiary shrink-0" />
                              )}
                              <span className="font-bold text-hf-text-primary leading-normal truncate">{member.email}</span>
                            </div>
                          </td>
                          <td className="p-3 font-semibold">{member.role}</td>
                          <td className="p-3 font-bold text-hf-text-tertiary">{formatDate(member.joined_at)}</td>
                          
                          {/* Remove button if active user is owner */}
                          {selectedTeam.owner_user_id === user?.id && (
                            <td className="p-3 text-right">
                              {!isMemberOwner && (
                                <button
                                  type="button"
                                  disabled={removeMemberMutation.isPending}
                                  onClick={() => handleRemoveMember(member.user_id)}
                                  className="p-1 rounded text-hf-text-tertiary hover:text-hf-error hover:bg-hf-error/5 transition-colors duration-150 disabled:opacity-50"
                                  aria-label="Remove member"
                                >
                                  <X className="h-3.5 w-3.5" />
                                </button>
                              )}
                            </td>
                          )}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Add member section (visible to owner only) */}
            {selectedTeam.owner_user_id === user?.id && (
              <form onSubmit={handleAddMember} className="p-4 rounded-xl border border-hf-border bg-hf-bg-tertiary/10 flex flex-col gap-3">
                <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider flex items-center gap-1.5">
                  <Shield className="h-3.5 w-3.5 text-hf-text-tertiary" />
                  Invite Member (Owner Control)
                </span>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Input
                    placeholder="hacker@example.com"
                    type="email"
                    value={newMemberEmail}
                    onChange={(e) => setNewMemberEmail(e.target.value)}
                    className="py-2 px-3"
                  />

                  <div className="flex gap-2">
                    <select
                      value={newMemberRole}
                      onChange={(e) => setNewMemberRole(e.target.value)}
                      className="flex-1 bg-hf-bg-tertiary/40 border border-hf-border text-xs text-hf-text-primary rounded-lg py-2.5 px-3 transition-all duration-200 outline-none focus:border-hf-accent-start/50 cursor-pointer appearance-none"
                    >
                      <option value="Frontend Developer" className="bg-hf-bg-secondary text-hf-text-primary">Frontend Developer</option>
                      <option value="Backend Developer" className="bg-hf-bg-secondary text-hf-text-primary">Backend Developer</option>
                      <option value="Fullstack Developer" className="bg-hf-bg-secondary text-hf-text-primary">Fullstack Developer</option>
                      <option value="AI Engineer" className="bg-hf-bg-secondary text-hf-text-primary">AI Engineer</option>
                      <option value="UI/UX Designer" className="bg-hf-bg-secondary text-hf-text-primary">UI/UX Designer</option>
                    </select>

                    <Button type="submit" variant="secondary" isLoading={inviteMemberMutation.isPending} className="py-2.5 px-4 text-xs font-semibold">
                      Add
                    </Button>
                  </div>
                </div>
              </form>
            )}

            {/* Warning block */}
            {selectedTeam.members.length === 1 && (
              <div className="flex items-start gap-2.5 p-3 rounded-lg border border-hf-warning/20 bg-hf-warning/5 text-hf-warning text-[10px] font-semibold leading-relaxed">
                <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
                <span>
                  This team currently has only 1 member. Add collaboration partners before running time/scope planning sweeps.
                </span>
              </div>
            )}

          </div>
        )}
      </Modal>

    </div>
  );
};
