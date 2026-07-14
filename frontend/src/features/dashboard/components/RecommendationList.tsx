import React from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router';
import { Sparkles, Compass, AlertCircle } from 'lucide-react';
import { api, ApiError } from '@/api/client';
import type { RecommendationOut } from '@/types/recommendation';
import { RecommendationCard } from './RecommendationCard';
import { Skeleton } from '@/components/ui/Skeleton';
import { Button } from '@/components/ui/Button';

export const RecommendationList: React.FC = () => {
  const navigate = useNavigate();

  const { data, isLoading, error, refetch } = useQuery<RecommendationOut, ApiError>({
    queryKey: ['recommendations', 'latest'],
    queryFn: () => api.get<RecommendationOut>('/recommendations/latest'),
    retry: false, // Don't retry infinitely on 404
  });

  const queryClient = useQueryClient();

  const { mutate: runRecommendations, isPending: isRunning } = useMutation({
    mutationFn: () => api.post('/recommendations/run'),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['recommendations'] });
    },
  });

  if (isLoading) {
    return (
      <div className="flex flex-col gap-4">
        <Skeleton className="h-4 w-40 rounded" />
        <Skeleton className="h-[180px] w-full rounded-2xl" />
        <Skeleton className="h-[180px] w-full rounded-2xl" />
      </div>
    );
  }

  if (error) {
    const is404 = error.status === 404;

    if (is404) {
      return (
        <div className="flex flex-col items-center justify-center p-8 text-center border border-dashed border-hf-border rounded-2xl bg-hf-bg-secondary/40 min-h-[300px] select-none">
          <div className="h-14 w-14 rounded-full bg-hf-accent-start/10 flex items-center justify-center text-hf-accent-end shadow-md mb-4 animate-pulse">
            <Compass className="h-7 w-7" />
          </div>
          <h4 className="text-base font-bold text-hf-text-primary tracking-tight">
            No Recommendations Found
          </h4>
          <p className="text-xs text-hf-text-secondary leading-relaxed max-w-sm mt-2">
            Personalized hackathon suggestions are computed once you complete onboarding and select your stack.
          </p>
          <Button
            variant="primary"
            onClick={() => runRecommendations()}
            disabled={isRunning}
            className="mt-5"
            leftIcon={<Sparkles className="h-4 w-4" />}
          >
            {isRunning ? 'Generating...' : 'Generate Matches'}
          </Button>
        </div>
      );
    }

    return (
      <div className="flex flex-col items-center justify-center p-8 text-center border border-hf-error/25 rounded-2xl bg-hf-error/5 min-h-[250px] select-none">
        <div className="h-12 w-12 rounded-full bg-hf-error/10 flex items-center justify-center text-hf-error mb-3">
          <AlertCircle className="h-6 w-6" />
        </div>
        <h4 className="text-sm font-bold text-hf-text-primary">
          Unable to Load Recommendations
        </h4>
        <p className="text-xs text-hf-text-secondary mt-1">
          {error.message || 'An error occurred while fetching your suggestions.'}
        </p>
        <Button variant="secondary" onClick={() => refetch()} className="mt-4 shrink-0">
          Try Again
        </Button>
      </div>
    );
  }

  const list = data?.result_json?.recommendations || [];

  if (list.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-8 text-center border border-dashed border-hf-border rounded-2xl bg-hf-bg-secondary/40 min-h-[250px] select-none">
        <div className="h-12 w-12 rounded-full bg-hf-bg-tertiary flex items-center justify-center text-hf-text-tertiary mb-3">
          <Compass className="h-6 w-6" />
        </div>
        <h4 className="text-sm font-bold text-hf-text-primary">
          No matches found
        </h4>
        <p className="text-xs text-hf-text-secondary mt-1">
          We computed matches but none fit your specific onboarding stack. Consider editing your profile domains.
        </p>
        <Button variant="secondary" onClick={() => navigate('/profile')} className="mt-4">
          Edit Profile Domains
        </Button>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex justify-between items-center select-none">
        <h3 className="text-xl font-semibold tracking-tight text-hf-text-primary">
          Personalized Matches
        </h3>
        <span className="text-[10px] font-semibold text-hf-text-tertiary uppercase tracking-wider">
          Model: {data?.model_version || 'LangGraph Hybrid'}
        </span>
      </div>

      <div className="flex flex-col gap-4">
        {list.slice(0, 3).map((rec, i) => (
          <RecommendationCard key={i} {...rec} />
        ))}
      </div>
    </div>
  );
};
