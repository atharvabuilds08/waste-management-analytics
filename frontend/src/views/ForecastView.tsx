import React, { useEffect, useState } from 'react';
import { FlaskConical, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { apiRequest, buildFilterParams } from '../api';
import { AnalyticsCard } from '../components/AnalyticsCard';
import { DualLineChart } from '../components/Charts';
import { LoadingState, ErrorState } from '../components/States';
import { FilterState, ViewId } from '../types';

interface ForecastViewProps {
  filters: FilterState;
  isDemo: boolean;
  onNavigate: (view: ViewId) => void;
  refreshKey: number;
}

export const ForecastView: React.FC<ForecastViewProps> = ({ filters, isDemo, onNavigate, refreshKey }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    apiRequest(`/api/analytics/forecast?${buildFilterParams(filters, isDemo)}`, {}, isDemo)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [JSON.stringify(filters), isDemo, refreshKey]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;

  const expBadge = (
    <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#FF9B2F] text-[#050505] text-[11px] font-bold uppercase tracking-wider">
      <FlaskConical className="w-3.5 h-3.5" /> Experimental
    </span>
  );

  if (!data.available) {
    return (
      <div className="space-y-5">
        <div className="bg-[#1D1D1D] border border-[#FF9B2F]/50 rounded-[32px] p-8">
          <div className="flex items-start gap-4">
            <div className="w-12 h-12 rounded-full bg-[#FF9B2F]/15 text-[#FF9B2F] flex items-center justify-center shrink-0">
              <AlertTriangle className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-3 flex-wrap">
                <h2 className="font-display font-bold uppercase text-2xl text-white">Forecast Unavailable</h2>
                {expBadge}
              </div>
              <p className="text-sm text-white/90 mt-2 max-w-2xl">{data.reason}</p>
              <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-3 max-w-xl">
                <div className="bg-[#050505] border border-[#2E2E2E] rounded-2xl p-3.5">
                  <div className="text-[11px] uppercase text-[#8C8C8C]">Available days</div>
                  <div className="font-display font-bold text-2xl text-[#FF9B2F] mt-1 tabular-nums">
                    {data.requirements.unique_days_available}
                  </div>
                </div>
                <div className="bg-[#050505] border border-[#2E2E2E] rounded-2xl p-3.5">
                  <div className="text-[11px] uppercase text-[#8C8C8C]">Required minimum</div>
                  <div className="font-display font-bold text-2xl text-white mt-1 tabular-nums">
                    {data.requirements.minimum_days_required}
                  </div>
                </div>
                <div className="bg-[#050505] border border-[#2E2E2E] rounded-2xl p-3.5">
                  <div className="text-[11px] uppercase text-[#8C8C8C]">Holdout window</div>
                  <div className="font-display font-bold text-2xl text-white mt-1 tabular-nums">
                    {data.requirements.holdout_days}d
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const m = data.metrics;
  const labels = data.series.map((s: any) => s.date);
  return (
    <div className="space-y-5">
      <AnalyticsCard
        title="Experimental Forecast vs Baseline"
        subtitle={`${data.model_name} compared against ${data.baseline_name} (${data.requirements.unique_days_available} valid days)`}
        badge={expBadge}
        tableData={data.series}
        exportName="experimental_forecast.csv"
        onNavigate={onNavigate}
        definition={data.label}
      >
        <DualLineChart
          labels={labels}
          series={[
            { label: 'Actual kg', color: '#FFFFFF', values: data.series.map((s: any) => s.actual_kg) },
            { label: 'Trend blend forecast', color: '#B9F54F', values: data.series.map((s: any) => s.forecast_kg) },
            { label: '7-day naive baseline', color: '#FF9B2F', values: data.series.map((s: any) => s.baseline_kg), dashed: true },
          ]}
          height={290}
          showAxes
          unit="kg"
        />
      </AnalyticsCard>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="bg-[#1D1D1D] border border-[#2E2E2E] rounded-[28px] p-6">
            <div className="text-[11px] uppercase tracking-wider text-[#B9F54F]">Trend Blend (Holdout)</div>
            <div className="font-display font-bold text-4xl text-white mt-2 tabular-nums">{m.model_mae_kg} kg</div>
            <div className="text-[12px] text-[#8C8C8C] mt-1">
              MAE · RMSE {m.model_rmse_kg} kg {m.model_mape_pct !== null ? `· MAPE ${m.model_mape_pct}%` : ''}
            </div>
          </div>
          <div className="bg-[#1D1D1D] border border-[#2E2E2E] rounded-[28px] p-6">
            <div className="text-[11px] uppercase tracking-wider text-[#FF9B2F]">Naive Baseline (Holdout)</div>
            <div className="font-display font-bold text-4xl text-white mt-2 tabular-nums">{m.baseline_mae_kg} kg</div>
            <div className="text-[12px] text-[#8C8C8C] mt-1">
              MAE · RMSE {m.baseline_rmse_kg} kg {m.baseline_mape_pct !== null ? `· MAPE ${m.baseline_mape_pct}%` : ''}
            </div>
          </div>
        </div>

        <div className="lg:col-span-5 bg-[#1D1D1D] border border-[#2E2E2E] rounded-[28px] p-6 flex flex-col justify-between">
          <div className="flex items-start gap-3">
            {m.beats_baseline ? (
              <CheckCircle2 className="w-5 h-5 text-[#B9F54F] shrink-0 mt-0.5" />
            ) : (
              <AlertTriangle className="w-5 h-5 text-[#FF9B2F] shrink-0 mt-0.5" />
            )}
            <p className="text-[13px] text-white/90 leading-relaxed">{m.summary}</p>
          </div>
          <ul className="mt-4 space-y-1.5 text-[12px] text-[#8C8C8C] list-disc pl-5">
            {data.caveats.map((c: string, i: number) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
};
