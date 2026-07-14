import { createBrowserRouter, Navigate } from 'react-router';
import { AuthLayout } from '@/features/auth/components/AuthLayout';
import { LoginPage } from '@/features/auth/LoginPage';
import { SignupPage } from '@/features/auth/SignupPage';
import { ForgotPasswordPage } from '@/features/auth/ForgotPasswordPage';
import { ResetPasswordPage } from '@/features/auth/ResetPasswordPage';
import { VerifyEmailPage } from '@/features/auth/VerifyEmailPage';

import { ProtectedRoute } from './ProtectedRoute';
import { AppShell } from '@/components/layout/AppShell';
import { DashboardPage } from '@/features/dashboard/DashboardPage';
import { OnboardingPage } from '@/features/onboarding/OnboardingPage';
import { RecommendationsPage } from '@/features/recommendations/RecommendationsPage';
import { ProfilePage } from '@/features/profile/ProfilePage';
import { TeamsPage } from '@/features/teams/TeamsPage';
import { TeamDiscoveryPage } from '@/features/teams/TeamDiscoveryPage';
import { TeamSettingsPage } from '@/features/teams/TeamSettingsPage';
import { WorkspacePage } from '@/features/workspace/WorkspacePage';

import { AdminRoute } from './AdminRoute';
import { AdminPage } from '@/features/admin/AdminPage';

export const router = createBrowserRouter([
  // Public routes
  {
    element: <AuthLayout />,
    children: [
      { path: '/login', element: <LoginPage /> },
      { path: '/signup', element: <SignupPage /> },
      { path: '/forgot-password', element: <ForgotPasswordPage /> },
      { path: '/reset-password', element: <ResetPasswordPage /> },
      { path: '/verify', element: <VerifyEmailPage /> },
    ],
  },
  // Protected routes
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppShell />,
        children: [
          { path: '/', element: <Navigate to="/dashboard" replace /> },
          { path: '/dashboard', element: <DashboardPage /> },
          { path: '/onboarding', element: <OnboardingPage /> },
          { path: '/recommendations', element: <RecommendationsPage /> },
          { path: '/profile', element: <ProfilePage /> },
          { path: '/teams', element: <TeamsPage /> },
          { path: '/teams/discover', element: <TeamDiscoveryPage /> },
          { path: '/teams/:teamId/settings', element: <TeamSettingsPage /> },
          { path: '/teams/:teamId/workspace', element: <WorkspacePage /> },
          // Admin only
          {
            element: <AdminRoute />,
            children: [
              { path: '/admin', element: <AdminPage /> },
            ],
          },
        ],
      },
    ],
  },
]);
