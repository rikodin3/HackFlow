import React from 'react';
import { useNavigate } from 'react-router';
import { Menu, Search, LogOut, User, ChevronDown, Bell } from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';
import { useUIStore } from '@/stores/uiStore';
import { cn } from '@/lib/cn';
import { Logo } from '@/components/ui/Logo';

export const TopBar: React.FC = () => {
  const navigate = useNavigate();
  const { user, logout } = useAuthStore();
  const { toggleSidebar } = useUIStore();
  const [dropdownOpen, setDropdownOpen] = React.useState(false);
  const dropdownRef = React.useRef<HTMLDivElement>(null);

  // Close dropdown on click outside
  React.useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const displayName = user?.display_name || user?.full_name || user?.email.split('@')[0] || 'User';
  const userInitials = displayName
    ? displayName.substring(0, 2).toUpperCase()
    : 'US';

  return (
    <header className="h-20 flex items-center justify-between px-5 md:px-8 bg-white/35 backdrop-blur-xl border-b border-white/60 shrink-0 sticky top-0 z-40">
      <div className="flex items-center gap-4">
        {/* Sidebar Toggle (visible on desktop and tablet) */}
        <button
          type="button"
          onClick={toggleSidebar}
          className="hidden md:inline-flex p-1.5 rounded-lg border border-transparent text-hf-text-secondary hover:text-hf-text-primary hover:bg-hf-bg-tertiary/50 transition-colors duration-200"
          aria-label="Toggle Sidebar"
        >
          <Menu className="h-5 w-5" />
        </button>

        {/* Mobile Logo (hidden on desktop) */}
        <Logo size="sm" className="md:hidden" />
      </div>

      {/* Search Bar (center) */}
      <div className="hidden sm:block max-w-md w-full mx-8">
        <div className="relative flex items-center">
          <Search className="absolute left-3.5 h-4 w-4 text-hf-text-tertiary pointer-events-none" />
          <input
            type="text"
            placeholder="Search hackathons, ideas, teams..."
            className="w-full bg-white/65 hover:bg-white border border-white/80 focus:border-hf-accent-start focus:ring-2 focus:ring-hf-accent-start/10 text-xs text-hf-text-primary placeholder:text-hf-text-tertiary rounded-full py-2.5 pl-10 pr-4 transition-all duration-200 outline-none"
          />
        </div>
      </div>

      {/* Right Side Actions */}
      <div className="flex items-center gap-3">
        {/* Notifications */}
        <button
          type="button"
          className="p-2 rounded-xl text-hf-text-secondary hover:text-hf-text-primary hover:bg-hf-bg-tertiary/40 transition-colors duration-200 relative"
          aria-label="Notifications"
        >
          <Bell className="h-5 w-5" />
          <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-hf-text-primary ring-2 ring-white" />
        </button>

        {/* User Dropdown */}
        <div className="relative" ref={dropdownRef}>
          <button
            type="button"
            onClick={() => setDropdownOpen(!dropdownOpen)}
            className="flex items-center gap-2 p-1 rounded-xl hover:bg-hf-bg-tertiary/40 border border-transparent hover:border-hf-border/30 transition-all duration-200"
          >
            {/* Avatar */}
            {user?.avatar_url ? <img src={user.avatar_url} alt={displayName} className="h-8 w-8 rounded-full object-cover" /> : <div className="h-8 w-8 rounded-full bg-hf-accent-start flex items-center justify-center text-white text-xs font-bold">{userInitials}</div>}

            <ChevronDown className={cn("h-4 w-4 text-hf-text-secondary transition-transform duration-200", dropdownOpen && "rotate-180")} />
          </button>

          {/* Dropdown Menu */}
          {dropdownOpen && (
            <div className="absolute right-0 mt-2 w-56 bg-white border border-hf-border rounded-xl shadow-lg p-2 flex flex-col gap-0.5 animate-in fade-in slide-in-from-top-2 duration-150">
              <div className="px-3 py-2 border-b border-hf-border/50 mb-1">
                <p className="text-xs font-semibold text-hf-text-tertiary uppercase tracking-wider">
                  Signed in as
                </p>
                <p className="text-sm font-semibold text-hf-text-primary truncate mt-0.5">
                  {displayName}
                </p>
                <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-bold mt-1 bg-hf-accent-start/10 text-hf-accent-start border border-hf-accent-start/20 uppercase tracking-tight">
                  {user?.role || 'USER'}
                </span>
              </div>

              <button
                type="button"
                onClick={() => {
                  setDropdownOpen(false);
                  navigate('/profile');
                }}
                className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium text-hf-text-secondary hover:text-hf-text-primary hover:bg-hf-bg-tertiary/50 transition-all duration-150 text-left w-full"
              >
                <User className="h-4 w-4" />
                Profile Settings
              </button>

              <button
                type="button"
                onClick={handleLogout}
                className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium text-hf-error hover:bg-hf-error/10 transition-all duration-150 text-left w-full"
              >
                <LogOut className="h-4 w-4" />
                Sign Out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
