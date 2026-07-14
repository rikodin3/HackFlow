import { create } from 'zustand';

interface UIState {
  sidebarExpanded: boolean;
  theme: 'dark' | 'light';

  toggleSidebar: () => void;
  setSidebarExpanded: (expanded: boolean) => void;
  setTheme: (theme: 'dark' | 'light') => void;
}

export const useUIStore = create<UIState>((set) => ({
  sidebarExpanded: true,
  theme: 'dark', // Dark-mode-first per guidelines

  toggleSidebar: () => set((state) => ({ sidebarExpanded: !state.sidebarExpanded })),
  setSidebarExpanded: (expanded) => set({ sidebarExpanded: expanded }),
  setTheme: (theme) => {
    // Add theme class to document element
    const root = window.document.documentElement;
    root.classList.remove('light', 'dark');
    root.classList.add(theme);
    set({ theme });
  },
}));
