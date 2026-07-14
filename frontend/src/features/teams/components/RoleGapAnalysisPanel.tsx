import React, { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Target, AlertCircle, Sparkles, RefreshCw, CheckCircle, HelpCircle } from 'lucide-react';
import { matchingApi } from '@/api/matching';
import { ApiError } from '@/api/client';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Skeleton } from '@/components/ui/Skeleton';
import { FreeAgentSuggestionsPanel } from './FreeAgentSuggestionsPanel';

interface RoleGapAnalysisPanelProps {
  teamId: number;
  hackathonKey?: string;
  isOwner: boolean;
}

const formatScore = (value: number) => `${Math.round(value * 100)}%`;

export const RoleGapAnalysisPanel: React.FC<RoleGapAnalysisPanelProps> = ({
  teamId,
  hackathonKey,
  isOwner,
}) => {
  const [selectedRoleKey, setSelectedRoleKey] = useState<string | null>(null);

  const analyzeMutation = useMutation<any[], ApiError, void>({
    mutationFn: () => matchingApi.analyzeTeamRoleGaps(teamId, hackathonKey),
    onSuccess: () => {
      // Clear suggestions selected role when running a fresh analysis
      setSelectedRoleKey(null);
    },
  });

  const handleAnalyze = () => {
    analyzeMutation.mutate();
  };

  const gaps = analyzeMutation.data || [];

  return (
    <Card padding="md" className="border border-hf-border/30 w-full select-none text-xs">
      <div className="flex flex-col gap-4">
        
        {/* Header */}
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 border-b border-hf-border/20 pb-3">
          <div className="flex items-center gap-2">
            <Target className="h-4.5 w-4.5 text-hf-accent-start animate-pulse" />
            <div className="flex flex-col">
              <h3 className="text-sm font-extrabold text-hf-text-primary">
                Semantic Role Gap Analysis
              </h3>
              <p className="text-[10px] text-hf-text-tertiary">
                Evaluate your team's skills against standard roles using AI hierarchical embeddings.
              </p>
            </div>
          </div>
          
          <Button
            size="sm"
            onClick={handleAnalyze}
            isLoading={analyzeMutation.isPending}
            leftIcon={<RefreshCw className={`h-3.5 w-3.5 ${analyzeMutation.isPending ? 'animate-spin' : ''}`} />}
            className="text-[11px] font-bold"
          >
            {gaps.length > 0 ? 'Re-Analyze Role Gaps' : 'Analyze Role Gaps'}
          </Button>
        </div>

        {/* Content States */}
        {analyzeMutation.isPending ? (
          <div className="flex flex-col gap-3 py-4">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : analyzeMutation.isIdle && gaps.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-6 text-center text-hf-text-secondary">
            <HelpCircle className="h-8 w-8 text-hf-text-tertiary mb-2" />
            <span className="font-bold">No gap data analyzed yet.</span>
            <p className="text-[10px] text-hf-text-tertiary mt-1 max-w-xs leading-normal">
              Click the button above to run vector matching algorithms across recruiting criteria and active member profiles.
            </p>
          </div>
        ) : analyzeMutation.isError ? (
          <div className="flex items-center gap-2 text-hf-error p-3 bg-hf-error/5 border border-hf-error/20 rounded-xl">
            <AlertCircle className="h-4.5 w-4.5 shrink-0" />
            <span className="font-semibold">
              {(analyzeMutation.error as ApiError).message || 'Failed to complete gap matching analysis.'}
            </span>
          </div>
        ) : gaps.length === 0 ? (
          <div className="text-center py-4 text-hf-text-tertiary font-semibold">
            Analysis complete: No role requirements have been initialized for this team yet.
          </div>
        ) : (
          <div className="flex flex-col gap-4">
            {/* Gaps List Table */}
            <div className="overflow-x-auto border border-hf-border/40 rounded-xl">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="bg-hf-bg-tertiary/40 border-b border-hf-border/40 text-hf-text-tertiary font-bold">
                    <th className="p-3">Role Archetype</th>
                    <th className="p-3">Status</th>
                    <th className="p-3">Best Match Score</th>
                    <th className="p-3">Min Threshold</th>
                    <th className="p-3">Key Match Insights</th>
                    {isOwner && <th className="p-3 text-right">Teammate Finder</th>}
                  </tr>
                </thead>
                <tbody>
                  {gaps.map((gap) => {
                    const isUnfilled = gap.status === 'UNFILLED';
                    const isSelected = selectedRoleKey === gap.role_key;
                    return (
                      <tr
                        key={gap.role_key}
                        className={`border-b border-hf-border/20 transition-colors text-hf-text-secondary ${isSelected ? 'bg-hf-accent-start/5' : 'hover:bg-hf-bg-tertiary/10'}`}
                      >
                        <td className="p-3">
                          <span className="font-extrabold text-hf-text-primary">{gap.role_name}</span>
                        </td>
                        <td className="p-3">
                          <Badge variant={isUnfilled ? 'error' : 'success'} size="sm" className="font-bold text-[9px] uppercase tracking-wider px-2 py-0.5">
                            {gap.status}
                          </Badge>
                        </td>
                        <td className="p-3 font-extrabold text-hf-text-primary">
                          {gap.best_score > 0 ? formatScore(gap.best_score) : '0%'}
                        </td>
                        <td className="p-3 text-hf-text-tertiary font-semibold">
                          {formatScore(gap.minimum_fit_score)}
                        </td>
                        <td className="p-3 max-w-[240px]">
                          {gap.reasons && gap.reasons.length > 0 ? (
                            <ul className="list-disc pl-3 text-[10px] leading-relaxed text-hf-text-secondary flex flex-col gap-0.5 font-medium">
                              {gap.reasons.slice(0, 2).map((reason: string, rIdx: number) => (
                                <li key={rIdx}>{reason}</li>
                              ))}
                            </ul>
                          ) : (
                            <span className="text-[10px] text-hf-text-tertiary font-semibold">No analysis logs.</span>
                          )}
                        </td>
                        {isOwner && (
                          <td className="p-3 text-right">
                            {isUnfilled ? (
                              <Button
                                size="sm"
                                variant={isSelected ? 'primary' : 'secondary'}
                                onClick={() => setSelectedRoleKey(isSelected ? null : gap.role_key)}
                                leftIcon={<Sparkles className="h-3.5 w-3.5" />}
                                className="text-[10px] font-bold py-1 px-2.5"
                              >
                                {isSelected ? 'Hiding Agents' : 'Find Free Agents'}
                              </Button>
                            ) : (
                              <div className="flex justify-end items-center gap-1 text-[10px] text-hf-success font-bold pr-2.5">
                                <CheckCircle className="h-3.5 w-3.5" />
                                <span>Filled</span>
                              </div>
                            )}
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* Free Agent Suggestions Drawer (Visible if a role is selected) */}
            {selectedRoleKey && (
              <FreeAgentSuggestionsPanel
                teamId={teamId}
                roleKey={selectedRoleKey}
                hackathonKey={hackathonKey}
              />
            )}
          </div>
        )}
      </div>
    </Card>
  );
};
