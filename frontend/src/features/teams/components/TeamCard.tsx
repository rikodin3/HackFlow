import React from 'react';
import { useNavigate } from 'react-router';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Users2, Calendar, Crown, Settings, Terminal } from 'lucide-react';
import type { TeamOut } from '@/types/team';

interface TeamCardProps {
  team: TeamOut;
  isOwner: boolean;
  onView: () => void;
}

export const TeamCard: React.FC<TeamCardProps> = ({ team, isOwner, onView }) => {
  const navigate = useNavigate();
  const memberCount = team.members.length;

  const formatDate = (isoString: string) => {
    const d = new Date(isoString);
    return d.toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  };

  const handleWorkspaceRedirect = (e: React.MouseEvent) => {
    e.stopPropagation();
    navigate(`/teams/${team.id}/workspace`);
  };

  const handleSettingsRedirect = (e: React.MouseEvent) => {
    e.stopPropagation();
    navigate(`/teams/${team.id}/settings`);
  };

  return (
    <Card
      hover
      padding="md"
      className="cursor-pointer flex flex-col gap-4 select-none relative border border-hf-border/30 hover:border-hf-accent-start/30"
      onClick={onView}
    >
      {/* Header Info */}
      <div className="flex justify-between items-start gap-4">
        <div className="flex flex-col gap-1 min-w-0">
          <h4 className="text-base font-extrabold text-hf-text-primary leading-tight truncate">
            {team.name}
          </h4>
          <span className="text-[10px] text-hf-text-tertiary font-bold flex items-center gap-1">
            <Calendar className="h-3.5 w-3.5 shrink-0" />
            <span>Created {formatDate(team.created_at)}</span>
          </span>
        </div>

        {/* Badges indicators */}
        <div className="flex items-center gap-2 shrink-0">
          {isOwner && (
            <Badge variant="success" size="sm" className="flex items-center gap-1 font-bold uppercase tracking-wider text-[8px] px-2 py-0.5">
              <Crown className="h-2.5 w-2.5" />
              Owner
            </Badge>
          )}
          <Badge variant="default" size="sm" className="flex items-center gap-1 font-bold uppercase tracking-wider text-[8px] px-2 py-0.5">
            <Users2 className="h-2.5 w-2.5" />
            {memberCount} {memberCount === 1 ? 'Hacker' : 'Hackers'}
          </Badge>
        </div>
      </div>

      {/* Description text */}
      <p className="text-xs text-hf-text-secondary leading-relaxed font-medium min-h-[36px] line-clamp-2">
        {team.description || 'No description provided for this team roster.'}
      </p>

      {/* Action Buttons row */}
      <div className="flex justify-between items-center pt-2 border-t border-hf-border/30 mt-auto gap-2">
        
        {/* Settings shortcut */}
        <Button
          variant="secondary"
          size="sm"
          onClick={handleSettingsRedirect}
          leftIcon={<Settings className="h-3.5 w-3.5" />}
          className="text-[10px] font-bold py-1.5 px-3 border-hf-border/40 hover:bg-hf-bg-tertiary"
        >
          Roster
        </Button>

        {/* Workspace Launcher */}
        <Button
          size="sm"
          onClick={handleWorkspaceRedirect}
          leftIcon={<Terminal className="h-3.5 w-3.5" />}
          className="text-[10px] font-bold py-1.5 px-3"
        >
          Workspace
        </Button>
      </div>

    </Card>
  );
};
