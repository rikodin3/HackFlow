import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Calendar, ChevronDown, ChevronUp, Sparkles, FolderDot } from 'lucide-react';
import type { RecommendationOut } from '@/types/recommendation';
import { HackathonCard } from './HackathonCard';

interface HistoryTimelineProps {
  history: RecommendationOut[];
}

export const HistoryTimeline: React.FC<HistoryTimelineProps> = ({ history }) => {
  const [expandedId, setExpandedId] = React.useState<number | null>(null);

  const toggleExpand = (id: number) => {
    setExpandedId((prev) => (prev === id ? null : id));
  };

  const formatDate = (isoString: string) => {
    const d = new Date(isoString);
    return d.toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  if (history.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-8 text-center border border-dashed border-hf-border rounded-2xl bg-hf-bg-secondary/40 min-h-[250px] select-none">
        <div className="h-12 w-12 rounded-full bg-hf-bg-tertiary flex items-center justify-center text-hf-text-tertiary mb-3">
          <FolderDot className="h-6 w-6" />
        </div>
        <h4 className="text-sm font-bold text-hf-text-primary">
          No history available
        </h4>
        <p className="text-xs text-hf-text-secondary mt-1">
          Complete onboarding to trigger your first recommendation run.
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 relative select-none">
      {/* Timeline line */}
      <div className="absolute left-4 top-4 bottom-4 w-0.5 bg-hf-border/50" />

      {history.map((run, index) => {
        const isExpanded = expandedId === run.id;
        const count = run.result_json?.recommendations?.length || 0;
        const isLatest = index === 0;

        return (
          <div key={run.id} className="relative pl-10">
            {/* Timeline Dot Indicator */}
            <div
              className={`absolute left-2.5 top-1.5 h-3.5 w-3.5 rounded-full border-2 border-hf-bg-secondary shrink-0 z-10 transition-all duration-300 ${
                isLatest
                  ? 'bg-hf-accent-end scale-110 shadow-sm shadow-hf-accent-end/50'
                  : 'bg-hf-text-tertiary'
              }`}
            />

            {/* Run Card Item */}
            <div className="border border-hf-border/50 rounded-2xl bg-hf-bg-secondary/60 hover:bg-hf-bg-secondary/90 transition-all duration-200">
              <button
                type="button"
                onClick={() => toggleExpand(run.id)}
                className="w-full flex items-center justify-between p-4 focus:outline-none"
              >
                {/* Info summary */}
                <div className="flex items-center gap-4 text-left">
                  <div className="h-9 w-9 rounded-xl bg-hf-bg-tertiary/70 border border-hf-border/30 flex items-center justify-center shrink-0">
                    <Calendar className="h-4.5 w-4.5 text-hf-text-secondary" />
                  </div>
                  <div className="flex flex-col">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-hf-text-primary">
                        Recommendation Run #{history.length - index}
                      </span>
                      {isLatest && (
                        <span className="inline-flex items-center gap-0.5 text-[8px] font-extrabold px-1.5 py-0.5 rounded-full bg-hf-accent-end/15 text-hf-accent-end uppercase tracking-wider">
                          Active
                        </span>
                      )}
                    </div>
                    <span className="text-[10px] text-hf-text-tertiary mt-0.5 font-bold">
                      {formatDate(run.created_at)}
                    </span>
                  </div>
                </div>

                {/* Right metadata controls */}
                <div className="flex items-center gap-3">
                  <span className="text-[10px] font-bold text-hf-text-secondary bg-hf-bg-tertiary/60 border border-hf-border px-2 py-0.5 rounded-md">
                    {count} {count === 1 ? 'Match' : 'Matches'}
                  </span>
                  {isExpanded ? (
                    <ChevronUp className="h-4 w-4 text-hf-text-secondary" />
                  ) : (
                    <ChevronDown className="h-4 w-4 text-hf-text-secondary" />
                  )}
                </div>
              </button>

              {/* Collapsed recommendations list expansion */}
              <AnimatePresence initial={false}>
                {isExpanded && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.25, ease: 'easeInOut' }}
                    className="overflow-hidden"
                  >
                    <div className="border-t border-hf-border/40 p-4 bg-hf-bg-tertiary/10 flex flex-col gap-4">
                      <div className="text-[10px] font-extrabold text-hf-text-tertiary uppercase tracking-wider flex items-center gap-1 select-none pb-1">
                        <Sparkles className="h-3 w-3 text-hf-accent-end" />
                        Run details &bull; Model version: {run.model_version || 'LangGraph'}
                      </div>
                      
                      {count === 0 ? (
                        <div className="text-center py-6 text-xs text-hf-text-secondary font-medium">
                          No recommendation results produced during this run.
                        </div>
                      ) : (
                        <div className="grid grid-cols-1 gap-4">
                          {run.result_json.recommendations.map((rec, i) => (
                            <HackathonCard key={i} {...rec} />
                          ))}
                        </div>
                      )}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        );
      })}
    </div>
  );
};
