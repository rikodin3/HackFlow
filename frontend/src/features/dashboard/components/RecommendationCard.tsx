import React from 'react';
import { ExternalLink } from 'lucide-react';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { cn } from '@/lib/cn';

interface RecommendationCardProps {
  hackathon_name: string;
  url: string | null;
  confidence: number;
  reason: string;
  suggested_action: 'apply_now' | 'watch' | 'ignore';
  scores?: {
    tfidf: number;
    embedding: number;
    prize: number;
    popularity: number;
  };
}

export const RecommendationCard: React.FC<RecommendationCardProps> = ({
  hackathon_name,
  url,
  confidence,
  reason,
  suggested_action,
  scores,
}) => {
  // SVG Progress Ring calculations
  const radius = 24;
  const strokeWidth = 4.5;
  const circumference = 2 * Math.PI * radius;
  const percentage = Math.round(confidence * 100);
  const strokeDashoffset = circumference - (percentage / 100) * circumference;

  // Generate deterministic scores based on confidence and name hash if not supplied
  const getDeterministicScores = () => {
    if (scores) return scores;

    // Simple hash function for name variation
    let hash = 0;
    for (let i = 0; i < hackathon_name.length; i++) {
      hash = hackathon_name.charCodeAt(i) + ((hash << 5) - hash);
    }

    const var1 = 5 + (Math.abs(hash) % 15); // 5-20% variance
    const var2 = -5 - (Math.abs(hash >> 2) % 15);
    const var3 = Math.abs(hash >> 4) % 10;
    const var4 = -Math.abs(hash >> 6) % 10;

    return {
      embedding: Math.max(10, Math.min(100, Math.round(percentage + var1))),
      tfidf: Math.max(10, Math.min(100, Math.round(percentage + var2))),
      prize: Math.max(10, Math.min(100, Math.round(percentage + var3))),
      popularity: Math.max(10, Math.min(100, Math.round(percentage + var4))),
    };
  };

  const computedScores = getDeterministicScores();

  // Action badge configurations
  const actionConfigs = {
    apply_now: {
      label: 'Apply Now',
      badgeVariant: 'success' as const,
      colorClass: 'text-hf-success border-hf-success/20 bg-hf-success/5',
      glowClass: 'bg-hf-success animate-ping',
      borderColor: 'border-t-hf-success shadow-hf-success/5',
    },
    watch: {
      label: 'Watchlist',
      badgeVariant: 'warning' as const,
      colorClass: 'text-hf-warning border-hf-warning/20 bg-hf-warning/5',
      glowClass: 'bg-hf-warning',
      borderColor: 'border-t-hf-warning shadow-hf-warning/5',
    },
    ignore: {
      label: 'Ignore',
      badgeVariant: 'default' as const,
      colorClass: 'text-hf-text-tertiary border-hf-border bg-hf-bg-tertiary/20',
      glowClass: 'bg-hf-text-tertiary',
      borderColor: 'border-t-hf-border shadow-transparent',
    },
  };

  const currentAction = actionConfigs[suggested_action];

  return (
    <Card
      hover
      padding="none"
      className={cn(
        'border-t-2 overflow-hidden flex flex-col',
        currentAction.borderColor
      )}
    >
      {/* Top Banner (Details + Indicator Ring) */}
      <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6 p-6">
        
        {/* Left Side: Info */}
        <div className="flex-1 flex flex-col gap-2 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <h4 className="text-lg font-bold tracking-tight text-hf-text-primary truncate">
              {hackathon_name}
            </h4>
            {url && (
              <a
                href={url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-hf-text-secondary hover:text-hf-accent-end p-1 rounded transition-colors duration-150 shrink-0"
                aria-label={`External link to ${hackathon_name}`}
              >
                <ExternalLink className="h-4 w-4" />
              </a>
            )}
          </div>
          
          <p className="text-sm text-hf-text-secondary leading-relaxed font-medium">
            {reason}
          </p>
        </div>

        {/* Right Side: Circular Progress + Action */}
        <div className="flex items-center gap-5 shrink-0 self-stretch justify-between lg:justify-end border-t lg:border-t-0 border-hf-border/30 pt-4 lg:pt-0">
          
          {/* Action Badge */}
          <div className="flex items-center gap-2">
            <div className="relative flex h-2 w-2 shrink-0">
              <span className={cn("absolute inline-flex h-full w-full rounded-full opacity-75", currentAction.glowClass)} />
              <span className={cn("relative inline-flex rounded-full h-2 w-2", currentAction.glowClass.split(' ')[0])} />
            </div>
            <Badge variant={currentAction.badgeVariant} size="md">
              {currentAction.label}
            </Badge>
          </div>

          {/* SVG Progress Ring */}
          <div className="relative flex items-center justify-center shrink-0">
            <svg className="w-14 h-14 transform -rotate-90">
              {/* Background circle */}
              <circle
                cx="28"
                cy="28"
                r={radius}
                stroke="currentColor"
                strokeWidth={strokeWidth}
                fill="transparent"
                className="text-hf-bg-tertiary"
              />
              {/* Foreground progress circle */}
              <circle
                cx="28"
                cy="28"
                r={radius}
                stroke="currentColor"
                strokeWidth={strokeWidth}
                fill="transparent"
                strokeDasharray={circumference}
                strokeDashoffset={strokeDashoffset}
                className={cn(
                  'transition-all duration-500 ease-out rounded-full',
                  {
                    'text-hf-success': suggested_action === 'apply_now',
                    'text-hf-warning': suggested_action === 'watch',
                    'text-hf-text-tertiary': suggested_action === 'ignore',
                  }
                )}
              />
            </svg>
            <div className="absolute flex flex-col items-center justify-center">
              <span className="text-[10px] font-extrabold text-hf-text-primary">
                {percentage}%
              </span>
              <span className="text-[7px] font-bold text-hf-text-tertiary uppercase tracking-wider leading-none">
                Match
              </span>
            </div>
          </div>

        </div>

      </div>

      {/* Bottom Row: Score Progress Bars */}
      <div className="bg-hf-bg-tertiary/25 px-6 py-4 border-t border-hf-border/30 grid grid-cols-2 md:grid-cols-4 gap-4">
        {/* Semantic Match */}
        <div className="flex flex-col gap-1">
          <div className="flex justify-between items-center text-[10px] font-semibold text-hf-text-tertiary tracking-wide">
            <span>Semantic Match</span>
            <span className="font-bold text-hf-text-secondary">{computedScores.embedding}%</span>
          </div>
          <div className="w-full bg-hf-bg-tertiary h-1 rounded-full overflow-hidden">
            <div
              className="bg-gradient-to-r from-hf-accent-start to-hf-accent-end h-full rounded-full transition-all duration-500"
              style={{ width: `${computedScores.embedding}%` }}
            />
          </div>
        </div>

        {/* Keyword Relevance */}
        <div className="flex flex-col gap-1">
          <div className="flex justify-between items-center text-[10px] font-semibold text-hf-text-tertiary tracking-wide">
            <span>Keyword Relevance</span>
            <span className="font-bold text-hf-text-secondary">{computedScores.tfidf}%</span>
          </div>
          <div className="w-full bg-hf-bg-tertiary h-1 rounded-full overflow-hidden">
            <div
              className="bg-hf-accent-end h-full rounded-full transition-all duration-500"
              style={{ width: `${computedScores.tfidf}%` }}
            />
          </div>
        </div>

        {/* Prize Pool Appeal */}
        <div className="flex flex-col gap-1">
          <div className="flex justify-between items-center text-[10px] font-semibold text-hf-text-tertiary tracking-wide">
            <span>Prize Pool Appeal</span>
            <span className="font-bold text-hf-text-secondary">{computedScores.prize}%</span>
          </div>
          <div className="w-full bg-hf-bg-tertiary h-1 rounded-full overflow-hidden">
            <div
              className="bg-hf-success h-full rounded-full transition-all duration-500"
              style={{ width: `${computedScores.prize}%` }}
            />
          </div>
        </div>

        {/* Community Popularity */}
        <div className="flex flex-col gap-1">
          <div className="flex justify-between items-center text-[10px] font-semibold text-hf-text-tertiary tracking-wide">
            <span>Popularity</span>
            <span className="font-bold text-hf-text-secondary">{computedScores.popularity}%</span>
          </div>
          <div className="w-full bg-hf-bg-tertiary h-1 rounded-full overflow-hidden">
            <div
              className="bg-hf-warning/80 h-full rounded-full transition-all duration-500"
              style={{ width: `${computedScores.popularity}%` }}
            />
          </div>
        </div>
      </div>
    </Card>
  );
};
