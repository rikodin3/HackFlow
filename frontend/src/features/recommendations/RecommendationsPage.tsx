import React from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router';
import { Compass, Calendar, RefreshCw, AlertCircle, Sparkles } from 'lucide-react';
import { api, ApiError } from '@/api/client';
import type { RecommendationOut } from '@/types/recommendation';
import { HackathonCard } from './components/HackathonCard';
import { HistoryTimeline } from './components/HistoryTimeline';
import { Skeleton } from '@/components/ui/Skeleton';
import { Button } from '@/components/ui/Button';
import { cn } from '@/lib/cn';
import { TabBar } from '@/components/ui/TabBar';
import { EmptyState } from '@/components/ui/EmptyState';

export const RecommendationsPage: React.FC = () => {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = React.useState<'latest' | 'history'>('latest');

  // Query latest matches
  const {
    data: latest,
    isLoading: isLatestLoading,
    error: latestError,
  } = useQuery<RecommendationOut, ApiError>({
    queryKey: ['recommendations', 'latest'],
    queryFn: () => api.get<RecommendationOut>('/recommendations/latest'),
    retry: false,
  });

  // Query history
  const {
    data: history = [],
    isLoading: isHistoryLoading,
    error: historyError,
  } = useQuery<RecommendationOut[], ApiError>({
    queryKey: ['recommendations', 'history'],
    queryFn: () => api.get<RecommendationOut[]>('/recommendations/history'),
    retry: false,
  });

  const queryClient = useQueryClient();

  const { mutate: runRecommendations, isPending: isRunning } = useMutation({
    mutationFn: () => api.post('/recommendations/run'),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['recommendations'] });
    },
  });

  const handleRefresh = () => {
    runRecommendations();
  };

  const isDataLoading = activeTab === 'latest' ? (isLatestLoading || isRunning) : isHistoryLoading;
  const isError = activeTab === 'latest' ? !!latestError : !!historyError;
  const errorObj = activeTab === 'latest' ? latestError : historyError;

  return (
    <div className="flex flex-col gap-6 py-2 select-none">
      
      {/* Header section with refresh button */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div className="flex flex-col gap-1.5">
          <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
            Match Recommendations
          </h2>
          <p className="text-xs text-hf-text-secondary leading-normal">
            Explore personalized hackathons generated using semantic models and your custom skills.
          </p>
        </div>

        <Button
          variant="secondary"
          onClick={handleRefresh}
          disabled={isDataLoading}
          leftIcon={<RefreshCw className={cn('h-4 w-4', isDataLoading && 'animate-spin')} />}
          className="shrink-0 self-end sm:self-auto"
        >
          Refresh Feed
        </Button>
      </div>

      {/* Modern tab selectors */}
      <TabBar
        tabs={[
          { id: 'latest', label: 'Latest Suggestions', icon: Compass },
          { id: 'history', label: 'Previous Runs', icon: Calendar },
        ]}
        activeTab={activeTab}
        onTabChange={(id) => setActiveTab(id as 'latest' | 'history')}
      />

      {/* Main Content Pane */}
      <div className="mt-2">
        {isDataLoading ? (
          <div className="grid grid-cols-1 gap-5">
            <Skeleton className="h-[200px] w-full rounded-2xl" />
            <Skeleton className="h-[200px] w-full rounded-2xl" />
            <Skeleton className="h-[200px] w-full rounded-2xl" />
          </div>
        ) : isError ? (
          errorObj?.status === 404 ? (
            <EmptyState
              icon={Compass}
              title="No Recommendations Available"
              description="We generate matches once you configure your profile domains and skills."
              iconGlow
              minHeight="min-h-[320px]"
              action={
                <Button
                  variant="primary"
                  onClick={() => runRecommendations()}
                  disabled={isRunning}
                  leftIcon={<Sparkles className="h-4 w-4" />}
                >
                  {isRunning ? 'Generating...' : 'Generate Matches'}
                </Button>
              }
            />
          ) : (
            <EmptyState
              icon={AlertCircle}
              title="Unable to Load Content"
              description={errorObj?.message || 'Connection failed while retrieving matching suggestions.'}
              className="border-hf-error/20 bg-hf-error/5"
              minHeight="min-h-[250px]"
              action={
                <Button variant="secondary" onClick={handleRefresh}>
                  Retry Connection
                </Button>
              }
            />
          )
        ) : activeTab === 'latest' ? (
          latest?.result_json?.recommendations && latest.result_json.recommendations.length > 0 ? (
            <div className="grid grid-cols-1 gap-5">
              {latest.result_json.recommendations.map((rec, i) => (
                <HackathonCard key={i} {...rec} />
              ))}
            </div>
          ) : (
            <EmptyState
              icon={Compass}
              title="Matches are empty"
              description="Try updating your domains to broad themes to matches more hackathons."
              action={
                <Button variant="secondary" onClick={() => navigate('/profile')}>
                  Update Interests
                </Button>
              }
            />
          )
        ) : (
          <HistoryTimeline history={history} />
        )}
      </div>

    </div>
  );
};
