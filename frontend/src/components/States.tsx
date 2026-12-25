import React from 'react';
import { AlertTriangle, Database, RefreshCw } from 'lucide-react';

export const LoadingState: React.FC<{ label?: string }> = ({ label = 'Loading analytics...' }) => (
  <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 animate-pulse" aria-busy="true">
    <div className="lg:col-span-7 space-y-5">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
        <div className="h-[230px] rounded-[28px] bg-[#1D1D1D]" />
        <div className="h-[230px] rounded-[28px] bg-[#1D1D1D]" />
      </div>
      <div className="h-[260px] rounded-[28px] bg-[#1D1D1D]" />
    </div>
    <div className="lg:col-span-5 h-[510px] rounded-[28px] bg-[#1D1D1D]" />
    <span className="sr-only">{label}</span>
  </div>
);

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div className="bg-[#1D1D1D] border border-[#FF9B2F]/40 rounded-[28px] p-8 flex flex-col items-center text-center max-w-xl mx-auto my-8">
    <div className="w-12 h-12 rounded-full bg-[#FF9B2F]/15 text-[#FF9B2F] flex items-center justify-center mb-4">
      <AlertTriangle className="w-6 h-6" />
    </div>
    <h3 className="font-display font-bold uppercase text-xl text-white tracking-wide">Unable to load view</h3>
    <p className="text-sm text-[#8C8C8C] mt-2">{message}</p>
    {onRetry && (
      <button
        type="button"
        onClick={onRetry}
        className="mt-5 h-11 px-6 rounded-full bg-[#B9F54F] text-[#050505] font-semibold text-sm inline-flex items-center gap-2"
      >
        <RefreshCw className="w-4 h-4" /> Retry
      </button>
    )}
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}> = ({ title, description, actionLabel, onAction }) => (
  <div className="bg-[#1D1D1D] border border-[#2E2E2E] rounded-[28px] p-10 flex flex-col items-center text-center">
    <div className="w-12 h-12 rounded-full bg-[#262626] text-[#B9F54F] flex items-center justify-center mb-4">
      <Database className="w-6 h-6" />
    </div>
    <h3 className="font-display font-bold uppercase text-2xl text-white tracking-wide">{title}</h3>
    <p className="text-sm text-[#8C8C8C] mt-2 max-w-md">{description}</p>
    {actionLabel && onAction && (
      <button
        type="button"
        onClick={onAction}
        className="mt-6 h-11 px-6 rounded-full bg-[#B9F54F] text-[#050505] font-semibold text-sm hover:opacity-90 transition-opacity"
      >
        {actionLabel}
      </button>
    )}
  </div>
);

export const DemoBadge: React.FC = () => (
  <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#FF9B2F] text-[#050505] text-[11px] font-bold uppercase tracking-wider shrink-0">
    Demo data · Synthetic
  </span>
);
