import React from 'react';
import { Card } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { Mail, MapPin, User, ShieldAlert } from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';

interface ProfileHeaderProps {
  fullName: string | null;
  displayName: string | null;
  location: string | null;
  avatarUrl: string | null;
  onEditClick?: () => void;
}

export const ProfileHeader: React.FC<ProfileHeaderProps> = ({
  fullName,
  displayName,
  location,
  avatarUrl,
  onEditClick,
}) => {
  const { user } = useAuthStore();

  const getInitials = () => {
    if (fullName) {
      return fullName
        .split(' ')
        .map((n) => n[0])
        .join('')
        .slice(0, 2)
        .toUpperCase();
    }
    return user?.email.slice(0, 2).toUpperCase() || 'HF';
  };

  return (
    <Card glass padding="md" className="flex flex-col sm:flex-row items-center sm:items-start justify-between gap-6 select-none">
      
      {/* Avatar + Basic Details */}
      <div className="flex flex-col sm:flex-row items-center sm:items-start gap-5 text-center sm:text-left min-w-0">
        
        {/* Avatar Image */}
        <div className="h-20 w-20 rounded-full border-2 border-hf-border/80 bg-hf-bg-tertiary shadow-lg flex items-center justify-center shrink-0 overflow-hidden relative">
          {avatarUrl ? (
            <img src={avatarUrl} alt="User Profile Avatar" className="h-full w-full object-cover" />
          ) : (
            <span className="text-xl font-bold tracking-tight text-hf-text-secondary select-none">
              {getInitials()}
            </span>
          )}
        </div>

        {/* Identity Details */}
        <div className="flex flex-col min-w-0">
          <div className="flex items-center gap-2.5 flex-col sm:flex-row">
            <h3 className="text-xl font-extrabold tracking-tight text-hf-text-primary truncate">
              {fullName || 'Developer Profile'}
            </h3>
            {user?.role && (
              <Badge variant={user.role === 'ADMIN' ? 'error' : 'info'} size="sm" className="shrink-0 flex items-center gap-1.5 font-bold uppercase tracking-wider">
                {user.role === 'ADMIN' && <ShieldAlert className="h-3 w-3" />}
                {user.role}
              </Badge>
            )}
          </div>

          <div className="flex items-center gap-1.5 text-xs font-semibold text-hf-text-secondary mt-1 justify-center sm:justify-start">
            <User className="h-3.5 w-3.5 text-hf-text-tertiary" />
            <span>@{displayName || 'hacker'}</span>
          </div>

          <div className="flex flex-col gap-1.5 mt-3 text-xs text-hf-text-tertiary font-semibold justify-center sm:justify-start">
            <div className="flex items-center gap-1.5 justify-center sm:justify-start">
              <Mail className="h-3.5 w-3.5 text-hf-text-tertiary" />
              <span className="truncate">{user?.email}</span>
            </div>
            {location && (
              <div className="flex items-center gap-1.5 justify-center sm:justify-start">
                <MapPin className="h-3.5 w-3.5 text-hf-text-tertiary" />
                <span className="truncate">{location}</span>
              </div>
            )}
          </div>
        </div>

      </div>

      {/* Edit Trigger Button */}
      {onEditClick && (
        <button
          type="button"
          onClick={onEditClick}
          className="px-4 py-2.5 rounded-xl border border-hf-border bg-hf-bg-tertiary/40 hover:bg-hf-bg-tertiary/80 text-xs font-bold text-hf-text-secondary hover:text-hf-text-primary transition-all duration-200 shrink-0 shadow-sm"
        >
          Edit Profile Fields
        </button>
      )}

    </Card>
  );
};
