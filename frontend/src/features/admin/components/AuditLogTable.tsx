import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { ShieldCheck, ArrowLeft, ArrowRight } from 'lucide-react';
import { api, ApiError } from '@/api/client';
import type { AuditLogOut } from '@/types/admin';
import { Skeleton } from '@/components/ui/Skeleton';
import { cn } from '@/lib/cn';

export const AuditLogTable: React.FC = () => {
  const [skip, setSkip] = React.useState(0);
  const [limit] = React.useState(10);
  const [actionFilter, setActionFilter] = React.useState<string>('');

  // Fetch audit logs query
  const {
    data: logs,
    isLoading,
    isPlaceholderData,
  } = useQuery<AuditLogOut[], ApiError>({
    queryKey: ['adminAuditLogs', skip, limit, actionFilter],
    queryFn: () => {
      const filterParam = actionFilter ? `&action_filter=${actionFilter}` : '';
      return api.get<AuditLogOut[]>(`/admin/audit-logs?skip=${skip}&limit=${limit}${filterParam}`);
    },
    placeholderData: (prev) => prev,
  });

  const handleNextPage = () => {
    if (logs && logs.length === limit) {
      setSkip((prev) => prev + limit);
    }
  };

  const handlePrevPage = () => {
    setSkip((prev) => Math.max(0, prev - limit));
  };

  const formatDate = (isoString: string) => {
    const d = new Date(isoString);
    return d.toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    });
  };

  const getActionBadgeVariant = (action: string) => {
    const act = action.toLowerCase();
    if (act.includes('delete') || act.includes('disable')) return 'bg-hf-error/10 text-hf-error border border-hf-error/20';
    if (act.includes('role') || act.includes('enable')) return 'bg-hf-warning/10 text-hf-warning border border-hf-warning/20';
    return 'bg-hf-info/10 text-hf-info border border-hf-info/20';
  };

  const actionTypes = [
    { value: '', label: 'All Operations' },
    { value: 'login', label: 'Login Sessions' },
    { value: 'signup', label: 'New Signups' },
    { value: 'change_user_role', label: 'Role Modifies' },
    { value: 'disable_user', label: 'Suspensions' },
    { value: 'enable_user', label: 'Activations' },
    { value: 'export_data', label: 'GDPR Exports' },
  ];

  return (
    <div className="flex flex-col gap-4 select-none animate-in fade-in duration-200">
      
      {/* Filtering Header Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 bg-hf-bg-tertiary/20 p-4 border border-hf-border rounded-xl">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4.5 w-4.5 text-hf-success animate-pulse" />
          <span className="text-xs font-extrabold text-hf-text-primary tracking-tight">
            Security & Audit Activity Logs
          </span>
        </div>

        {/* Dropdown Action Filter */}
        <div className="relative shrink-0 min-w-[160px]">
          <select
            value={actionFilter}
            onChange={(e) => {
              setActionFilter(e.target.value);
              setSkip(0); // Reset page
            }}
            className="w-full bg-hf-bg-secondary border border-hf-border text-xs text-hf-text-secondary rounded-lg py-2 px-3 transition-all duration-200 outline-none focus:border-hf-accent-start/50 cursor-pointer appearance-none"
          >
            {actionTypes.map((t) => (
              <option key={t.value} value={t.value} className="bg-hf-bg-secondary text-hf-text-primary">
                {t.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Audit Log Table */}
      <div className="overflow-x-auto border border-hf-border/40 rounded-xl bg-hf-bg-secondary/40">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="bg-hf-bg-tertiary/40 border-b border-hf-border/40 text-hf-text-tertiary font-bold">
              <th className="p-3.5">Log ID</th>
              <th className="p-3.5">Actor (ID)</th>
              <th className="p-3.5">Operation Type</th>
              <th className="p-3.5">Target</th>
              <th className="p-3.5">IP Address</th>
              <th className="p-3.5">Timestamp</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              Array.from({ length: 4 }).map((_, i) => (
                <tr key={i} className="border-b border-hf-border/20">
                  <td className="p-3.5"><Skeleton className="h-4 w-6 rounded" /></td>
                  <td className="p-3.5"><Skeleton className="h-4 w-12 rounded" /></td>
                  <td className="p-3.5"><Skeleton className="h-5 w-20 rounded" /></td>
                  <td className="p-3.5"><Skeleton className="h-4 w-12 rounded" /></td>
                  <td className="p-3.5"><Skeleton className="h-4 w-28 rounded" /></td>
                  <td className="p-3.5"><Skeleton className="h-4 w-24 rounded" /></td>
                </tr>
              ))
            ) : logs?.length === 0 ? (
              <tr>
                <td colSpan={6} className="p-8 text-center text-hf-text-tertiary font-semibold">
                  No security audits found under this operation selector.
                </td>
              </tr>
            ) : (
              logs?.map((log) => (
                <tr
                  key={log.id}
                  className="border-b border-hf-border/20 hover:bg-hf-bg-tertiary/10 transition-colors duration-150 text-hf-text-secondary"
                >
                  <td className="p-3.5 font-bold text-hf-text-primary">{log.id}</td>
                  <td className="p-3.5 font-semibold text-hf-text-primary">
                    {log.actor_user_id ? `User #${log.actor_user_id}` : 'System'}
                  </td>
                  <td className="p-3.5">
                    <span className={cn(
                      'inline-flex items-center text-[9px] font-extrabold uppercase px-2 py-0.5 rounded',
                      getActionBadgeVariant(log.action)
                    )}>
                      {log.action}
                    </span>
                  </td>
                  <td className="p-3.5 font-bold text-hf-text-tertiary">
                    {log.target_type && log.target_id ? `${log.target_type} #${log.target_id}` : '—'}
                  </td>
                  <td className="p-3.5 font-semibold text-hf-text-secondary">{log.ip_address || '—'}</td>
                  <td className="p-3.5 font-bold text-hf-text-tertiary">{formatDate(log.created_at)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination controls */}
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
            disabled={isPlaceholderData || (logs && logs.length < limit) || isLoading}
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
