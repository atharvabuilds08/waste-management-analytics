import React, { useState } from 'react';
import { Home, ShoppingBag, GraduationCap, Trees } from 'lucide-react';
import { DeltaIndicator } from '../types';

export const LocationIcon: React.FC<{ type: string; className?: string }> = ({ type, className = 'w-4 h-4' }) => {
  const lower = (type || '').toLowerCase();
  if (lower.includes('market')) return <ShoppingBag className={className} />;
  if (lower.includes('campus')) return <GraduationCap className={className} />;
  if (lower.includes('park')) return <Trees className={className} />;
  return <Home className={className} />;
};

/* Triangle indicator: direction = change direction, color = favorability */
export const TriangleDelta: React.FC<{ delta?: DeltaIndicator; compact?: boolean }> = ({ delta, compact = false }) => {
  if (!delta || delta.direction === 'flat' || delta.pct === null) {
    return (
      <span className="inline-flex items-center gap-1 text-[11px] text-[#8C8C8C]" title="No prior period comparison">
        <span aria-hidden="true" className="w-2 h-0.5 bg-[#8C8C8C] rounded-full inline-block" />
        <span className="sr-only">No significant change</span>
        {!compact && <span>—</span>}
      </span>
    );
  }
  const color = delta.favorable ? '#B9F54F' : '#FF9B2F';
  const isUp = delta.direction === 'up';
  const label = `${isUp ? 'Up' : 'Down'} ${Math.abs(delta.pct)}% (${delta.favorable ? 'favorable' : 'needs attention'})`;
  return (
    <span className="inline-flex items-center gap-1.5 text-[11px] font-medium" style={{ color }} title={label}>
      <svg width="10" height="8" viewBox="0 0 10 8" aria-hidden="true" className="shrink-0">
        {isUp ? <polygon points="5,0 10,8 0,8" fill={color} /> : <polygon points="0,0 10,0 5,8" fill={color} />}
      </svg>
      <span className="sr-only">{label}</span>
      {!compact && <span className="tabular-nums">{Math.abs(delta.pct)}%</span>}
    </span>
  );
};

/* Reusable Tooltip card (#262626, 16px radius) */
interface TooltipInfo {
  x: number;
  y: number;
  title: string;
  lines: string[];
}

const ChartTooltip: React.FC<{ info: TooltipInfo | null }> = ({ info }) => {
  if (!info) return null;
  return (
    <div
      className="pointer-events-none absolute z-20 bg-[#262626] border border-[#2E2E2E] rounded-[16px] px-3.5 py-2.5 text-[12px] text-white min-w-[155px]"
      style={{
        left: `${Math.min(Math.max(info.x, 8), 72)}%`,
        top: `${Math.max(info.y - 12, 4)}px`,
        transform: 'translate(-20%, -100%)',
      }}
    >
      <div className="font-semibold text-white mb-0.5">{info.title}</div>
      {info.lines.map((line, i) => (
        <div key={i} className="text-[#8C8C8C] tabular-nums leading-snug">
          {line}
        </div>
      ))}
    </div>
  );
};

/* 1 & 2. Dual-Line SVG (full-bleed sparkline or Forecast with minimal axes & legend) */
export interface LineSeries {
  label: string;
  color: string;
  values: (number | null)[];
  dashed?: boolean;
}

export const DualLineChart: React.FC<{
  labels: string[];
  series: LineSeries[];
  height?: number;
  showAxes?: boolean;
  unit?: string;
  recordCounts?: number[];
}> = ({ labels, series, height = 100, showAxes = false, unit = 'kg', recordCounts }) => {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const w = 480;
  const h = height;
  const padL = showAxes ? 48 : 0;
  const padR = showAxes ? 16 : 0;
  const padT = showAxes ? 16 : 8;
  const padB = showAxes ? 28 : 4;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;

  const allVals = series.flatMap((s) => s.values.filter((v): v is number => v !== null && !Number.isNaN(v)));
  const maxVal = allVals.length ? Math.max(...allVals) * 1.08 : 100;
  const minVal = showAxes ? 0 : allVals.length ? Math.min(...allVals) * 0.9 : 0;
  const span = Math.max(maxVal - minVal, 1);

  const count = Math.max(labels.length, 2);
  const xAt = (i: number) => padL + (i / (count - 1)) * plotW;
  const yAt = (v: number) => padT + plotH - ((v - minVal) / span) * plotH;

  const buildPath = (vals: (number | null)[]) => {
    let d = '';
    let penDown = false;
    vals.forEach((v, i) => {
      if (v === null || Number.isNaN(v)) {
        penDown = false;
        return;
      }
      d += `${penDown ? 'L' : 'M'} ${xAt(i).toFixed(1)} ${yAt(v).toFixed(1)} `;
      penDown = true;
    });
    return d.trim();
  };

  const yTicks = showAxes ? [0, 0.5, 1].map((t) => minVal + t * span) : [];
  const xTickIdxs = showAxes && labels.length > 1 ? [0, Math.floor(labels.length / 2), labels.length - 1] : [];

  const tooltip: TooltipInfo | null =
    hoverIdx !== null && labels[hoverIdx]
      ? {
          x: (xAt(hoverIdx) / w) * 100,
          y: padT + 20,
          title: labels[hoverIdx],
          lines: [
            ...series
              .filter((s) => s.values[hoverIdx] !== null && s.values[hoverIdx] !== undefined)
              .map((s) => `${s.label}: ${Number(s.values[hoverIdx]).toLocaleString()} ${unit}`),
            ...(recordCounts && recordCounts[hoverIdx] !== undefined ? [`Records: ${recordCounts[hoverIdx]}`] : []),
          ],
        }
      : null;

  return (
    <div className="relative w-full select-none">
      <svg
        viewBox={`0 0 ${w} ${h}`}
        preserveAspectRatio={showAxes ? 'xMidYMid meet' : 'none'}
        className="w-full block overflow-visible"
        style={{ height: showAxes ? `${height}px` : `${height}px` }}
        onMouseLeave={() => setHoverIdx(null)}
      >
        {showAxes &&
          yTicks.map((tv, i) => (
            <g key={i}>
              <line
                x1={padL}
                x2={w - padR}
                y1={yAt(tv)}
                y2={yAt(tv)}
                stroke="#2E2E2E"
                strokeDasharray="4 4"
                strokeWidth="1"
              />
              <text x={padL - 8} y={yAt(tv) + 4} textAnchor="end" fill="#8C8C8C" fontSize="10">
                {Math.round(tv).toLocaleString()}
              </text>
            </g>
          ))}

        {showAxes &&
          xTickIdxs.map((idx) => (
            <text key={idx} x={xAt(idx)} y={h - 6} textAnchor={idx === 0 ? 'start' : idx === labels.length - 1 ? 'end' : 'middle'} fill="#8C8C8C" fontSize="10">
              {labels[idx]?.slice(5)}
            </text>
          ))}

        {series.map((s, si) => (
          <path
            key={si}
            d={buildPath(s.values)}
            fill="none"
            stroke={s.color}
            strokeWidth={showAxes ? 2.2 : 2.1}
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeDasharray={s.dashed ? '6 5' : undefined}
            className={s.dashed ? '' : 'anim-line'}
          />
        ))}

        {/* Hover guide */}
        {hoverIdx !== null && (
          <>
            <line x1={xAt(hoverIdx)} x2={xAt(hoverIdx)} y1={padT} y2={h - padB} stroke="#2E2E2E" strokeWidth="1" />
            {series.map((s, si) => {
              const v = s.values[hoverIdx];
              if (v === null || v === undefined) return null;
              return <circle key={si} cx={xAt(hoverIdx)} cy={yAt(v)} r="4" fill={s.color} stroke="#050505" strokeWidth="1.5" />;
            })}
          </>
        )}

        {/* Interactive invisible hit strips */}
        {labels.map((_, i) => {
          const step = plotW / Math.max(labels.length - 1, 1);
          return (
            <rect
              key={i}
              x={xAt(i) - step / 2}
              y={0}
              width={Math.max(step, 8)}
              height={h}
              fill="transparent"
              onMouseEnter={() => setHoverIdx(i)}
            />
          );
        })}
      </svg>
      <ChartTooltip info={tooltip} />
      {showAxes && (
        <div className="flex items-center flex-wrap gap-4 mt-3 text-[12px] text-[#8C8C8C]">
          {series.map((s, i) => (
            <span key={i} className="inline-flex items-center gap-2">
              <span
                className="inline-block w-3 h-0.5 rounded-full"
                style={{ backgroundColor: s.color, borderTop: s.dashed ? `2px dashed ${s.color}` : undefined }}
              />
              {s.label}
            </span>
          ))}
        </div>
      )}
    </div>
  );
};

/* 3. Dot-Matrix Card (rows of ~8px dots encoding values, bleeding off the bottom edge) */
export interface DotColumn {
  label: string;
  primaryValue: number; // Lime
  secondaryValue: number; // Orange
  tertiaryValue?: number; // White
  unit?: string;
  recordCount?: number;
}

export const DotMatrixChart: React.FC<{
  columns: DotColumn[];
  legend: Array<{ label: string; color: string }>;
  totalLabel?: string;
  maxRows?: number;
}> = ({ columns, legend, totalLabel, maxRows = 12 }) => {
  const [hovered, setHovered] = useState<{ idx: number; info: TooltipInfo } | null>(null);
  const maxVal = Math.max(
    ...columns.map((c) => c.primaryValue + c.secondaryValue + (c.tertiaryValue || 0)),
    1
  );

  return (
    <div className="relative flex flex-col flex-1 justify-end select-none">
      <div className="grid gap-4 items-end pt-4 -mb-6 overflow-hidden" style={{ gridTemplateColumns: `repeat(${Math.max(columns.length, 1)}, minmax(0, 1fr))` }}>
        {columns.map((col, colIdx) => {
          const totalDots = Math.max(2, Math.round(((col.primaryValue + col.secondaryValue + (col.tertiaryValue || 0)) / maxVal) * maxRows));
          const sum = Math.max(col.primaryValue + col.secondaryValue + (col.tertiaryValue || 0), 1);
          const limeDots = Math.round((col.primaryValue / sum) * totalDots);
          const orangeDots = Math.round((col.secondaryValue / sum) * totalDots);
          const whiteDots = Math.max(0, totalDots - limeDots - orangeDots);

          const dots: string[] = [
            ...Array(whiteDots).fill('#FFFFFF'),
            ...Array(orangeDots).fill('#FF9B2F'),
            ...Array(limeDots).fill('#B9F54F'),
          ];
          const colsPerGroup = 3;
          const rowsNeeded = Math.max(4, Math.ceil(dots.length / 1));

          return (
            <div
              key={col.label}
              className="flex flex-col items-center cursor-pointer group"
              onMouseEnter={() =>
                setHovered({
                  idx: colIdx,
                  info: {
                    x: ((colIdx + 0.5) / Math.max(columns.length, 1)) * 100,
                    y: 44,
                    title: col.label,
                    lines: [
                      `${legend[0]?.label || 'Primary'}: ${col.primaryValue.toLocaleString()} ${col.unit || 'kg'}`,
                      `${legend[1]?.label || 'Secondary'}: ${col.secondaryValue.toLocaleString()} ${col.unit || 'kg'}`,
                      ...(col.tertiaryValue !== undefined && legend[2]
                        ? [`${legend[2].label}: ${col.tertiaryValue.toLocaleString()} ${col.unit || 'kg'}`]
                        : []),
                      ...(col.recordCount !== undefined ? [`Records: ${col.recordCount}`] : []),
                    ],
                  },
                })
              }
              onMouseLeave={() => setHovered(null)}
            >
              <span className="text-[11px] font-display uppercase tracking-wider text-[#8C8C8C] group-hover:text-white mb-2.5 transition-colors">
                {col.label}
              </span>
              <div className="grid gap-1.5" style={{ gridTemplateColumns: `repeat(${colsPerGroup}, 8px)` }}>
                {Array.from({ length: Math.min(rowsNeeded, maxRows) * colsPerGroup }).map((_, dotIdx) => {
                  const rowFromBottom = Math.floor(dotIdx / colsPerGroup);
                  const activeRow = Math.min(rowsNeeded, maxRows) - 1 - rowFromBottom;
                  const isFilled = activeRow < totalDots;
                  const color = isFilled ? dots[Math.min(activeRow, dots.length - 1)] : '#2E2E2E';
                  return (
                    <span
                      key={dotIdx}
                      className="w-2 h-2 rounded-full transition-transform duration-150 group-hover:scale-110 anim-dot"
                      style={{
                        backgroundColor: color,
                        opacity: isFilled ? 1 : 0.25,
                        animationDelay: `${Math.min(activeRow * 22, 300)}ms`,
                      }}
                    />
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>

      <ChartTooltip info={hovered?.info || null} />

      <div className="relative z-10 mt-8 pt-3 flex items-center justify-between gap-2 flex-wrap bg-[#1D1D1D]/90 border-t border-[#2E2E2E]/50 text-[12px]">
        <div className="flex items-center gap-3.5 flex-wrap">
          {legend.map((item) => (
            <span key={item.label} className="inline-flex items-center gap-1.5 text-[#8C8C8C]">
              <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color }} />
              {item.label}
            </span>
          ))}
        </div>
        {totalLabel && <span className="text-[#8C8C8C] tabular-nums">{totalLabel}</span>}
      </div>
    </div>
  );
};

/* 4. Capsule Range Chart (vertical guides, 2 floating vertical capsules, midpoint marker) */
export interface RangeColumn {
  label: string;
  topValue: number;
  topColor: string;
  topLabel: string;
  bottomValue: number;
  bottomColor: string;
  bottomLabel: string;
  unit?: string;
  recordCount?: number;
}

export const CapsuleRangeChart: React.FC<{
  columns: RangeColumn[];
  legend: Array<{ label: string; color: string }>;
  totalLabel?: string;
}> = ({ columns, legend, totalLabel }) => {
  const [hovered, setHovered] = useState<TooltipInfo | null>(null);
  const maxVal = Math.max(...columns.flatMap((c) => [c.topValue, c.bottomValue]), 1);

  return (
    <div className="relative flex flex-col flex-1 select-none">
      <div
        className="grid gap-3 pt-4 pb-6 min-h-[260px] items-stretch"
        style={{ gridTemplateColumns: `repeat(${Math.max(columns.length, 1)}, minmax(0, 1fr))` }}
      >
        {columns.map((col, idx) => {
          const topPct = Math.max(24, Math.min(76, (col.topValue / maxVal) * 74));
          const botPct = Math.max(0, Math.min(58, (col.bottomValue / maxVal) * 74));
          const highPct = Math.max(topPct, botPct);
          let lowPct = Math.min(topPct, botPct);
          // Guarantee clear vertical separation so capsule values never overlap
          if (highPct - lowPct < 28) {
            lowPct = Math.max(0, highPct - 28);
          }
          const finalHighPct = Math.max(highPct, lowPct + 28);
          const midPct = (finalHighPct + lowPct) / 2;

          return (
            <div
              key={col.label}
              className="relative flex flex-col items-center cursor-pointer group"
              onMouseEnter={() =>
                setHovered({
                  x: ((idx + 0.5) / Math.max(columns.length, 1)) * 100,
                  y: 40,
                  title: col.label,
                  lines: [
                    `${col.topLabel}: ${col.topValue.toLocaleString()} ${col.unit || ''}`,
                    `${col.bottomLabel}: ${col.bottomValue.toLocaleString()} ${col.unit || ''}`,
                    ...(col.recordCount !== undefined ? [`Records: ${col.recordCount}`] : []),
                  ],
                })
              }
              onMouseLeave={() => setHovered(null)}
            >
              {/* Thin vertical guide line */}
              <div className="relative w-full flex-1 flex justify-center min-h-[220px]">
                <div className="w-[1px] h-full bg-[#2E2E2E] z-0" />

                {/* Midpoint round marker strictly behind capsules */}
                <div
                  className="absolute z-0 w-2.5 h-2.5 rounded-full bg-[#050505] border-2 border-[#8C8C8C]"
                  style={{ bottom: `calc(${midPct}% + 17px)` }}
                />

                {/* Top capsule */}
                <div
                  className="absolute z-10 w-11 sm:w-12 min-h-[44px] rounded-full flex items-center justify-center font-display font-bold text-[12px] text-[#050505] tabular-nums transition-transform duration-150 group-hover:scale-105 anim-capsule"
                  style={{
                    backgroundColor: col.topColor,
                    bottom: `${Math.min(finalHighPct, 78)}%`,
                    height: '44px',
                    animationDelay: `${idx * 60}ms`,
                  }}
                >
                  {col.topValue >= 1000 ? `${(col.topValue / 1000).toFixed(1)}k` : Math.round(col.topValue)}
                </div>

                {/* Bottom capsule */}
                <div
                  className="absolute z-10 w-11 sm:w-12 min-h-[44px] rounded-full flex items-center justify-center font-display font-bold text-[12px] text-[#050505] tabular-nums transition-transform duration-150 group-hover:scale-105 anim-capsule"
                  style={{
                    backgroundColor: col.bottomColor,
                    bottom: `${lowPct}%`,
                    height: '44px',
                    animationDelay: `${idx * 60 + 90}ms`,
                  }}
                >
                  {col.bottomValue >= 1000 ? `${(col.bottomValue / 1000).toFixed(1)}k` : Math.round(col.bottomValue)}
                </div>
              </div>

              <span className="mt-3 text-[12px] font-display uppercase tracking-wider text-[#8C8C8C] group-hover:text-white transition-colors">
                {col.label}
              </span>
            </div>
          );
        })}
      </div>

      <ChartTooltip info={hovered} />

      <div className="pt-3 flex items-center justify-between gap-2 flex-wrap border-t border-[#2E2E2E]/60 text-[12px]">
        <div className="flex items-center gap-4 flex-wrap">
          {legend.map((item) => (
            <span key={item.label} className="inline-flex items-center gap-1.5 text-[#8C8C8C]">
              <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color }} />
              {item.label}
            </span>
          ))}
        </div>
        {totalLabel && <span className="text-[#8C8C8C] tabular-nums">{totalLabel}</span>}
      </div>
    </div>
  );
};

/* 5. Capsule Timeline (date labels left, horizontal capsule bars with location badge + value right) */
export interface TimelineRow {
  date: string;
  location_type: string;
  total_kg: number;
  status: 'collected' | 'not_collected' | 'unknown';
  sample_time?: string;
  record_count: number;
}

export const CapsuleTimeline: React.FC<{
  rows: TimelineRow[];
  totalLabel?: string;
}> = ({ rows, totalLabel }) => {
  const [hovered, setHovered] = useState<TooltipInfo | null>(null);
  const maxKg = Math.max(...rows.map((r) => r.total_kg), 10);
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => Math.round(maxKg * t));

  return (
    <div className="relative select-none">
      <div className="relative">
        {/* Dashed vertical gridlines */}
        <div className="absolute inset-y-0 left-[78px] right-0 pointer-events-none grid grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="border-l border-dashed border-[#2E2E2E]" />
          ))}
          <div className="absolute right-0 inset-y-0 border-r border-dashed border-[#2E2E2E]" />
        </div>

        <div className="space-y-3 relative z-10">
          {rows.map((row, idx) => {
            const widthPct = Math.max(24, Math.min(100, (row.total_kg / maxKg) * 100));
            const bg =
              row.status === 'collected' ? '#B9F54F' : row.status === 'not_collected' ? '#FF9B2F' : '#FFFFFF';
            const statusText =
              row.status === 'collected' ? 'Collected' : row.status === 'not_collected' ? 'Not Collected' : 'Unknown';
            return (
              <div
                key={`${row.date}-${row.location_type}-${idx}`}
                className="flex items-center gap-3 cursor-pointer group"
                onMouseEnter={() =>
                  setHovered({
                    x: 42,
                    y: Math.min(idx * 48 + 30, 360),
                    title: `${row.date} · ${row.location_type}`,
                    lines: [
                      `Weight: ${row.total_kg.toLocaleString()} kg`,
                      `Status: ${statusText}`,
                      ...(row.sample_time ? [`Sample time: ${row.sample_time}`] : []),
                      `Records: ${row.record_count}`,
                    ],
                  })
                }
                onMouseLeave={() => setHovered(null)}
              >
                <div className="w-[66px] shrink-0 font-display font-bold text-[13px] tracking-wide text-white/90 uppercase tabular-nums">
                  {row.date.slice(5)}
                </div>
                <div className="flex-1">
                  <div
                    className="h-10 rounded-full flex items-center justify-between pl-1.5 pr-4 text-[#050505] transition-transform duration-150 group-hover:scale-[1.01] anim-bar-x"
                    style={{ width: `${widthPct}%`, backgroundColor: bg, animationDelay: `${idx * 35}ms` }}
                  >
                    <span className="w-7 h-7 rounded-full bg-[#050505]/15 flex items-center justify-center shrink-0">
                      <LocationIcon type={row.location_type} className="w-3.5 h-3.5 text-[#050505]" />
                    </span>
                    <span className="font-display font-bold text-[13px] tabular-nums whitespace-nowrap ml-2">
                      {row.total_kg.toLocaleString()} kg
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        {/* X-axis ticks */}
        <div className="ml-[78px] mt-3 flex justify-between text-[11px] text-[#8C8C8C] tabular-nums">
          {ticks.map((t, i) => (
            <span key={i}>{t.toLocaleString()}</span>
          ))}
        </div>
      </div>

      <ChartTooltip info={hovered} />

      <div className="mt-5 pt-3 flex items-center justify-between gap-2 flex-wrap border-t border-[#2E2E2E]/60 text-[12px]">
        <div className="flex items-center gap-4 flex-wrap">
          <span className="inline-flex items-center gap-1.5 text-[#8C8C8C]">
            <span className="w-2.5 h-2.5 rounded-full bg-[#B9F54F]" /> Collected
          </span>
          <span className="inline-flex items-center gap-1.5 text-[#8C8C8C]">
            <span className="w-2.5 h-2.5 rounded-full bg-[#FF9B2F]" /> Not collected
          </span>
          <span className="inline-flex items-center gap-1.5 text-[#8C8C8C]">
            <span className="w-2.5 h-2.5 rounded-full bg-white" /> Unknown
          </span>
        </div>
        {totalLabel && <span className="text-[#8C8C8C] tabular-nums">{totalLabel}</span>}
      </div>
    </div>
  );
};
