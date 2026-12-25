import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api';
import { AnalyticsCard } from '../components/AnalyticsCard';
import { LoadingState, ErrorState } from '../components/States';
import { ViewId } from '../types';

export const MethodologyView: React.FC<{ isDemo: boolean; onNavigate: (view: ViewId) => void }> = ({
  isDemo,
  onNavigate,
}) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    apiRequest(`/api/analytics/methodology${isDemo ? '?demo=true' : ''}`, {}, isDemo)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [isDemo]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} />;
  if (!data) return null;

  return (
    <div className="space-y-5">
      <AnalyticsCard title="Data Dictionary" subtitle="Placeholder definitions — confirm with the data owner" onNavigate={onNavigate}>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {data.data_dictionary.map((entry: any) => (
            <div key={entry.term} className="bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl p-4">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <h3 className="font-display font-bold uppercase text-lg text-white">{entry.term}</h3>
                <span className="px-2.5 py-0.5 rounded-full bg-[#FF9B2F]/20 text-[#FF9B2F] text-[10px] font-semibold uppercase">
                  {entry.status}
                </span>
              </div>
              <p className="text-[13px] text-[#8C8C8C] mt-2 leading-relaxed">{entry.definition}</p>
              <div className="mt-3 text-[11px] font-mono text-[#B9F54F]">{entry.allowed_values}</div>
            </div>
          ))}
        </div>
      </AnalyticsCard>

      <AnalyticsCard title="Formulas & Calculations" subtitle="Server-side definitions matching dashboard figures" tableData={data.formulas} exportName="methodology_formulas.csv" onNavigate={onNavigate}>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-[13px]">
            <thead>
              <tr className="border-b border-[#2E2E2E] text-[#8C8C8C] uppercase text-[11px] tracking-wider">
                <th className="py-2.5 px-3">Metric</th>
                <th className="py-2.5 px-3">Formula</th>
                <th className="py-2.5 px-3">Notes / Caveats</th>
              </tr>
            </thead>
            <tbody>
              {data.formulas.map((f: any) => (
                <tr key={f.metric} className="border-b border-[#2E2E2E]/50">
                  <td className="py-3 px-3 font-semibold text-white whitespace-nowrap">{f.metric}</td>
                  <td className="py-3 px-3 font-mono text-[12px] text-[#B9F54F]">{f.formula}</td>
                  <td className="py-3 px-3 text-[#8C8C8C]">{f.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </AnalyticsCard>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <AnalyticsCard title="Active Conversion Factors" subtitle="Multiply raw quantity by factor to obtain kg" onNavigate={onNavigate}>
          <div className="grid grid-cols-2 gap-3">
            {Object.entries(data.settings.unit_factors).map(([unit, factor]) => (
              <div key={unit} className="bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl p-4 flex items-center justify-between">
                <span className="font-display font-bold uppercase text-lg text-[#B9F54F]">{unit}</span>
                <span className="font-mono text-sm text-white tabular-nums">{String(factor)} kg</span>
              </div>
            ))}
          </div>
        </AnalyticsCard>

        <AnalyticsCard title="Validation Rules" subtitle="Checked on upload preview and manual entry" onNavigate={onNavigate}>
          <ul className="space-y-2 text-[13px] text-white/90">
            {data.validation_rules.map((r: string, i: number) => (
              <li key={i} className="flex items-start gap-2">
                <span className="w-2 h-2 rounded-full bg-[#B9F54F] mt-1.5 shrink-0" />
                <span>{r}</span>
              </li>
            ))}
          </ul>
        </AnalyticsCard>
      </div>
    </div>
  );
};
