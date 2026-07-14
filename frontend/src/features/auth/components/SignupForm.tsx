import React from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link } from 'react-router';
import { Mail, Lock, ArrowRight, CheckCircle2 } from 'lucide-react';
import { toast } from 'sonner';
import { api, ApiError } from '@/api/client';
import { Input } from '@/components/ui/Input';
import { Button } from '@/components/ui/Button';

const signupSchema = z
  .object({
    email: z.string().min(1, 'Email is required').email('Please enter a valid email address'),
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

type SignupSchema = z.infer<typeof signupSchema>;

export const SignupForm: React.FC = () => {
  const [loading, setLoading] = React.useState(false);
  const [success, setSuccess] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<SignupSchema>({
    resolver: zodResolver(signupSchema),
    defaultValues: { email: '', password: '', confirmPassword: '' },
  });

  const passwordValue = watch('password', '');

  // Calculate password strength score (0 to 4)
  const getPasswordStrength = (pass: string): { score: number; label: string; color: string } => {
    if (!pass) return { score: 0, label: 'None', color: 'bg-hf-bg-tertiary' };
    let score = 0;
    if (pass.length >= 8) score++;
    if (/[A-Z]/.test(pass)) score++;
    if (/[0-9]/.test(pass)) score++;
    if (/[^a-zA-Z0-9]/.test(pass)) score++;

    switch (score) {
      case 1:
        return { score, label: 'Weak', color: 'bg-hf-error' };
      case 2:
        return { score, label: 'Fair', color: 'bg-hf-warning' };
      case 3:
        return { score, label: 'Good', color: 'bg-hf-info' };
      case 4:
        return { score, label: 'Strong', color: 'bg-hf-success' };
      default:
        return { score: 0, label: 'Weak', color: 'bg-hf-error' };
    }
  };

  const strength = getPasswordStrength(passwordValue);

  const onSignupSubmit = async (data: SignupSchema) => {
    setLoading(true);
    setFormError(null);
    try {
      await api.post('/auth/signup', {
        email: data.email.trim().toLowerCase(),
        password: data.password,
      });

      setSuccess(true);
      toast.success('Registration successful! Check your email.');
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setFormError(err.message || 'Signup failed. Email might already be taken.');
      } else {
        toast.error('Network connection failed. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  if (success) {
    return (
      <div className="flex flex-col items-center text-center gap-6 py-6 select-none">
        <div className="h-16 w-16 rounded-full bg-hf-success/10 border border-hf-success/20 flex items-center justify-center text-hf-success shadow-lg shadow-hf-success/5">
          <CheckCircle2 className="h-8 w-8" />
        </div>
        <div className="flex flex-col gap-2">
          <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
            Confirm Your Email
          </h2>
          <p className="text-sm text-hf-text-secondary leading-relaxed max-w-sm">
            We have sent a verification link to your registered email address. Please click the link to complete your account setup.
          </p>
        </div>
        <div className="w-full mt-2">
          <Link to="/login" className="w-full">
            <Button className="w-full">Proceed to Sign In</Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-2 select-none">
        <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
          Create Account
        </h2>
        <p className="text-sm text-hf-text-secondary">
          Join HackFlow and start building hackathon timelines.
        </p>
      </div>

      {formError && (
        <div className="p-3.5 rounded-xl bg-hf-error/10 border border-hf-error/25 text-xs text-hf-error font-medium">
          {formError}
        </div>
      )}

      <form onSubmit={handleSubmit(onSignupSubmit)} className="flex flex-col gap-4">
        <Input
          label="Email Address"
          type="email"
          placeholder="name@example.com"
          leftIcon={<Mail className="h-4 w-4" />}
          error={errors.email?.message}
          {...register('email')}
        />

        <Input
          label="Password"
          type="password"
          placeholder="••••••••"
          leftIcon={<Lock className="h-4 w-4" />}
          error={errors.password?.message}
          {...register('password')}
        />

        {/* Password Strength Indicator */}
        {passwordValue && (
          <div className="flex flex-col gap-2 select-none px-1">
            <div className="flex justify-between items-center text-xs">
              <span className="font-semibold text-hf-text-secondary">Password strength:</span>
              <span className={strength.score === 4 ? 'text-hf-success font-bold' : 'font-bold text-hf-text-primary'}>
                {strength.label}
              </span>
            </div>
            <div className="grid grid-cols-4 gap-1.5 h-1">
              {[1, 2, 3, 4].map((index) => (
                <div
                  key={index}
                  className={`h-full rounded-full transition-colors duration-300 ${
                    index <= strength.score ? strength.color : 'bg-hf-bg-tertiary'
                  }`}
                />
              ))}
            </div>
            <span className="text-[10px] text-hf-text-tertiary leading-tight">
              Must contain 8+ characters, uppercase, lowercase, numbers, and special characters.
            </span>
          </div>
        )}

        <Input
          label="Confirm Password"
          type="password"
          placeholder="••••••••"
          leftIcon={<Lock className="h-4 w-4" />}
          error={errors.confirmPassword?.message}
          {...register('confirmPassword')}
        />

        <Button type="submit" isLoading={loading} rightIcon={<ArrowRight className="h-4 w-4" />} className="mt-4">
          Create Account
        </Button>
      </form>

      <p className="text-center text-xs text-hf-text-secondary font-medium py-1 select-none">
        Already have an account?{' '}
        <Link
          to="/login"
          className="font-bold text-hf-accent-end hover:text-hf-accent-end/80 transition-colors duration-150"
        >
          Sign In
        </Link>
      </p>
    </div>
  );
};
