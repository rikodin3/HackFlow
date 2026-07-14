import React from 'react';
import { Button } from '@/components/ui/Button';
import { Modal } from '@/components/ui/Modal';
import { Input } from '@/components/ui/Input';
import { Download, Trash2, AlertTriangle, AlertOctagon } from 'lucide-react';
import { toast } from 'sonner';
import { api, ApiError } from '@/api/client';
import { useAuthStore } from '@/stores/authStore';

export const DangerZone: React.FC = () => {
  const logoutState = useAuthStore((state) => state.logout);
  const [exportLoading, setExportLoading] = React.useState(false);
  const [deleteLoading, setDeleteLoading] = React.useState(false);
  
  const [deleteModalOpen, setDeleteModalOpen] = React.useState(false);
  const [confirmText, setConfirmText] = React.useState('');
  const [deleteError, setDeleteError] = React.useState<string | null>(null);

  const handleExportData = async () => {
    setExportLoading(true);
    try {
      const data = await api.post<any>('/users/me/export');
      
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `hackflow_user_profile_export.json`;
      a.click();
      window.URL.revokeObjectURL(url);
      
      toast.success('PII and audit logs exported successfully!');
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        toast.error(err.message || 'Export failed.');
      } else {
        toast.error('Failed to connect to export endpoint.');
      }
    } finally {
      setExportLoading(false);
    }
  };

  const handleDeleteAccount = async () => {
    if (confirmText !== 'DELETE') {
      setDeleteError('Please type "DELETE" exactly to confirm.');
      return;
    }

    setDeleteError(null);
    setDeleteLoading(true);
    try {
      await api.delete('/users/me');
      toast.success('Your account has been deactivated successfully.');
      
      // Clear auth cookies & Zustand store local states
      logoutState();
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        toast.error(err.message || 'Failed to request account deletion.');
      } else {
        toast.error('Connection failed during account deactivation.');
      }
    } finally {
      setDeleteLoading(false);
      setDeleteModalOpen(false);
    }
  };

  return (
    <div className="flex flex-col gap-6 select-none">
      
      {/* GDPR Export Card */}
      <div className="flex flex-col gap-4">
        <div className="flex flex-col gap-1">
          <h4 className="text-sm font-bold tracking-tight text-hf-text-primary flex items-center gap-2">
            <Download className="h-4 w-4 text-hf-text-tertiary" />
            GDPR Data Portability (Art. 20)
          </h4>
          <p className="text-xs text-hf-text-secondary">
            Request and download a JSON compilation of your profile data, recommendations, and security logs.
          </p>
        </div>
        <div className="flex">
          <Button
            onClick={handleExportData}
            isLoading={exportLoading}
            variant="secondary"
            leftIcon={<Download className="h-4 w-4" />}
          >
            Export All Profile Data
          </Button>
        </div>
      </div>

      <div className="border-t border-hf-border/40" />

      {/* Account Deactivation Card */}
      <div className="flex flex-col gap-4">
        <div className="flex flex-col gap-1">
          <h4 className="text-sm font-bold tracking-tight text-hf-error flex items-center gap-2">
            <AlertTriangle className="h-4 w-4" />
            Deactivate HackFlow Account
          </h4>
          <p className="text-xs text-hf-text-secondary">
            Deactivating your profile will instantly revoke your active sessions. All personal data is scheduled for erasure in 30 days.
          </p>
        </div>
        <div className="flex">
          <Button
            onClick={() => {
              setConfirmText('');
              setDeleteError(null);
              setDeleteModalOpen(true);
            }}
            variant="secondary"
            className="border-hf-error/30 hover:border-hf-error text-hf-error hover:bg-hf-error/5"
            leftIcon={<Trash2 className="h-4 w-4" />}
          >
            Deactivate Account
          </Button>
        </div>
      </div>

      {/* Confirm Deactivate Dialog */}
      <Modal
        isOpen={deleteModalOpen}
        onClose={() => setDeleteModalOpen(false)}
        title="Confirm Account Deactivation"
        size="sm"
      >
        <div className="flex flex-col gap-4 select-none">
          <div className="flex gap-3 p-3.5 rounded-xl border border-hf-error/20 bg-hf-error/5 text-hf-error text-xs font-semibold leading-relaxed">
            <AlertOctagon className="h-5 w-5 shrink-0 mt-0.5" />
            <span>
              This is a high-risk operation. You will be logged out immediately, and all dashboard matches will be archived. You can reactivate by signing in before the 30-day grace period.
            </span>
          </div>

          <div className="flex flex-col gap-1.5 mt-2">
            <label className="text-xs font-bold text-hf-text-primary">
              Type <span className="font-extrabold text-hf-error bg-hf-error/5 px-1.5 py-0.5 rounded border border-hf-error/15">DELETE</span> below to confirm deactivation:
            </label>
            <Input
              placeholder="DELETE"
              value={confirmText}
              onChange={(e) => {
                setConfirmText(e.target.value);
                setDeleteError(null);
              }}
              error={deleteError || undefined}
              className="font-bold border-hf-error/25 focus:border-hf-error/50 tracking-wider text-center"
            />
          </div>

          <div className="flex items-center gap-3 justify-end w-full mt-4 pt-4 border-t border-hf-border/50">
            <Button variant="secondary" onClick={() => setDeleteModalOpen(false)}>
              Cancel
            </Button>
            <Button
              onClick={handleDeleteAccount}
              isLoading={deleteLoading}
              className="bg-hf-error hover:bg-hf-error/80 border-transparent text-white focus:ring-hf-error/20"
            >
              Confirm Deactivate
            </Button>
          </div>
        </div>
      </Modal>

    </div>
  );
};
