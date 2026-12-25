import React, { useState, useRef, useEffect } from 'react';
import { MoreHorizontal, Maximize2, Table2, Download, HelpCircle, X } from 'lucide-react';
import { exportRowsToCsv } from '../api';
import { ViewId } from '../types';

interface AnalyticsCardProps {
  title: string;
  subtitle?: string;
  badge?: React.ReactNode;
  children: React.ReactNode;
  tableData?: Record<string, any>[];
  exportName?: string;
  onNavigate?: (view: ViewId) => void;
  className?: string;
  noPaddingBottom?: boolean;
  fullBleed?: boolean;
  definition?: string;
}

export const AnalyticsCard: React.FC<AnalyticsCardProps> = ({
  title,
  subtitle,
  badge,
  children,
  tableData,
  exportName,
  onNavigate,
  className = '',
  noPaddingBottom = false,
  fullBleed = false,
  definition,
}) => {
  const [menuOpen, setMenuOpen] = useState(false);
  const [modalMode, setModalMode] = useState<'none' | 'expand' | 'table'>('none');
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClick = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    if (menuOpen) document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, [menuOpen]);

  const handleExport = () => {
    if (tableData && tableData.length > 0) {
      exportRowsToCsv(exportName || `${title.toLowerCase().replace(/\s+/g, '_')}.csv`, tableData);
    }
    setMenuOpen(false);
  };

  const columns = tableData && tableData.length > 0 ? Object.keys(tableData[0]) : [];

  return (
    <>
      <section
        className={`relative bg-[#1D1D1D] rounded-[28px] lg:rounded-[32px] border border-[#2E2E2E]/60 flex flex-col overflow-hidden ${className}`}
      >
        {/* Header */}
        <div
          className={`flex items-start justify-between gap-3 ${
            fullBleed ? 'px-6 pt-6 lg:px-7 lg:pt-7' : 'px-6 pt-6 lg:px-7 lg:pt-7'
          }`}
        >
          <div className="min-w-0">
            <div className="flex items-center gap-2.5 flex-wrap">
              <h2 className="font-display font-bold uppercase text-[20px] lg:text-[22px] tracking-[0.04em] text-white leading-tight">
                {title}
              </h2>
              {badge}
            </div>
            {subtitle && <p className="text-[12px] text-[#8C8C8C] mt-1 leading-snug">{subtitle}</p>}
          </div>

          <div className="relative shrink-0" ref={menuRef}>
            <button
              type="button"
              onClick={() => setMenuOpen((v) => !v)}
              aria-label={`Card options for ${title}`}
              className="w-11 h-11 -mt-2 -mr-2 rounded-full flex items-center justify-center text-[#8C8C8C] hover:text-white hover:bg-[#262626] transition-colors"
            >
              <MoreHorizontal className="w-5 h-5" />
            </button>
            {menuOpen && (
              <div
                role="menu"
                className="absolute right-0 top-10 z-30 w-52 bg-[#262626] border border-[#2E2E2E] rounded-2xl p-1.5"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setModalMode('expand');
                    setMenuOpen(false);
                  }}
                  className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-[13px] text-white hover:bg-[#1D1D1D] text-left"
                >
                  <Maximize2 className="w-4 h-4 text-[#8C8C8C]" />
                  Expand view
                </button>
                <button
                  type="button"
                  role="menuitem"
                  disabled={!tableData || tableData.length === 0}
                  onClick={() => {
                    setModalMode('table');
                    setMenuOpen(false);
                  }}
                  className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-[13px] text-white hover:bg-[#1D1D1D] disabled:opacity-40 text-left"
                >
                  <Table2 className="w-4 h-4 text-[#8C8C8C]" />
                  View data table
                </button>
                <button
                  type="button"
                  role="menuitem"
                  disabled={!tableData || tableData.length === 0}
                  onClick={handleExport}
                  className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-[13px] text-white hover:bg-[#1D1D1D] disabled:opacity-40 text-left"
                >
                  <Download className="w-4 h-4 text-[#8C8C8C]" />
                  Export CSV
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenuOpen(false);
                    onNavigate?.('methodology');
                  }}
                  className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-[13px] text-[#B9F54F] hover:bg-[#1D1D1D] text-left"
                >
                  <HelpCircle className="w-4 h-4" />
                  How is this calculated?
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Body */}
        <div
          className={`flex-1 flex flex-col ${
            fullBleed ? (noPaddingBottom ? 'pt-4' : 'pt-4 pb-0') : noPaddingBottom ? 'px-6 pt-4 lg:px-7' : 'px-6 pt-4 pb-6 lg:px-7 lg:pb-7'
          }`}
        >
          {children}
        </div>
      </section>

      {/* Expand / Data Table Modal */}
      {modalMode !== 'none' && (
        <div
          className="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4"
          onClick={() => setModalMode('none')}
        >
          <div
            className="bg-[#1D1D1D] border border-[#2E2E2E] rounded-[28px] w-full max-w-4xl max-h-[85vh] flex flex-col overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-6 py-5 border-b border-[#2E2E2E]">
              <div>
                <h3 className="font-display font-bold uppercase text-xl tracking-[0.04em] text-white">
                  {title} — {modalMode === 'table' ? 'Data Table' : 'Expanded'}
                </h3>
                {definition && <p className="text-[12px] text-[#8C8C8C] mt-1">{definition}</p>}
              </div>
              <div className="flex items-center gap-2">
                {tableData && tableData.length > 0 && (
                  <button
                    type="button"
                    onClick={handleExport}
                    className="h-10 px-4 rounded-full bg-[#262626] text-[12px] font-medium text-white hover:bg-[#2E2E2E] flex items-center gap-2"
                  >
                    <Download className="w-3.5 h-3.5" /> CSV
                  </button>
                )}
                <button
                  type="button"
                  aria-label="Close modal"
                  onClick={() => setModalMode('none')}
                  className="w-10 h-10 rounded-full bg-[#262626] flex items-center justify-center text-[#8C8C8C] hover:text-white"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>
            <div className="p-6 overflow-auto flex-1">
              {modalMode === 'expand' ? (
                <div className="min-h-[320px] flex flex-col">{children}</div>
              ) : tableData && tableData.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-[13px]">
                    <thead>
                      <tr className="border-b border-[#2E2E2E]">
                        {columns.map((c) => (
                          <th key={c} className="py-2.5 px-3 text-[#8C8C8C] font-medium uppercase text-[11px] tracking-wider whitespace-nowrap">
                            {c.replace(/_/g, ' ')}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {tableData.slice(0, 150).map((row, idx) => (
                        <tr key={idx} className="border-b border-[#2E2E2E]/50 hover:bg-[#262626]/60">
                          {columns.map((c) => (
                            <td key={c} className="py-2.5 px-3 text-white/90 whitespace-nowrap tabular-nums">
                              {row[c] === null || row[c] === undefined ? '—' : String(row[c])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="text-[#8C8C8C] text-sm">No tabular rows available for this card.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
};
