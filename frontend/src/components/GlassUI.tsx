import React from 'react';
import { AlertTriangle, Inbox } from 'lucide-react';

export const GlassCard: React.FC<{
  children: React.ReactNode;
  className?: string;
  elevated?: boolean;
}> = ({ children, className = '', elevated = false }) => (
  <div className={`${elevated ? 'liquid-glass-elevated' : 'liquid-glass'} rounded-2xl p-5 ${className}`}>
    {children}
  </div>
);

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const norm = status.toLowerCase();
  let cls = 'bg-slate-500/20 text-slate-200 border-slate-400/30';
  if (['approved', 'handed_over', 'returned', 'recovered', 'strong_candidate', 'low'].includes(norm)) {
    cls = 'bg-emerald-500/20 text-emerald-300 border-emerald-400/40';
  } else if (['matched', 'potential_candidate', 'in_custodian_possession', 'reserved_for_approved_claimant', 'medium'].includes(norm)) {
    cls = 'bg-cyan-500/20 text-cyan-300 border-cyan-400/40';
  } else if (['pending_review', 'additional_evidence_requested', 'claim_under_review', 'awaiting_custody', 'reported', 'high'].includes(norm)) {
    cls = 'bg-amber-500/20 text-amber-300 border-amber-400/40';
  } else if (['rejected', 'withdrawn', 'manual_review_required', 'low_relevance'].includes(norm)) {
    cls = 'bg-red-500/20 text-red-300 border-red-400/40';
  }
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
      {status.replace(/_/g, ' ')}
    </span>
  );
};

export const SkeletonBlock: React.FC<{ className?: string }> = ({ className = 'h-24 w-full' }) => (
  <div className={`animate-pulse rounded-2xl bg-slate-200/60 dark:bg-white/10 ${className}`} />
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <GlassCard className="text-center py-10 px-6">
    <div className="mx-auto h-12 w-12 rounded-2xl bg-cyan-500/15 border border-cyan-400/30 flex items-center justify-center mb-3">
      <Inbox className="h-6 w-6 text-cyan-400" />
    </div>
    <h3 className="text-base font-semibold text-slate-900 dark:text-white">{title}</h3>
    <p className="text-sm text-slate-600 dark:text-slate-400 max-w-md mx-auto mt-1">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </GlassCard>
);

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <GlassCard className="border-red-500/40 bg-red-500/10">
    <div className="flex items-start gap-3">
      <AlertTriangle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" />
      <div className="flex-1">
        <p className="text-sm font-semibold text-red-200">Unable to load data</p>
        <p className="text-xs text-red-300/90 mt-0.5">{message}</p>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="px-3 py-1.5 rounded-lg text-xs font-medium bg-red-500/20 hover:bg-red-500/30 text-red-100 border border-red-400/30"
        >
          Retry
        </button>
      )}
    </div>
  </GlassCard>
);

export const StatCard: React.FC<{
  label: string;
  value: string | number;
  sublabel?: string;
  icon?: React.ReactNode;
}> = ({ label, value, sublabel, icon }) => (
  <GlassCard className="flex items-start justify-between gap-3">
    <div>
      <p className="text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">{label}</p>
      <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">{value}</p>
      {sublabel && <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{sublabel}</p>}
    </div>
    {icon && (
      <div className="p-2.5 rounded-xl bg-cyan-500/10 border border-cyan-400/25 text-cyan-400">
        {icon}
      </div>
    )}
  </GlassCard>
);
