import React, { useEffect, useState } from 'react';
import { apiRequest, buildFilterParams } from '../api';
import { AnalyticsCard } from '../components/AnalyticsCard';
import { DotMatrixChart, DualLineChart, TriangleDelta } from '../components/Charts';
import { LoadingState, ErrorState, EmptyState } from '../components/States';
import { FilterState, ViewId } from '../types';

interface SegregationViewProps {
  filters: FilterState;
  isDemo: boolean;
  onNavigate: (view: ViewId) => void;
  refreshKey: number;
}

export const SegregationView: React.FC<SegregationViewProps> = ({ filters, isDemo, onNavigate, refreshKey }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    apiRequest(`/api/analytics/segregation?${buildFilterParams(filters, isDemo)}`, {}, isDemo)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [JSON.stringify(filters), isDemo, refreshKey]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data || data.kpis.total_rows === 0) {
    return (
      <EmptyState
        title="No segregation records"
        description="Upload records with segregation status in Data Hub to evaluate source sorting rates."
        actionLabel="Open Data Hub"
        onAction={() => onNavigate('data-hub')}
      />
    );
  }

  const { kpis, by_location, stream_breakdown, trend, recyclable_within_dry } = data;
  const dotColumns = by_location.map((l: any) => ({
    label: l.location_type,
    primaryValue: Math.round(l.segregated_kg),
    secondaryValue: Math.round(l.not_segregated_kg),
    unit: 'kg',
    recordCount: l.record_count,
  }));

  return (
    <div className="space-y-5">
      {/* Definition callout */}
      <div className="bg-[#1D1D1D] border border-[#2E2E2E] rounded-[24px] px-5 py-3.5 flex items-center justify-between gap-4 flex-wrap text-[13px]">
        <div className="text-[#8C8C8C]">
          <span className="text-white font-semibold">Dry / Recyclable rule:</span>{' '}
          {recyclable_within_dry
            ? 'Recyclable is counted INSIDE Dry for comparable totals — zero double counting.'
            : 'Dry, Recyclable, and Wet are counted as disjoint streams.'}
        </div>
        <button
          type="button"
          onClick={() => onNavigate('settings')}
          className="text-[#B9F54F] font-semibold hover:underline"
        >
          Change in Settings →
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <AnalyticsCard
          title="Segregation Rate"
          subtitle="Weighted by normalized kg (missing status excluded)"
          tableData={trend}
          exportName="segregation_trend.csv"
          onNavigate={onNavigate}
          fullBleed
          noPaddingBottom
          className="lg:col-span-7"
          definition={kpis.definitions.segregation_rate_pct}
        >
          <div className="px-6 lg:px-7 grid grid-cols-3 gap-4 mb-4">
            <div>
              <TriangleDelta delta={kpis.deltas.segregation_rate_pct} />
              <div className="font-display font-bold text-[44px] leading-tight text-white mt-1 tabular-nums">
                {kpis.segregation_rate_pct}%
              </div>
              <div className="text-[12px] text-[#8C8C8C]">Overall rate</div>
            </div>
            <div>
              <div className="text-[11px] uppercase tracking-wider text-[#B9F54F] mb-1">Segregated</div>
              <div className="font-display font-bold text-[36px] leading-tight text-white tabular-nums">
                {Math.round(kpis.segregated_kg).toLocaleString()}
              </div>
              <div className="text-[12px] text-[#8C8C8C]">kg</div>
            </div>
            <div>
              <div className="text-[11px] uppercase tracking-wider text-[#FF9B2F] mb-1">Not Segregated</div>
              <div className="font-display font-bold text-[36px] leading-tight text-white tabular-nums">
                {Math.round(kpis.not_segregated_kg).toLocaleString()}
              </div>
              <div className="text-[12px] text-[#8C8C8C]">kg</div>
            </div>
          </div>
          <DualLineChart
            labels={trend.map((t: any) => t.date)}
            series={[
              { label: 'Segregated kg', color: '#B9F54F', values: trend.map((t: any) => t.segregated_kg) },
              { label: 'Not segregated kg', color: '#FF9B2F', values: trend.map((t: any) => t.not_segregated_kg) },
            ]}
            height={170}
          />
        </AnalyticsCard>

        <AnalyticsCard
          title="Segregated vs Mixed"
          subtitle="Dot-matrix comparison across location groups"
          tableData={by_location}
          exportName="segregation_by_location.csv"
          onNavigate={onNavigate}
          className="lg:col-span-5 min-h-[380px]"
        >
          <DotMatrixChart
            columns={dotColumns}
            legend={[
              { label: 'Segregated', color: '#B9F54F' },
              { label: 'Not segregated', color: '#FF9B2F' },
            ]}
            totalLabel={`Total rated: ${Math.round(kpis.segregated_kg + kpis.not_segregated_kg).toLocaleString()} kg`}
            maxRows={12}
          />
        </AnalyticsCard>
      </div>

      {/* Comparable stream breakdown */}
      <AnalyticsCard
        title="Comparable Stream Breakdown"
        subtitle={recyclable_within_dry ? 'Recyclable rolled into Dry' : 'Disjoint streams'}
        tableData={stream_breakdown}
        exportName="segregation_by_stream.csv"
        onNavigate={onNavigate}
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {stream_breakdown.map((st: any) => (
            <div key={st.stream} className="bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl p-5">
              <div className="flex items-baseline justify-between">
                <span className="font-display font-bold uppercase text-xl text-white">{st.stream}</span>
                <span className="font-display font-bold text-3xl text-[#B9F54F] tabular-nums">{st.rate_pct}%</span>
              </div>
              <div className="mt-3 h-2.5 rounded-full bg-[#2E2E2E] overflow-hidden">
                <div className="h-full rounded-full bg-[#B9F54F] anim-bar-x" style={{ width: `${st.rate_pct}%` }} />
              </div>
              <div className="mt-2.5 flex justify-between text-[12px] text-[#8C8C8C] tabular-nums">
                <span>Seg: {Math.round(st.segregated_kg).toLocaleString()} kg</span>
                <span>Mix: {Math.round(st.not_segregated_kg).toLocaleString()} kg</span>
              </div>
            </div>
          ))}
        </div>
      </AnalyticsCard>
    </div>
  );
};
