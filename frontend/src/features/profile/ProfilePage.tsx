import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router';
import { User, Shield, KeyRound, AlertTriangle, Compass, Sparkles, BrainCircuit } from 'lucide-react';
import { TabBar } from '@/components/ui/TabBar';
import { api, ApiError } from '@/api/client';
import type { UserProfileOut } from '@/types/user';
import { ProfileHeader } from './components/ProfileHeader';
import { ProfileEditForm } from './components/ProfileEditForm';
import { AvatarUploader } from './components/AvatarUploader';
import { LinkedAccounts } from './components/LinkedAccounts';
import { SecuritySettings } from './components/SecuritySettings';
import { DangerZone } from './components/DangerZone';
import { SemanticProfilePanel } from './components/SemanticProfilePanel';
import { Card } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { Button } from '@/components/ui/Button';

type ProfileTab = 'details' | 'semantic' | 'sso' | 'security' | 'danger';

export const ProfilePage: React.FC = () => {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = React.useState<ProfileTab>('details');

  const {
    data: profile,
    isLoading,
    error,
    refetch,
  } = useQuery<UserProfileOut, ApiError>({
    queryKey: ['profile'],
    queryFn: () => api.get<UserProfileOut>('/users/me'),
    retry: false,
  });

  const handleAvatarUploadSuccess = (_newUrl: string) => {
    // Refetch profile data to sync new avatar throughout header and top bars
    refetch();
  };

  if (isLoading) {
    return (
      <div className="flex flex-col gap-6 py-2">
        <Skeleton className="h-[120px] w-full rounded-2xl" />
        <div className="flex gap-2">
          <Skeleton className="h-10 w-28 rounded-lg" />
          <Skeleton className="h-10 w-28 rounded-lg" />
        </div>
        <Card glass className="p-6">
          <Skeleton className="h-6 w-40 rounded mb-4" />
          <Skeleton className="h-10 w-full rounded-xl mb-4" />
          <Skeleton className="h-10 w-full rounded-xl" />
        </Card>
      </div>
    );
  }

  if (error) {
    const is404 = error.status === 404;
    return (
      <div className="flex flex-col items-center justify-center p-12 text-center border border-dashed border-hf-border rounded-2xl bg-hf-bg-secondary/40 min-h-[350px] select-none">
        <div className="h-14 w-14 rounded-full bg-hf-accent-start/10 flex items-center justify-center text-hf-accent-end mb-4">
          <Compass className="h-7 w-7" />
        </div>
        <h4 className="text-base font-bold text-hf-text-primary">
          {is404 ? 'Profile Not Initialized' : 'Failed to Load Profile'}
        </h4>
        <p className="text-xs text-hf-text-secondary leading-relaxed max-w-sm mt-2">
          {is404
            ? 'You need to set up your basic profile stack before viewing account settings.'
            : error.message || 'An error occurred while connecting to the server.'}
        </p>
        {is404 ? (
          <Button
            variant="primary"
            onClick={() => navigate('/onboarding')}
            className="mt-6"
            leftIcon={<Sparkles className="h-4 w-4" />}
          >
            Go to Onboarding Setup
          </Button>
        ) : (
          <Button variant="secondary" onClick={() => refetch()} className="mt-4 shrink-0">
            Retry Connection
          </Button>
        )}
      </div>
    );
  }

  const tabsMeta = [
    { id: 'details' as const, label: 'Profile Fields', icon: User },
    { id: 'semantic' as const, label: 'Semantic Skills', icon: BrainCircuit },
    { id: 'sso' as const, label: 'Linked Accounts', icon: Shield },
    { id: 'security' as const, label: 'Security Settings', icon: KeyRound },
    { id: 'danger' as const, label: 'Danger Zone', icon: AlertTriangle },
  ];

  return (
    <div className="flex flex-col gap-6 py-2 select-none">
      
      {/* Profile Header */}
      {profile && (
        <ProfileHeader
          fullName={profile.full_name}
          displayName={profile.display_name}
          location={profile.location}
          avatarUrl={profile.avatar_url}
          onEditClick={activeTab !== 'details' ? () => setActiveTab('details') : undefined}
        />
      )}

      <TabBar
        tabs={tabsMeta}
        activeTab={activeTab}
        onTabChange={(id) => setActiveTab(id as ProfileTab)}
      />

      {/* Tab Panels */}
      <div className="mt-2">
        <Card glass padding="lg" className="shadow-lg">
          {activeTab === 'details' && profile && (
            <div className="flex flex-col gap-8">
              {/* Image Uploader */}
              <AvatarUploader
                currentAvatarUrl={profile.avatar_url}
                onUploadSuccess={handleAvatarUploadSuccess}
              />
              
              <div className="border-t border-hf-border/40" />
              
              {/* Text Fields Editor Form */}
              <ProfileEditForm profile={profile} onUpdateSuccess={refetch} />
            </div>
          )}

          {activeTab === 'semantic' && <SemanticProfilePanel />}

          {activeTab === 'sso' && profile && (
            <LinkedAccounts linkedProviders={profile.linked_providers ?? []} />
          )}

          {activeTab === 'security' && <SecuritySettings />}

          {activeTab === 'danger' && <DangerZone />}
        </Card>
      </div>

    </div>
  );
};
