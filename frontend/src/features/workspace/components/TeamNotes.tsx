import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { FileText, Save, History, RefreshCw, AlertTriangle } from 'lucide-react';
import { useProjectStore } from '@/stores/projectStore';
import { projectsApi } from '@/api/projects';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Modal } from '@/components/ui/Modal';
import { Badge } from '@/components/ui/Badge';
import type { NotesOut, NotesVersionSummary } from '@/types/project';
import type { ApiError } from '@/api/client';

interface TeamNotesProps {
  isOwnerOrContributor: boolean;
}

export const TeamNotes: React.FC<TeamNotesProps> = ({ isOwnerOrContributor }) => {
  const queryClient = useQueryClient();
  const { project, notes, setNotes } = useProjectStore();

  const [localContent, setLocalContent] = useState('');
  const [historyModalOpen, setHistoryModalOpen] = useState(false);
  const [conflictModalOpen, setConflictModalOpen] = useState(false);
  const [conflictDetails, setConflictDetails] = useState<{
    latestVersion: number;
    currentContent: string;
    editedBy: string | null;
  } | null>(null);

  // Fetch Notes Query
  const { data: notesData, isLoading, refetch } = useQuery<NotesOut, ApiError>({
    queryKey: ['project-notes', project?.id],
    queryFn: () => projectsApi.getNotes(project!.id),
    enabled: !!project?.id,
  });

  // Notes history Query
  const { data: history = [], refetch: refetchHistory } = useQuery<NotesVersionSummary[], ApiError>({
    queryKey: ['project-notes-history', project?.id],
    queryFn: () => projectsApi.getNotesHistory(project!.id),
    enabled: !!project?.id && historyModalOpen,
  });

  // Sync store notes when query data updates
  useEffect(() => {
    if (notesData) {
      setNotes(notesData);
      setLocalContent(notesData.content);
    }
  }, [notesData, setNotes]);

  // Update notes mutation
  const saveMutation = useMutation<NotesOut, ApiError, { content: string; version: number }>({
    mutationFn: ({ content, version }) => projectsApi.updateNotes(project!.id, content, version),
    onSuccess: (updatedNote) => {
      toast.success('Notes saved successfully.');
      setNotes(updatedNote);
      setLocalContent(updatedNote.content);
      queryClient.invalidateQueries({ queryKey: ['project-notes', project!.id] });
    },
    onError: (err: any) => {
      if (err.status === 409) {
        // Concurrency conflict detected!
        setConflictDetails({
          latestVersion: err.detail?.latest_version || notes?.version || 1,
          currentContent: err.detail?.current_content || '',
          editedBy: err.detail?.edited_by || 'Another teammate',
        });
        setConflictModalOpen(true);
      } else {
        toast.error(err.message || 'Failed to save notes.');
      }
    },
  });

  const handleSave = () => {
    if (!notes) return;
    saveMutation.mutate({ content: localContent, version: notes.version });
  };

  const handleResolveConflict = (resolution: 'overwrite' | 'discard' | 'merge') => {
    if (!conflictDetails || !notes) return;
    
    setConflictModalOpen(false);
    
    if (resolution === 'overwrite') {
      // Save with forced latest version
      saveMutation.mutate({ content: localContent, version: conflictDetails.latestVersion });
    } else if (resolution === 'discard') {
      // Discard local and fetch latest
      refetch();
    } else if (resolution === 'merge') {
      // Simple visual diff append merge
      const merged = `<<<<<<< LOCAL EDITS\n${localContent}\n=======\n${conflictDetails.currentContent}\n>>>>>>> REMOTE EDITS`;
      setLocalContent(merged);
      // Update local notes version tracking to latest version so they can save successfully next
      setNotes({
        ...notes,
        version: conflictDetails.latestVersion,
      });
      toast.info('Merged conflicts. Review and hit Save to commit.');
    }
    setConflictDetails(null);
  };

  const openHistory = () => {
    setHistoryModalOpen(true);
    refetchHistory();
  };

  if (isLoading) {
    return (
      <div className="flex flex-col gap-4 py-8 justify-center items-center">
        <RefreshCw className="h-6 w-6 text-hf-accent-start animate-spin" />
        <span className="text-xs text-hf-text-secondary font-bold">Connecting notes board...</span>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 select-none h-full">
      
      {/* Action Header */}
      <div className="flex justify-between items-center border-b border-hf-border/30 pb-4">
        <div className="flex flex-col gap-0.5">
          <h3 className="text-sm font-bold text-hf-text-primary flex items-center gap-2">
            <FileText className="h-4.5 w-4.5 text-hf-accent-start" />
            Collaborative Notes Workspace
          </h3>
          <p className="text-[10px] text-hf-text-secondary leading-relaxed font-semibold">
            {notes && notes.edited_by_display_name
              ? `Last edited by @${notes.edited_by_display_name} (v${notes.version})`
              : 'Write down project designs, credentials, and reference credentials.'}
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Button
            variant="secondary"
            size="sm"
            onClick={openHistory}
            leftIcon={<History className="h-4 w-4" />}
            className="text-xs font-bold py-1.5 px-3"
          >
            History
          </Button>
          {isOwnerOrContributor && (
            <Button
              size="sm"
              disabled={saveMutation.isPending || !notes || localContent === notes.content}
              onClick={handleSave}
              leftIcon={<Save className="h-4 w-4" />}
              className="text-xs font-bold py-1.5 px-3"
            >
              Save Notes
            </Button>
          )}
        </div>
      </div>

      {/* Editor Body */}
      <Card padding="none" className="border border-hf-border/30 rounded-2xl flex-1 flex flex-col min-h-[400px] overflow-hidden">
        <textarea
          disabled={!isOwnerOrContributor}
          placeholder={
            isOwnerOrContributor
              ? 'Start writing down project drafts, endpoints description, API schemas, or ideas board details...'
              : 'Notes workspace is read-only for view-only memberships.'
          }
          value={localContent}
          onChange={(e) => setLocalContent(e.target.value)}
          className="w-full h-full min-h-[400px] bg-hf-bg-secondary/20 p-5 text-sm font-medium leading-relaxed text-hf-text-primary outline-none resize-none placeholder:text-hf-text-tertiary/60"
        />
      </Card>

      {/* Version conflict warning Modal */}
      <Modal
        isOpen={conflictModalOpen}
        onClose={() => setConflictModalOpen(false)}
        title="Notes Out of Sync Conflict"
        size="sm"
      >
        <div className="flex flex-col gap-4 text-xs select-none">
          <div className="flex items-start gap-3 p-4 rounded-xl border border-hf-error/20 bg-hf-error/5 text-hf-error font-semibold leading-relaxed">
            <AlertTriangle className="h-6 w-6 shrink-0 text-hf-error mt-0.5" />
            <div className="flex flex-col gap-0.5">
              <span>Collision Conflict Detected!</span>
              <span className="text-[10px] text-hf-error/80 leading-normal">
                {conflictDetails?.editedBy} committed v{conflictDetails?.latestVersion} edits while you were drafting.
              </span>
            </div>
          </div>

          <p className="text-hf-text-secondary leading-relaxed font-semibold">
            Choose how to resolve this collision conflict:
          </p>

          <div className="flex flex-col gap-2 mt-2">
            <Button
              variant="secondary"
              onClick={() => handleResolveConflict('merge')}
              className="w-full text-left justify-start font-bold py-2.5 px-3"
            >
              Merge & Review (Append local edits below remote changes)
            </Button>
            <Button
              variant="secondary"
              onClick={() => handleResolveConflict('overwrite')}
              className="w-full text-left justify-start font-bold py-2.5 px-3 hover:bg-hf-error hover:text-white"
            >
              Force Overwrite (Overwrite remote edits with my changes)
            </Button>
            <Button
              variant="secondary"
              onClick={() => handleResolveConflict('discard')}
              className="w-full text-left justify-start font-bold py-2.5 px-3"
            >
              Discard my Edits (Load the latest remote notes)
            </Button>
          </div>
        </div>
      </Modal>

      {/* History Version Modal */}
      <Modal
        isOpen={historyModalOpen}
        onClose={() => setHistoryModalOpen(false)}
        title="Notes Version History"
        size="sm"
      >
        <div className="flex flex-col gap-3 max-h-[400px] overflow-y-auto pr-1 text-xs select-none">
          {history.length === 0 ? (
            <span className="text-hf-text-tertiary text-center py-6 font-semibold">No version logs found.</span>
          ) : (
            history.map((h) => (
              <div key={h.version} className="p-3.5 bg-hf-bg-tertiary/40 border border-hf-border/30 rounded-xl flex flex-col gap-2">
                <div className="flex justify-between items-center">
                  <Badge variant="default" size="sm" className="font-extrabold px-2.5 bg-hf-bg-tertiary">
                    Version {h.version}
                  </Badge>
                  <span className="text-[10px] text-hf-text-tertiary font-bold">
                    {new Date(h.created_at).toLocaleString()}
                  </span>
                </div>
                <div className="flex flex-col gap-0.5">
                  <span className="text-[10px] font-bold text-hf-text-secondary">Edited by: @{h.edited_by_display_name || 'Teammate'}</span>
                  <p className="text-[10px] text-hf-text-tertiary leading-relaxed font-semibold italic truncate mt-1">
                    "{h.preview || 'Empty content'}"
                  </p>
                </div>
              </div>
            ))
          )}
        </div>
      </Modal>

    </div>
  );
};
