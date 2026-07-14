import React, { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { Lightbulb, Plus, ThumbsUp, ThumbsDown, Check, Trash2, Brain, MessageCircle, ShieldCheck } from 'lucide-react';
import { useProjectStore } from '@/stores/projectStore';
import { projectsApi } from '@/api/projects';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Input } from '@/components/ui/Input';
import { Modal } from '@/components/ui/Modal';
import { useAuthStore } from '@/stores/authStore';
import type { IdeaOut, VoteValue } from '@/types/project';
import type { ApiError } from '@/api/client';

interface IdeasBoardProps {
  isOwnerOrContributor: boolean;
}

const AssistantMessage: React.FC<{ content: string }> = ({ content }) => {
  const clean = content.replace(/<think>[\s\S]*?<\/think>\s*/gi, '').trim();
  return <div className="flex flex-col gap-1.5 leading-relaxed">{clean.split('\n').filter(Boolean).map((line, index) => {
    const heading = line.match(/^#{1,3}\s+(.+)/) || line.match(/^\*\*(.+)\*\*$/);
    if (heading) return <h5 key={index} className="font-bold text-hf-text-primary mt-2">{heading[1]}</h5>;
    if (/^(?:[-•]|\d+\.)\s+/.test(line)) return <div key={index} className="flex gap-2"><span className="text-hf-accent-end">•</span><span>{line.replace(/^(?:[-•]|\d+\.)\s+/, '')}</span></div>;
    return <p key={index}>{line.replace(/\*\*(.*?)\*\*/g, '$1')}</p>;
  })}</div>;
};

export const IdeasBoard: React.FC<IdeasBoardProps> = ({ isOwnerOrContributor }) => {
  const queryClient = useQueryClient();
  const { user } = useAuthStore();
  const { project, ideas } = useProjectStore();

  const [addModalOpen, setAddModalOpen] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [targetUsersInput, setTargetUsersInput] = useState('');
  const [mvpFeaturesInput, setMvpFeaturesInput] = useState('');
  const [creationMode, setCreationMode] = useState<'manual' | 'guided'>('manual');
  const [guidedMessage, setGuidedMessage] = useState('');
  const [chatIdea, setChatIdea] = useState<IdeaOut | null>(null);
  const [detailIdea, setDetailIdea] = useState<IdeaOut | null>(null);
  const [chatMessage, setChatMessage] = useState('');
  const [chatSessionId, setChatSessionId] = useState<string | null>(null);
  const [chatMessages, setChatMessages] = useState<any[]>([]);
  const [changeProposal, setChangeProposal] = useState<any | null>(null);

  // Mutations
  const createIdeaMutation = useMutation<IdeaOut, ApiError, any>({
    mutationFn: (data) => projectsApi.createIdea(project!.id, data),
    onSuccess: () => {
      toast.success('Idea added to board.');
      queryClient.invalidateQueries({ queryKey: ['project-ideas', project!.id] });
      resetForm();
      setAddModalOpen(false);
    },
    onError: (err) => toast.error(err.message || 'Failed to create idea.'),
  });

  const voteMutation = useMutation<IdeaOut, ApiError, { ideaId: number; vote: VoteValue }>({
    mutationFn: ({ ideaId, vote }) => projectsApi.voteOnIdea(project!.id, ideaId, vote),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['project-ideas', project!.id] });
    },
    onError: (err) => toast.error(err.message || 'Failed to submit vote.'),
  });

  const guidedMutation = useMutation<any, ApiError, string>({
    mutationFn: (message) => projectsApi.guidedIdea(project!.id, message),
    onSuccess: (proposal) => {
      setNewTitle(proposal.title || ''); setNewDesc(proposal.description || '');
      setTargetUsersInput((proposal.target_users || []).join(', ')); setMvpFeaturesInput((proposal.mvp_features || []).join(', '));
      setCreationMode('manual'); toast.success('Proposal drafted — review and submit it.');
    },
    onError: (err) => toast.error(err.message || 'The ideation assistant could not draft a proposal.'),
  });

  const chatMutation = useMutation<any, ApiError, void>({
    mutationFn: () => projectsApi.sendIdeaMessage(project!.id, chatIdea!.id, chatSessionId, chatMessage),
    onSuccess: (response) => { setChatMessages((items) => [...items, { role: 'user', content: chatMessage }, { role: 'assistant', content: response.message }]); setChatSessionId(response.session_id); setChatMessage(''); },
    onError: (err) => toast.error(err.message || 'Idea assistant is unavailable.'),
  });

  const proposeChangeMutation = useMutation<any, ApiError, void>({
    mutationFn: () => projectsApi.proposeIdeaChange(project!.id, chatIdea!.id, chatMessage),
    onSuccess: (result) => { setChangeProposal(result); setChatMessage(''); },
    onError: (err) => toast.error(err.message || 'Could not prepare a change proposal.'),
  });

  const applyChangeMutation = useMutation<IdeaOut, ApiError, void>({
    mutationFn: () => projectsApi.applyIdeaChange(project!.id, chatIdea!.id, changeProposal.proposal),
    onSuccess: (updated) => { setChangeProposal(null); setChatIdea(updated); setDetailIdea(updated); queryClient.invalidateQueries({ queryKey: ['project-ideas', project!.id] }); toast.success('Accepted changes and refreshed feasibility.'); },
    onError: (err) => toast.error(err.message || 'Could not apply the proposed changes.'),
  });

  useEffect(() => {
    if (!chatIdea || !project) return;
    projectsApi.getIdeaChatHistory(project.id, chatIdea.id).then((history) => {
      setChatSessionId(history.session_id || null); setChatMessages(history.messages || []); setChangeProposal(null);
    }).catch(() => { setChatSessionId(null); setChatMessages([]); });
  }, [chatIdea?.id, project?.id]);

  const acceptMutation = useMutation<IdeaOut, ApiError, number>({
    mutationFn: (ideaId) => projectsApi.updateIdeaStatus(project!.id, ideaId, 'accepted'),
    onSuccess: () => {
      toast.success('Idea accepted. Project description updated.');
      queryClient.invalidateQueries({ queryKey: ['project-ideas', project!.id] });
      queryClient.invalidateQueries({ queryKey: ['project-details', project!.id] });
    },
    onError: (err) => toast.error(err.message || 'Failed to accept idea.'),
  });

  const deleteMutation = useMutation<void, ApiError, number>({
    mutationFn: (ideaId) => projectsApi.deleteIdea(project!.id, ideaId),
    onSuccess: () => {
      toast.success('Idea deleted.');
      queryClient.invalidateQueries({ queryKey: ['project-ideas', project!.id] });
    },
    onError: (err) => toast.error(err.message || 'Failed to delete idea.'),
  });

  const resetForm = () => {
    setNewTitle('');
    setNewDesc('');
    setTargetUsersInput('');
    setMvpFeaturesInput('');
  };

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) {
      toast.error('Title is required');
      return;
    }
    const targets = targetUsersInput.split(',').map((x) => x.trim()).filter(Boolean);
    const mvps = mvpFeaturesInput.split(',').map((x) => x.trim()).filter(Boolean);
    
    createIdeaMutation.mutate({
      title: newTitle,
      description: newDesc,
      target_users: targets,
      mvp_features: mvps,
      source: 'manual',
    });
  };

  const handleVote = (ideaId: number, currentVote: boolean | undefined, type: 'up' | 'down') => {
    let nextVote: VoteValue = 'none';
    if (type === 'up') {
      nextVote = currentVote === true ? 'none' : 'up';
    } else {
      nextVote = currentVote === false ? 'none' : 'down';
    }
    voteMutation.mutate({ ideaId, vote: nextVote });
  };

  if (!project) return null;

  return (
    <div className="flex flex-col gap-6 select-none">
      
      {/* Header board */}
      <div className="flex justify-between items-center border-b border-hf-border/30 pb-4">
        <div className="flex flex-col gap-0.5">
          <h3 className="text-sm font-bold text-hf-text-primary flex items-center gap-2">
            <Lightbulb className="h-4.5 w-4.5 text-hf-accent-start" />
            Brainstorming Board ({ideas.length})
          </h3>
          <p className="text-[10px] text-hf-text-secondary leading-relaxed font-semibold">
            Propose project options, cast votes, and accept a winning MVP template scope.
          </p>
        </div>

        {isOwnerOrContributor && (
          <Button
            size="sm"
            onClick={() => setAddModalOpen(true)}
            leftIcon={<Plus className="h-4 w-4" />}
            className="text-xs font-bold py-1.5 px-3"
          >
            Add Idea
          </Button>
        )}
      </div>

      {/* Ideas Card Grid */}
      {ideas.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-16 border border-dashed border-hf-border/40 bg-hf-bg-secondary/10 rounded-2xl gap-3">
          <Lightbulb className="h-10 w-10 text-hf-text-tertiary" />
          <span className="text-xs text-hf-text-secondary font-bold">No ideas proposed yet.</span>
          {isOwnerOrContributor && (
            <Button size="sm" onClick={() => setAddModalOpen(true)}>
              Propose First Idea
            </Button>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {ideas.map((idea) => {
            const userVote = idea.votes[String(user?.id)]; // true = up, false = down, undefined = none
            const isAccepted = idea.status === 'accepted';
            return (
              <Card
                key={idea.id}
                padding="md"
                onClick={() => setDetailIdea(idea)}
                className={`flex flex-col gap-3.5 border relative cursor-pointer transition-all duration-200 ${
                  isAccepted
                    ? 'border-hf-success/40 bg-hf-success/5 shadow-hf-success/5'
                    : 'border-hf-border/30'
                }`}
              >
                {/* Header indicators */}
                <div className="flex justify-between items-start gap-4">
                  <div className="flex flex-col gap-0.5 min-w-0">
                    <h4 className="text-sm font-extrabold text-hf-text-primary leading-snug truncate">
                      {idea.title}
                    </h4>
                    
                    {/* Source badge */}
                    <div className="flex items-center gap-1.5 mt-1">
                      {idea.source === 'ai_generated' ? (
                        <Badge variant="success" size="sm" className="font-extrabold text-[8px] uppercase tracking-wider px-2 py-0.5 flex items-center gap-1 bg-hf-success/10 text-hf-success">
                          <Brain className="h-2.5 w-2.5" />
                          AI
                        </Badge>
                      ) : (
                        <Badge variant="default" size="sm" className="font-extrabold text-[8px] uppercase tracking-wider px-2 py-0.5 bg-hf-bg-tertiary/40 border border-hf-border/30 text-hf-text-secondary">
                          Manual
                        </Badge>
                      )}
                      {isAccepted && (
                        <Badge variant="success" size="sm" className="font-extrabold text-[8px] uppercase tracking-wider px-2 py-0.5">
                          Winner
                        </Badge>
                      )}
                      {idea.is_locked && <Badge variant="default" size="sm" className="text-[8px]">Locked</Badge>}
                    </div>
                  </div>

                  {/* Vote count tally */}
                  <div className="flex items-center gap-1 shrink-0 bg-hf-bg-tertiary/40 px-2 py-1 border border-hf-border/30 rounded-lg text-xs font-extrabold text-hf-text-primary">
                    Score: {idea.vote_score}
                  </div>
                </div>

                {/* Description */}
                <p className="text-xs text-hf-text-secondary leading-relaxed font-medium min-h-[48px] line-clamp-3">
                  {idea.description || 'No description provided.'}
                </p>

                {/* Target Users */}
                {idea.target_users.length > 0 && (
                  <div className="flex flex-col gap-1">
                    <span className="text-[9px] font-bold text-hf-text-tertiary uppercase tracking-wider">Target Users</span>
                    <div className="flex flex-wrap gap-1">
                      {idea.target_users.map((target, idx) => (
                        <Badge key={idx} variant="default" size="sm" className="text-[9px] font-semibold bg-hf-bg-secondary/40 text-hf-text-secondary border border-hf-border/20 px-2">
                          {target}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}
                {idea.feasibility?.verdict && (
                  <div className="text-[10px] text-hf-text-secondary flex items-center gap-1">
                    <ShieldCheck className="h-3 w-3 text-hf-success" /> Feasibility: <b>{idea.feasibility.verdict}</b>
                  </div>
                )}

                {/* Voting and Actions Bar */}
                <div className="flex items-center justify-between pt-3 border-t border-hf-border/20 mt-auto">
                  
                  {/* Upvote/Downvote buttons */}
                  <div className="flex items-center gap-2.5">
                    <button
                      type="button"
                      disabled={voteMutation.isPending}
                      onClick={() => handleVote(idea.id, userVote, 'up')}
                      className={`p-1.5 rounded transition-all duration-150 ${
                        userVote === true
                          ? 'text-hf-success bg-hf-success/10'
                          : 'text-hf-text-tertiary hover:text-hf-success hover:bg-hf-bg-tertiary/60'
                      }`}
                    >
                      <ThumbsUp className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      disabled={voteMutation.isPending}
                      onClick={() => handleVote(idea.id, userVote, 'down')}
                      className={`p-1.5 rounded transition-all duration-150 ${
                        userVote === false
                          ? 'text-hf-error bg-hf-error/10'
                          : 'text-hf-text-tertiary hover:text-hf-error hover:bg-hf-bg-tertiary/60'
                      }`}
                    >
                      <ThumbsDown className="h-4 w-4" />
                    </button>
                  </div>

                  {/* Accept / Delete buttons */}
                  {isOwnerOrContributor && (
                    <div className="flex items-center gap-1.5">
                      <button type="button" onClick={(e) => { e.stopPropagation(); setChatIdea(idea); }} className="p-1.5 rounded text-hf-text-tertiary hover:text-hf-accent-end" title="Chat with idea assistant"><MessageCircle className="h-4 w-4" /></button>
                      {!isAccepted && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={(e) => { e.stopPropagation(); acceptMutation.mutate(idea.id); }}
                          leftIcon={<Check className="h-3.5 w-3.5" />}
                          className="text-[10px] font-bold py-1 px-2.5 border-hf-border/40 hover:bg-hf-success/5 hover:text-hf-success hover:border-hf-success/30 transition-colors"
                        >
                          Accept
                        </Button>
                      )}
                      {project.status === 'IDEATING' && (
                        <button
                          type="button"
                          onClick={(e) => { e.stopPropagation(); deleteMutation.mutate(idea.id); }}
                          className="p-1.5 rounded text-hf-text-tertiary hover:text-hf-error hover:bg-hf-error/5 transition-colors"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  )}
                </div>

              </Card>
            );
          })}
        </div>
      )}

      {/* Add Idea Modal */}
      <Modal
        isOpen={addModalOpen}
        onClose={() => {
          resetForm();
          setAddModalOpen(false);
        }}
        title="Propose Project Idea"
        size="sm"
      >
        <form onSubmit={handleCreate} className="flex flex-col gap-4 text-xs select-none">
          <div className="flex gap-2">
            <Button type="button" size="sm" variant={creationMode === 'manual' ? 'primary' : 'secondary'} onClick={() => setCreationMode('manual')}>Manual</Button>
            <Button type="button" size="sm" variant={creationMode === 'guided' ? 'primary' : 'secondary'} onClick={() => setCreationMode('guided')}>Guided ideation</Button>
          </div>
          {creationMode === 'guided' && <div className="flex flex-col gap-2"><textarea rows={4} value={guidedMessage} onChange={(e) => setGuidedMessage(e.target.value)} placeholder="Describe the problem, users, and what you want to build…" className="w-full bg-hf-bg-tertiary/40 border border-hf-border rounded-xl p-3" /><Button type="button" isLoading={guidedMutation.isPending} onClick={() => guidedMutation.mutate(guidedMessage)}>Generate proposal</Button></div>}
          
          <Input
            label="Idea Title"
            placeholder="e.g. MediScan AI Mobile Scans"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
          />

          <div className="flex flex-col gap-1 w-full">
            <label className="font-semibold text-hf-text-secondary uppercase tracking-wider text-[10px]">
              Detailed Description
            </label>
            <textarea
              placeholder="Detail the core value, target market, and technical challenges solved..."
              rows={3}
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              className="w-full bg-hf-bg-tertiary/40 border border-hf-border text-xs text-hf-text-primary rounded-xl py-2 px-3 transition-all duration-200 outline-none focus:border-hf-accent-start/50 resize-none"
            />
          </div>

          <Input
            label="Target Users (comma separated)"
            placeholder="e.g. Patients, Doctors, Students"
            value={targetUsersInput}
            onChange={(e) => setTargetUsersInput(e.target.value)}
          />

          <Input
            label="MVP Features (comma separated)"
            placeholder="e.g. Auth, ML Scanner, Report PDF Export"
            value={mvpFeaturesInput}
            onChange={(e) => setMvpFeaturesInput(e.target.value)}
          />

          <div className="flex gap-3 justify-end mt-4 pt-4 border-t border-hf-border/30">
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                resetForm();
                setAddModalOpen(false);
              }}
            >
              Cancel
            </Button>
            <Button type="submit" isLoading={createIdeaMutation.isPending}>
              Submit Idea
            </Button>
          </div>

        </form>
      </Modal>
      <Modal isOpen={!!detailIdea} onClose={() => setDetailIdea(null)} title={detailIdea?.title || 'Idea details'} size="lg">
        {detailIdea && <div className="flex flex-col gap-5 text-xs"><section><h4 className="font-bold text-hf-text-primary mb-2">Project concept</h4><p className="whitespace-pre-wrap text-hf-text-secondary leading-relaxed">{detailIdea.description || 'No description supplied.'}</p></section><section className="grid grid-cols-1 sm:grid-cols-2 gap-3"><Card padding="sm"><b>Target users</b><p className="mt-1 text-hf-text-secondary">{detailIdea.target_users.join(', ') || 'Not specified'}</p></Card><Card padding="sm"><b>MVP features</b><p className="mt-1 text-hf-text-secondary">{detailIdea.mvp_features.join(', ') || 'Not specified'}</p></Card></section><section className="border-t border-hf-border/30 pt-4"><h4 className="font-bold text-hf-text-primary mb-3 flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-hf-success" /> Four-tier feasibility</h4><div className="grid gap-2"><Card padding="sm"><b>Rule & scope</b><p className="mt-1 text-hf-text-secondary">{detailIdea.feasibility?.rule_scope?.length ? JSON.stringify(detailIdea.feasibility.rule_scope) : 'No rule violations identified.'}</p></Card><Card padding="sm"><b>Time check</b><p className="mt-1 text-hf-text-secondary">{detailIdea.feasibility?.time ? `Estimated ${detailIdea.feasibility.time.total_estimated_hours ?? '?'}h; available ${detailIdea.feasibility.time.total_available_hours ?? '?'}h.` : 'Analysis pending.'}</p></Card><Card padding="sm"><b>Team skill gaps</b><p className="mt-1 text-hf-text-secondary">{detailIdea.feasibility?.team_skill_gaps?.join(', ') || 'No gaps identified.'}</p></Card><Card padding="sm"><b>Available external talent</b><p className="mt-1 text-hf-text-secondary">{detailIdea.feasibility?.external_talent?.length ? detailIdea.feasibility.external_talent.map((person: any) => `${person.name} (${person.matching_skills.join(', ')})`).join('; ') : 'No matching free agents found.'}</p></Card></div></section><Button onClick={() => setChatIdea(detailIdea)} leftIcon={<MessageCircle className="h-4 w-4" />}>Open idea assistant</Button></div>}
      </Modal>
      <Modal isOpen={!!chatIdea} onClose={() => setChatIdea(null)} title={chatIdea ? `${chatIdea.title} assistant` : 'Idea assistant'} size="lg">
        <div className="flex flex-col gap-3 text-xs"><p className="text-hf-text-secondary">Ask for research, validation, or a refinement. Use “Propose change” to receive a reviewable diff; nothing changes until you accept it.</p><div className="max-h-64 overflow-y-auto flex flex-col gap-2 pr-1">{chatMessages.length === 0 && <p className="text-hf-text-tertiary">No previous messages yet.</p>}{chatMessages.map((message, index) => <Card key={index} padding="sm" className={message.role === 'user' ? 'ml-8 bg-hf-accent-start/5 border-hf-accent-start/20' : 'mr-8 border-hf-border/40'}><span className="text-[10px] font-bold uppercase tracking-wider text-hf-text-tertiary">{message.role === 'user' ? 'You' : 'Idea assistant'}</span><div className="mt-1"><AssistantMessage content={message.content} /></div></Card>)}</div>{changeProposal && <Card padding="sm" className="border-hf-success/40"><b>Proposed changes</b><div className="mt-2 flex flex-col gap-2">{changeProposal.changes.map((change: any, index: number) => <div key={index}><span className="font-semibold">{change.field}</span><div className="grid grid-cols-2 gap-2 mt-1"><pre className="whitespace-pre-wrap bg-hf-error/5 p-2 rounded">- {JSON.stringify(change.before)}</pre><pre className="whitespace-pre-wrap bg-hf-success/5 p-2 rounded">+ {JSON.stringify(change.after)}</pre></div></div>)}</div><div className="flex gap-2 mt-3"><Button size="sm" onClick={() => applyChangeMutation.mutate()} isLoading={applyChangeMutation.isPending}>Accept changes</Button><Button size="sm" variant="secondary" onClick={() => setChangeProposal(null)}>Discard</Button></div></Card>}<textarea rows={3} value={chatMessage} onChange={(e) => setChatMessage(e.target.value)} placeholder="Ask how to refine or validate this idea…" className="w-full bg-hf-bg-tertiary/40 border border-hf-border rounded-xl p-3" /><div className="flex gap-2"><Button isLoading={chatMutation.isPending} disabled={!chatMessage.trim()} onClick={() => chatMutation.mutate()}>Ask assistant</Button>{!chatIdea?.is_locked && <Button variant="secondary" isLoading={proposeChangeMutation.isPending} disabled={!chatMessage.trim()} onClick={() => proposeChangeMutation.mutate()}>Propose change</Button>}</div></div>
      </Modal>

    </div>
  );
};
