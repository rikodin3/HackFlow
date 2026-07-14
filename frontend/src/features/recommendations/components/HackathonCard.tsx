import React from 'react';
import { ExternalLink, Tag } from 'lucide-react';
import {
  Radar,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  ResponsiveContainer,
} from 'recharts';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { cn } from '@/lib/cn';

interface HackathonCardProps {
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

export const HackathonCard: React.FC<HackathonCardProps> = ({
  hackathon_name,
  url,
  confidence,
  reason,
  suggested_action,
  scores,
}) => {
  const percentage = Math.round(confidence * 100);

  // Generate deterministic scores based on confidence and name hash if not supplied
  const getDeterministicScores = () => {
    if (scores) return scores;

    let hash = 0;
    for (let i = 0; i < hackathon_name.length; i++) {
      hash = hackathon_name.charCodeAt(i) + ((hash << 5) - hash);
    }

    const var1 = 5 + (Math.abs(hash) % 15);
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

  // Recharts format
  const chartData = [
    { subject: 'Semantic', value: computedScores.embedding },
    { subject: 'Keyword', value: computedScores.tfidf },
    { subject: 'Prize Pool', value: computedScores.prize },
    { subject: 'Popularity', value: computedScores.popularity },
  ];

  // Action badge configurations
  const actionConfigs = {
    apply_now: {
      label: 'Apply Now',
      badgeVariant: 'success' as const,
      borderColor: 'border-t-hf-success shadow-hf-success/5',
      glowColor: 'bg-hf-success',
      radarStroke: '#10b981',
      radarFill: '#10b981',
    },
    watch: {
      label: 'Watchlist',
      badgeVariant: 'warning' as const,
      borderColor: 'border-t-hf-warning shadow-hf-warning/5',
      glowColor: 'bg-hf-warning',
      radarStroke: '#f59e0b',
      radarFill: '#f59e0b',
    },
    ignore: {
      label: 'Ignore',
      badgeVariant: 'default' as const,
      borderColor: 'border-t-hf-border shadow-transparent',
      glowColor: 'bg-hf-text-tertiary',
      radarStroke: '#71717a',
      radarFill: '#71717a',
    },
  };

  const currentAction = actionConfigs[suggested_action];

  // Parse keywords from the reason and title to render as tags
  const getTags = () => {
    const keywords = [
      'React',
      'TypeScript',
      'Node.js',
      'Python',
      'FastAPI',
      'AI/ML',
      'PyTorch',
      'TensorFlow',
      'SQL',
      'Docker',
      'Web3',
      'FinTech',
      'HealthTech',
      'SaaS',
      'Security',
      'Mobile',
      'AR/VR',
      'Rust',
      'LangGraph',
    ];

    const matchText = `${reason} ${hackathon_name}`.toLowerCase();
    const matched = keywords.filter((kw) => matchText.includes(kw.toLowerCase()));

    // Make sure we have at least one fallback tag if nothing matches
    if (matched.length === 0) {
      if (suggested_action === 'apply_now') matched.push('High Match');
      else matched.push('Hackathon');
    }

    return matched;
  };

  const tags = getTags();

  return (
    <Card
      hover
      padding="none"
      className={cn(
        'border-t-2 overflow-hidden flex flex-col md:flex-row h-full transition-all duration-200',
        currentAction.borderColor
      )}
    >
      {/* Left side: Information, reason, tags */}
      <div className="flex-1 flex flex-col justify-between p-6 select-none">
        <div className="flex flex-col gap-3">
          
          {/* Header row */}
          <div className="flex items-start justify-between gap-4">
            <div className="flex flex-col gap-1 min-w-0">
              <div className="flex items-center gap-2">
                <h4 className="text-lg font-bold tracking-tight text-hf-text-primary leading-tight truncate">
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
              <div className="flex items-center gap-1.5 mt-0.5">
                <span className="text-[10px] text-hf-text-tertiary font-bold uppercase tracking-wider">
                  Confidence
                </span>
                <span className="text-[10px] text-hf-accent-end font-bold">
                  {percentage}%
                </span>
              </div>
            </div>

            {/* Pulsing Action Badge */}
            <div className="flex items-center gap-1.5 shrink-0">
              <span className="relative flex h-2 w-2">
                <span className={cn(
                  'absolute inline-flex h-full w-full rounded-full opacity-75',
                  currentAction.glowColor,
                  suggested_action === 'apply_now' && 'animate-ping'
                )} />
                <span className={cn('relative inline-flex rounded-full h-2 w-2', currentAction.glowColor)} />
              </span>
              <Badge variant={currentAction.badgeVariant} size="sm">
                {currentAction.label}
              </Badge>
            </div>
          </div>

          {/* Reason */}
          <p className="text-sm text-hf-text-secondary leading-relaxed font-medium mt-1">
            {reason}
          </p>
        </div>

        {/* Tags */}
        <div className="flex flex-wrap gap-1.5 mt-6 pt-4 border-t border-hf-border/30">
          <Tag className="h-3.5 w-3.5 text-hf-text-tertiary mr-1 shrink-0 self-center" />
          {tags.map((tag) => (
            <span
              key={tag}
              className="inline-flex items-center text-[10px] font-semibold px-2 py-0.5 rounded-md bg-hf-bg-tertiary/40 border border-hf-border text-hf-text-secondary"
            >
              {tag}
            </span>
          ))}
        </div>
      </div>

      {/* Right side: Radar Chart breakdown (1/3 width on desktop) */}
      <div className="w-full md:w-60 border-t md:border-t-0 md:border-l border-hf-border/30 bg-hf-bg-tertiary/15 flex items-center justify-center p-4 min-h-[180px]">
        <div className="w-full h-40">
          <ResponsiveContainer width="100%" height="100%">
            <RadarChart cx="50%" cy="50%" outerRadius="70%" data={chartData}>
              <PolarGrid stroke="#27272a" />
              <PolarAngleAxis
                dataKey="subject"
                tick={{ fill: '#a1a1aa', fontSize: 8, fontWeight: 600 }}
              />
              <PolarRadiusAxis
                angle={30}
                domain={[0, 100]}
                tick={false}
                axisLine={false}
              />
              <Radar
                name="Scores"
                dataKey="value"
                stroke={currentAction.radarStroke}
                fill={currentAction.radarFill}
                fillOpacity={0.2}
              />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </Card>
  );
};
