import React, { useEffect, useState } from 'react';
import { ArrowUpRight, Download } from 'lucide-react';
import { apiRequest, buildFilterParams, exportRowsToCsv } from '../api';
import { LoadingState, ErrorState } from '../components/States';
import { FilterState, ViewId } from '../types';

interface RecommendationsViewProps {
  filters: FilterState;
  isDemo: boolean;
  onNavigate: (view: ViewId) => void;
  refreshKey: number;
}

export const RecommendationsView: React.FC<RecommendationsViewProps> = ({
  filters,
  isDemo,
  onNavigate,
  refreshKey,
}) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    apiRequest(`/api/analytics/recommendations?${buildFilterParams(filters, isDemo)}`, {}, isDemo)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [JSON.stringify(filters), isDemo, refreshKey]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;

  const handleExport = () => {
    const flat = data.items.map((it: any) => ({
      priority: it.priority,
      category: it.category,
      title: it.title,
      action: it.action,
      evidence: it.evidence.join(' | '),
      threshold: it.threshold,
      caveat: it.caveat,
    }));
    exportRowsToCsv('recommendations.csv', flat);
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <p className="text-sm text-[#8C8C8C] max-w-2xl">{data.note}</p>
        {data.items.length > 0 && (
          <button
            type="button"
            onClick={handleExport}
            className="h-10 px-4 rounded-full bg-[#1D1D1D] border border-[#2E2E2E] text-[12px] font-semibold text-white hover:border-[#B9F54F] inline-flex items-center gap-2"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {data.items.map((item: any) => {
          const isHigh = item.priority === 'high';
          const badgeBg = isHigh ? '#FF9B2F' : item.priority === 'medium' ? '#FFFFFF' : '#B9F54F';
          return (
            <article
              key={item.id}
              className="bg-[#1D1D1D] border border-[#2E2E2E]/70 rounded-[28px] p-6 flex flex-col justify-between gap-4"
            >
              <div>
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className="px-3 py-1 rounded-full text-[11px] font-bold uppercase tracking-wider text-[#050505]" style={{ backgroundColor: badgeBg }}>
                    {item.priority} priority
                  </span>
                  <span className="text-[11px] uppercase tracking-wider text-[#8C8C8C]">{item.category}</span>
                </div>
                <h3 className="font-display font-bold uppercase text-2xl text-white tracking-[0.02em] mt-3 leading-tight">
                  {item.title}
                </h3>
                <p className="text-sm text-white/85 mt-2 leading-relaxed">{item.action}</p>

                <div className="mt-4 bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl p-4 space-y-2.5">
                  <div className="text-[11px] uppercase tracking-wider text-[#B9F54F] font-semibold">Evidence</div>
                  <ul className="space-y-1 text-[13px] text-white/90 tabular-nums">
                    {item.evidence.map((ev: string, i: number) => (
                      <li key={i}>• {ev}</li>
                    ))}
                  </ul>
                  <div className="pt-2 border-t border-[#2E2E2E] text-[12px] text-[#8C8C8C]">
                    <strong className="text-white">Threshold:</strong> {item.threshold}
                  </div>
                  <div className="text-[12px] text-[#FF9B2F]">
                    <strong>Caveat:</strong> {item.caveat}
                  </div>
                </div>
              </div>

              <button
                type="button"
                onClick={() => onNavigate(item.target_view)}
                className="self-start h-10 px-4 rounded-full bg-[#262626] border border-[#2E2E2E] text-[12px] font-semibold text-[#B9F54F] hover:border-[#B9F54F] inline-flex items-center gap-1.5"
              >
                {item.target_label}
                <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            </article>
          );
        })}
      </div>
    </div>
  );
};
