import React, { useEffect, useState } from 'react';
import { Upload, Download, Plus, Trash2, FileSpreadsheet, CheckCircle2, AlertCircle, History, Save } from 'lucide-react';
import { apiRequest, buildFilterParams } from '../api';
import { AnalyticsCard } from '../components/AnalyticsCard';
import { FilterState, Workspace, ViewId } from '../types';

interface DataHubViewProps {
  filters: FilterState;
  isDemo: boolean;
  workspace: Workspace;
  onWorkspaceUpdated: (ws: Workspace) => void;
  onDataChanged: () => void;
  onNavigate: (view: ViewId) => void;
  refreshKey: number;
}

export const DataHubView: React.FC<DataHubViewProps> = ({
  filters,
  isDemo,
  workspace,
  onWorkspaceUpdated,
  onDataChanged,
  onNavigate,
  refreshKey,
}) => {
  const [records, setRecords] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [imports, setImports] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Upload preview state
  const [preview, setPreview] = useState<any>(null);
  const [importMode, setImportMode] = useState<'append' | 'replace'>('append');
  const [committing, setCommitting] = useState(false);

  // Single record form state
  const [form, setForm] = useState({
    record_date: new Date().toISOString().slice(0, 10),
    location_type: workspace.settings.location_types[0] || 'Residential',
    location_name: '',
    category: workspace.settings.categories[0] || 'Dry',
    quantity: '',
    unit: Object.keys(workspace.settings.unit_factors)[0] || 'kg',
    segregation_status: 'Segregated',
    collected: 'Yes',
    collection_time: '08:00',
    notes: '',
  });

  // Editable dataset metadata
  const [meta, setMeta] = useState(workspace.dataset_metadata);

  useEffect(() => {
    setMeta(workspace.dataset_metadata);
  }, [workspace]);

  const loadData = () => {
    setLoading(true);
    Promise.all([
      apiRequest<{ records: any[]; total: number }>(`/api/records?${buildFilterParams(filters, isDemo)}&limit=120`, {}, isDemo),
      isDemo ? Promise.resolve({ imports: [] }) : apiRequest<{ imports: any[] }>('/api/imports', {}, false),
    ])
      .then(([recRes, impRes]) => {
        setRecords(recRes.records || []);
        setTotal(recRes.total || 0);
        setImports(impRes.imports || []);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(loadData, [JSON.stringify(filters), isDemo, refreshKey]);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || isDemo) return;
    setError(null);
    setNotice(null);
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await apiRequest<any>('/api/records/upload-preview', { method: 'POST', body: fd }, false);
      setPreview(res);
    } catch (err: any) {
      setError(err.message);
    } finally {
      e.target.value = '';
    }
  };

  const handleRevalidateMapping = async (newMapping: Record<string, string>) => {
    if (!preview) return;
    try {
      const res = await apiRequest<any>('/api/records/import-validate', {
        method: 'POST',
        body: JSON.stringify({
          filename: preview.filename,
          mode: importMode,
          mapping: newMapping,
          rows: preview.rows,
        }),
      });
      setPreview({
        ...preview,
        mapping: newMapping,
        preview_summary: res.preview_summary,
        issues: res.issues,
        sample_processed: res.sample_processed,
      });
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleCommitImport = async () => {
    if (!preview || isDemo) return;
    setCommitting(true);
    setError(null);
    try {
      const res = await apiRequest<any>('/api/records/import-commit', {
        method: 'POST',
        body: JSON.stringify({
          filename: preview.filename,
          mode: importMode,
          mapping: preview.mapping,
          rows: preview.rows,
        }),
      });
      setNotice(
        `Imported ${res.inserted} row(s) (${res.valid_rows} valid, ${res.invalid_rows} invalid) using ${res.mode} mode.`
      );
      setPreview(null);
      loadData();
      onDataChanged();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setCommitting(false);
    }
  };

  const handleAddSingle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isDemo) return;
    setError(null);
    setNotice(null);
    try {
      const res = await apiRequest<any>('/api/records', {
        method: 'POST',
        body: JSON.stringify(form),
      });
      const issCnt = res.record.validation_issues?.length || 0;
      setNotice(
        issCnt > 0
          ? `Record saved with ${issCnt} validation note(s). Check Data Quality to inspect.`
          : 'Validated record saved to your workspace.'
      );
      setForm({ ...form, quantity: '', location_name: '', notes: '' });
      loadData();
      onDataChanged();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleDeleteRecord = async (id: string) => {
    if (isDemo) return;
    try {
      await apiRequest(`/api/records/${id}`, { method: 'DELETE' });
      loadData();
      onDataChanged();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleSaveMeta = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isDemo) return;
    try {
      const res = await apiRequest<{ workspace: Workspace }>('/api/workspace', {
        method: 'PUT',
        body: JSON.stringify({ dataset_metadata: meta }),
      });
      onWorkspaceUpdated(res.workspace);
      setNotice('Dataset metadata saved.');
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-5">
      {isDemo && (
        <div className="bg-[#FF9B2F]/15 border border-[#FF9B2F]/50 rounded-[24px] p-4 text-[13px] text-[#FF9B2F]">
          You are browsing the <strong>synthetic Demo Sandbox</strong>. Downloads and previews work, but uploads and manual edits are disabled so demo mode never saves personal records. Create an account to save your own data.
        </div>
      )}
      {error && (
        <div className="bg-[#FF9B2F]/15 border border-[#FF9B2F]/50 rounded-[24px] p-4 flex items-center gap-2 text-[13px] text-[#FF9B2F]">
          <AlertCircle className="w-4 h-4 shrink-0" /> {error}
        </div>
      )}
      {notice && (
        <div className="bg-[#B9F54F]/12 border border-[#B9F54F]/40 rounded-[24px] p-4 flex items-center gap-2 text-[13px] text-[#B9F54F]">
          <CheckCircle2 className="w-4 h-4 shrink-0" /> {notice}
        </div>
      )}

      {/* Top row: Upload + Templates & Exports */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <AnalyticsCard
          title="Import CSV / XLSX"
          subtitle="Preview column mapping & validation before saving"
          onNavigate={onNavigate}
          className="lg:col-span-7"
        >
          <label
            className={`border-2 border-dashed rounded-[24px] p-7 flex flex-col items-center justify-center text-center transition-colors ${
              isDemo
                ? 'border-[#2E2E2E] opacity-50 cursor-not-allowed'
                : 'border-[#2E2E2E] hover:border-[#B9F54F] cursor-pointer bg-[#050505]/60'
            }`}
          >
            <Upload className="w-8 h-8 text-[#B9F54F] mb-2" />
            <span className="font-semibold text-white text-sm">Click to choose a CSV or XLSX file</span>
            <span className="text-[12px] text-[#8C8C8C] mt-1">Max 15 MB · Nothing is saved until you confirm import</span>
            <input type="file" accept=".csv,.xlsx,.xls" disabled={isDemo} onChange={handleFileChange} className="hidden" />
          </label>

          {/* Column mapping & validation preview */}
          {preview && (
            <div className="mt-5 bg-[#050505] border border-[#2E2E2E] rounded-2xl p-4 space-y-4">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div>
                  <div className="text-sm font-semibold text-white">{preview.filename}</div>
                  <div className="text-[12px] text-[#8C8C8C] tabular-nums">
                    Total: {preview.preview_summary.total_rows} · Valid:{' '}
                    <span className="text-[#B9F54F]">{preview.preview_summary.valid_rows}</span> · Invalid:{' '}
                    <span className="text-[#FF9B2F]">{preview.preview_summary.invalid_rows}</span> · Issues:{' '}
                    {preview.preview_summary.issue_count}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <select
                    value={importMode}
                    onChange={(e) => setImportMode(e.target.value as 'append' | 'replace')}
                    className="h-10 px-3 rounded-full bg-[#1D1D1D] border border-[#2E2E2E] text-white text-[12px]"
                  >
                    <option value="append">Append to existing</option>
                    <option value="replace">Replace existing</option>
                  </select>
                  <button
                    type="button"
                    disabled={committing}
                    onClick={handleCommitImport}
                    className="h-10 px-5 rounded-full bg-[#B9F54F] text-[#050505] font-semibold text-[12px]"
                  >
                    {committing ? 'Saving...' : 'Confirm import'}
                  </button>
                </div>
              </div>

              {/* Column mapping dropdowns */}
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
                {preview.canonical_fields.map((cf: string) => (
                  <div key={cf} className="bg-[#1D1D1D] rounded-xl p-2">
                    <div className="text-[10px] uppercase tracking-wider text-[#8C8C8C] mb-1">
                      {cf.replace(/_/g, ' ')} {preview.required_fields.includes(cf) ? '*' : ''}
                    </div>
                    <select
                      value={preview.mapping[cf] || ''}
                      onChange={(e) => handleRevalidateMapping({ ...preview.mapping, [cf]: e.target.value })}
                      className="w-full bg-[#050505] text-white text-[12px] rounded-lg px-2 py-1 border border-[#2E2E2E]"
                    >
                      <option value="">(Unmapped)</option>
                      {preview.headers.map((h: string) => (
                        <option key={h} value={h}>
                          {h}
                        </option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>

              {preview.issues?.length > 0 && (
                <div className="max-h-36 overflow-y-auto space-y-1 text-[12px] border-t border-[#2E2E2E] pt-3">
                  {preview.issues.slice(0, 12).map((iss: any, i: number) => (
                    <div key={i} className="text-[#FF9B2F]">
                      Row {iss.row_number} [{iss.field}]: {iss.message}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </AnalyticsCard>

        <AnalyticsCard
          title="Templates & Exports"
          subtitle="Download samples or export active dataset"
          onNavigate={onNavigate}
          className="lg:col-span-5"
        >
          <div className="space-y-3">
            {[
              { label: 'Blank Template', kind: 'blank', desc: 'Headers only, ready for field entry' },
              { label: 'Clean Sample (Synthetic)', kind: 'clean', desc: '14 days of valid demo records' },
              { label: 'Sample With Issues (Synthetic)', kind: 'issues', desc: 'Deliberate errors for QA testing' },
            ].map((t) => (
              <div key={t.kind} className="bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl p-3.5 flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-[13px] font-semibold text-white flex items-center gap-1.5">
                    <FileSpreadsheet className="w-4 h-4 text-[#B9F54F]" /> {t.label}
                  </div>
                  <div className="text-[11px] text-[#8C8C8C] mt-0.5">{t.desc}</div>
                </div>
                <div className="flex gap-1.5 shrink-0">
                  <a
                    href={`/api/templates/${t.kind}?fmt=csv`}
                    className="h-8 px-3 rounded-full bg-[#262626] text-[11px] font-semibold text-white hover:bg-[#2E2E2E] inline-flex items-center"
                  >
                    CSV
                  </a>
                  <a
                    href={`/api/templates/${t.kind}?fmt=xlsx`}
                    className="h-8 px-3 rounded-full bg-[#262626] text-[11px] font-semibold text-[#B9F54F] hover:bg-[#2E2E2E] inline-flex items-center"
                  >
                    XLSX
                  </a>
                </div>
              </div>
            ))}

            <div className="pt-3 border-t border-[#2E2E2E] flex gap-2">
              <a
                href={`/api/records/export?fmt=csv&${buildFilterParams(filters, isDemo)}`}
                className="flex-1 h-11 rounded-full bg-[#B9F54F] text-[#050505] font-semibold text-[12px] inline-flex items-center justify-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" /> Export CSV
              </a>
              <a
                href={`/api/records/export?fmt=xlsx&${buildFilterParams(filters, isDemo)}`}
                className="flex-1 h-11 rounded-full bg-[#262626] border border-[#2E2E2E] text-white font-semibold text-[12px] inline-flex items-center justify-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" /> Export XLSX
              </a>
            </div>
          </div>
        </AnalyticsCard>
      </div>

      {/* Single-Record Entry + Dataset Metadata */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <AnalyticsCard title="Add Single Record" subtitle="Manual entry validated identically to uploads" onNavigate={onNavigate} className="lg:col-span-7">
          <form onSubmit={handleAddSingle} className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="text-[11px] text-[#8C8C8C]">Date *</label>
              <input
                type="date"
                required
                disabled={isDemo}
                value={form.record_date}
                onChange={(e) => setForm({ ...form, record_date: e.target.value })}
                className="w-full h-11 mt-1 px-3 rounded-xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              />
            </div>
            <div>
              <label className="text-[11px] text-[#8C8C8C]">Location Type *</label>
              <select
                disabled={isDemo}
                value={form.location_type}
                onChange={(e) => setForm({ ...form, location_type: e.target.value })}
                className="w-full h-11 mt-1 px-3 rounded-xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              >
                {workspace.settings.location_types.map((lt) => (
                  <option key={lt} value={lt}>{lt}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-[11px] text-[#8C8C8C]">Location Name</label>
              <input
                disabled={isDemo}
                placeholder="e.g. Main Library Hub"
                value={form.location_name}
                onChange={(e) => setForm({ ...form, location_name: e.target.value })}
                className="w-full h-11 mt-1 px-3 rounded-xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              />
            </div>
            <div>
              <label className="text-[11px] text-[#8C8C8C]">Category *</label>
              <select
                disabled={isDemo}
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="w-full h-11 mt-1 px-3 rounded-xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              >
                {workspace.settings.categories.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-[11px] text-[#8C8C8C]">Quantity *</label>
              <input
                required
                type="number"
                step="any"
                disabled={isDemo}
                placeholder="42.5"
                value={form.quantity}
                onChange={(e) => setForm({ ...form, quantity: e.target.value })}
                className="w-full h-11 mt-1 px-3 rounded-xl bg-[#050505] border border-[#2E2E2E] text-white text-sm tabular-nums"
              />
            </div>
            <div>
              <label className="text-[11px] text-[#8C8C8C]">Unit *</label>
              <select
                disabled={isDemo}
                value={form.unit}
                onChange={(e) => setForm({ ...form, unit: e.target.value })}
                className="w-full h-11 mt-1 px-3 rounded-xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              >
                {Object.keys(workspace.settings.unit_factors).map((u) => (
                  <option key={u} value={u}>{u}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-[11px] text-[#8C8C8C]">Segregation</label>
              <select
                disabled={isDemo}
                value={form.segregation_status}
                onChange={(e) => setForm({ ...form, segregation_status: e.target.value })}
                className="w-full h-11 mt-1 px-3 rounded-xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              >
                <option value="Segregated">Segregated</option>
                <option value="Not Segregated">Not Segregated</option>
                <option value="">(Missing)</option>
              </select>
            </div>
            <div>
              <label className="text-[11px] text-[#8C8C8C]">Collected</label>
              <select
                disabled={isDemo}
                value={form.collected}
                onChange={(e) => setForm({ ...form, collected: e.target.value })}
                className="w-full h-11 mt-1 px-3 rounded-xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              >
                <option value="Yes">Yes</option>
                <option value="No">No</option>
              </select>
            </div>
            <div>
              <label className="text-[11px] text-[#8C8C8C]">Pickup Time (HH:MM)</label>
              <input
                disabled={isDemo}
                value={form.collection_time}
                onChange={(e) => setForm({ ...form, collection_time: e.target.value })}
                className="w-full h-11 mt-1 px-3 rounded-xl bg-[#050505] border border-[#2E2E2E] text-white text-sm tabular-nums"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="text-[11px] text-[#8C8C8C]">Notes</label>
              <input
                disabled={isDemo}
                placeholder="Optional field note"
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
                className="w-full h-11 mt-1 px-3 rounded-xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              />
            </div>
            <div className="flex items-end">
              <button
                type="submit"
                disabled={isDemo}
                className="w-full h-11 rounded-full bg-[#B9F54F] text-[#050505] font-semibold text-sm disabled:opacity-40 inline-flex items-center justify-center gap-1.5"
              >
                <Plus className="w-4 h-4" /> Save record
              </button>
            </div>
          </form>
        </AnalyticsCard>

        <AnalyticsCard title="Dataset Metadata" subtitle="Editable source & ownership notes" onNavigate={onNavigate} className="lg:col-span-5">
          <form onSubmit={handleSaveMeta} className="space-y-2.5">
            {[
              ['source', 'Source'],
              ['collection_period', 'Collection Period'],
              ['locations', 'Locations'],
              ['category_definitions', 'Category Definitions'],
              ['data_owner', 'Data Owner'],
            ].map(([key, label]) => (
              <div key={key}>
                <label className="text-[11px] text-[#8C8C8C]">{label}</label>
                <input
                  disabled={isDemo}
                  value={(meta as any)[key] || ''}
                  onChange={(e) => setMeta({ ...meta, [key]: e.target.value })}
                  className="w-full h-9 mt-0.5 px-3 rounded-xl bg-[#050505] border border-[#2E2E2E] text-white text-[12px]"
                />
              </div>
            ))}
            {!isDemo && (
              <button
                type="submit"
                className="mt-2 h-10 px-5 rounded-full bg-[#262626] border border-[#2E2E2E] text-[12px] font-semibold text-[#B9F54F] hover:border-[#B9F54F] inline-flex items-center gap-1.5"
              >
                <Save className="w-3.5 h-3.5" /> Save metadata
              </button>
            )}
          </form>
        </AnalyticsCard>
      </div>

      {/* Saved records table */}
      <AnalyticsCard
        title="Saved Records"
        subtitle={`Showing ${records.length} of ${total} matching records`}
        tableData={records}
        exportName="saved_records_view.csv"
        onNavigate={onNavigate}
      >
        {loading ? (
          <p className="text-sm text-[#8C8C8C]">Loading records...</p>
        ) : records.length === 0 ? (
          <p className="text-sm text-[#8C8C8C]">No records saved yet. Upload a file or add a single record above.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-[12px]">
              <thead>
                <tr className="border-b border-[#2E2E2E] text-[#8C8C8C] uppercase text-[10px] tracking-wider">
                  <th className="py-2.5 px-2.5">Date</th>
                  <th className="py-2.5 px-2.5">Group</th>
                  <th className="py-2.5 px-2.5">Site</th>
                  <th className="py-2.5 px-2.5">Category</th>
                  <th className="py-2.5 px-2.5 text-right">Raw</th>
                  <th className="py-2.5 px-2.5 text-right">Normalized kg</th>
                  <th className="py-2.5 px-2.5">Segregation</th>
                  <th className="py-2.5 px-2.5">Status</th>
                  {!isDemo && <th className="py-2.5 px-2.5 text-right">Action</th>}
                </tr>
              </thead>
              <tbody>
                {records.slice(0, 60).map((r: any) => (
                  <tr key={r.id} className="border-b border-[#2E2E2E]/50 hover:bg-[#262626]/60">
                    <td className="py-2.5 px-2.5 text-white tabular-nums whitespace-nowrap">{r.record_date || '—'}</td>
                    <td className="py-2.5 px-2.5 text-[#8C8C8C]">{r.location_type || '—'}</td>
                    <td className="py-2.5 px-2.5 text-white/90 whitespace-nowrap">{r.location_name || '—'}</td>
                    <td className="py-2.5 px-2.5 text-white/90">{r.category || '—'}</td>
                    <td className="py-2.5 px-2.5 text-right text-[#8C8C8C] tabular-nums whitespace-nowrap">
                      {r.quantity_raw ?? '—'} {r.unit_raw || ''}
                    </td>
                    <td className="py-2.5 px-2.5 text-right text-white font-semibold tabular-nums">
                      {r.normalized_kg !== null && r.normalized_kg !== undefined ? Number(r.normalized_kg).toLocaleString() : '—'}
                    </td>
                    <td className="py-2.5 px-2.5 text-white/90">{r.segregation_status || 'Missing'}</td>
                    <td className="py-2.5 px-2.5">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                          r.is_valid === 1 ? 'bg-[#B9F54F] text-[#050505]' : 'bg-[#FF9B2F] text-[#050505]'
                        }`}
                      >
                        {r.is_valid === 1 ? 'Valid' : 'Invalid'}
                      </span>
                    </td>
                    {!isDemo && (
                      <td className="py-2.5 px-2.5 text-right">
                        <button
                          type="button"
                          aria-label="Delete record"
                          onClick={() => handleDeleteRecord(r.id)}
                          className="p-1.5 rounded-full text-[#8C8C8C] hover:text-[#FF9B2F] hover:bg-[#050505]"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </AnalyticsCard>

      {/* Import History Audit Log */}
      {!isDemo && (
        <AnalyticsCard
          title="Import History"
          subtitle="Audit log of append and replace spreadsheet imports"
          badge={<History className="w-4 h-4 text-[#8C8C8C]" />}
          tableData={imports}
          exportName="import_history.csv"
          onNavigate={onNavigate}
        >
          {imports.length === 0 ? (
            <p className="text-sm text-[#8C8C8C]">No imports recorded yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-[13px]">
                <thead>
                  <tr className="border-b border-[#2E2E2E] text-[#8C8C8C] uppercase text-[11px] tracking-wider">
                    <th className="py-2 px-3">Date</th>
                    <th className="py-2 px-3">Filename</th>
                    <th className="py-2 px-3">Mode</th>
                    <th className="py-2 px-3 text-right">Total</th>
                    <th className="py-2 px-3 text-right">Valid</th>
                    <th className="py-2 px-3 text-right">Invalid</th>
                  </tr>
                </thead>
                <tbody>
                  {imports.map((imp: any) => (
                    <tr key={imp.id} className="border-b border-[#2E2E2E]/50">
                      <td className="py-2 px-3 text-[#8C8C8C] tabular-nums whitespace-nowrap">{imp.created_at?.slice(0, 19).replace('T', ' ')}</td>
                      <td className="py-2 px-3 text-white">{imp.filename}</td>
                      <td className="py-2 px-3 uppercase text-[11px] font-semibold text-[#B9F54F]">{imp.mode}</td>
                      <td className="py-2 px-3 text-right text-white tabular-nums">{imp.total_rows}</td>
                      <td className="py-2 px-3 text-right text-[#B9F54F] tabular-nums">{imp.valid_rows}</td>
                      <td className="py-2 px-3 text-right text-[#FF9B2F] tabular-nums">{imp.invalid_rows}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </AnalyticsCard>
      )}
    </div>
  );
};
