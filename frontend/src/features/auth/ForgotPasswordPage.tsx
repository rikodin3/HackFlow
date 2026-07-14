import React from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link } from 'react-router';
import { Mail, ArrowRight, CheckCircle2, ArrowLeft } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '@/api/client';
import { Input } from '@/components/ui/Input';
import { Button } from '@/components/ui/Button';

const forgotPasswordSchema = z.object({
  email: z.string().min(1, 'Email is required').email('Please enter a valid email address'),
});

type ForgotPasswordSchema = z.infer<typeof forgotPasswordSchema>;

export const ForgotPasswordPage: React.FC = () => {
  const [loading, setLoading] = React.useState(false);
  const [submitted, setSubmitted] = React.useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ForgotPasswordSchema>({
    resolver: zodResolver(forgotPasswordSchema),
    defaultValues: { email: '' },
  });

  const onSubmit = async (data: ForgotPasswordSchema) => {
    setLoading(true);
    try {
      await api.post('/auth/forgot-password', {
        email: data.email.trim().toLowerCase(),
      });
      setSubmitted(true);
      toast.success('Password reset request submitted.');
    } catch {
      // In case of connection failure
      toast.error('Network connection failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      {submitted ? (
        <div className="flex flex-col items-center text-center gap-6 py-6 select-none">
          <div className="h-16 w-16 rounded-full bg-hf-success/10 border border-hf-success/20 flex items-center justify-center text-hf-success shadow-lg shadow-hf-success/5 animate-in zoom-in duration-200">
            <CheckCircle2 className="h-8 w-8" />
          </div>
          <div className="flex flex-col gap-2">
            <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
              Check Your Inbox
            </h2>
            <p className="text-sm text-hf-text-secondary leading-relaxed max-w-sm">
              If an account is associated with that email, a password reset link has been dispatched. Please review your email client inbox and spam folders.
            </p>
          </div>
          <div className="w-full mt-2">
            <Link to="/login" className="w-full">
              <Button className="w-full">Back to Sign In</Button>
            </Link>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-6">
          <div className="flex flex-col gap-2 select-none">
            <div className="flex items-center gap-1 mb-1">
              <Link to="/login" className="inline-flex items-center gap-1.5 text-xs font-semibold text-hf-text-tertiary hover:text-hf-text-secondary transition-colors duration-150">
                <ArrowLeft className="h-3 w-3" />
                Back to Login
              </Link>
            </div>
            <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
              Reset Password
            </h2>
            <p className="text-sm text-hf-text-secondary">
              Enter your email address and we will forward a secure recovery link.
            </p>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4">
            <Input
              label="Email Address"
              type="email"
              placeholder="name@example.com"
              leftIcon={<Mail className="h-4 w-4" />}
              error={errors.email?.message}
              {...register('email')}
            />

            <Button type="submit" isLoading={loading} rightIcon={<ArrowRight className="h-4 w-4" />} className="mt-2">
              Send Recovery Link
            </Button>
          </form>
        </div>
      )}
    </>
  );
};
