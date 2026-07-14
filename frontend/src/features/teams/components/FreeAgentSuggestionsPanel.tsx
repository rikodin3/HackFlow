import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { toast } from 'sonner';
import { UserPlus, Copy, Check, Info, Sparkles } from 'lucide-react';
import { matchingApi } from '@/api/matching';
import { ApiError } from '@/api/client';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Skeleton } from '@/components/ui/Skeleton';
import { EmptyState } from '@/components/ui/EmptyState';

interface FreeAgentSuggestionsPanelProps {
  teamId: number;
  roleKey?: string;
  hackathonKey?: string;
}

const formatScore = (value: number) => `${Math.round(value * 100)}%`;

export const FreeAgentSuggestionsPanel: React.FC<FreeAgentSuggestionsPanelProps> = ({
  teamId,
  roleKey,
  hackathonKey,
}) => {
  const [copiedId, setCopiedId] = React.useState<number | null>(null);

  const { data: suggestions = [], isLoading, error } = useQuery<any[], ApiError>({
    queryKey: ['free-agents', teamId, roleKey, hackathonKey],
    queryFn: () => matchingApi.suggestFreeAgents(teamId, roleKey, hackathonKey, 10),
    enabled: Boolean(roleKey),
  });

  const handleCopyUserId = (userId: number) => {
    navigator.clipboard.writeText(String(userId));
    setCopiedId(userId);
    toast.success(`Copied user ID ${userId} to clipboard.`);
    setTimeout(() => setCopiedId(null), 2000);
  };

  if (!roleKey) return null;

  return (
    <Card glass padding="sm" className="border border-hf-border-glow/20 mt-4 flex flex-col gap-4">
      {/* Header */}
      <div className="flex justify-between items-center border-b border-hf-border/20 pb-3">
        <div className="flex items-center gap-2">
          <UserPlus className="h-4.5 w-4.5 text-hf-accent-start animate-bounce" />
          <div className="flex flex-col">
            <h4 className="text-xs font-extrabold text-hf-text-primary">
              Suggested Free Agents
            </h4>
            <span className="text-[10px] text-hf-text-tertiary font-bold uppercase tracking-wider">
              Role Focus: {roleKey.replace(/_/g, ' ')}
            </span>
          </div>
        </div>
      </div>

      {isLoading ? (
        <div className="flex flex-col gap-3 py-4">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      ) : error ? (
        <div className="text-center py-4 text-hf-error text-[11px] font-semibold">
          Failed to load free agents: {error.message || 'Unknown error'}
        </div>
      ) : suggestions.length === 0 ? (
        <EmptyState
          icon={UserPlus}
          title="No candidates found"
          description="There are currently no free agents matching this role's semantic requirement."
          minHeight="min-h-[140px]"
          glass={false}
          className="border border-dashed border-hf-border/20 py-6"
        />
      ) : (
        <div className="flex flex-col gap-4">
          {suggestions.map((agent) => (
            <div
              key={agent.user_id}
              className="p-4 rounded-xl border border-hf-border/30 bg-hf-bg-tertiary/20 flex flex-col gap-3 transition-all duration-200 hover:border-hf-border-glow/30"
            >
              {/* Header Info */}
              <div className="flex justify-between items-start gap-4">
                <div className="flex flex-col gap-0.5">
                  <span className="text-xs font-extrabold text-hf-text-primary">
                    {agent.display_name}
                  </span>
                  <span className="text-[10px] text-hf-text-tertiary font-bold">
                    Suggested Role: {agent.suggested_role}
                  </span>
                </div>

                <Badge variant="success" size="sm" className="font-extrabold text-[9px] px-2 py-0.5 shrink-0 bg-hf-success/15 border-hf-success/30 text-hf-success">
                  {formatScore(agent.fit_score)} Match
                </Badge>
              </div>

              {/* Matching Reasons */}
              {agent.reasons && agent.reasons.length > 0 && (
                <div className="flex flex-col gap-1">
                  <span className="text-[9px] font-bold text-hf-text-tertiary uppercase tracking-wider flex items-center gap-1">
                    <Info className="h-3 w-3 text-hf-accent-start" />
                    Matching Rationale
                  </span>
                  <ul className="list-disc pl-4 text-[10px] text-hf-text-secondary font-medium leading-relaxed flex flex-col gap-0.5">
                    {agent.reasons.slice(0, 3).map((reason: string, rIdx: number) => (
                      <li key={rIdx}>{reason}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Evidence Signals */}
              {agent.evidence && agent.evidence.length > 0 && (
                <div className="flex flex-col gap-1 pt-1.5 border-t border-hf-border/10">
                  <span className="text-[9px] font-bold text-hf-text-tertiary uppercase tracking-wider flex items-center gap-1">
                    <Sparkles className="h-3 w-3 text-hf-accent-end animate-pulse" />
                    Verified Skills Ingested
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {agent.evidence.map((ev: string, eIdx: number) => (
                      <Badge
                        key={eIdx}
                        variant="default"
                        size="sm"
                        className="text-[9px] font-bold px-2 py-0.5 bg-hf-bg-tertiary/40 text-hf-text-secondary border border-hf-border/30"
                      >
                        {ev}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {/* Actions row */}
              <div className="flex items-center justify-between pt-2 border-t border-hf-border/10 mt-1">
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => handleCopyUserId(agent.user_id)}
                  leftIcon={copiedId === agent.user_id ? <Check className="h-3.5 w-3.5 text-hf-success" /> : <Copy className="h-3.5 w-3.5" />}
                  className="text-[10px] font-bold py-1 px-2.5"
                >
                  {copiedId === agent.user_id ? 'Copied' : 'Copy User ID'}
                </Button>

                <Button
                  size="sm"
                  variant="primary"
                  disabled
                  className="text-[10px] font-bold py-1 px-2.5 opacity-55 cursor-not-allowed"
                >
                  Invite coming soon
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
};
