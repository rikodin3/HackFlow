import React from 'react';
import { useProjectStore } from '@/stores/projectStore';
import { Users2 } from 'lucide-react';
import type { TeamMemberOut } from '@/types/team';

interface PresenceIndicatorProps {
  members: TeamMemberOut[];
}

export const PresenceIndicator: React.FC<PresenceIndicatorProps> = ({ members }) => {
  const { activeUsers } = useProjectStore();

  const activeMembersList = members.filter(
    (m) => m.status === 'active'
  );

  return (
    <div className="flex items-center gap-3 bg-hf-bg-secondary/40 border border-hf-border/30 rounded-2xl py-2 px-3.5 select-none w-fit text-xs font-semibold text-hf-text-secondary">
      <Users2 className="h-4 w-4 text-hf-text-tertiary" />
      <div className="flex items-center gap-2">
        <span className="font-bold text-hf-text-primary">Teammates Online:</span>
        <div className="flex flex-wrap items-center gap-3">
          {activeMembersList.map((m) => {
            const isOnline = activeUsers.includes(m.user_id);
            return (
              <div key={m.user_id} className="flex items-center gap-1.5 bg-hf-bg-tertiary/40 px-2 py-0.5 rounded-full border border-hf-border/20">
                <span className={`h-1.5 w-1.5 rounded-full shrink-0 ${isOnline ? 'bg-hf-success animate-pulse' : 'bg-hf-text-tertiary/40'}`} />
                <span className={`text-[10px] truncate max-w-[120px] ${isOnline ? 'font-extrabold text-hf-text-primary' : 'font-semibold text-hf-text-secondary'}`}>
                  {m.display_name || m.email.split('@')[0]}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
