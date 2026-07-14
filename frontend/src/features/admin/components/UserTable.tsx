import React from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { ShieldAlert, ArrowLeft, ArrowRight, Loader2, Check, X } from 'lucide-react';
import { api, ApiError } from '@/api/client';
import { useAuthStore } from '@/stores/authStore';
import type { UserOut } from '@/types/user';
import { Skeleton } from '@/components/ui/Skeleton';
import { cn } from '@/lib/cn';

export const UserTable: React.FC = () => {
  const queryClient = useQueryClient();
  const { user: currentUser } = useAuthStore();

  const [skip, setSkip] = React.useState(0);
  const [limit] = React.useState(10);
  const [includeDeleted, setIncludeDeleted] = React.useState(false);

  // Fetch users query
  const {
    data: users,
    isLoading,
    isPlaceholderData,
  } = useQuery<UserOut[], ApiError>({
    queryKey: ['adminUsers', skip, limit, includeDeleted],
    queryFn: () =>
      api.get<UserOut[]>(
        `/admin/users?skip=${skip}&limit=${limit}&include_deleted=${includeDeleted}`
      ),
    placeholderData: (prev) => prev,
  });

  // Mutation for updating user role
  const updateRoleMutation = useMutation<UserOut, ApiError, { userId: number; role: 'USER' | 'ADMIN' }>({
    mutationFn: ({ userId, role }) =>
      api.put<UserOut>(`/admin/users/${userId}/role?role=${role}`),
    onSuccess: (updatedUser) => {
      toast.success(`Role for ${updatedUser.email} changed to ${updatedUser.role}.`);
      queryClient.invalidateQueries({ queryKey: ['adminUsers'] });
    },
    onError: (err) => {
      toast.error(err.message || 'Failed to update user role.');
    },
  });

  // Mutation for toggling active status
  const updateStatusMutation = useMutation<UserOut, ApiError, { userId: number; isActive: boolean }>({
    mutationFn: ({ userId, isActive }) =>
      api.put<UserOut>(`/admin/users/${userId}/status?is_active=${isActive}`),
    onSuccess: (updatedUser) => {
      const stateLabel = updatedUser.is_active ? 'enabled' : 'suspended';
      toast.success(`Account ${updatedUser.email} has been ${stateLabel}.`);
      queryClient.invalidateQueries({ queryKey: ['adminUsers'] });
    },
    onError: (err) => {
      toast.error(err.message || 'Failed to toggle account status.');
    },
  });

  const handleRoleChange = (userId: number, currentRole: 'USER' | 'ADMIN') => {
    const nextRole = currentRole === 'ADMIN' ? 'USER' : 'ADMIN';
    updateRoleMutation.mutate({ userId, role: nextRole });
  };

  const handleStatusChange = (userId: number, currentActive: boolean) => {
    updateStatusMutation.mutate({ userId, isActive: !currentActive });
  };

  const handleNextPage = () => {
    if (users && users.length === limit) {
      setSkip((prev) => prev + limit);
    }
  };

  const handlePrevPage = () => {
    setSkip((prev) => Math.max(0, prev - limit));
  };

  const formatDate = (isoString: string) => {
    const d = new Date(isoString);
    return d.toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  };

  return (
    <div className="flex flex-col gap-4 select-none">
      
      {/* Search Header Bar / Deleted toggler */}
      <div className="flex flex-wrap items-center justify-between gap-4 bg-hf-bg-tertiary/20 p-4 border border-hf-border rounded-xl">
        <span className="text-xs font-extrabold text-hf-text-primary tracking-tight">
          User Account Records
        </span>

        {/* Soft-deleted filter */}
        <label className="flex items-center gap-2.5 text-xs font-semibold text-hf-text-secondary cursor-pointer select-none">
          <input
            type="checkbox"
            checked={includeDeleted}
            onChange={(e) => {
              setIncludeDeleted(e.target.checked);
              setSkip(0); // Reset page
            }}
            className="h-4 w-4 rounded border-hf-border/60 bg-hf-bg-tertiary/40 text-hf-accent-end focus:ring-hf-accent-end/20 accent-hf-accent-end cursor-pointer"
          />
          Include Soft-Deleted Accounts
        </label>
      </div>

      {/* Roster logs Table container */}
      <div className="overflow-x-auto border border-hf-border/40 rounded-xl bg-hf-bg-secondary/40">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="bg-hf-bg-tertiary/40 border-b border-hf-border/40 text-hf-text-tertiary font-bold">
              <th className="p-3.5">ID</th>
              <th className="p-3.5">Email / Account</th>
              <th className="p-3.5">Administrative Role</th>
              <th className="p-3.5">Account Status</th>
              <th className="p-3.5">Created At</th>
              <th className="p-3.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              // Loading table skeletons
              Array.from({ length: 4 }).map((_, i) => (
                <tr key={i} className="border-b border-hf-border/20">
                  <td className="p-3.5"><Skeleton className="h-4 w-6 rounded" /></td>
                  <td className="p-3.5"><Skeleton className="h-4 w-40 rounded" /></td>
                  <td className="p-3.5"><Skeleton className="h-5 w-16 rounded" /></td>
                  <td className="p-3.5"><Skeleton className="h-5 w-16 rounded" /></td>
                  <td className="p-3.5"><Skeleton className="h-4 w-20 rounded" /></td>
                  <td className="p-3.5"><Skeleton className="h-7 w-20 rounded ml-auto" /></td>
                </tr>
              ))
            ) : users?.length === 0 ? (
              <tr>
                <td colSpan={6} className="p-8 text-center text-hf-text-tertiary font-semibold">
                  No accounts found under current search parameters.
                </td>
              </tr>
            ) : (
              users?.map((usr) => {
                const isSelf = usr.id === currentUser?.id;
                const isUpdating =
                  (updateRoleMutation.isPending && updateRoleMutation.variables?.userId === usr.id) ||
                  (updateStatusMutation.isPending && updateStatusMutation.variables?.userId === usr.id);

                return (
                  <tr
                    key={usr.id}
                    className="border-b border-hf-border/20 hover:bg-hf-bg-tertiary/10 transition-colors duration-150 text-hf-text-secondary"
                  >
                    <td className="p-3.5 font-bold text-hf-text-primary">{usr.id}</td>
                    <td className="p-3.5 font-semibold text-hf-text-primary">{usr.email}</td>
                    <td className="p-3.5">
                      <span className={cn(
                        'inline-flex items-center gap-1 text-[9px] font-extrabold uppercase px-2 py-0.5 rounded-full border',
                        usr.role === 'ADMIN'
                          ? 'bg-hf-error/10 text-hf-error border-hf-error/25'
                          : 'bg-hf-bg-tertiary text-hf-text-secondary border-hf-border/40'
                      )}>
                        {usr.role === 'ADMIN' && <ShieldAlert className="h-2.5 w-2.5" />}
                        {usr.role}
                      </span>
                    </td>
                    <td className="p-3.5">
                      <span className={cn(
                        'inline-flex items-center gap-1 text-[9px] font-extrabold uppercase px-2 py-0.5 rounded-full border',
                        usr.is_active
                          ? 'bg-hf-success/10 text-hf-success border-hf-success/25'
                          : 'bg-hf-warning/10 text-hf-warning border-hf-warning/25'
                      )}>
                        {usr.is_active ? <Check className="h-2.5 w-2.5" /> : <X className="h-2.5 w-2.5" />}
                        {usr.is_active ? 'Active' : 'Suspended'}
                      </span>
                    </td>
                    <td className="p-3.5 font-bold text-hf-text-tertiary">{formatDate(usr.created_at)}</td>
                    <td className="p-3.5 text-right">
                      <div className="flex items-center justify-end gap-3.5">
                        
                        {/* Status toggle Switch */}
                        <button
                          type="button"
                          disabled={isSelf || isUpdating}
                          onClick={() => handleStatusChange(usr.id, usr.is_active)}
                          className={cn(
                            'relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none focus:ring-2 focus:ring-hf-accent-start/20',
                            usr.is_active ? 'bg-hf-success' : 'bg-hf-bg-tertiary',
                            (isSelf || isUpdating) && 'opacity-40 cursor-not-allowed'
                          )}
                          title={isSelf ? 'Cannot suspend your own account' : 'Toggle status'}
                        >
                          <span
                            className={cn(
                              'pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out',
                              usr.is_active ? 'translate-x-4' : 'translate-x-0'
                            )}
                          />
                        </button>

                        {/* Role Change Selector button */}
                        <button
                          type="button"
                          disabled={isSelf || isUpdating}
                          onClick={() => handleRoleChange(usr.id, usr.role)}
                          className={cn(
                            'flex items-center gap-1 px-2.5 py-1.5 rounded-lg border text-[10px] font-bold uppercase transition-all duration-150 select-none',
                            usr.role === 'ADMIN'
                              ? 'bg-hf-bg-tertiary text-hf-text-secondary border-hf-border hover:bg-hf-bg-tertiary/80'
                              : 'bg-hf-error/10 text-hf-error border-hf-error/25 hover:bg-hf-error/20',
                            (isSelf || isUpdating) && 'opacity-40 cursor-not-allowed'
                          )}
                          title={isSelf ? 'Cannot change your own role' : `Change to ${usr.role === 'ADMIN' ? 'USER' : 'ADMIN'}`}
                        >
                          {isUpdating ? (
                            <Loader2 className="h-3 w-3 animate-spin" />
                          ) : usr.role === 'ADMIN' ? (
                            'Demote User'
                          ) : (
                            'Make Admin'
                          )}
                        </button>

                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination logs Controls */}
      <div className="flex items-center justify-between mt-2 pt-2 border-t border-hf-border/30">
        <span className="text-[10px] text-hf-text-tertiary font-bold">
          Showing page {Math.floor(skip / limit) + 1}
        </span>

        <div className="flex gap-2">
          <button
            type="button"
            disabled={skip === 0 || isLoading}
            onClick={handlePrevPage}
            className="flex items-center justify-center p-2 rounded-lg border border-hf-border/50 text-hf-text-secondary hover:text-hf-text-primary hover:bg-hf-bg-tertiary/50 disabled:opacity-40 transition-colors duration-150"
            aria-label="Previous Page"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>
          <button
            type="button"
            disabled={isPlaceholderData || (users && users.length < limit) || isLoading}
            onClick={handleNextPage}
            className="flex items-center justify-center p-2 rounded-lg border border-hf-border/50 text-hf-text-secondary hover:text-hf-text-primary hover:bg-hf-bg-tertiary/50 disabled:opacity-40 transition-colors duration-150"
            aria-label="Next Page"
          >
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>

    </div>
  );
};
