import React from 'react';
import { Outlet } from 'react-router';
import { useAuthStore } from '@/stores/authStore';
import { useUIStore } from '@/stores/uiStore';
import { Sidebar } from './Sidebar';
import { TopBar } from './TopBar';
import { MobileNav } from './MobileNav';

export const AppShell: React.FC = () => {
  const { user } = useAuthStore();
  const { sidebarExpanded, setSidebarExpanded } = useUIStore();

  const userRole = user?.role || 'USER';

  React.useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth >= 1024) {
        setSidebarExpanded(true);
      } else if (window.innerWidth >= 768) {
        setSidebarExpanded(false);
      }
    };
    window.addEventListener('resize', handleResize);
    handleResize();
    return () => window.removeEventListener('resize', handleResize);
  }, [setSidebarExpanded]);

  return (
    <div className="flex h-screen bg-transparent overflow-hidden text-hf-text-primary">
      {/* Sidebar - Hidden on mobile, visible on desktop/tablet */}
      <div className="hidden md:flex shrink-0 h-full">
        <Sidebar
          expanded={sidebarExpanded}
          userRole={userRole}
        />
      </div>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 h-full relative">
        <TopBar />

        {/* Scrollable page body */}
        <main className="flex-1 overflow-y-auto p-5 md:p-8 lg:p-10 pb-20 md:pb-10">
          <div className="max-w-6xl mx-auto w-full">
            <Outlet />
          </div>
        </main>

        {/* Mobile Navigation - Visible only on mobile */}
        <MobileNav />
      </div>
    </div>
  );
};
