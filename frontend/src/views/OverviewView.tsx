import React, { useEffect, useState } from 'react';
import { apiRequest, buildFilterParams } from '../api';
import { AnalyticsCard } from '../components/AnalyticsCard';
import { DualLineChart, DotMatrixChart, TriangleDelta, LocationIcon } from '../components/Charts';
import { LoadingState, ErrorState, EmptyState } from '../components/States';
import { FilterState, ViewId } from '../types';

interface OverviewViewProps {
  filters: FilterState;
  isDemo: boolean;
  onNavigate: (view: ViewId) => void;
  refreshKey: number;
}

export const OverviewView: React.FC<OverviewViewProps> = ({ filters, isDemo, onNavigate, refreshKey }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    apiRequest(`/api/analytics/overview?${buildFilterParams(filters, isDemo)}`, {}, isDemo)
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
        title="No waste records yet"
        description="Upload a CSV or XLSX spreadsheet, try the blank template, or enter a single record manually in Data Hub to populate your overview."
        actionLabel="Go to Data Hub"
        onAction={() => onNavigate('data-hub')}
      />
    );
  }

  const { kpis, trend, comparable_mix, location_summary, scope } = data;
  const labels = trend.map((t: any) => t.date);
  const segSeries = trend.map((t: any) => t.segregated_kg);
  const nonSegSeries = trend.map((t: any) => t.not_segregated_kg);
  const totalSeries = trend.map((t: any) => t.total_kg);
  const colSeries = trend.map((t: any) => t.collected_kg);
  const counts = trend.map((t: any) => t.record_count);

  const locColumns = location_summary.map((loc: any) => ({
    label: loc.location_type,
    primaryValue: Math.round(loc.total_kg * (loc.segregation_rate_pct / 100)),
    secondaryValue: Math.round(loc.total_kg * (1 - loc.segregation_rate_pct / 100)),
    unit: 'kg',
    recordCount: loc.record_count,
  }));

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
      {/* Left Zone ~58% (7/12 cols): 2 KPI cards on top + 1 wide card below */}
      <div className="lg:col-span-7 flex flex-col gap-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
          {/* KPI Card 1: Waste Volume */}
          <AnalyticsCard
            title="Waste Volume"
            subtitle={`${kpis.valid_rows} valid · ${kpis.unique_days} days · kg`}
            tableData={trend}
            exportName="overview_volume_trend.csv"
            onNavigate={onNavigate}
            fullBleed
            noPaddingBottom
            definition={kpis.definitions.total_kg}
          >
            <div className="px-6 lg:px-7 grid grid-cols-2 gap-4 mb-4">
              <div>
                <TriangleDelta delta={kpis.deltas.total_kg} />
                <div className="font-display font-bold text-[42px] xl:text-[48px] leading-[1.02] text-white mt-1 tabular-nums">
                  {kpis.total_kg >= 10000 ? `${(kpis.total_kg / 1000).toFixed(1)}t` : Math.round(kpis.total_kg).toLocaleString()}
                </div>
                <div className="text-[12px] text-[#8C8C8C] mt-1">Total waste (kg)</div>
              </div>
              <div>
                <TriangleDelta delta={kpis.deltas.avg_daily_kg} />
                <div className="font-display font-bold text-[42px] xl:text-[48px] leading-[1.02] text-white mt-1 tabular-nums">
                  {Math.round(kpis.avg_daily_kg).toLocaleString()}
                </div>
                <div className="text-[12px] text-[#8C8C8C] mt-1">Avg daily kg</div>
              </div>
            </div>
            <DualLineChart
              labels={labels}
              series={[
                { label: 'Segregated', color: '#B9F54F', values: segSeries },
                { label: 'Not segregated', color: '#FF9B2F', values: nonSegSeries },
              ]}
              height={96}
              recordCounts={counts}
            />
          </AnalyticsCard>

          {/* KPI Card 2: Segregation & Collection */}
          <AnalyticsCard
            title="Performance"
            subtitle={`Completeness: ${kpis.completeness_pct}%`}
            tableData={trend}
            exportName="overview_performance_trend.csv"
            onNavigate={onNavigate}
            fullBleed
            noPaddingBottom
            definition={kpis.definitions.segregation_rate_pct}
          >
            <div className="px-6 lg:px-7 grid grid-cols-2 gap-4 mb-4">
              <div>
                <TriangleDelta delta={kpis.deltas.segregation_rate_pct} />
                <div className="font-display font-bold text-[42px] xl:text-[48px] leading-[1.02] text-white mt-1 tabular-nums">
                  {kpis.segregation_rate_pct}%
                </div>
                <div className="text-[12px] text-[#8C8C8C] mt-1">Segregation rate</div>
              </div>
              <div>
                <TriangleDelta delta={kpis.deltas.collected_rate_pct} />
                <div className="font-display font-bold text-[42px] xl:text-[48px] leading-[1.02] text-white mt-1 tabular-nums">
                  {kpis.collected_rate_pct}%
                </div>
                <div className="text-[12px] text-[#8C8C8C] mt-1">Share collected</div>
              </div>
            </div>
            <DualLineChart
              labels={labels}
              series={[
                { label: 'Collected', color: '#B9F54F', values: colSeries },
                { label: 'Total', color: '#FFFFFF', values: totalSeries },
              ]}
              height={96}
              recordCounts={counts}
            />
          </AnalyticsCard>
        </div>

        {/* Wide Card below left: Daily Trend + Category Mix */}
        <AnalyticsCard
          title="Category Mix & Daily Flow"
          subtitle={
            kpis.recyclable_within_dry
              ? 'Recyclable counted within Dry (no double counting)'
              : 'Dry, Recyclable, and Wet reported separately'
          }
          tableData={comparable_mix}
          exportName="overview_category_mix.csv"
          onNavigate={onNavigate}
          definition="Normalized kg per comparable stream across active date and location filters."
          className="flex-1"
        >
          <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-end flex-1">
            <div className="md:col-span-5 space-y-3">
              {comparable_mix.map((item: any, idx: number) => {
                const color = idx === 0 ? '#B9F54F' : idx === 1 ? '#FF9B2F' : '#FFFFFF';
                return (
                  <div key={item.stream} className="bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl p-3.5">
                    <div className="flex items-center justify-between">
                      <span className="inline-flex items-center gap-2 text-[13px] font-medium text-white">
                        <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: color }} />
                        {item.stream}
                      </span>
                      <span className="font-display font-bold text-lg text-white tabular-nums">{item.share_pct}%</span>
                    </div>
                    <div className="mt-2 h-2 rounded-full bg-[#2E2E2E] overflow-hidden">
                      <div
                        className="h-full rounded-full anim-bar-x"
                        style={{ width: `${Math.max(4, item.share_pct)}%`, backgroundColor: color }}
                      />
                    </div>
                    <div className="mt-1.5 flex justify-between text-[11px] text-[#8C8C8C] tabular-nums">
                      <span>{item.kg.toLocaleString()} kg</span>
                      <span>{item.record_count} rows</span>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="md:col-span-7 flex flex-col justify-end">
              <div className="text-[11px] uppercase tracking-wider text-[#8C8C8C] mb-2">
                Daily Trend ({scope.date_label})
              </div>
              <DualLineChart
                labels={labels}
                series={[
                  { label: 'Total kg', color: '#FFFFFF', values: totalSeries },
                  { label: 'Segregated kg', color: '#B9F54F', values: segSeries },
                  { label: 'Not segregated', color: '#FF9B2F', values: nonSegSeries },
                ]}
                height={180}
                showAxes
                unit="kg"
                recordCounts={counts}
              />
            </div>
          </div>
        </AnalyticsCard>
      </div>

      {/* Right Zone ~42% (5/12 cols): Tall Dot-Matrix card spanning both rows */}
      <div className="lg:col-span-5 flex flex-col">
        <AnalyticsCard
          title="Location Breakdown"
          subtitle="Segregated vs not segregated weight across groups"
          badge={
            <span className="px-2.5 py-0.5 rounded-full bg-[#262626] border border-[#2E2E2E] text-[11px] text-[#8C8C8C]">
              {kpis.invalid_rows} invalid excluded
            </span>
          }
          tableData={location_summary}
          exportName="overview_location_summary.csv"
          onNavigate={onNavigate}
          definition="Each dot column encodes total normalized kg split into segregated (lime) and not segregated (orange)."
          className="flex-1 min-h-[480px]"
        >
          {/* Compact metrics strip */}
          <div className="grid grid-cols-2 gap-3 mb-4">
            {location_summary.map((loc: any) => (
              <div key={loc.location_type} className="bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl p-3 flex items-center gap-3">
                <div className="w-9 h-9 rounded-full bg-[#262626] text-[#B9F54F] flex items-center justify-center shrink-0">
                  <LocationIcon type={loc.location_type} className="w-4 h-4" />
                </div>
                <div className="min-w-0">
                  <div className="text-[11px] uppercase tracking-wider text-[#8C8C8C] truncate">{loc.location_type}</div>
                  <div className="font-display font-bold text-lg text-white leading-tight tabular-nums">
                    {Math.round(loc.avg_daily_kg).toLocaleString()} <span className="text-[11px] font-sans font-normal text-[#8C8C8C]">kg/d</span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <DotMatrixChart
            columns={locColumns}
            legend={[
              { label: 'Segregated', color: '#B9F54F' },
              { label: 'Not segregated', color: '#FF9B2F' },
            ]}
            totalLabel={`Total: ${Math.round(kpis.total_kg).toLocaleString()} kg`}
            maxRows={14}
          />
        </AnalyticsCard>
      </div>
    </div>
  );
};
