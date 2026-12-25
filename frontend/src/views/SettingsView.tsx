import React, { useState } from 'react';
import { Save, Download, Trash2, LogOut, ShieldCheck, KeyRound, HardDrive } from 'lucide-react';
import { apiRequest } from '../api';
import { DeploymentSummary, Workspace } from '../types';

interface SettingsViewProps {
  workspace: Workspace;
  deployment: DeploymentSummary | null;
  isDemo: boolean;
  onWorkspaceUpdated: (ws: Workspace) => void;
  onDataChanged: () => void;
  onSignedOut: () => void;
}

export const SettingsView: React.FC<SettingsViewProps> = ({
  workspace,
  deployment,
  isDemo,
  onWorkspaceUpdated,
  onDataChanged,
  onSignedOut,
}) => {
  const [wsName, setWsName] = useState(workspace.name);
  const [locTypes, setLocTypes] = useState(workspace.settings.location_types.join(', '));
  const [categories, setCategories] = useState(workspace.settings.categories.join(', '));
  const [unitFactors, setUnitFactors] = useState<Record<string, number>>(workspace.settings.unit_factors);
  const [newUnitName, setNewUnitName] = useState('');
  const [newUnitFactor, setNewUnitFactor] = useState('');
  const [recyclableWithinDry, setRecyclableWithinDry] = useState(workspace.settings.recyclable_within_dry);
  const [thresholds, setThresholds] = useState(workspace.settings.thresholds);
  const [segDefs, setSegDefs] = useState(workspace.settings.segregation_definitions);

  const [curPw, setCurPw] = useState('');
  const [newPw, setNewPw] = useState('');
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isDemo) return;
    setError(null);
    setNotice(null);
    try {
      const parsedLocs = locTypes.split(',').map((s) => s.trim()).filter(Boolean);
      const parsedCats = categories.split(',').map((s) => s.trim()).filter(Boolean);
      const res = await apiRequest<{ workspace: Workspace }>('/api/workspace', {
        method: 'PUT',
        body: JSON.stringify({
          name: wsName.trim() || workspace.name,
          settings: {
            ...workspace.settings,
            location_types: parsedLocs,
            categories: parsedCats,
            unit_factors: unitFactors,
            recyclable_within_dry: recyclableWithinDry,
            thresholds,
            segregation_definitions: segDefs,
          },
        }),
      });
      onWorkspaceUpdated(res.workspace);
      onDataChanged();
      setNotice('Settings saved and workspace records revalidated.');
    } catch (err: any) {
      setError(err.message);
    }
  };

  const addUnit = () => {
    const u = newUnitName.trim().toLowerCase();
    const f = Number(newUnitFactor);
    if (!u || !Number.isFinite(f) || f <= 0) return;
    setUnitFactors({ ...unitFactors, [u]: f });
    setNewUnitName('');
    setNewUnitFactor('');
  };

  const handleChangePw = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const res = await apiRequest<{ message: string }>('/api/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ current_password: curPw, new_password: newPw }),
      });
      setCurPw('');
      setNewPw('');
      setNotice(res.message);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleClearChat = async () => {
    try {
      await apiRequest('/api/assistant/history', { method: 'DELETE' });
      setNotice('Saved assistant conversation history cleared.');
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleBackup = async () => {
    try {
      const res = await apiRequest<{ message: string }>('/api/workspace/backup', { method: 'POST' });
      setNotice(res.message);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleDeleteAccount = async () => {
    try {
      await apiRequest('/api/account', { method: 'DELETE' });
      onSignedOut();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-5">
      {notice && (
        <div className="bg-[#B9F54F]/12 border border-[#B9F54F]/40 rounded-[24px] p-4 text-sm text-[#B9F54F]">{notice}</div>
      )}
      {error && (
        <div className="bg-[#FF9B2F]/15 border border-[#FF9B2F]/50 rounded-[24px] p-4 text-sm text-[#FF9B2F]">{error}</div>
      )}

      {/* Privacy & Active Deployment Mode */}
      <section className="bg-[#1D1D1D] border border-[#2E2E2E] rounded-[28px] p-6">
        <div className="flex items-start gap-3">
          <ShieldCheck className="w-5 h-5 text-[#B9F54F] shrink-0 mt-0.5" />
          <div className="text-[13px] text-[#8C8C8C] leading-relaxed">
            <div className="text-white font-display font-bold uppercase text-xl tracking-wide mb-1">
              Active Deployment Mode: {deployment?.label || 'Local prototype mode'}
            </div>
            <p><strong className="text-white">Storage:</strong> {deployment?.storage}</p>
            <p className="mt-1"><strong className="text-white">Auth:</strong> {deployment?.auth}</p>
            <p className="mt-1"><strong className="text-white">AI / Chatbot:</strong> {deployment?.ai_layer}</p>
            <p className="mt-1"><strong className="text-white">Password reset:</strong> {deployment?.email_reset}</p>
            <p className="mt-2 text-[#FF9B2F]">{deployment?.durability_note}</p>
          </div>
        </div>
      </section>

      {/* Workspace Configuration Form */}
      <form onSubmit={handleSaveSettings} className="bg-[#1D1D1D] border border-[#2E2E2E] rounded-[28px] p-7 space-y-6">
        <h2 className="font-display font-bold uppercase text-2xl text-white">Workspace Definitions &amp; Thresholds</h2>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="text-[12px] text-[#8C8C8C]">Workspace Name</label>
            <input
              disabled={isDemo}
              value={wsName}
              onChange={(e) => setWsName(e.target.value)}
              className="w-full h-11 mt-1 px-3 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
            />
          </div>
          <div>
            <label className="text-[12px] text-[#8C8C8C]">Location Types (comma-separated)</label>
            <input
              disabled={isDemo}
              value={locTypes}
              onChange={(e) => setLocTypes(e.target.value)}
              className="w-full h-11 mt-1 px-3 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
            />
          </div>
          <div>
            <label className="text-[12px] text-[#8C8C8C]">Categories (comma-separated)</label>
            <input
              disabled={isDemo}
              value={categories}
              onChange={(e) => setCategories(e.target.value)}
              className="w-full h-11 mt-1 px-3 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
            />
          </div>
        </div>

        <label className="flex items-start gap-3 bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl p-4 cursor-pointer">
          <input
            type="checkbox"
            disabled={isDemo}
            checked={recyclableWithinDry}
            onChange={(e) => setRecyclableWithinDry(e.target.checked)}
            className="mt-0.5 w-5 h-5 accent-[#B9F54F]"
          />
          <div>
            <div className="text-sm font-semibold text-white">Count Recyclable within Dry</div>
            <div className="text-[12px] text-[#8C8C8C]">Prevents double counting across comparable Dry vs Wet totals and segregation breakdowns.</div>
          </div>
        </label>

        {/* Unit conversion factors */}
        <div>
          <div className="text-[12px] text-[#8C8C8C] mb-2">Units &amp; kg Conversion Factors</div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {Object.entries(unitFactors).map(([u, f]) => (
              <div key={u} className="bg-[#050505] border border-[#2E2E2E] rounded-2xl p-3">
                <div className="text-[11px] font-bold uppercase text-[#B9F54F]">{u}</div>
                <input
                  type="number"
                  step="any"
                  disabled={isDemo}
                  value={f}
                  onChange={(e) => setUnitFactors({ ...unitFactors, [u]: Number(e.target.value) })}
                  className="w-full bg-transparent text-white text-sm mt-1 outline-none tabular-nums"
                />
              </div>
            ))}
          </div>
          {!isDemo && (
            <div className="mt-3 flex flex-wrap gap-2">
              <input
                placeholder="New unit (e.g. bag)"
                value={newUnitName}
                onChange={(e) => setNewUnitName(e.target.value)}
                className="h-10 px-3 rounded-full bg-[#050505] border border-[#2E2E2E] text-white text-[12px]"
              />
              <input
                placeholder="kg per unit"
                type="number"
                step="any"
                value={newUnitFactor}
                onChange={(e) => setNewUnitFactor(e.target.value)}
                className="h-10 w-32 px-3 rounded-full bg-[#050505] border border-[#2E2E2E] text-white text-[12px]"
              />
              <button
                type="button"
                onClick={addUnit}
                className="h-10 px-4 rounded-full bg-[#262626] text-[12px] font-semibold text-white hover:bg-[#2E2E2E]"
              >
                Add unit
              </button>
            </div>
          )}
        </div>

        {/* Thresholds */}
        <div>
          <div className="text-[12px] text-[#8C8C8C] mb-2">Rule &amp; Forecast Thresholds</div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {[
              ['min_segregation_rate_pct', 'Min Segregation %'],
              ['min_completeness_pct', 'Min Completeness %'],
              ['min_collected_rate_pct', 'Min Collected %'],
              ['suspect_daily_location_kg', 'Suspect Outlier kg'],
              ['high_daily_avg_kg', 'High Daily Alert kg'],
              ['forecast_min_days', 'Forecast Min Days'],
              ['forecast_holdout_days', 'Holdout Days'],
              ['forecast_horizon_days', 'Horizon Days'],
            ].map(([k, label]) => (
              <div key={k} className="bg-[#050505] border border-[#2E2E2E] rounded-2xl p-3">
                <div className="text-[10px] uppercase text-[#8C8C8C]">{label}</div>
                <input
                  type="number"
                  step="any"
                  disabled={isDemo}
                  value={(thresholds as any)[k]}
                  onChange={(e) => setThresholds({ ...thresholds, [k]: Number(e.target.value) })}
                  className="w-full bg-transparent text-white text-sm mt-1 outline-none tabular-nums"
                />
              </div>
            ))}
          </div>
        </div>

        <div>
          <label className="text-[12px] text-[#8C8C8C]">Segregated definition (editable placeholder)</label>
          <textarea
            rows={2}
            disabled={isDemo}
            value={segDefs.Segregated || ''}
            onChange={(e) => setSegDefs({ ...segDefs, Segregated: e.target.value })}
            className="w-full mt-1 p-3 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
          />
        </div>

        {!isDemo && (
          <button
            type="submit"
            className="h-12 px-7 rounded-full bg-[#B9F54F] text-[#050505] font-display font-bold uppercase tracking-[0.06em] inline-flex items-center gap-2"
          >
            <Save className="w-4 h-4" /> Save &amp; recalculate dashboard
          </button>
        )}
      </form>

      {/* Account Controls */}
      {!isDemo && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <section className="bg-[#1D1D1D] border border-[#2E2E2E] rounded-[28px] p-6 space-y-4">
            <h3 className="font-display font-bold uppercase text-xl text-white flex items-center gap-2">
              <KeyRound className="w-5 h-5 text-[#B9F54F]" /> Change Password
            </h3>
            <form onSubmit={handleChangePw} className="space-y-3">
              <input
                type="password"
                required
                placeholder="Current password"
                value={curPw}
                onChange={(e) => setCurPw(e.target.value)}
                className="w-full h-11 px-4 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              />
              <input
                type="password"
                required
                minLength={8}
                placeholder="New password (min 8 chars + number)"
                value={newPw}
                onChange={(e) => setNewPw(e.target.value)}
                className="w-full h-11 px-4 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              />
              <button type="submit" className="h-11 px-5 rounded-full bg-[#262626] text-white text-sm font-semibold hover:bg-[#2E2E2E]">
                Update password
              </button>
            </form>
          </section>

          <section className="bg-[#1D1D1D] border border-[#2E2E2E] rounded-[28px] p-6 flex flex-col justify-between gap-4">
            <div className="space-y-3">
              <h3 className="font-display font-bold uppercase text-xl text-white">Account Data &amp; Privacy</h3>
              <div className="flex flex-wrap gap-2.5">
                <a
                  href="/api/account/export"
                  className="h-10 px-4 rounded-full bg-[#B9F54F] text-[#050505] text-[12px] font-semibold inline-flex items-center gap-1.5"
                >
                  <Download className="w-3.5 h-3.5" /> Export full account (JSON)
                </a>
                <button
                  type="button"
                  onClick={handleBackup}
                  className="h-10 px-4 rounded-full bg-[#262626] text-white text-[12px] font-semibold inline-flex items-center gap-1.5"
                >
                  <HardDrive className="w-3.5 h-3.5" /> Create local backup
                </button>
                <button
                  type="button"
                  onClick={handleClearChat}
                  className="h-10 px-4 rounded-full bg-[#262626] text-[#8C8C8C] hover:text-white text-[12px] font-semibold"
                >
                  Clear chat history
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await apiRequest('/api/auth/logout', { method: 'POST' });
                    onSignedOut();
                  }}
                  className="h-10 px-4 rounded-full bg-[#262626] text-white text-[12px] font-semibold inline-flex items-center gap-1.5"
                >
                  <LogOut className="w-3.5 h-3.5" /> Sign out
                </button>
              </div>
            </div>

            <div className="pt-4 border-t border-[#2E2E2E]">
              {!confirmDelete ? (
                <button
                  type="button"
                  onClick={() => setConfirmDelete(true)}
                  className="text-[12px] font-semibold text-[#FF9B2F] hover:underline inline-flex items-center gap-1.5"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Permanently delete account &amp; all data
                </button>
              ) : (
                <div className="bg-[#FF9B2F]/15 border border-[#FF9B2F]/50 rounded-2xl p-3 flex items-center justify-between gap-2 flex-wrap">
                  <span className="text-[12px] text-[#FF9B2F]">Deletes account, records, settings, and chat history.</span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => setConfirmDelete(false)}
                      className="h-8 px-3 rounded-full bg-[#262626] text-white text-[11px]"
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      onClick={handleDeleteAccount}
                      className="h-8 px-3 rounded-full bg-[#FF9B2F] text-[#050505] font-bold text-[11px]"
                    >
                      Confirm delete
                    </button>
                  </div>
                </div>
              )}
            </div>
          </section>
        </div>
      )}
    </div>
  );
};
