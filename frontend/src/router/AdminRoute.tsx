import React from 'react';
import { Navigate, Outlet } from 'react-router';
import { useAuthStore } from '@/stores/authStore';
import { toast } from 'sonner';

export const AdminRoute: React.FC = () => {
  const { user } = useAuthStore();
  const isAdmin = user?.role === 'ADMIN';

  const toastShown = React.useRef(false);

  React.useEffect(() => {
    if (user && !isAdmin && !toastShown.current) {
      toast.error('Access denied. Admin privileges required.');
      toastShown.current = true;
    }
  }, [user, isAdmin]);

  if (!isAdmin) {
    return <Navigate to="/dashboard" replace />;
  }

  return <Outlet />;
};
