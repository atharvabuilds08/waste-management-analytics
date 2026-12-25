import React, { useEffect, useState } from 'react';
import { apiRequest, buildFilterParams } from '../api';
import { AnalyticsCard } from '../components/AnalyticsCard';
import { CapsuleRangeChart, TriangleDelta } from '../components/Charts';
import { LoadingState, ErrorState, EmptyState } from '../components/States';
import { FilterState, ViewId } from '../types';

interface CompareViewProps {
  filters: FilterState;
  isDemo: boolean;
  onNavigate: (view: ViewId) => void;
  refreshKey: number;
}

export const CompareView: React.FC<CompareViewProps> = ({ filters, isDemo, onNavigate, refreshKey }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    apiRequest(`/api/analytics/compare?${buildFilterParams(filters, isDemo)}`, {}, isDemo)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [JSON.stringify(filters), isDemo, refreshKey]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data || data.total_records === 0) {
    return (
      <EmptyState
        title="No records to compare"
        description="Broaden your date or location filters, or import records in Data Hub to compare sites side by side."
        actionLabel="Open Data Hub"
        onAction={() => onNavigate('data-hub')}
      />
    );
  }

  const rangeColumns = data.by_location_type.map((lt: any) => ({
    label: lt.location_type,
    topValue: Math.round(lt.current_total_kg),
    topColor: '#B9F54F',
    topLabel: 'Current period',
    bottomValue: Math.round(lt.previous_total_kg),
    bottomColor: '#FFFFFF',
    bottomLabel: 'Previous period',
    unit: 'kg',
    recordCount: lt.record_count,
  }));

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <AnalyticsCard
          title="Current vs Previous Period"
          subtitle={`Normalized kg across ${data.scope.date_label} vs equal prior window`}
          tableData={data.by_location_type}
          exportName="compare_location_types.csv"
          onNavigate={onNavigate}
          className="lg:col-span-7"
          definition="Side-by-side total kg per location group compared against the immediately preceding window of identical length."
        >
          <CapsuleRangeChart
            columns={rangeColumns}
            legend={[
              { label: 'Current period (kg)', color: '#B9F54F' },
              { label: 'Previous period (kg)', color: '#FFFFFF' },
            ]}
            totalLabel={`Total records: ${data.total_records}`}
          />
        </AnalyticsCard>

        <AnalyticsCard
          title="Group Summary"
          subtitle="Average daily kg, segregation, and pickup share"
          tableData={data.by_location_type}
          exportName="compare_group_summary.csv"
          onNavigate={onNavigate}
          className="lg:col-span-5"
        >
          <div className="space-y-3">
            {data.by_location_type.map((lt: any) => (
              <div key={lt.location_type} className="bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl p-4 flex items-center justify-between gap-4">
                <div>
                  <div className="font-display font-bold uppercase text-lg text-white">{lt.location_type}</div>
                  <div className="text-[12px] text-[#8C8C8C] mt-0.5 tabular-nums">
                    Seg: {lt.segregation_rate_pct}% · Collected: {lt.collected_rate_pct}% · {lt.record_count} rows
                  </div>
                </div>
                <div className="text-right">
                  <div className="font-display font-bold text-2xl text-white tabular-nums">
                    {Math.round(lt.current_avg_daily_kg).toLocaleString()}
                  </div>
                  <div className="flex items-center justify-end gap-2 mt-0.5">
                    <span className="text-[11px] text-[#8C8C8C]">kg/day</span>
                    <TriangleDelta delta={lt.delta} compact />
                  </div>
                </div>
              </div>
            ))}
          </div>
        </AnalyticsCard>
      </div>

      {/* Site-level comparison table */}
      <AnalyticsCard
        title="Named Location Comparison"
        subtitle="Ranked by average daily waste (kg/day)"
        tableData={data.by_site}
        exportName="compare_sites.csv"
        onNavigate={onNavigate}
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-[13px]">
            <thead>
              <tr className="border-b border-[#2E2E2E] text-[#8C8C8C] uppercase text-[11px] tracking-wider">
                <th className="py-3 px-3">Location</th>
                <th className="py-3 px-3">Group</th>
                <th className="py-3 px-3 text-right">Avg kg/day</th>
                <th className="py-3 px-3 text-right">Total kg</th>
                <th className="py-3 px-3 text-right">Segregation</th>
                <th className="py-3 px-3 text-right">Collected</th>
                <th className="py-3 px-3 text-right">Days</th>
                <th className="py-3 px-3 text-right">Rows</th>
              </tr>
            </thead>
            <tbody>
              {data.by_site.map((s: any) => (
                <tr key={`${s.location_type}-${s.location_name}`} className="border-b border-[#2E2E2E]/50 hover:bg-[#262626]/60">
                  <td className="py-3 px-3 font-medium text-white whitespace-nowrap">{s.location_name}</td>
                  <td className="py-3 px-3 text-[#8C8C8C]">{s.location_type}</td>
                  <td className="py-3 px-3 text-right font-semibold text-[#B9F54F] tabular-nums">{s.avg_daily_kg.toLocaleString()}</td>
                  <td className="py-3 px-3 text-right text-white tabular-nums">{s.total_kg.toLocaleString()}</td>
                  <td className="py-3 px-3 text-right text-white tabular-nums">{s.segregation_rate_pct}%</td>
                  <td className="py-3 px-3 text-right text-white tabular-nums">{s.collected_rate_pct}%</td>
                  <td className="py-3 px-3 text-right text-[#8C8C8C] tabular-nums">{s.days}</td>
                  <td className="py-3 px-3 text-right text-[#8C8C8C] tabular-nums">{s.record_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </AnalyticsCard>
    </div>
  );
};
