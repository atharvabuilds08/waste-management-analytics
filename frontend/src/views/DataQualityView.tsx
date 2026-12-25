import React, { useEffect, useState } from 'react';
import { apiRequest, buildFilterParams } from '../api';
import { AnalyticsCard } from '../components/AnalyticsCard';
import { CapsuleRangeChart } from '../components/Charts';
import { LoadingState, ErrorState, EmptyState } from '../components/States';
import { FilterState, ViewId } from '../types';

interface DataQualityViewProps {
  filters: FilterState;
  isDemo: boolean;
  onNavigate: (view: ViewId) => void;
  refreshKey: number;
}

export const DataQualityView: React.FC<DataQualityViewProps> = ({ filters, isDemo, onNavigate, refreshKey }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sevFilter, setSevFilter] = useState<'all' | 'error' | 'warning'>('all');

  const load = () => {
    setLoading(true);
    setError(null);
    apiRequest(`/api/analytics/data-quality?${buildFilterParams(filters, isDemo)}`, {}, isDemo)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, [JSON.stringify(filters), isDemo, refreshKey]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data || data.summary.total === 0) {
    return (
      <EmptyState
        title="No records to audit"
        description="Upload records in Data Hub to run validation, unit conversion checks, and completeness auditing."
        actionLabel="Open Data Hub"
        onAction={() => onNavigate('data-hub')}
      />
    );
  }

  const { summary, by_location, issue_counts, issues_log } = data;
  const filteredIssues = issues_log.filter((i: any) => sevFilter === 'all' || i.severity === sevFilter);

  const capsuleCols = [
    {
      label: 'All Sites',
      topValue: summary.total,
      topColor: '#FFFFFF',
      topLabel: 'Total rows',
      bottomValue: summary.valid,
      bottomColor: '#B9F54F',
      bottomLabel: 'Valid rows',
      unit: 'rows',
      recordCount: summary.invalid,
    },
    ...by_location.map((loc: any) => ({
      label: loc.location_type,
      topValue: loc.valid,
      topColor: '#B9F54F',
      topLabel: 'Valid',
      bottomValue: loc.invalid,
      bottomColor: '#FF9B2F',
      bottomLabel: 'Invalid',
      unit: 'rows',
      recordCount: loc.total,
    })),
  ];

  return (
    <div className="space-y-5">
      {/* Top metrics row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Total rows', value: summary.total, color: '#FFFFFF' },
          { label: 'Valid rows', value: summary.valid, color: '#B9F54F' },
          { label: 'Invalid rows', value: summary.invalid, color: '#FF9B2F' },
          { label: 'Completeness', value: `${summary.completeness_pct}%`, color: summary.completeness_pct >= 90 ? '#B9F54F' : '#FF9B2F' },
        ].map((card) => (
          <div key={card.label} className="bg-[#1D1D1D] border border-[#2E2E2E]/60 rounded-[28px] p-6">
            <div className="text-[12px] uppercase tracking-wider text-[#8C8C8C]">{card.label}</div>
            <div className="font-display font-bold text-[44px] leading-tight mt-2 tabular-nums" style={{ color: card.color }}>
              {card.value}
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <AnalyticsCard
          title="Total · Valid · Invalid"
          subtitle="Row validation distribution by location group"
          tableData={by_location}
          exportName="data_quality_summary.csv"
          onNavigate={onNavigate}
          className="lg:col-span-8"
          definition="Unknown units, negative quantities, unparseable dates, and unconfigured categories mark a row Invalid."
        >
          <CapsuleRangeChart
            columns={capsuleCols}
            legend={[
              { label: 'Total', color: '#FFFFFF' },
              { label: 'Valid', color: '#B9F54F' },
              { label: 'Invalid', color: '#FF9B2F' },
            ]}
            totalLabel={`Total: ${summary.total}`}
          />
        </AnalyticsCard>

        <AnalyticsCard
          title="Issue Types"
          subtitle="Flagged before analysis — never silently altered"
          tableData={issue_counts}
          exportName="data_quality_issue_types.csv"
          onNavigate={onNavigate}
          className="lg:col-span-4"
        >
          {issue_counts.length === 0 ? (
            <div className="text-sm text-[#B9F54F] py-6">No validation issues found in this filter scope.</div>
          ) : (
            <div className="space-y-3">
              {issue_counts.map((ic: any) => (
                <div key={ic.code} className="flex items-center justify-between bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl px-4 py-3">
                  <span className="text-[13px] text-white/90 capitalize">{ic.code.replace(/_/g, ' ')}</span>
                  <span className="px-2.5 py-0.5 rounded-full bg-[#FF9B2F] text-[#050505] font-display font-bold text-sm tabular-nums">
                    {ic.count}
                  </span>
                </div>
              ))}
            </div>
          )}
        </AnalyticsCard>
      </div>

      {/* Row-level issue log */}
      <AnalyticsCard
        title="Row-Level Issue Log"
        subtitle={`${filteredIssues.length} issue(s) shown · Original raw values preserved`}
        tableData={filteredIssues}
        exportName="data_quality_issues_log.csv"
        onNavigate={onNavigate}
        badge={
          <div className="flex items-center gap-1.5">
            {(['all', 'error', 'warning'] as const).map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setSevFilter(s)}
                className={`px-3 py-1 rounded-full text-[11px] font-semibold uppercase tracking-wider ${
                  sevFilter === s ? 'bg-[#B9F54F] text-[#050505]' : 'bg-[#262626] text-[#8C8C8C] hover:text-white'
                }`}
              >
                {s}
              </button>
            ))}
          </div>
        }
      >
        {filteredIssues.length === 0 ? (
          <p className="text-sm text-[#8C8C8C]">No issues match this filter.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-[13px]">
              <thead>
                <tr className="border-b border-[#2E2E2E] text-[#8C8C8C] uppercase text-[11px] tracking-wider">
                  <th className="py-2.5 px-3">Severity</th>
                  <th className="py-2.5 px-3">Date</th>
                  <th className="py-2.5 px-3">Location</th>
                  <th className="py-2.5 px-3">Field</th>
                  <th className="py-2.5 px-3">Raw Value</th>
                  <th className="py-2.5 px-3">Issue Message</th>
                </tr>
              </thead>
              <tbody>
                {filteredIssues.map((iss: any, idx: number) => (
                  <tr key={idx} className="border-b border-[#2E2E2E]/50 hover:bg-[#262626]/60">
                    <td className="py-2.5 px-3">
                      <span
                        className={`inline-block px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase ${
                          iss.severity === 'error' ? 'bg-[#FF9B2F] text-[#050505]' : 'bg-[#262626] text-[#FF9B2F] border border-[#FF9B2F]/40'
                        }`}
                      >
                        {iss.severity}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-white whitespace-nowrap tabular-nums">{iss.record_date}</td>
                    <td className="py-2.5 px-3 text-[#8C8C8C] whitespace-nowrap">
                      {iss.location_name} ({iss.location_type})
                    </td>
                    <td className="py-2.5 px-3 text-white font-mono text-[12px]">{iss.field}</td>
                    <td className="py-2.5 px-3 text-[#8C8C8C] tabular-nums">
                      {iss.field === 'unit' ? iss.unit_raw || '—' : iss.field === 'quantity' ? iss.quantity_raw || '—' : '—'}
                    </td>
                    <td className="py-2.5 px-3 text-white/90">{iss.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </AnalyticsCard>
    </div>
  );
};
