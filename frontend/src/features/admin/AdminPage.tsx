import React from 'react';
import { ShieldAlert, Users, FileSpreadsheet } from 'lucide-react';
import { AdminStats } from './components/AdminStats';
import { UserTable } from './components/UserTable';
import { AuditLogTable } from './components/AuditLogTable';
import { Card } from '@/components/ui/Card';
import { TabBar } from '@/components/ui/TabBar';

type AdminTab = 'users' | 'audit';

export const AdminPage: React.FC = () => {
  const [activeTab, setActiveTab] = React.useState<AdminTab>('users');

  return (
    <div className="flex flex-col gap-6 py-2 select-none animate-in fade-in duration-200">
      
      {/* Title Header */}
      <div className="flex flex-col gap-1.5">
        <div className="flex items-center gap-1.5">
          <ShieldAlert className="h-5 w-5 text-hf-error shrink-0" />
          <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
            Admin Console
          </h2>
        </div>
        <p className="text-xs text-hf-text-secondary leading-normal">
          Manage member credential directories, update authority roles, and monitor security access trails.
        </p>
      </div>

      {/* Admin Stats Dashboard Grid */}
      <AdminStats
        totalUsers={34}
        activeUsers={31}
        adminCount={3}
        recentSignups={8}
      />

      <TabBar
        tabs={[
          { id: 'users', label: 'User Directory', icon: Users },
          { id: 'audit', label: 'Audit Trail Logs', icon: FileSpreadsheet },
        ]}
        activeTab={activeTab}
        onTabChange={(id) => setActiveTab(id as AdminTab)}
      />

      {/* View Panels */}
      <div className="mt-2">
        <Card glass padding="lg" className="shadow-lg">
          {activeTab === 'users' ? <UserTable /> : <AuditLogTable />}
        </Card>
      </div>

    </div>
  );
};
