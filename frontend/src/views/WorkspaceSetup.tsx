import React, { useState } from 'react';
import { Check, ArrowRight, Settings2 } from 'lucide-react';
import { apiRequest } from '../api';
import { Workspace } from '../types';

interface WorkspaceSetupProps {
  workspace: Workspace;
  onComplete: (updated: Workspace) => void;
}

export const WorkspaceSetup: React.FC<WorkspaceSetupProps> = ({ workspace, onComplete }) => {
  const [name, setName] = useState(workspace.name);
  const [locationTypes, setLocationTypes] = useState(workspace.settings.location_types.join(', '));
  const [categories, setCategories] = useState(workspace.settings.categories.join(', '));
  const [recyclableWithinDry, setRecyclableWithinDry] = useState(workspace.settings.recyclable_within_dry);
  const [unitFactors, setUnitFactors] = useState<Record<string, number>>(workspace.settings.unit_factors);
  const [segDef, setSegDef] = useState(workspace.settings.segregation_definitions.Segregated || '');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFinish = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const parsedLocs = locationTypes.split(',').map((s) => s.trim()).filter(Boolean);
      const parsedCats = categories.split(',').map((s) => s.trim()).filter(Boolean);
      const res = await apiRequest<{ workspace: Workspace }>('/api/workspace', {
        method: 'PUT',
        body: JSON.stringify({
          name: name.trim() || workspace.name,
          setup_completed: true,
          settings: {
            ...workspace.settings,
            location_types: parsedLocs.length ? parsedLocs : workspace.settings.location_types,
            categories: parsedCats.length ? parsedCats : workspace.settings.categories,
            recyclable_within_dry: recyclableWithinDry,
            unit_factors: unitFactors,
            segregation_definitions: {
              ...workspace.settings.segregation_definitions,
              Segregated: segDef,
            },
          },
        }),
      });
      onComplete(res.workspace);
    } catch (err: any) {
      setError(err.message || 'Could not save workspace setup.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#050505] text-white flex items-center justify-center p-4 sm:p-8">
      <div className="max-w-3xl w-full bg-[#1D1D1D] border border-[#2E2E2E] rounded-[32px] p-7 sm:p-10">
        <div className="flex items-center gap-3 mb-4">
          <div className="w-11 h-11 rounded-full bg-[#B9F54F] text-[#050505] flex items-center justify-center">
            <Settings2 className="w-5 h-5" />
          </div>
          <div>
            <div className="text-[11px] uppercase tracking-wider text-[#B9F54F] font-semibold">Step 2 of 6 · Workspace Setup</div>
            <h1 className="font-display font-bold uppercase text-3xl tracking-[0.03em]">Confirm your definitions</h1>
          </div>
        </div>
        <p className="text-sm text-[#8C8C8C] mb-7">
          All defaults below are editable placeholders. Confirm them now before adding records so validation, conversions, and segregation rates stay consistent. You can adjust them anytime in Settings.
        </p>

        {error && (
          <div className="mb-5 rounded-2xl bg-[#FF9B2F]/15 border border-[#FF9B2F]/50 p-3.5 text-sm text-[#FF9B2F]">
            {error}
          </div>
        )}

        <form onSubmit={handleFinish} className="space-y-5">
          <div>
            <label className="block text-[12px] text-[#8C8C8C] mb-1.5">Organization or workspace name</label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full h-12 px-4 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[12px] text-[#8C8C8C] mb-1.5">Location types (comma-separated)</label>
              <input
                value={locationTypes}
                onChange={(e) => setLocationTypes(e.target.value)}
                className="w-full h-12 px-4 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              />
            </div>
            <div>
              <label className="block text-[12px] text-[#8C8C8C] mb-1.5">Waste categories (comma-separated)</label>
              <input
                value={categories}
                onChange={(e) => setCategories(e.target.value)}
                className="w-full h-12 px-4 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
              />
            </div>
          </div>

          {/* Unit conversion factors */}
          <div>
            <div className="text-[12px] text-[#8C8C8C] mb-2">Unit conversion factors to kilograms (kg)</div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {Object.entries(unitFactors).map(([unit, factor]) => (
                <div key={unit} className="bg-[#050505] border border-[#2E2E2E] rounded-2xl p-3">
                  <div className="text-[11px] uppercase font-bold text-[#B9F54F] mb-1">{unit}</div>
                  <input
                    type="number"
                    step="any"
                    min="0.000001"
                    value={factor}
                    onChange={(e) => setUnitFactors({ ...unitFactors, [unit]: Number(e.target.value) })}
                    className="w-full bg-transparent text-white text-sm tabular-nums outline-none"
                  />
                </div>
              ))}
            </div>
          </div>

          {/* Dry / Recyclable rule */}
          <label className="flex items-start gap-3.5 bg-[#050505] border border-[#2E2E2E] rounded-2xl p-4 cursor-pointer">
            <input
              type="checkbox"
              checked={recyclableWithinDry}
              onChange={(e) => setRecyclableWithinDry(e.target.checked)}
              className="mt-1 w-5 h-5 accent-[#B9F54F]"
            />
            <div>
              <div className="text-sm font-semibold text-white">Count Recyclable within Dry (prevent double counting)</div>
              <div className="text-[12px] text-[#8C8C8C] mt-0.5">
                When enabled, Recyclable rows roll up under Dry in comparable Dry-vs-Wet totals so no kilogram is counted twice.
              </div>
            </div>
          </label>

          <div>
            <label className="block text-[12px] text-[#8C8C8C] mb-1.5">Segregation definition (placeholder — confirm with data owner)</label>
            <textarea
              rows={2}
              value={segDef}
              onChange={(e) => setSegDef(e.target.value)}
              className="w-full p-4 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={saving}
            className="w-full h-12 rounded-full bg-[#B9F54F] text-[#050505] font-display font-bold uppercase tracking-[0.06em] text-[15px] inline-flex items-center justify-center gap-2 hover:opacity-90 disabled:opacity-50"
          >
            <Check className="w-4 h-4" />
            {saving ? 'Saving workspace...' : 'Save definitions & open dashboard'}
            <ArrowRight className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
};
