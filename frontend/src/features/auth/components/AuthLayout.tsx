import React from 'react';
import { motion } from 'framer-motion';
import { Outlet } from 'react-router';

interface AuthLayoutProps {
  children?: React.ReactNode;
}

export const AuthLayout: React.FC<AuthLayoutProps> = ({ children }) => {
  return (
    <div className="flex min-h-screen bg-hf-bg-primary text-hf-text-primary overflow-hidden">
      {/* Left side: Brand hero (hidden on mobile/sm, visible on md+) */}
      <div className="hidden md:flex md:w-1/2 relative bg-hf-bg-secondary border-r border-hf-border/40 flex-col justify-between p-12 overflow-hidden select-none">
        {/* Background glow effects */}
        <div className="absolute top-[-20%] left-[-20%] w-[80%] h-[80%] rounded-full bg-hf-accent-start/10 blur-[120px]" />
        <div className="absolute bottom-[-20%] right-[-20%] w-[80%] h-[80%] rounded-full bg-hf-accent-end/10 blur-[120px]" />

        {/* Brand header */}
        <div className="flex items-center gap-3 relative z-10">
          <div className="flex items-center justify-center h-10 w-10 rounded-2xl bg-gradient-to-r from-hf-accent-start to-hf-accent-end text-white font-extrabold text-xl shadow-lg shadow-hf-accent-start/20">
            H
          </div>
          <span className="font-extrabold text-lg tracking-tight bg-gradient-to-r from-hf-accent-start to-hf-accent-end bg-clip-text text-transparent">
            HackFlow
          </span>
        </div>

        {/* Hero content */}
        <div className="my-auto relative z-10 max-w-lg">
          <motion.h1
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="text-4xl lg:text-5xl font-extrabold tracking-tight leading-[1.1] text-hf-text-primary"
          >
            Plan, discover, and build the{' '}
            <span className="bg-gradient-to-r from-hf-accent-start to-hf-accent-end bg-clip-text text-transparent">
              future of hackathons
            </span>
            .
          </motion.h1>
          <motion.p
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.15 }}
            className="mt-6 text-base text-hf-text-secondary leading-relaxed font-medium"
          >
            Receive AI-powered recommendations, formulate scoped timelines, and build collaboration teams in one centralized platform.
          </motion.p>

          {/* Floating dashboard element demonstration */}
          <motion.div
            initial={{ opacity: 0, scale: 0.9, y: 30 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            transition={{ duration: 0.6, delay: 0.3 }}
            className="mt-12 p-6 rounded-2xl bg-hf-bg-tertiary/40 border border-hf-border/50 backdrop-blur-md shadow-2xl relative"
          >
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-hf-success animate-pulse" />
              <span className="text-[10px] uppercase font-bold tracking-wider text-hf-text-tertiary">
                AI Planner Agent
              </span>
            </div>
            <div className="mt-3 text-sm font-semibold text-hf-text-primary italic leading-normal">
              &ldquo;Project scope check: Feasible. Calculated 36 available hours for 3 developers. Recommended MVP: Core Recommendation Router.&rdquo;
            </div>
            <div className="mt-4 flex items-center justify-between border-t border-hf-border/30 pt-3">
              <span className="text-xs text-hf-text-secondary font-medium">
                Time limit: 48 Hours
              </span>
              <span className="text-xs text-hf-success font-semibold">
                Feasibility: 92%
              </span>
            </div>
          </motion.div>
        </div>

        {/* Footer info */}
        <div className="text-xs text-hf-text-tertiary relative z-10 font-medium">
          &copy; 2026 HackFlow Inc. All rights reserved.
        </div>
      </div>

      {/* Right side: Form Panel (100% on mobile, 50% on desktop) */}
      <div className="w-full md:w-1/2 flex items-center justify-center p-6 sm:p-12 relative">
        {/* Mobile branding header */}
        <div className="absolute top-6 left-6 flex items-center gap-2 md:hidden">
          <div className="flex items-center justify-center h-8 w-8 rounded-xl bg-gradient-to-r from-hf-accent-start to-hf-accent-end text-white font-bold text-lg shadow-md shadow-hf-accent-start/20">
            H
          </div>
          <span className="font-bold text-sm tracking-tight text-hf-text-primary">
            HackFlow
          </span>
        </div>

        {/* Floating background blur for mobile */}
        <div className="absolute right-0 top-1/4 w-[50%] h-[50%] rounded-full bg-hf-accent-end/5 blur-[100px] pointer-events-none md:hidden" />

        <div className="w-full max-w-md relative z-10">
          {children || <Outlet />}
        </div>
      </div>
    </div>
  );
};
