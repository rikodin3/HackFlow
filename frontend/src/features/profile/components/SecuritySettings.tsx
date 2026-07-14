import React from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { toast } from 'sonner';
import { Lock, ShieldAlert, KeyRound, QrCode, ClipboardCheck } from 'lucide-react';
import { Input } from '@/components/ui/Input';
import { Button } from '@/components/ui/Button';

const passwordSchema = z
  .object({
    currentPassword: z.string().min(1, 'Current password is required'),
    newPassword: z
      .string()
      .min(8, 'Password must be at least 8 characters')
      .regex(/[a-z]/, 'Password must contain at least one lowercase letter')
      .regex(/[A-Z]/, 'Password must contain at least one uppercase letter')
      .regex(/[0-9]/, 'Password must contain at least one number')
      .regex(/[^a-zA-Z0-9]/, 'Password must contain at least one special character'),
    confirmPassword: z.string().min(1, 'Please confirm your new password'),
  })
  .refine((data) => data.newPassword === data.confirmPassword, {
    message: 'Passwords do not match',
    path: ['confirmPassword'],
  });

type PasswordSchema = z.infer<typeof passwordSchema>;

export const SecuritySettings: React.FC = () => {
  const [passLoading, setPassLoading] = React.useState(false);
  const [twoFactorEnabled, setTwoFactorEnabled] = React.useState(false);
  const [twoFactorSetupStep, setTwoFactorSetupStep] = React.useState<'toggle' | 'qr' | 'verified'>('toggle');
  const [totpCode, setTotpCode] = React.useState('');
  const [totpError, setTotpError] = React.useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<PasswordSchema>({
    resolver: zodResolver(passwordSchema),
  });

  const onSubmitPassword = async (_data: PasswordSchema) => {
    setPassLoading(true);
    // Simulate API update
    setTimeout(() => {
      setPassLoading(false);
      reset({ currentPassword: '', newPassword: '', confirmPassword: '' });
      toast.success('Your password has been changed successfully!');
    }, 1500);
  };

  const handleToggle2FA = () => {
    if (twoFactorEnabled) {
      setTwoFactorEnabled(false);
      setTwoFactorSetupStep('toggle');
      toast.success('Two-factor authentication disabled.');
    } else {
      setTwoFactorSetupStep('qr');
    }
  };

  const verifyTotp = () => {
    if (totpCode.length !== 6 || !/^\d+$/.test(totpCode)) {
      setTotpError('Please enter a valid 6-digit numeric code.');
      return;
    }
    setTotpError(null);
    setTwoFactorEnabled(true);
    setTwoFactorSetupStep('verified');
    toast.success('Two-Factor authentication activated successfully!');
  };

  return (
    <div className="flex flex-col gap-8 select-none">
      
      {/* Change Password Card */}
      <div className="flex flex-col gap-5">
        <div className="flex flex-col gap-1">
          <h4 className="text-sm font-bold tracking-tight text-hf-text-primary flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-hf-text-tertiary" />
            Update Password
          </h4>
          <p className="text-xs text-hf-text-secondary">
            Change your account credentials password regularly for security.
          </p>
        </div>

        <form onSubmit={handleSubmit(onSubmitPassword)} className="flex flex-col gap-4 max-w-md">
          <Input
            label="Current Password"
            type="password"
            placeholder="••••••••"
            leftIcon={<Lock className="h-4 w-4" />}
            error={errors.currentPassword?.message}
            {...register('currentPassword')}
          />

          <Input
            label="New Password"
            type="password"
            placeholder="••••••••"
            leftIcon={<Lock className="h-4 w-4" />}
            error={errors.newPassword?.message}
            {...register('newPassword')}
          />

          <Input
            label="Confirm New Password"
            type="password"
            placeholder="••••••••"
            leftIcon={<Lock className="h-4 w-4" />}
            error={errors.confirmPassword?.message}
            {...register('confirmPassword')}
          />

          <Button type="submit" isLoading={passLoading} className="mt-2 self-start shrink-0">
            Save Password
          </Button>
        </form>
      </div>

      <div className="border-t border-hf-border/40" />

      {/* 2FA Card Setup */}
      <div className="flex flex-col gap-5">
        <div className="flex flex-col gap-1">
          <h4 className="text-sm font-bold tracking-tight text-hf-text-primary flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-hf-text-tertiary" />
            Two-Factor Authentication (2FA)
          </h4>
          <p className="text-xs text-hf-text-secondary">
            Protect your profile from hijackings by requiring a security key token on logins.
          </p>
        </div>

        {twoFactorSetupStep === 'toggle' && (
          <div className="flex items-center justify-between p-4 rounded-xl border border-hf-border bg-hf-bg-tertiary/10 max-w-xl">
            <div className="flex flex-col gap-1">
              <span className="text-xs font-bold text-hf-text-primary">
                Google Authenticator / Authy support
              </span>
              <span className="text-[10px] text-hf-text-tertiary font-semibold">
                Use a security app to scan QR codes and generate TOTP credentials.
              </span>
            </div>
            <Button onClick={handleToggle2FA} variant="secondary" className="py-2.5 px-4 font-semibold text-xs shrink-0">
              Setup 2FA
            </Button>
          </div>
        )}

        {twoFactorSetupStep === 'qr' && (
          <div className="p-5 rounded-2xl border border-hf-border bg-hf-bg-secondary/40 flex flex-col md:flex-row gap-6 max-w-xl animate-in zoom-in duration-150">
            {/* Mock QR Code block */}
            <div className="h-40 w-40 bg-white p-3 rounded-xl border border-hf-border flex items-center justify-center shrink-0 self-center">
              <QrCode className="h-full w-full text-black stroke-[1.25]" />
            </div>

            {/* Verification Inputs */}
            <div className="flex-1 flex flex-col justify-between gap-4">
              <div className="flex flex-col gap-1.5">
                <span className="text-xs font-bold text-hf-text-primary">
                  1. Scan the QR Code
                </span>
                <p className="text-[10px] text-hf-text-secondary leading-relaxed">
                  Open your TOTP authenticator (Google Authenticator, Microsoft Authenticator, Authy) and scan the QR barcode above.
                </p>
              </div>

              <div className="flex flex-col gap-2">
                <span className="text-xs font-bold text-hf-text-primary">
                  2. Enter Verification Code
                </span>
                <div className="flex gap-2">
                  <div className="flex-1">
                    <Input
                      placeholder="e.g. 123456"
                      value={totpCode}
                      onChange={(e) => setTotpCode(e.target.value)}
                      error={totpError || undefined}
                      className="py-2.5 px-3 text-sm tracking-widest text-center"
                    />
                  </div>
                  <Button onClick={verifyTotp} variant="primary" className="py-2.5 px-4 text-xs font-semibold shrink-0">
                    Verify
                  </Button>
                </div>
              </div>
            </div>
          </div>
        )}

        {twoFactorSetupStep === 'verified' && (
          <div className="flex items-center justify-between p-4 rounded-xl border border-hf-success/20 bg-hf-success/5 max-w-xl animate-in zoom-in duration-200">
            <div className="flex items-center gap-3">
              <div className="h-9 w-9 rounded-full bg-hf-success/10 flex items-center justify-center text-hf-success shrink-0">
                <ClipboardCheck className="h-5 w-5" />
              </div>
              <div className="flex flex-col">
                <span className="text-xs font-bold text-hf-success">
                  Two-Factor Authentication Active
                </span>
                <span className="text-[10px] text-hf-text-tertiary font-semibold">
                  TOTP checking is now bound to your account profile login flows.
                </span>
              </div>
            </div>
            <Button onClick={handleToggle2FA} variant="secondary" className="py-2 px-3 text-[10px] shrink-0">
              Deactivate
            </Button>
          </div>
        )}

      </div>
    </div>
  );
};
