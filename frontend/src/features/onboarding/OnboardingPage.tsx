import React from 'react';
import { useNavigate } from 'react-router';
import { motion, AnimatePresence } from 'framer-motion';
import { toast } from 'sonner';
import { api, ApiError } from '@/api/client';
import type { UserProfileUpdate } from '@/types/user';
import { useAuthStore } from '@/stores/authStore';
import { Card } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { StepProfile } from './components/StepProfile';
import { StepSkills } from './components/StepSkills';
import { StepDomains } from './components/StepDomains';
import { ArrowLeft, ArrowRight, Check } from 'lucide-react';

const slideVariants = {
  enter: (direction: number) => ({
    x: direction > 0 ? 300 : -300,
    opacity: 0,
  }),
  center: {
    x: 0,
    opacity: 1,
    transition: {
      duration: 0.3,
      ease: 'easeOut' as const,
    },
  },
  exit: (direction: number) => ({
    x: direction < 0 ? 300 : -300,
    opacity: 0,
    transition: {
      duration: 0.25,
      ease: 'easeIn' as const,
    },
  }),
};

export const OnboardingPage: React.FC = () => {
  const navigate = useNavigate();
  const checkSession = useAuthStore((state) => state.checkSession);
  const [step, setStep] = React.useState(0);
  const [direction, setDirection] = React.useState(1); // 1 = forward, -1 = backward
  const [loading, setLoading] = React.useState(false);

  const [formData, setFormData] = React.useState<Partial<UserProfileUpdate>>({
    full_name: '',
    display_name: '',
    bio: '',
    location: '',
    timezone: 'UTC',
    skills: [],
    domains: [],
  });

  const [errors, setErrors] = React.useState<Record<string, string>>({});

  const handleDataChange = (data: Partial<UserProfileUpdate>) => {
    setFormData((prev) => ({ ...prev, ...data }));
    // Clear errors when fields are edited
    const updatedErrors = { ...errors };
    Object.keys(data).forEach((key) => {
      delete updatedErrors[key];
    });
    setErrors(updatedErrors);
  };

  const validateStep = (currentStep: number): boolean => {
    const stepErrors: Record<string, string> = {};

    if (currentStep === 0) {
      if (!formData.full_name?.trim()) {
        stepErrors.full_name = 'Full name is required';
      }
      if (!formData.display_name?.trim()) {
        stepErrors.display_name = 'Display name is required';
      }
    } else if (currentStep === 1) {
      if (!formData.skills || formData.skills.length === 0) {
        stepErrors.skills = 'Please select at least one technical skill';
      }
    }

    setErrors(stepErrors);
    return Object.keys(stepErrors).length === 0;
  };

  const handleNext = () => {
    if (!validateStep(step)) {
      toast.error('Please correct the validation errors before proceeding.');
      return;
    }
    setDirection(1);
    setStep((prev) => prev + 1);
  };

  const handleBack = () => {
    setDirection(-1);
    setStep((prev) => prev - 1);
  };

  const handleSubmit = async () => {
    if (!validateStep(step)) {
      toast.error('Please correct validation errors.');
      return;
    }

    setLoading(true);
    try {
      // consolidate all profile data to submit in single PATCH request
      await api.patch('/users/me', {
        full_name: formData.full_name?.trim(),
        display_name: formData.display_name?.trim(),
        bio: formData.bio?.trim() || null,
        location: formData.location?.trim() || null,
        timezone: formData.timezone || 'UTC',
        skills: formData.skills,
        domains: formData.domains,
      });
      
      // Sync auth state locally
      await checkSession();

      toast.success('Onboarding complete! Initial recommendations generated.');
      navigate('/dashboard');
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        toast.error(err.message || 'Onboarding failed. Please review your details.');
      } else {
        toast.error('Connection failed. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  const stepsMeta = [
    { title: 'Personal Profile', subtitle: 'Step 1 of 3' },
    { title: 'Technical Stack', subtitle: 'Step 2 of 3' },
    { title: 'Business Interests', subtitle: 'Step 3 of 3' },
  ];

  return (
    <div className="min-h-[80vh] flex flex-col items-center justify-center p-4 py-12 select-none">
      {/* Container Card */}
      <div className="w-full max-w-lg flex flex-col gap-8">
        
        {/* Step Indicator Panel */}
        <div className="flex flex-col items-center gap-4">
          <div className="flex items-center justify-center gap-1">
            <span className="text-[10px] font-bold text-hf-accent-end uppercase tracking-wider">
              Onboarding Setup
            </span>
            <span className="text-[10px] text-hf-text-tertiary font-semibold">&bull;</span>
            <span className="text-[10px] text-hf-text-secondary font-semibold">
              {stepsMeta[step].subtitle}
            </span>
          </div>

          {/* Connected dots layout */}
          <div className="relative flex items-center justify-between w-64">
            <div className="absolute left-0 right-0 h-0.5 bg-hf-border/50 top-1/2 -translate-y-1/2 z-0" />
            <div
              className="absolute left-0 h-0.5 bg-gradient-to-r from-hf-accent-start to-hf-accent-end top-1/2 -translate-y-1/2 z-0 transition-all duration-300"
              style={{ width: `${(step / 2) * 100}%` }}
            />

            {[0, 1, 2].map((idx) => {
              const isActive = idx === step;
              const isCompleted = idx < step;
              return (
                <div
                  key={idx}
                  className={`h-7 w-7 rounded-full flex items-center justify-center font-bold text-xs z-10 transition-all duration-300 ring-4 ${
                    isActive
                      ? 'bg-hf-bg-secondary text-hf-accent-end border-2 border-hf-accent-end ring-hf-accent-end/10 scale-110'
                      : isCompleted
                      ? 'bg-gradient-to-r from-hf-accent-start to-hf-accent-end text-white border-none ring-hf-accent-start/15'
                      : 'bg-hf-bg-tertiary text-hf-text-tertiary border border-hf-border ring-transparent'
                  }`}
                >
                  {isCompleted ? <Check className="h-3.5 w-3.5 stroke-[3px]" /> : idx + 1}
                </div>
              );
            })}
          </div>
        </div>

        {/* Form Wizard Component Container */}
        <Card glass padding="lg" className="shadow-2xl overflow-hidden relative min-h-[380px] flex flex-col justify-between">
          <div className="flex-1 flex flex-col">
            <AnimatePresence mode="wait" custom={direction}>
              <motion.div
                key={step}
                custom={direction}
                variants={slideVariants}
                initial="enter"
                animate="center"
                exit="exit"
                className="w-full flex-1 flex flex-col justify-between"
              >
                {step === 0 && (
                  <StepProfile
                    data={formData}
                    onChange={handleDataChange}
                    errors={errors}
                  />
                )}
                {step === 1 && (
                  <StepSkills
                    data={formData}
                    onChange={handleDataChange}
                    errors={errors}
                  />
                )}
                {step === 2 && (
                  <StepDomains
                    data={formData}
                    onChange={handleDataChange}
                    errors={errors}
                  />
                )}
              </motion.div>
            </AnimatePresence>
          </div>

          {/* Wizard Action Controls */}
          <div className="flex items-center justify-between border-t border-hf-border/50 pt-6 mt-8">
            <Button
              variant="secondary"
              onClick={handleBack}
              disabled={step === 0 || loading}
              leftIcon={<ArrowLeft className="h-4 w-4" />}
            >
              Back
            </Button>

            {step < 2 ? (
              <Button
                variant="primary"
                onClick={handleNext}
                disabled={loading}
                rightIcon={<ArrowRight className="h-4 w-4" />}
              >
                Next Step
              </Button>
            ) : (
              <Button
                variant="primary"
                onClick={handleSubmit}
                isLoading={loading}
                rightIcon={<Check className="h-4 w-4" />}
              >
                Submit Form
              </Button>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
};
