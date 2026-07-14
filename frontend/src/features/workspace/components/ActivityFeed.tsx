import React from 'react';
import { useInfiniteQuery } from '@tanstack/react-query';
import {
  ListRestart, Clock, GitCommit, GitPullRequest, AlertCircle,
  Lightbulb, ClipboardCheck, ArrowRightLeft, Sparkles, Loader2
} from 'lucide-react';
import { projectsApi } from '@/api/projects';
import { useProjectStore } from '@/stores/projectStore';
import { Button } from '@/components/ui/Button';
import type { ActivityOut, ActivityPage } from '@/types/project';
import type { ApiError } from '@/api/client';

export const ActivityFeed: React.FC = () => {
  const { project, activities } = useProjectStore();

  // Infinite query for cursor-paginated feed
  const {
    data,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    isLoading,
  } = useInfiniteQuery<ActivityPage, ApiError>({
    queryKey: ['project-activity-feed', project?.id],
    queryFn: ({ pageParam }) =>
      projectsApi.getActivityFeed(project!.id, 20, pageParam as number),
    initialPageParam: undefined,
    getNextPageParam: (lastPage) => lastPage.next_cursor || undefined,
    enabled: !!project?.id,
  });

  // Flat mapping pages to single list of items, merging with real-time websocket activity feed updates
  const apiItems = data?.pages.flatMap((page) => page.items) || [];
  
  // Merge lists by ID (de-duplicate)
  const allItemsMap = new Map<number, ActivityOut>();
  // 1. Add API fetched items
  apiItems.forEach((item) => allItemsMap.set(item.id, item));
  // 2. Add real-time store items (taking precedence)
  activities.forEach((item) => allItemsMap.set(item.id, item));
  
  const mergedItems = Array.from(allItemsMap.values()).sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  );

  const getActivityIcon = (type: string) => {
    switch (type) {
      case 'github_push':
        return <GitCommit className="h-4 w-4 text-hf-text-secondary" />;
      case 'github_pr':
        return <GitPullRequest className="h-4 w-4 text-hf-success" />;
      case 'github_issue':
        return <AlertCircle className="h-4 w-4 text-hf-warning" />;
      case 'idea_created':
      case 'idea_voted':
      case 'idea_status_changed':
        return <Lightbulb className="h-4 w-4 text-hf-accent-start" />;
      case 'task_created':
      case 'tasks_created':
        return <ClipboardCheck className="h-4 w-4 text-hf-success" />;
      case 'task_moved':
      case 'tasks_reordered':
        return <ArrowRightLeft className="h-4 w-4 text-hf-text-tertiary" />;
      default:
        return <Sparkles className="h-4 w-4 text-hf-accent-end" />;
    }
  };

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center py-16 gap-3">
        <Loader2 className="h-7 w-7 text-hf-accent-start animate-spin" />
        <span className="text-xs text-hf-text-secondary font-bold">Scanning project timelines...</span>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 select-none max-w-2xl mx-auto">
      
      {/* Header bar */}
      <div className="flex justify-between items-center border-b border-hf-border/30 pb-4">
        <div className="flex flex-col gap-0.5">
          <h3 className="text-sm font-bold text-hf-text-primary flex items-center gap-2">
            <ListRestart className="h-4.5 w-4.5 text-hf-text-tertiary" />
            Activity Timeline
          </h3>
          <p className="text-[10px] text-hf-text-secondary font-semibold">
            Audit logs of workspace mutations, commit merges, and task moves.
          </p>
        </div>
      </div>

      {/* Logs feed list */}
      {mergedItems.length === 0 ? (
        <div className="text-hf-text-tertiary text-xs font-semibold py-12 text-center">
          No logs recorded in this project workspace yet.
        </div>
      ) : (
        <div className="flex flex-col gap-4 relative pl-6 before:absolute before:left-2.5 before:top-2 before:bottom-2 before:w-[1px] before:bg-hf-border/30">
          {mergedItems.map((item) => (
            <div key={item.id} className="relative flex flex-col gap-1.5 text-xs text-hf-text-secondary">
              
              {/* Left timeline dot */}
              <div className="absolute -left-[23px] top-0.5 p-1 bg-hf-bg-secondary border border-hf-border/30 rounded-lg shadow-sm shrink-0">
                {getActivityIcon(item.activity_type)}
              </div>

              {/* Log entry details */}
              <div className="flex flex-col bg-hf-bg-tertiary/20 border border-hf-border/20 p-3 rounded-xl gap-1">
                <span className="font-semibold text-hf-text-primary leading-relaxed">
                  {item.summary}
                </span>
                
                {/* Footer time and actor */}
                <div className="flex items-center gap-2 text-[9px] text-hf-text-tertiary font-bold mt-1">
                  {item.actor_display_name && (
                    <span>Actor: @{item.actor_display_name}</span>
                  )}
                  {item.actor_display_name && <span>•</span>}
                  <span className="flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {new Date(item.created_at).toLocaleString()}
                  </span>
                </div>
              </div>

            </div>
          ))}
        </div>
      )}

      {/* Load More pagination button */}
      {hasNextPage && (
        <Button
          variant="secondary"
          size="sm"
          disabled={isFetchingNextPage}
          onClick={() => fetchNextPage()}
          className="mx-auto text-xs font-bold py-2 px-4 mt-2 border-hf-border/40"
        >
          {isFetchingNextPage ? 'Loading more logs...' : 'Load More'}
        </Button>
      )}

    </div>
  );
};
