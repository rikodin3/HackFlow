import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import {
  Users2, Crown, ShieldAlert, ArrowLeft, Trash2, LogOut, Link2, Copy,
  Check, Trash, UserX, UserCheck, Shield
} from 'lucide-react';
import { teamsApi } from '@/api/teams';
import { useAuthStore } from '@/stores/authStore';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Input } from '@/components/ui/Input';
import { Skeleton } from '@/components/ui/Skeleton';
import { Modal } from '@/components/ui/Modal';
import type { TeamOut, InviteLinkOut, MembershipRole } from '@/types/team';
import type { ApiError } from '@/api/client';
import { RoleGapAnalysisPanel } from './components/RoleGapAnalysisPanel';

export const TeamSettingsPage: React.FC = () => {
  const { teamId } = useParams<{ teamId: string }>();
  const idNum = Number(teamId);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user: currentUser } = useAuthStore();

  const [copiedCode, setCopiedCode] = useState<string | null>(null);
  
  // Modals state
  const [transferModalOpen, setTransferModalOpen] = useState(false);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [leaveModalOpen, setLeaveModalOpen] = useState(false);
  const [transferTargetId, setTransferTargetId] = useState<number | null>(null);

  // Invite link form state
  const [maxUses, setMaxUses] = useState<number | undefined>(undefined);
  const [linkRole, setLinkRole] = useState<MembershipRole>('contributor');
  const [expiresIn, setExpiresIn] = useState<number | undefined>(undefined);

  // Team profile settings form state
  const [editName, setEditName] = useState('');
  const [editDesc, setEditDesc] = useState('');
  const [editVisibility, setEditVisibility] = useState<'private' | 'public'>('private');
  const [editRecruiting, setEditRecruiting] = useState(false);
  const [editMaxMembers, setEditMaxMembers] = useState(6);
  const [editSkills, setEditSkills] = useState('');

  // Query team details
  const { data: team, isLoading } = useQuery<TeamOut, ApiError>({
    queryKey: ['team-details', idNum],
    queryFn: () => teamsApi.getTeam(idNum),
    enabled: !isNaN(idNum),
  });

  // Query invite links
  const { data: links = [] } = useQuery<InviteLinkOut[], ApiError>({
    queryKey: ['team-links', idNum],
    queryFn: () => teamsApi.listInviteLinks(idNum),
    enabled: !isNaN(idNum) && team?.owner_user_id === currentUser?.id,
  });

  const isOwner = team?.owner_user_id === currentUser?.id;

  // Mutations
  const updateRoleMutation = useMutation<TeamOut, ApiError, { userId: number; role: MembershipRole }>({
    mutationFn: ({ userId, role }) => teamsApi.updateMemberRole(idNum, userId, role),
    onSuccess: () => {
      toast.success('Member role updated.');
      queryClient.invalidateQueries({ queryKey: ['team-details', idNum] });
      queryClient.invalidateQueries({ queryKey: ['teams'] });
    },
    onError: (err) => toast.error(err.message || 'Failed to update role.'),
  });

  const removeMemberMutation = useMutation<TeamOut, ApiError, number>({
    mutationFn: (userId) => teamsApi.removeMember(idNum, userId),
    onSuccess: () => {
      toast.success('Member removed from team.');
      queryClient.invalidateQueries({ queryKey: ['team-details', idNum] });
      queryClient.invalidateQueries({ queryKey: ['teams'] });
    },
    onError: (err) => toast.error(err.message || 'Failed to remove member.'),
  });

  const transferMutation = useMutation<TeamOut, ApiError, number>({
    mutationFn: (targetId) => teamsApi.transferOwnership(idNum, targetId),
    onSuccess: () => {
      toast.success('Ownership transferred successfully.');
      setTransferModalOpen(false);
      queryClient.invalidateQueries({ queryKey: ['team-details', idNum] });
      queryClient.invalidateQueries({ queryKey: ['teams'] });
    },
    onError: (err) => toast.error(err.message || 'Transfer failed.'),
  });

  const updateTeamMutation = useMutation<TeamOut, ApiError, any>({
    mutationFn: (payload) => teamsApi.updateTeam(idNum, payload),
    onSuccess: () => {
      toast.success('Team settings updated successfully.');
      queryClient.invalidateQueries({ queryKey: ['team-details', idNum] });
      queryClient.invalidateQueries({ queryKey: ['teams'] });
    },
    onError: (err) => toast.error(err.message || 'Failed to update team settings.'),
  });

  const handleUpdateTeam = (e: React.FormEvent) => {
    e.preventDefault();
    if (!editName.trim()) {
      toast.error('Team name is required');
      return;
    }
    const skillsArray = editSkills
      .split(',')
      .map((s) => s.trim())
      .filter((s) => s.length > 0);

    updateTeamMutation.mutate({
      name: editName,
      description: editDesc,
      visibility: editVisibility,
      looking_for_members: editRecruiting,
      max_members: editMaxMembers,
      required_skills: skillsArray,
    });
  };

  React.useEffect(() => {
    if (team) {
      setEditName(team.name);
      setEditDesc(team.description || '');
      setEditVisibility(team.visibility);
      setEditRecruiting(team.looking_for_members);
      setEditMaxMembers(team.max_members);
      setEditSkills(team.required_skills.join(', '));
    }
  }, [team]);

  const generateLinkMutation = useMutation<InviteLinkOut, ApiError, void>({
    mutationFn: () => teamsApi.generateInviteLink(idNum, maxUses, linkRole, expiresIn),
    onSuccess: () => {
      toast.success('Invite link generated.');
      queryClient.invalidateQueries({ queryKey: ['team-links', idNum] });
    },
    onError: (err) => toast.error(err.message || 'Failed to generate link.'),
  });

  const revokeLinkMutation = useMutation<void, ApiError, number>({
    mutationFn: (linkId) => teamsApi.revokeInviteLink(idNum, linkId),
    onSuccess: () => {
      toast.success('Invite link revoked.');
      queryClient.invalidateQueries({ queryKey: ['team-links', idNum] });
    },
    onError: (err) => toast.error(err.message || 'Failed to revoke link.'),
  });

  const deleteTeamMutation = useMutation<void, ApiError, void>({
    mutationFn: () => teamsApi.deleteTeam(idNum),
    onSuccess: () => {
      toast.success('Team deleted.');
      queryClient.invalidateQueries({ queryKey: ['teams'] });
      navigate('/teams');
    },
    onError: (err) => toast.error(err.message || 'Failed to delete team.'),
  });

  const leaveTeamMutation = useMutation<TeamOut, ApiError, void>({
    mutationFn: () => teamsApi.removeMember(idNum, currentUser!.id),
    onSuccess: () => {
      toast.success('You have left the team.');
      queryClient.invalidateQueries({ queryKey: ['teams'] });
      navigate('/teams');
    },
    onError: (err) => toast.error(err.message || 'Failed to leave team.'),
  });

  const handleCopyLink = (url: string, code: string) => {
    navigator.clipboard.writeText(url);
    setCopiedCode(code);
    toast.success('Invite link copied to clipboard.');
    setTimeout(() => setCopiedCode(null), 2000);
  };

  if (isLoading) {
    return (
      <div className="flex flex-col gap-6 py-4">
        <Skeleton className="h-10 w-48 rounded" />
        <Skeleton className="h-64 w-full rounded-2xl" />
        <Skeleton className="h-48 w-full rounded-2xl" />
      </div>
    );
  }

  if (!team) {
    return (
      <div className="flex flex-col items-center justify-center py-20 gap-4">
        <ShieldAlert className="h-12 w-12 text-hf-error" />
        <span className="text-sm font-bold text-hf-text-secondary">Team not found or access denied.</span>
        <Button onClick={() => navigate('/teams')}>Go Back</Button>
      </div>
    );
  }

  const activeMembers = team.members.filter((m) => m.status === 'active');
  const pendingMembers = team.members.filter((m) => m.status === 'pending');

  return (
    <div className="flex flex-col gap-6 py-4 select-none">
      
      {/* Header and Back Button */}
      <div className="flex items-center gap-3 border-b border-hf-border/30 pb-4">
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
          <h2 className="text-xl font-extrabold tracking-tight text-hf-text-primary">
            Settings: {team.name}
          </h2>
          <p className="text-xs text-hf-text-secondary leading-normal">
            Manage team members, roles, transfers, invite codes, and deletion controls.
          </p>
        </div>
      </div>

      {/* Grid: Left - Members & Transfer, Right - Links */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Members List Section */}
        <div className="lg:col-span-2 flex flex-col gap-6">
          
          {/* Team Profile & Settings Card */}
          <Card padding="md" className="flex flex-col gap-4 border border-hf-border/30">
            <h3 className="text-sm font-bold text-hf-text-primary flex items-center gap-2">
              <Users2 className="h-4 w-4 text-hf-text-tertiary" />
              Team Profile Settings
            </h3>
            
            {isOwner ? (
              <form onSubmit={handleUpdateTeam} className="flex flex-col gap-4 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <Input
                    label="Team Name"
                    value={editName}
                    onChange={(e: any) => setEditName(e.target.value)}
                    required
                  />
                  <div className="flex flex-col gap-1.5 w-full">
                    <label className="text-[10px] font-semibold text-hf-text-secondary tracking-wider uppercase">
                      Visibility
                    </label>
                    <select
                      value={editVisibility}
                      onChange={(e: any) => {
                        const val = e.target.value as 'private' | 'public';
                        setEditVisibility(val);
                        if (val === 'public') {
                          setEditRecruiting(true);
                        }
                      }}
                      className="bg-hf-bg-tertiary/40 border border-hf-border text-xs text-hf-text-primary rounded-xl py-2 px-3 outline-none cursor-pointer focus:border-hf-accent-start/50"
                    >
                      <option value="private">Private (Invite only)</option>
                      <option value="public">Public (Visible in Team Discovery)</option>
                    </select>
                  </div>
                </div>

                <div className="flex flex-col gap-1.5 w-full">
                  <label className="text-[10px] font-semibold text-hf-text-secondary tracking-wider uppercase">
                    Description
                  </label>
                  <textarea
                    rows={3}
                    value={editDesc}
                    onChange={(e: any) => setEditDesc(e.target.value)}
                    className="w-full bg-hf-bg-tertiary/40 border border-hf-border text-xs text-hf-text-primary rounded-xl py-2.5 px-3.5 outline-none placeholder:text-hf-text-tertiary/75 focus:border-hf-accent-start/50 resize-none"
                    placeholder="Short description of the team's project goals..."
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
                  <Input
                    label="Max Members"
                    type="number"
                    value={editMaxMembers}
                    onChange={(e: any) => setEditMaxMembers(Number(e.target.value))}
                    min={2}
                    max={20}
                    required
                  />
                  
                  <Input
                    label="Required Skills (Comma separated)"
                    placeholder="e.g. Python, React, PyTorch"
                    value={editSkills}
                    onChange={(e: any) => setEditSkills(e.target.value)}
                  />

                  <label className="flex items-center gap-2.5 bg-hf-bg-tertiary/20 border border-hf-border/30 hover:border-hf-accent-start/20 rounded-xl p-2.5 cursor-pointer h-10 select-none transition-all duration-200">
                    <input
                      type="checkbox"
                      checked={editRecruiting}
                      onChange={(e) => setEditRecruiting(e.target.checked)}
                      className="accent-hf-accent-end h-4 w-4"
                    />
                    <span className="text-[11px] font-semibold text-hf-text-secondary">Recruiting members</span>
                  </label>
                </div>

                <div className="flex justify-end pt-2">
                  <Button
                    type="submit"
                    isLoading={updateTeamMutation.isPending}
                    size="sm"
                    className="text-xs font-bold py-1.5 px-4"
                  >
                    Save Settings
                  </Button>
                </div>
              </form>
            ) : (
              <div className="flex flex-col gap-4 text-xs font-semibold text-hf-text-secondary leading-relaxed bg-hf-bg-tertiary/10 p-4 border border-hf-border/20 rounded-2xl">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider block mb-0.5">Team Name</span>
                    <span className="text-hf-text-primary text-sm font-extrabold">{team.name}</span>
                  </div>
                  <div>
                    <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider block mb-0.5">Visibility</span>
                    <Badge variant={team.visibility === 'public' ? 'success' : 'default'} size="sm" className="capitalize">
                      {team.visibility}
                    </Badge>
                  </div>
                </div>
                <div>
                  <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider block mb-0.5">Description</span>
                  <p className="text-hf-text-secondary leading-relaxed font-medium">{team.description || 'No description set.'}</p>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 border-t border-hf-border/10 pt-3">
                  <div>
                    <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider block mb-0.5">Teammates Cap</span>
                    <span className="text-hf-text-primary">{team.member_count} / {team.max_members} members</span>
                  </div>
                  <div>
                    <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider block mb-0.5">Required Skills</span>
                    <span className="text-hf-text-primary leading-normal">{team.required_skills.join(', ') || 'None specified'}</span>
                  </div>
                  <div>
                    <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider block mb-0.5">Recruiting Status</span>
                    <Badge variant={team.looking_for_members ? 'success' : 'default'} size="sm">
                      {team.looking_for_members ? 'Recruiting' : 'Roster Closed'}
                    </Badge>
                  </div>
                </div>
              </div>
            )}
          </Card>

          {/* Role Gap Analysis and Free Agent Suggestions */}
          <RoleGapAnalysisPanel
            teamId={idNum}
            isOwner={isOwner}
          />

          <Card padding="md" className="flex flex-col gap-4 border border-hf-border/30">
            <h3 className="text-sm font-bold text-hf-text-primary flex items-center gap-2">
              <Users2 className="h-4 w-4 text-hf-text-tertiary" />
              Active Team Roster ({activeMembers.length})
            </h3>
            
            <div className="overflow-x-auto border border-hf-border/40 rounded-xl">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="bg-hf-bg-tertiary/40 border-b border-hf-border/40 text-hf-text-tertiary font-bold">
                    <th className="p-3">Email</th>
                    <th className="p-3">Role</th>
                    {isOwner && <th className="p-3 text-right">Actions</th>}
                  </tr>
                </thead>
                <tbody>
                  {activeMembers.map((member) => {
                    const isMemberOwner = member.role === 'owner';
                    return (
                      <tr key={member.user_id} className="border-b border-hf-border/20 hover:bg-hf-bg-tertiary/10 transition-colors text-hf-text-secondary">
                        <td className="p-3">
                          <div className="flex items-center gap-2">
                            {isMemberOwner ? (
                              <Crown className="h-3.5 w-3.5 text-hf-success shrink-0" />
                            ) : (
                              <Shield className="h-3.5 w-3.5 text-hf-text-tertiary shrink-0" />
                            )}
                            <div className="flex flex-col">
                              <span className="font-bold text-hf-text-primary truncate">{member.email}</span>
                              {member.display_name && (
                                <span className="text-[10px] text-hf-text-tertiary font-medium">@{member.display_name}</span>
                              )}
                            </div>
                          </div>
                        </td>
                        <td className="p-3">
                          {isOwner && !isMemberOwner ? (
                            <select
                              value={member.role}
                              onChange={(e) => updateRoleMutation.mutate({ userId: member.user_id, role: e.target.value as MembershipRole })}
                              className="bg-hf-bg-tertiary/50 border border-hf-border text-[11px] font-semibold text-hf-text-primary rounded-lg py-1 px-2 cursor-pointer outline-none focus:border-hf-accent-start/50"
                            >
                              <option value="contributor">Contributor</option>
                              <option value="viewer">Viewer</option>
                            </select>
                          ) : (
                            <Badge variant={isMemberOwner ? 'success' : 'default'} size="sm" className="font-bold text-[9px] uppercase tracking-wider px-2">
                              {member.role}
                            </Badge>
                          )}
                        </td>
                        {isOwner && (
                          <td className="p-3 text-right">
                            {!isMemberOwner && (
                              <button
                                type="button"
                                disabled={removeMemberMutation.isPending}
                                onClick={() => removeMemberMutation.mutate(member.user_id)}
                                className="p-1 rounded text-hf-text-tertiary hover:text-hf-error hover:bg-hf-error/5 transition-colors disabled:opacity-50"
                                title="Remove member"
                              >
                                <UserX className="h-4 w-4" />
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

            {/* Pending Requests */}
            {pendingMembers.length > 0 && (
              <div className="flex flex-col gap-2 mt-2">
                <span className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider flex items-center gap-1.5">
                  Pending Invites / Requests ({pendingMembers.length})
                </span>
                <div className="border border-hf-border/30 rounded-xl overflow-hidden divide-y divide-hf-border/20 text-xs">
                  {pendingMembers.map((member) => (
                    <div key={member.user_id} className="p-3 bg-hf-bg-tertiary/20 flex justify-between items-center gap-3">
                      <div className="flex flex-col gap-0.5">
                        <span className="font-bold text-hf-text-primary truncate">{member.email}</span>
                        <span className="text-[10px] text-hf-text-tertiary font-bold">Role: {member.role}</span>
                      </div>
                      
                      {isOwner && (
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => updateRoleMutation.mutate({ userId: member.user_id, role: 'contributor' })} // Approves request by resetting status active via API implicitly
                            className="p-1 rounded text-hf-success hover:bg-hf-success/5 transition-colors"
                            title="Approve request"
                          >
                            <UserCheck className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() => removeMemberMutation.mutate(member.user_id)}
                            className="p-1 rounded text-hf-text-tertiary hover:text-hf-error hover:bg-hf-error/5 transition-colors"
                            title="Reject request"
                          >
                            <UserX className="h-4 w-4" />
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </Card>

          {/* Owner options: Transfer Ownership */}
          {isOwner && activeMembers.length > 1 && (
            <Card padding="md" className="flex justify-between items-center gap-4 border border-hf-border/30">
              <div className="flex flex-col gap-1">
                <h4 className="text-xs font-bold text-hf-text-primary">
                  Transfer Team Ownership
                </h4>
                <p className="text-[10px] text-hf-text-secondary">
                  Transfer team control and settings management authority to another teammate.
                </p>
              </div>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setTransferModalOpen(true)}
                className="text-xs font-bold py-1.5 px-3"
              >
                Transfer
              </Button>
            </Card>
          )}
        </div>

        {/* Shareable Invite Links Panel (Owner only) */}
        {isOwner ? (
          <div className="flex flex-col gap-6">
            <Card padding="md" className="flex flex-col gap-4 border border-hf-border/30">
              <h3 className="text-sm font-bold text-hf-text-primary flex items-center gap-2">
                <Link2 className="h-4 w-4 text-hf-text-tertiary" />
                Generate Invite Link
              </h3>
              
              <div className="flex flex-col gap-3 text-xs">
                <div className="flex flex-col gap-1.5">
                  <label className="font-semibold text-hf-text-secondary">Default Membership Role</label>
                  <select
                    value={linkRole}
                    onChange={(e) => setLinkRole(e.target.value as MembershipRole)}
                    className="bg-hf-bg-tertiary/40 border border-hf-border text-hf-text-primary rounded-lg py-2 px-3 outline-none"
                  >
                    <option value="contributor">Contributor</option>
                    <option value="viewer">Viewer</option>
                  </select>
                </div>
                
                <Input
                  label="Max Uses (Optional)"
                  placeholder="e.g. 5 (leave blank for unlimited)"
                  type="number"
                  value={maxUses || ''}
                  onChange={(e) => setMaxUses(e.target.value ? Number(e.target.value) : undefined)}
                />

                <Input
                  label="Expiry Hours (Optional)"
                  placeholder="e.g. 24 (leave blank for never)"
                  type="number"
                  value={expiresIn || ''}
                  onChange={(e) => setExpiresIn(e.target.value ? Number(e.target.value) : undefined)}
                />

                <Button
                  onClick={() => generateLinkMutation.mutate()}
                  isLoading={generateLinkMutation.isPending}
                  className="w-full text-xs font-bold py-2 mt-2"
                >
                  Generate Link
                </Button>
              </div>
            </Card>

            {/* Active links list */}
            {links.length > 0 && (
              <Card padding="md" className="flex flex-col gap-3 border border-hf-border/30 max-h-[300px] overflow-y-auto">
                <h4 className="text-[10px] font-bold text-hf-text-tertiary uppercase tracking-wider">
                  Active Shareable Links ({links.length})
                </h4>
                
                <div className="flex flex-col gap-2">
                  {links.map((link) => (
                    <div key={link.id} className="p-3 bg-hf-bg-tertiary/30 rounded-xl flex items-center justify-between border border-hf-border/10 gap-2 text-[11px]">
                      <div className="flex flex-col gap-1 min-w-0">
                        <span className="font-bold text-hf-text-primary font-mono truncate">{link.code}</span>
                        <span className="text-[9px] text-hf-text-tertiary font-semibold flex items-center gap-1.5">
                          <span>{link.use_count} / {link.max_uses || '∞'} uses</span>
                          <span>•</span>
                          <span className="capitalize">{link.default_role}</span>
                        </span>
                      </div>
                      
                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          type="button"
                          onClick={() => handleCopyLink(link.url, link.code)}
                          className="p-1.5 rounded text-hf-text-tertiary hover:text-hf-text-primary hover:bg-hf-bg-tertiary/60 transition-colors"
                        >
                          {copiedCode === link.code ? <Check className="h-3.5 w-3.5 text-hf-success" /> : <Copy className="h-3.5 w-3.5" />}
                        </button>
                        <button
                          type="button"
                          disabled={revokeLinkMutation.isPending}
                          onClick={() => revokeLinkMutation.mutate(link.id)}
                          className="p-1.5 rounded text-hf-text-tertiary hover:text-hf-error hover:bg-hf-error/5 transition-colors disabled:opacity-50"
                          title="Revoke code"
                        >
                          <Trash className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            )}
          </div>
        ) : (
          <Card padding="md" className="flex flex-col gap-3 border border-hf-border/30">
            <h3 className="text-sm font-bold text-hf-text-primary flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-hf-text-tertiary" />
              Permissions Information
            </h3>
            <p className="text-xs text-hf-text-secondary leading-relaxed font-medium">
              You are viewing this settings page in read-only mode because you do not own this team roster. Sharing keys, generating links, and danger settings are disabled.
            </p>
          </Card>
        )}
      </div>

      {/* Danger Zone Controls */}
      <div className="mt-8 border-t border-hf-border/50 pt-6">
        <h3 className="text-sm font-extrabold text-hf-error uppercase tracking-wider mb-4 flex items-center gap-2">
          Danger Zone
        </h3>
        
        {isOwner ? (
          <Card padding="md" className="border border-hf-error/20 bg-hf-error/5 flex justify-between items-center gap-4">
            <div className="flex flex-col gap-0.5">
              <span className="text-xs font-bold text-hf-text-primary">Delete Team Workspace</span>
              <span className="text-[10px] text-hf-text-secondary leading-normal">
                Permanently delete this team roster, including linked projects, task boards, and historical synced data.
              </span>
            </div>
            <Button
              variant="secondary"
              onClick={() => setDeleteModalOpen(true)}
              leftIcon={<Trash2 className="h-4.5 w-4.5" />}
              className="hover:bg-hf-error hover:text-white hover:border-hf-error text-hf-error font-bold text-xs py-2 px-4 shrink-0 transition-all duration-200"
            >
              Delete Team
            </Button>
          </Card>
        ) : (
          <Card padding="md" className="border border-hf-error/20 bg-hf-error/5 flex justify-between items-center gap-4">
            <div className="flex flex-col gap-0.5">
              <span className="text-xs font-bold text-hf-text-primary">Leave Team Roster</span>
              <span className="text-[10px] text-hf-text-secondary leading-normal">
                Remove yourself from this team roster. You will lose workspace access and task assignments immediately.
              </span>
            </div>
            <Button
              variant="secondary"
              onClick={() => setLeaveModalOpen(true)}
              leftIcon={<LogOut className="h-4.5 w-4.5" />}
              className="hover:bg-hf-error hover:text-white hover:border-hf-error text-hf-error font-bold text-xs py-2 px-4 shrink-0 transition-all duration-200"
            >
              Leave Team
            </Button>
          </Card>
        )}
      </div>

      {/* Transfer Ownership Modal */}
      <Modal
        isOpen={transferModalOpen}
        onClose={() => setTransferModalOpen(false)}
        title="Transfer Team Ownership"
        size="sm"
      >
        <div className="flex flex-col gap-4 text-xs select-none">
          <p className="text-hf-text-secondary leading-relaxed font-semibold">
            Select a contributor to transfer ownership to. This action is irreversible and demotes your account role to contributor.
          </p>
          
          <select
            value={transferTargetId || ''}
            onChange={(e) => setTransferTargetId(Number(e.target.value))}
            className="bg-hf-bg-tertiary border border-hf-border text-hf-text-primary rounded-xl py-2.5 px-3.5 outline-none cursor-pointer"
          >
            <option value="">-- Choose Teammate --</option>
            {activeMembers
              .filter((m) => m.user_id !== currentUser?.id)
              .map((m) => (
                <option key={m.user_id} value={m.user_id}>
                  {m.email}
                </option>
              ))}
          </select>
          
          <div className="flex gap-3 justify-end mt-4 pt-4 border-t border-hf-border/30">
            <Button variant="secondary" onClick={() => setTransferModalOpen(false)}>
              Cancel
            </Button>
            <Button
              disabled={!transferTargetId || transferMutation.isPending}
              onClick={() => transferMutation.mutate(transferTargetId!)}
            >
              Transfer Control
            </Button>
          </div>
        </div>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={deleteModalOpen}
        onClose={() => setDeleteModalOpen(false)}
        title="Delete Team Workspace?"
        size="sm"
      >
        <div className="flex flex-col gap-4 text-xs select-none">
          <p className="text-hf-text-secondary leading-relaxed font-semibold">
            Are you absolutely sure you want to delete <span className="font-extrabold text-hf-text-primary">"{team.name}"</span>? This will permanently delete all task boards, ideas, shared version notes, and unregister all GitHub webhooks.
          </p>
          <div className="flex gap-3 justify-end mt-4 pt-4 border-t border-hf-border/30">
            <Button variant="secondary" onClick={() => setDeleteModalOpen(false)}>
              Cancel
            </Button>
            <Button
              isLoading={deleteTeamMutation.isPending}
              onClick={() => deleteTeamMutation.mutate()}
              className="bg-hf-error hover:bg-hf-error text-white"
            >
              Delete Permanently
            </Button>
          </div>
        </div>
      </Modal>

      {/* Leave Confirmation Modal */}
      <Modal
        isOpen={leaveModalOpen}
        onClose={() => setLeaveModalOpen(false)}
        title="Leave Team Roster?"
        size="sm"
      >
        <div className="flex flex-col gap-4 text-xs select-none">
          <p className="text-hf-text-secondary leading-relaxed font-semibold">
            Are you sure you want to leave the team <span className="font-extrabold text-hf-text-primary">"{team.name}"</span>? You will lose access to all project assets, activity logs, and code sync dashboards.
          </p>
          <div className="flex gap-3 justify-end mt-4 pt-4 border-t border-hf-border/30">
            <Button variant="secondary" onClick={() => setLeaveModalOpen(false)}>
              Cancel
            </Button>
            <Button
              isLoading={leaveTeamMutation.isPending}
              onClick={() => leaveTeamMutation.mutate()}
              className="bg-hf-error hover:bg-hf-error text-white"
            >
              Leave Team
            </Button>
          </div>
        </div>
      </Modal>

    </div>
  );
};
