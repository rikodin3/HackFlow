import React from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { BrainCircuit, RefreshCw, Calendar, AlertCircle } from 'lucide-react';
import { matchingApi } from '@/api/matching';
import { ApiError } from '@/api/client';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Skeleton } from '@/components/ui/Skeleton';
import { EmptyState } from '@/components/ui/EmptyState';

const formatScore = (value: number) => `${Math.round(value * 100)}%`;

const formatDate = (value: string | null) =>
  value ? new Date(value).toLocaleDateString() : 'Unknown';

const GithubIcon = (props: React.SVGProps<SVGSVGElement>) => (
  <svg viewBox="0 0 24 24" width="1em" height="1em" fill="currentColor" {...props}>
    <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />
  </svg>
);

export const SemanticProfilePanel: React.FC = () => {
  const queryClient = useQueryClient();

  const { data: profile, isLoading, error } = useQuery<any, ApiError>({
    queryKey: ['semantic-profile'],
    queryFn: () => matchingApi.getSemanticProfile(),
  });

  const refreshMutation = useMutation<any, ApiError, { include_github: boolean }>({
    mutationFn: (variables) =>
      matchingApi.refreshSemanticProfile({
        include_github: variables.include_github,
        max_repositories: 20,
      }),
    onSuccess: () => {
      toast.success('Semantic profile refreshed successfully.');
      queryClient.invalidateQueries({ queryKey: ['semantic-profile'] });
      queryClient.invalidateQueries({ queryKey: ['teams-that-need-me'] });
    },
    onError: (err) => {
      if (err.status === 412) {
        toast.error('Connect GitHub from Linked Accounts before using GitHub evidence.');
      } else {
        toast.error(err.message || 'Semantic profile refresh failed.');
      }
    },
  });

  if (isLoading) {
    return (
      <div className="flex flex-col gap-6">
        <div className="flex justify-between items-center pb-4 border-b border-hf-border/30">
          <div className="flex flex-col gap-1">
            <Skeleton className="h-6 w-48" />
            <Skeleton className="h-4 w-64" />
          </div>
          <div className="flex gap-2">
            <Skeleton className="h-9 w-32" />
            <Skeleton className="h-9 w-32" />
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card className="p-5 flex flex-col gap-4">
            <Skeleton className="h-5 w-40" />
            <Skeleton className="h-24 w-full" />
          </Card>
          <Card className="p-5 flex flex-col gap-4">
            <Skeleton className="h-5 w-40" />
            <Skeleton className="h-24 w-full" />
          </Card>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <EmptyState
        icon={AlertCircle}
        title="Failed to Load Semantic Profile"
        description={error.message || 'An error occurred while loading your profile skills.'}
      />
    );
  }

  // Group normalized skills by category
  const skillsByCategory = (profile?.normalized_skills || []).reduce(
    (acc: Record<string, any[]>, skill: any) => {
      const cat = skill.category || 'Other';
      if (!acc[cat]) acc[cat] = [];
      acc[cat].push(skill);
      return acc;
    },
    {}
  );

  return (
    <div className="flex flex-col gap-6 text-xs text-hf-text-secondary select-none">
      {/* Top action row */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 pb-4 border-b border-hf-border/30">
        <div className="flex flex-col gap-0.5">
          <h3 className="text-base font-extrabold text-hf-text-primary flex items-center gap-2">
            <BrainCircuit className="h-5 w-5 text-hf-accent-start" />
            Semantic Skill Matrix
          </h3>
          <p className="text-[11px] text-hf-text-tertiary">
            Generated via LLM ingestion of your hackathon profiles, linked GitHub repositories, and platform history.
          </p>
        </div>
        
        <div className="flex flex-wrap gap-2 shrink-0">
          <Button
            variant="secondary"
            size="sm"
            disabled={refreshMutation.isPending}
            onClick={() => refreshMutation.mutate({ include_github: false })}
            leftIcon={<RefreshCw className={`h-3.5 w-3.5 ${refreshMutation.isPending && !refreshMutation.variables?.include_github ? 'animate-spin' : ''}`} />}
            className="text-[11px] font-bold"
          >
            Refresh from Profile
          </Button>
          <Button
            variant="primary"
            size="sm"
            disabled={refreshMutation.isPending}
            onClick={() => refreshMutation.mutate({ include_github: true })}
            leftIcon={<GithubIcon className="h-3.5 w-3.5" />}
            className="text-[11px] font-bold"
          >
            {refreshMutation.isPending && refreshMutation.variables?.include_github ? (
              <RefreshCw className="h-3.5 w-3.5 animate-spin mr-1.5" />
            ) : null}
            Refresh with GitHub
          </Button>
        </div>
      </div>

      {/* Grid: Left: Normalized Skills, Right: Clusters/Embeddings */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Normalized Skills list */}
        <div className="lg:col-span-2 flex flex-col gap-4">
          <div className="flex flex-col gap-1">
            <h4 className="text-xs font-bold text-hf-text-primary uppercase tracking-wider">
              Normalized Core Skills
            </h4>
            <span className="text-[10px] text-hf-text-tertiary font-medium">
              Consolidated competencies mapped to standardized technical concepts.
            </span>
          </div>

          {Object.keys(skillsByCategory).length === 0 ? (
            <Card padding="md" className="border border-hf-border/30 text-center py-8">
              <span className="text-hf-text-tertiary font-semibold">No normalized skills analyzed yet. Click refresh to begin.</span>
            </Card>
          ) : (
            <div className="flex flex-col gap-4">
              {Object.entries(skillsByCategory).map(([category, skills]) => (
                <Card
                  key={category}
                  padding="sm"
                  className="border border-hf-border/20 bg-hf-bg-secondary/40 flex flex-col gap-3"
                >
                  <h5 className="text-[11px] font-extrabold text-hf-accent-end uppercase tracking-wider border-b border-hf-border/10 pb-1.5">
                    {category}
                  </h5>

                  <div className="flex flex-col gap-2">
                    {(skills as any[]).map((skill: any, idx: number) => (
                      <div
                        key={idx}
                        className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-2 bg-hf-bg-tertiary/20 rounded-xl hover:bg-hf-bg-tertiary/40 transition-all duration-200"
                      >
                        <div className="flex flex-col gap-1 min-w-0">
                          <span className="font-extrabold text-hf-text-primary text-[11px]">
                            {skill.concept}
                          </span>
                          {skill.tools && skill.tools.length > 0 && (
                            <div className="flex flex-wrap gap-1">
                              {skill.tools.map((tool: string, tIdx: number) => (
                                <Badge
                                  key={tIdx}
                                  variant="default"
                                  size="sm"
                                  className="text-[9px] px-1.5 py-0 bg-hf-bg-tertiary/50 border-hf-border/20 text-hf-text-secondary"
                                >
                                  {tool}
                                </Badge>
                              ))}
                            </div>
                          )}
                        </div>

                        <div className="flex items-center gap-3 shrink-0 self-end sm:self-auto">
                          <div className="flex flex-col items-end gap-0.5">
                            <span className="text-[10px] text-hf-text-tertiary font-bold uppercase tracking-wider">
                              Evidence
                            </span>
                            <span className="font-bold text-hf-text-primary">
                              {skill.evidence_count} source{skill.evidence_count !== 1 ? 's' : ''}
                            </span>
                          </div>

                          <div className="flex flex-col items-end gap-0.5 min-w-[50px]">
                            <span className="text-[10px] text-hf-text-tertiary font-bold uppercase tracking-wider">
                              Score
                            </span>
                            <span className="font-extrabold text-hf-accent-end">
                              {formatScore(skill.weighted_score)}
                            </span>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>

        {/* Skill clusters list */}
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-1">
            <h4 className="text-xs font-bold text-hf-text-primary uppercase tracking-wider">
              Semantic Vectors
            </h4>
            <span className="text-[10px] text-hf-text-tertiary font-medium">
              Multi-dimensional vector groupings used in hierarchical search.
            </span>
          </div>

          {(profile?.vectors || []).length === 0 ? (
            <Card padding="md" className="border border-hf-border/30 text-center py-8">
              <span className="text-hf-text-tertiary font-semibold">No vectors indexed.</span>
            </Card>
          ) : (
            <div className="flex flex-col gap-2.5 max-h-[500px] overflow-y-auto pr-1">
              {(profile.vectors || []).map((vector: any) => (
                <div
                  key={vector.id}
                  className="p-3 border border-hf-border/30 bg-hf-bg-tertiary/20 rounded-xl flex justify-between items-start gap-3"
                >
                  <div className="flex flex-col gap-0.5 min-w-0">
                    <span className="font-bold text-hf-text-primary truncate">
                      {vector.skill_cluster_label}
                    </span>
                    <span className="text-[9px] text-hf-text-tertiary font-bold uppercase tracking-wider">
                      {vector.vector_type} • {vector.category || 'N/A'}
                    </span>
                  </div>
                  <Badge variant="info" size="sm" className="font-extrabold text-[9px] px-2 py-0.5 shrink-0">
                    {formatScore(vector.weighted_score)}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Bottom section: Skill Evidence Table */}
      <div className="flex flex-col gap-3 mt-4 border-t border-hf-border/30 pt-6">
        <div className="flex flex-col gap-0.5 mb-2">
          <h4 className="text-xs font-bold text-hf-text-primary uppercase tracking-wider">
            Ingestion Evidence Logs
          </h4>
          <span className="text-[10px] text-hf-text-tertiary font-medium">
            Verifiable source signals backing up normalized skill ratings, adjusted for temporal decay.
          </span>
        </div>

        {(!profile?.evidence || profile.evidence.length === 0) ? (
          <Card padding="md" className="border border-hf-border/30 text-center py-8">
            <span className="text-hf-text-tertiary font-semibold">No ingestion history found.</span>
          </Card>
        ) : (
          <div className="overflow-x-auto border border-hf-border/40 rounded-xl">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-hf-bg-tertiary/40 border-b border-hf-border/40 text-hf-text-tertiary font-bold">
                  <th className="p-3">Skill Signal</th>
                  <th className="p-3">Standard mapping</th>
                  <th className="p-3">Source Ref / Repo</th>
                  <th className="p-3">Weight</th>
                  <th className="p-3">Score</th>
                  <th className="p-3 text-right">Last Observed</th>
                </tr>
              </thead>
              <tbody>
                {profile.evidence.map((ev: any) => (
                  <tr
                    key={ev.id}
                    className="border-b border-hf-border/20 hover:bg-hf-bg-tertiary/10 transition-colors text-hf-text-secondary"
                  >
                    <td className="p-3">
                      <div className="flex items-center gap-1.5">
                        <Badge variant="default" size="sm" className="font-bold text-[9px] uppercase tracking-wider px-2 py-0.5 bg-hf-bg-tertiary/60 border-hf-border/30">
                          {ev.source_type}
                        </Badge>
                        <span className="font-extrabold text-hf-text-primary">{ev.raw_skill}</span>
                      </div>
                    </td>
                    <td className="p-3">
                      <div className="flex flex-col">
                        <span>{ev.concept}</span>
                        <span className="text-[9px] text-hf-text-tertiary font-semibold">{ev.category}</span>
                      </div>
                    </td>
                    <td className="p-3 max-w-[200px] truncate font-mono text-[10px]" title={ev.source_ref}>
                      {ev.source_ref}
                    </td>
                    <td className="p-3 text-hf-text-tertiary font-semibold">
                      {Math.round(ev.recency_weight * 100)}%
                    </td>
                    <td className="p-3 font-extrabold text-hf-text-primary">
                      {formatScore(ev.weighted_score)}
                    </td>
                    <td className="p-3 text-right text-hf-text-tertiary">
                      <div className="flex items-center justify-end gap-1 text-[10px]">
                        <Calendar className="h-3 w-3 shrink-0" />
                        <span>{formatDate(ev.observed_at)}</span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
