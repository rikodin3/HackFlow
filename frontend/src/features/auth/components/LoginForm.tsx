import React from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { useNavigate, Link } from 'react-router';
import { Mail, Lock, ArrowRight, ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';
import { useAuthStore } from '@/stores/authStore';
import { api, ApiError } from '@/api/client';
import { Input } from '@/components/ui/Input';
import { Button } from '@/components/ui/Button';

const GoogleIcon = (props: React.SVGProps<SVGSVGElement>) => (
  <svg viewBox="0 0 24 24" width="1em" height="1em" fill="currentColor" {...props}>
    <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
    <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
    <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22-.19-.63z" />
    <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
  </svg>
);

const GithubIcon = (props: React.SVGProps<SVGSVGElement>) => (
  <svg viewBox="0 0 24 24" width="1em" height="1em" fill="currentColor" {...props}>
    <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />
  </svg>
);

const loginSchema = z.object({
  email: z.string().min(1, 'Email is required').email('Please enter a valid email address'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
  rememberMe: z.boolean().optional(),
});

type LoginSchema = z.infer<typeof loginSchema>;

const totpSchema = z.object({
  code: z.string().length(6, 'Verification code must be exactly 6 digits').regex(/^\d+$/, 'Code must contain only numbers'),
});

type TotpSchema = z.infer<typeof totpSchema>;

export const LoginForm: React.FC = () => {
  const navigate = useNavigate();
  const { setUser } = useAuthStore();
  const [loading, setLoading] = React.useState(false);
  const [require2fa, setRequire2fa] = React.useState(false);
  const [userId, setUserId] = React.useState<number | null>(null);
  const [formError, setFormError] = React.useState<string | null>(null);

  const {
    register: registerLogin,
    handleSubmit: handleSubmitLogin,
    formState: { errors: loginErrors },
  } = useForm<LoginSchema>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '', rememberMe: false },
  });

  const {
    register: registerTotp,
    handleSubmit: handleSubmitTotp,
    formState: { errors: totpErrors },
  } = useForm<TotpSchema>({
    resolver: zodResolver(totpSchema),
    defaultValues: { code: '' },
  });

  const onLoginSubmit = async (data: LoginSchema) => {
    setLoading(true);
    setFormError(null);
    try {
      const response = await api.post<{
        message: string;
        user?: { id: number; email: string; role: 'USER' | 'ADMIN' };
        require_2fa?: boolean;
        user_id?: number;
      }>('/auth/login', {
        email: data.email.trim().toLowerCase(),
        password: data.password,
      });

      if (response.require_2fa) {
        setRequire2fa(true);
        setUserId(response.user_id || null);
        toast.info('Two-Factor Authentication required. Please enter your code.');
      } else if (response.user) {
        setUser(response.user);
        toast.success('Successfully logged in!');
        navigate('/dashboard');
      }
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setFormError(err.message || 'Invalid email or password.');
      } else {
        toast.error('Network connection failed. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  const onTotpSubmit = async (data: TotpSchema) => {
    if (!userId) return;
    setLoading(true);
    setFormError(null);
    try {
      const response = await api.post<{
        message: string;
        user: { id: number; email: string; role: 'USER' | 'ADMIN' };
      }>('/auth/verify-2fa', {
        user_id: userId,
        code: data.code.trim(),
      });

      setUser(response.user);
      toast.success('Successfully authenticated!');
      navigate('/dashboard');
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setFormError(err.message || 'Invalid or expired verification code.');
      } else {
        toast.error('Verification request failed. Please check your network.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleOAuth = (provider: 'google' | 'github') => {
    // Redirect to backend OAuth route
    window.location.href = `/api/v1/auth/oauth/${provider}/login`;
  };

  if (require2fa) {
    return (
      <div className="flex flex-col gap-6 select-none">
        <div className="flex flex-col gap-2">
          <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
            Two-Factor Verification
          </h2>
          <p className="text-sm text-hf-text-secondary">
            Enter the 6-digit authorization code generated by your authenticator app.
          </p>
        </div>

        {formError && (
          <div className="p-3.5 rounded-xl bg-hf-error/10 border border-hf-error/25 text-xs text-hf-error font-medium">
            {formError}
          </div>
        )}

        <form onSubmit={handleSubmitTotp(onTotpSubmit)} className="flex flex-col gap-4">
          <Input
            label="Verification Code"
            type="text"
            maxLength={6}
            placeholder="000000"
            leftIcon={<ShieldCheck className="h-4 w-4" />}
            error={totpErrors.code?.message}
            {...registerTotp('code')}
          />

          <Button type="submit" isLoading={loading} className="mt-2">
            Verify Code
          </Button>

          <button
            type="button"
            onClick={() => {
              setRequire2fa(false);
              setUserId(null);
              setFormError(null);
            }}
            className="text-xs text-center text-hf-text-tertiary hover:text-hf-text-secondary transition-colors duration-150 py-1 font-semibold"
          >
            Back to Sign In
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2 select-none">
        <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
          Sign In
        </h2>
        <p className="text-sm text-hf-text-secondary">
          Enter your credentials to access your HackFlow account.
        </p>
      </div>

      {formError && (
        <div className="p-3.5 rounded-xl bg-hf-error/10 border border-hf-error/25 text-xs text-hf-error font-medium">
          {formError}
        </div>
      )}

      <form onSubmit={handleSubmitLogin(onLoginSubmit)} className="flex flex-col gap-4">
        <Input
          label="Email Address"
          type="email"
          placeholder="name@example.com"
          leftIcon={<Mail className="h-4 w-4" />}
          error={loginErrors.email?.message}
          {...registerLogin('email')}
        />

        <div className="flex flex-col gap-1.5">
          <div className="flex justify-between items-center select-none">
            <label className="text-xs font-semibold text-hf-text-secondary tracking-wider uppercase">
              Password
            </label>
            <Link
              to="/forgot-password"
              className="text-xs font-semibold text-hf-accent-end hover:text-hf-accent-end/80 transition-colors duration-150"
            >
              Forgot password?
            </Link>
          </div>
          <Input
            type="password"
            placeholder="••••••••"
            leftIcon={<Lock className="h-4 w-4" />}
            error={loginErrors.password?.message}
            {...registerLogin('password')}
          />
        </div>

        {/* Remember me checkbox */}
        <div className="flex items-center gap-2.5 py-1 select-none">
          <input
            id="rememberMe"
            type="checkbox"
            className="h-4.5 w-4.5 rounded bg-hf-bg-tertiary border-hf-border focus:ring-hf-accent-start/20 text-hf-accent-start cursor-pointer transition-all duration-150"
            {...registerLogin('rememberMe')}
          />
          <label
            htmlFor="rememberMe"
            className="text-xs text-hf-text-secondary font-medium cursor-pointer"
          >
            Remember this device for 30 days
          </label>
        </div>

        <Button type="submit" isLoading={loading} rightIcon={<ArrowRight className="h-4 w-4" />} className="mt-2">
          Sign In
        </Button>
      </form>

      {/* Divider */}
      <div className="relative flex py-2 items-center select-none">
        <div className="flex-grow border-t border-hf-border/50"></div>
        <span className="flex-shrink mx-4 text-xs font-semibold text-hf-text-tertiary uppercase tracking-wider">
          Or continue with
        </span>
        <div className="flex-grow border-t border-hf-border/50"></div>
      </div>

      {/* OAuth Buttons */}
      <div className="grid grid-cols-2 gap-3">
        <button
          type="button"
          onClick={() => handleOAuth('google')}
          className="flex items-center justify-center gap-2 py-3 px-4 rounded-xl border border-hf-border bg-hf-bg-tertiary/40 hover:bg-hf-bg-tertiary/80 text-sm font-semibold text-hf-text-secondary hover:text-hf-text-primary transition-all duration-200"
        >
          <GoogleIcon className="h-4 w-4 shrink-0" />
          Google
        </button>
        <button
          type="button"
          onClick={() => handleOAuth('github')}
          className="flex items-center justify-center gap-2 py-3 px-4 rounded-xl border border-hf-border bg-hf-bg-tertiary/40 hover:bg-hf-bg-tertiary/80 text-sm font-semibold text-hf-text-secondary hover:text-hf-text-primary transition-all duration-200"
        >
          <GithubIcon className="h-4 w-4 shrink-0" />
          GitHub
        </button>
      </div>

      <p className="text-center text-xs text-hf-text-secondary font-medium py-1 select-none">
        Don&apos;t have an account?{' '}
        <Link
          to="/signup"
          className="font-bold text-hf-accent-end hover:text-hf-accent-end/80 transition-colors duration-150"
        >
          Sign Up
        </Link>
      </p>
    </div>
  );
};
