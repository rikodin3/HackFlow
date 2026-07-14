import React from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { useNavigate, useSearchParams, Link } from 'react-router';
import { Lock, ArrowRight, CheckCircle2, AlertTriangle } from 'lucide-react';
import { toast } from 'sonner';
import { api, ApiError } from '@/api/client';
import { Input } from '@/components/ui/Input';
import { Button } from '@/components/ui/Button';

const resetPasswordSchema = z
  .object({
    password: z
      .string()
      .min(8, 'Password must be at least 8 characters')
      .regex(/[a-z]/, 'Password must contain at least one lowercase letter')
      .regex(/[A-Z]/, 'Password must contain at least one uppercase letter')
      .regex(/[0-9]/, 'Password must contain at least one number')
      .regex(/[^a-zA-Z0-9]/, 'Password must contain at least one special character'),
    confirmPassword: z.string().min(1, 'Please confirm your password'),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: 'Passwords do not match',
    path: ['confirmPassword'],
  });

type ResetPasswordSchema = z.infer<typeof resetPasswordSchema>;

export const ResetPasswordPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token');

  const [loading, setLoading] = React.useState(false);
  const [success, setSuccess] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ResetPasswordSchema>({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: { password: '', confirmPassword: '' },
  });

  const onSubmit = async (data: ResetPasswordSchema) => {
    if (!token) {
      setFormError('Reset token is missing from the URL.');
      return;
    }
    setLoading(true);
    setFormError(null);
    try {
      await api.post('/auth/reset-password', {
        token: token,
        new_password: data.password,
      });

      setSuccess(true);
      toast.success('Password updated successfully.');
      setTimeout(() => {
        navigate('/login');
      }, 3000);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setFormError(err.message || 'Verification token is invalid or has expired.');
      } else {
        toast.error('Network connection failed. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      {!token ? (
        <div className="flex flex-col items-center text-center gap-6 py-6 select-none animate-in zoom-in duration-200">
          <div className="h-16 w-16 rounded-full bg-hf-error/10 border border-hf-error/20 flex items-center justify-center text-hf-error shadow-lg shadow-hf-error/5">
            <AlertTriangle className="h-8 w-8" />
          </div>
          <div className="flex flex-col gap-2">
            <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
              Invalid Request
            </h2>
            <p className="text-sm text-hf-text-secondary leading-relaxed max-w-sm">
              The reset token is missing. Please request a new recovery link.
            </p>
          </div>
          <div className="w-full mt-2">
            <Link to="/forgot-password" className="w-full">
              <Button className="w-full">Request Reset Link</Button>
            </Link>
          </div>
        </div>
      ) : success ? (
        <div className="flex flex-col items-center text-center gap-6 py-6 select-none animate-in zoom-in duration-200">
          <div className="h-16 w-16 rounded-full bg-hf-success/10 border border-hf-success/20 flex items-center justify-center text-hf-success shadow-lg shadow-hf-success/5">
            <CheckCircle2 className="h-8 w-8" />
          </div>
          <div className="flex flex-col gap-2">
            <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
              Password Restored
            </h2>
            <p className="text-sm text-hf-text-secondary leading-relaxed max-w-sm">
              Your password has been successfully updated. Redirecting to sign in page...
            </p>
          </div>
          <div className="w-full mt-2">
            <Link to="/login" className="w-full">
              <Button className="w-full">Proceed to Sign In</Button>
            </Link>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-6">
          <div className="flex flex-col gap-2 select-none">
            <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
              Set New Password
            </h2>
            <p className="text-sm text-hf-text-secondary">
              Enter your new credentials below to finalize recovery.
            </p>
          </div>

          {formError && (
            <div className="p-3.5 rounded-xl bg-hf-error/10 border border-hf-error/25 text-xs text-hf-error font-medium animate-in fade-in duration-200">
              {formError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4">
            <Input
              label="New Password"
              type="password"
              placeholder="••••••••"
              leftIcon={<Lock className="h-4 w-4" />}
              error={errors.password?.message}
              {...register('password')}
            />

            <Input
              label="Confirm New Password"
              type="password"
              placeholder="••••••••"
              leftIcon={<Lock className="h-4 w-4" />}
              error={errors.confirmPassword?.message}
              {...register('confirmPassword')}
            />

            <Button type="submit" isLoading={loading} rightIcon={<ArrowRight className="h-4 w-4" />} className="mt-2">
              Save Password
            </Button>
          </form>
        </div>
      )}
    </>
  );
};
