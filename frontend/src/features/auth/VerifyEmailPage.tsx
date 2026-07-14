import React from 'react';
import { useNavigate, useSearchParams, Link } from 'react-router';
import { Loader2, CheckCircle2, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { api, ApiError } from '@/api/client';
import { Button } from '@/components/ui/Button';

export const VerifyEmailPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token');

  const [status, setStatus] = React.useState<'loading' | 'success' | 'error'>('loading');
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!token) {
      setStatus('error');
      setErrorMessage('Verification token is missing from the URL.');
      return;
    }

    const triggerVerification = async () => {
      try {
        await api.post(`/auth/verify-email?token=${token}`);
        setStatus('success');
        toast.success('Email verified successfully!');
        
        // Auto redirect to login page after 3 seconds
        setTimeout(() => {
          navigate('/login');
        }, 3000);
      } catch (err: unknown) {
        setStatus('error');
        if (err instanceof ApiError) {
          setErrorMessage(err.message || 'Invalid or expired email verification link.');
        } else {
          setErrorMessage('Connection failed. Please check your network.');
        }
      }
    };

    triggerVerification();
  }, [token, navigate]);

  return (
    <>
      <div className="flex flex-col items-center text-center gap-6 py-6 select-none animate-in zoom-in duration-200">
        {status === 'loading' && (
          <>
            <div className="h-16 w-16 rounded-full bg-hf-bg-tertiary border border-hf-border flex items-center justify-center text-hf-accent-end shadow-md">
              <Loader2 className="h-8 w-8 animate-spin" />
            </div>
            <div className="flex flex-col gap-2">
              <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
                Verifying Email
              </h2>
              <p className="text-sm text-hf-text-secondary">
                Please wait while we validate your email verification link.
              </p>
            </div>
          </>
        )}

        {status === 'success' && (
          <>
            <div className="h-16 w-16 rounded-full bg-hf-success/10 border border-hf-success/20 flex items-center justify-center text-hf-success shadow-lg shadow-hf-success/5 animate-in zoom-in duration-300">
              <CheckCircle2 className="h-8 w-8" />
            </div>
            <div className="flex flex-col gap-2">
              <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
                Email Verified
              </h2>
              <p className="text-sm text-hf-text-secondary max-w-sm">
                Your email has been confirmed successfully. Redirecting you to sign in page...
              </p>
            </div>
            <div className="w-full mt-2">
              <Link to="/login" className="w-full">
                <Button className="w-full">Proceed to Sign In</Button>
              </Link>
            </div>
          </>
        )}

        {status === 'error' && (
          <>
            <div className="h-16 w-16 rounded-full bg-hf-error/10 border border-hf-error/20 flex items-center justify-center text-hf-error shadow-lg shadow-hf-error/5 animate-in zoom-in duration-300">
              <XCircle className="h-8 w-8" />
            </div>
            <div className="flex flex-col gap-2">
              <h2 className="text-2xl font-bold tracking-tight text-hf-text-primary">
                Verification Failed
              </h2>
              <p className="text-sm text-hf-text-secondary leading-relaxed max-w-sm">
                {errorMessage || 'The verification link is invalid, expired, or has already been used.'}
              </p>
            </div>
            <div className="w-full mt-2">
              <Link to="/login" className="w-full">
                <Button className="w-full">Back to Sign In</Button>
              </Link>
            </div>
          </>
        )}
      </div>
    </>
  );
};
