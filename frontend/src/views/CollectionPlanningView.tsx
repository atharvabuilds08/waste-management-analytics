import React, { useEffect, useState } from 'react';
import { apiRequest, buildFilterParams } from '../api';
import { AnalyticsCard } from '../components/AnalyticsCard';
import { CapsuleTimeline, LocationIcon } from '../components/Charts';
import { LoadingState, ErrorState, EmptyState } from '../components/States';
import { FilterState, ViewId } from '../types';

interface CollectionPlanningViewProps {
  filters: FilterState;
  isDemo: boolean;
  onNavigate: (view: ViewId) => void;
  refreshKey: number;
}

export const CollectionPlanningView: React.FC<CollectionPlanningViewProps> = ({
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
    apiRequest(`/api/analytics/collection-planning?${buildFilterParams(filters, isDemo)}`, {}, isDemo)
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
        title="No collection records"
        description="Upload records with pickup status and collection times in Data Hub to view collection patterns."
        actionLabel="Open Data Hub"
        onAction={() => onNavigate('data-hub')}
      />
    );
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <AnalyticsCard
          title="Collection Timeline"
          subtitle="Recent pickup status & normalized kg by date and location group"
          tableData={data.timeline}
          exportName="collection_timeline.csv"
          onNavigate={onNavigate}
          className="lg:col-span-8"
          definition={data.note}
        >
          <CapsuleTimeline
            rows={data.timeline}
            totalLabel={`Showing ${data.timeline.length} entries · ${data.kpis.collected_rate_pct}% collected`}
          />
        </AnalyticsCard>

        <div className="lg:col-span-4 flex flex-col gap-5">
          <AnalyticsCard
            title="Pickup Reliability"
            subtitle="Collected vs missed rows by location group"
            tableData={data.by_location}
            exportName="collection_by_location.csv"
            onNavigate={onNavigate}
          >
            <div className="space-y-3">
              {data.by_location.map((loc: any) => (
                <div key={loc.location_type} className="bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl p-3.5">
                  <div className="flex items-center justify-between mb-2">
                    <span className="inline-flex items-center gap-2 font-medium text-sm text-white">
                      <LocationIcon type={loc.location_type} className="w-4 h-4 text-[#B9F54F]" />
                      {loc.location_type}
                    </span>
                    <span className="font-display font-bold text-lg text-[#B9F54F] tabular-nums">
                      {loc.collected_rate_pct}%
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-[#2E2E2E] overflow-hidden">
                    <div
                      className="h-full rounded-full"
                      style={{
                        width: `${loc.collected_rate_pct}%`,
                        backgroundColor: loc.collected_rate_pct >= 85 ? '#B9F54F' : '#FF9B2F',
                      }}
                    />
                  </div>
                  <div className="mt-1.5 flex justify-between text-[11px] text-[#8C8C8C] tabular-nums">
                    <span>Collected: {loc.collected_count}</span>
                    <span>Missed: {loc.not_collected_count}</span>
                  </div>
                </div>
              ))}
            </div>
          </AnalyticsCard>

          <AnalyticsCard
            title="Time Windows"
            subtitle="Recorded 24-hour pickup timestamps"
            tableData={data.time_windows}
            exportName="collection_time_windows.csv"
            onNavigate={onNavigate}
          >
            {data.time_windows.length === 0 ? (
              <p className="text-[13px] text-[#8C8C8C]">No HH:MM collection timestamps recorded in this filter scope.</p>
            ) : (
              <div className="space-y-2">
                {data.time_windows.slice(0, 8).map((tw: any) => (
                  <div key={tw.window} className="flex items-center justify-between text-[13px] bg-[#050505]/70 border border-[#2E2E2E] rounded-xl px-3.5 py-2">
                    <span className="text-white tabular-nums">{tw.window}</span>
                    <span className="text-[#B9F54F] font-semibold tabular-nums">{tw.count} pickups</span>
                  </div>
                ))}
              </div>
            )}
          </AnalyticsCard>
        </div>
      </div>

      <p className="text-[12px] text-[#8C8C8C] px-1">
        {data.note}
      </p>
    </div>
  );
};
