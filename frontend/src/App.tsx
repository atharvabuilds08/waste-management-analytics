import React, { useEffect, useState } from 'react';
import {
  LayoutGrid,
  GitCompare,
  Database,
  ShieldCheck,
  Recycle,
  Truck,
  TrendingUp,
  Lightbulb,
  BookOpen,
  Info,
  Settings as SettingsIcon,
  Bot,
  SlidersHorizontal,
  ChevronDown,
  LogOut,
} from 'lucide-react';
import { apiRequest } from './api';
import { DeploymentSummary, FilterState, UserProfile, ViewId, Workspace } from './types';
import { AuthPage } from './views/AuthPage';
import { WorkspaceSetup } from './views/WorkspaceSetup';
import { OverviewView } from './views/OverviewView';
import { CompareView } from './views/CompareView';
import { DataHubView } from './views/DataHubView';
import { DataQualityView } from './views/DataQualityView';
import { SegregationView } from './views/SegregationView';
import { CollectionPlanningView } from './views/CollectionPlanningView';
import { ForecastView } from './views/ForecastView';
import { RecommendationsView } from './views/RecommendationsView';
import { MethodologyView } from './views/MethodologyView';
import { AboutView } from './views/AboutView';
import { SettingsView } from './views/SettingsView';
import { AssistantPanel } from './components/AssistantPanel';
import { DemoBadge } from './components/States';

const NAV_ITEMS: Array<{ id: ViewId; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { id: 'overview', label: 'Overview', icon: LayoutGrid },
  { id: 'compare', label: 'Compare', icon: GitCompare },
  { id: 'data-hub', label: 'Data Hub', icon: Database },
  { id: 'data-quality', label: 'Data Quality', icon: ShieldCheck },
  { id: 'segregation', label: 'Segregation', icon: Recycle },
  { id: 'collection-planning', label: 'Collection Planning', icon: Truck },
  { id: 'forecast', label: 'Forecast', icon: TrendingUp },
  { id: 'recommendations', label: 'Recommendations', icon: Lightbulb },
  { id: 'methodology', label: 'Methodology', icon: BookOpen },
  { id: 'about', label: 'About', icon: Info },
  { id: 'settings', label: 'Settings', icon: SettingsIcon },
];

const DATE_OPTIONS = [
  { value: '7d', label: 'Last 7 days' },
  { value: '30d', label: 'Last 30 days' },
  { value: '90d', label: 'Last 90 days' },
  { value: 'last_month', label: 'Last month' },
  { value: 'all', label: 'All dates' },
];

export function App() {
  const [booting, setBooting] = useState(true);
  const [deployment, setDeployment] = useState<DeploymentSummary | null>(null);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [isDemo, setIsDemo] = useState(false);

  const [view, setView] = useState<ViewId>('overview');
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [extraFiltersOpen, setExtraFiltersOpen] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  const [filters, setFilters] = useState<FilterState>({
    date_range: '30d',
    location_type: 'All',
    category: 'All',
    segregation_status: 'All',
    collected: 'All',
  });

  useEffect(() => {
    apiRequest<{
      authenticated: boolean;
      user?: UserProfile;
      workspace?: Workspace;
      deployment?: DeploymentSummary;
    }>('/api/auth/me')
      .then((res) => {
        if (res.deployment) setDeployment(res.deployment);
        if (res.authenticated && res.user && res.workspace) {
          setUser(res.user);
          setWorkspace(res.workspace);
          setIsDemo(false);
        }
      })
      .catch(() => {
        // remain on auth screen
      })
      .finally(() => setBooting(false));
  }, []);

  const enterDemo = async () => {
    try {
      const res = await apiRequest<{ workspace: Workspace; deployment: DeploymentSummary }>(
        '/api/workspace?demo=true',
        {},
        true
      );
      setIsDemo(true);
      setUser(null);
      setWorkspace(res.workspace);
      setDeployment(res.deployment);
      setView('overview');
    } catch {
      // ignore
    }
  };

  const handleSignedOut = () => {
    setUser(null);
    setWorkspace(null);
    setIsDemo(false);
    setAssistantOpen(false);
    setView('overview');
  };

  if (booting) {
    return (
      <div className="min-h-screen bg-[#050505] flex items-center justify-center text-[#8C8C8C] text-sm">
        Loading Waste Management Analytics...
      </div>
    );
  }

  // First-page sign-in / account creation / recovery / demo entry
  if (!workspace && !isDemo) {
    return (
      <AuthPage
        deployment={deployment}
        onAuthenticated={(u, ws) => {
          setUser(u);
          setWorkspace(ws);
          setIsDemo(false);
          setView('overview');
        }}
        onEnterDemo={enterDemo}
      />
    );
  }

  // Step 2: Workspace setup for newly created accounts
  if (workspace && !isDemo && !workspace.setup_completed) {
    return (
      <WorkspaceSetup
        workspace={workspace}
        onComplete={(updated) => {
          setWorkspace(updated);
          setView('data-hub');
        }}
      />
    );
  }

  const activeNav = NAV_ITEMS.find((n) => n.id === view)!;
  const activeDateLabel = DATE_OPTIONS.find((d) => d.value === filters.date_range)?.label || 'Custom';
  const locTypes = ['All', ...(workspace?.settings.location_types || ['Residential', 'Market', 'Campus', 'Park'])];
  const categories = ['All', ...(workspace?.settings.categories || ['Dry', 'Recyclable', 'Wet'])];

  return (
    <div className="min-h-screen bg-[#050505] text-white flex flex-col lg:flex-row">
      {/* Desktop Left Circular Icon Rail */}
      <nav
        aria-label="Primary navigation"
        className="hidden lg:flex flex-col items-center justify-between w-[88px] shrink-0 py-6 sticky top-0 h-screen"
      >
        <div className="flex flex-col items-center gap-2.5 overflow-y-auto no-scrollbar py-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = view === item.id;
            return (
              <button
                key={item.id}
                type="button"
                title={item.label}
                aria-label={item.label}
                aria-current={active ? 'page' : undefined}
                onClick={() => setView(item.id)}
                className={`w-[50px] h-[50px] rounded-full flex items-center justify-center shrink-0 transition-colors ${
                  active
                    ? 'bg-[#B9F54F] text-[#050505]'
                    : 'bg-[#1D1D1D] text-[#8C8C8C] hover:text-white border border-[#2E2E2E]/60'
                }`}
              >
                <Icon className="w-5 h-5" />
              </button>
            );
          })}
        </div>

        {/* Assistant button pinned at bottom of rail */}
        <button
          type="button"
          title="Open Assistant"
          aria-label="Open Assistant"
          onClick={() => setAssistantOpen((o) => !o)}
          className={`w-[54px] h-[54px] rounded-full flex items-center justify-center shrink-0 mt-3 transition-colors ${
            assistantOpen
              ? 'bg-[#B9F54F] text-[#050505]'
              : 'bg-[#1D1D1D] text-[#B9F54F] border border-[#2E2E2E] hover:border-[#B9F54F]'
          }`}
        >
          <Bot className="w-6 h-6" />
        </button>
      </nav>

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col px-4 sm:px-6 lg:pr-8 lg:pl-2 py-5 pb-24 lg:pb-8 max-w-[1600px] mx-auto w-full">
        {/* Header with condensed wordmark & 3 filter pills + sliders button */}
        <header className="flex flex-col xl:flex-row xl:items-center xl:justify-between gap-3 mb-6">
          <div className="flex items-center gap-3 flex-wrap min-w-0 flex-1">
            <h1 className="font-display font-bold uppercase text-3xl sm:text-[36px] leading-none tracking-[0.04em] text-white whitespace-nowrap">
              {activeNav.label}
            </h1>
            <span className="hidden 2xl:inline-block text-[#2E2E2E] text-2xl font-light">/</span>
            <span className="font-display uppercase text-sm tracking-[0.06em] text-[#8C8C8C] hidden 2xl:inline whitespace-nowrap">
              Waste Management Analytics
            </span>
            {isDemo && <DemoBadge />}
          </div>

          <div className="flex items-center gap-2 shrink-0 overflow-x-auto no-scrollbar pb-1 xl:pb-0 max-w-full">
            {/* Pill 1: Date range */}
            <label className="relative shrink-0 h-11 px-3.5 rounded-full bg-[#1D1D1D] border border-[#2E2E2E] flex items-center gap-1.5 text-[13px] cursor-pointer hover:border-[#8C8C8C]">
              <span className="text-[#8C8C8C]">Date:</span>
              <select
                aria-label="Date range filter"
                value={filters.date_range}
                onChange={(e) => setFilters({ ...filters, date_range: e.target.value, start_date: undefined, end_date: undefined })}
                className="bg-transparent text-white font-semibold appearance-none pr-4 outline-none cursor-pointer"
              >
                {DATE_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value} className="bg-[#1D1D1D]">
                    {o.label}
                  </option>
                ))}
              </select>
              <ChevronDown className="w-3.5 h-3.5 text-[#8C8C8C] pointer-events-none -ml-3" />
            </label>

            {/* Pill 2: Location type */}
            <label className="relative shrink-0 h-11 px-3.5 rounded-full bg-[#1D1D1D] border border-[#2E2E2E] flex items-center gap-1.5 text-[13px] cursor-pointer hover:border-[#8C8C8C]">
              <span className="text-[#8C8C8C]">Location:</span>
              <select
                aria-label="Location filter"
                value={filters.location_type}
                onChange={(e) => setFilters({ ...filters, location_type: e.target.value })}
                className="bg-transparent text-white font-semibold appearance-none pr-4 outline-none cursor-pointer"
              >
                {locTypes.map((lt) => (
                  <option key={lt} value={lt} className="bg-[#1D1D1D]">
                    {lt}
                  </option>
                ))}
              </select>
              <ChevronDown className="w-3.5 h-3.5 text-[#8C8C8C] pointer-events-none -ml-3" />
            </label>

            {/* Pill 3: Workspace name */}
            <button
              type="button"
              onClick={() => (isDemo ? handleSignedOut() : setView('settings'))}
              className="shrink-0 h-11 px-3.5 rounded-full bg-[#1D1D1D] border border-[#2E2E2E] flex items-center gap-1.5 text-[13px] hover:border-[#8C8C8C]"
              title={isDemo ? 'Exit demo sandbox' : 'Open workspace settings'}
            >
              <span className="text-[#8C8C8C]">Workspace:</span>
              <span className="text-white font-semibold max-w-[125px] truncate">{workspace?.name || 'Demo'}</span>
              {isDemo ? <LogOut className="w-3.5 h-3.5 text-[#FF9B2F] ml-1" /> : <ChevronDown className="w-3.5 h-3.5 text-[#8C8C8C]" />}
            </button>

            {/* Round Sliders Button for extra filters */}
            <button
              type="button"
              aria-label="Extra filters"
              onClick={() => setExtraFiltersOpen((v) => !v)}
              className={`w-11 h-11 rounded-full shrink-0 flex items-center justify-center border transition-colors ${
                extraFiltersOpen
                  ? 'bg-[#B9F54F] text-[#050505] border-[#B9F54F]'
                  : 'bg-[#1D1D1D] text-[#8C8C8C] border-[#2E2E2E] hover:text-white'
              }`}
            >
              <SlidersHorizontal className="w-4 h-4" />
            </button>
          </div>
        </header>

        {/* Expandable Extra Filters Drawer */}
        {extraFiltersOpen && (
          <div className="mb-5 bg-[#1D1D1D] border border-[#2E2E2E] rounded-[24px] p-4 flex flex-wrap items-center gap-4 text-[13px]">
            <label className="flex items-center gap-2">
              <span className="text-[#8C8C8C]">Category:</span>
              <select
                value={filters.category}
                onChange={(e) => setFilters({ ...filters, category: e.target.value })}
                className="h-9 px-3 rounded-full bg-[#050505] border border-[#2E2E2E] text-white"
              >
                {categories.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-2">
              <span className="text-[#8C8C8C]">Segregation:</span>
              <select
                value={filters.segregation_status}
                onChange={(e) => setFilters({ ...filters, segregation_status: e.target.value })}
                className="h-9 px-3 rounded-full bg-[#050505] border border-[#2E2E2E] text-white"
              >
                <option value="All">All</option>
                <option value="Segregated">Segregated</option>
                <option value="Not Segregated">Not Segregated</option>
              </select>
            </label>
            <label className="flex items-center gap-2">
              <span className="text-[#8C8C8C]">Collected:</span>
              <select
                value={filters.collected}
                onChange={(e) => setFilters({ ...filters, collected: e.target.value })}
                className="h-9 px-3 rounded-full bg-[#050505] border border-[#2E2E2E] text-white"
              >
                <option value="All">All</option>
                <option value="Yes">Yes</option>
                <option value="No">No</option>
              </select>
            </label>
            <button
              type="button"
              onClick={() =>
                setFilters({ date_range: '30d', location_type: 'All', category: 'All', segregation_status: 'All', collected: 'All' })
              }
              className="ml-auto text-[12px] text-[#B9F54F] hover:underline"
            >
              Reset filters
            </button>
          </div>
        )}

        {/* Active View Content */}
        <main className="flex-1">
          {view === 'overview' && <OverviewView filters={filters} isDemo={isDemo} onNavigate={setView} refreshKey={refreshKey} />}
          {view === 'compare' && <CompareView filters={filters} isDemo={isDemo} onNavigate={setView} refreshKey={refreshKey} />}
          {view === 'data-hub' && workspace && (
            <DataHubView
              filters={filters}
              isDemo={isDemo}
              workspace={workspace}
              onWorkspaceUpdated={setWorkspace}
              onDataChanged={() => setRefreshKey((k) => k + 1)}
              onNavigate={setView}
              refreshKey={refreshKey}
            />
          )}
          {view === 'data-quality' && <DataQualityView filters={filters} isDemo={isDemo} onNavigate={setView} refreshKey={refreshKey} />}
          {view === 'segregation' && <SegregationView filters={filters} isDemo={isDemo} onNavigate={setView} refreshKey={refreshKey} />}
          {view === 'collection-planning' && (
            <CollectionPlanningView filters={filters} isDemo={isDemo} onNavigate={setView} refreshKey={refreshKey} />
          )}
          {view === 'forecast' && <ForecastView filters={filters} isDemo={isDemo} onNavigate={setView} refreshKey={refreshKey} />}
          {view === 'recommendations' && (
            <RecommendationsView filters={filters} isDemo={isDemo} onNavigate={setView} refreshKey={refreshKey} />
          )}
          {view === 'methodology' && <MethodologyView isDemo={isDemo} onNavigate={setView} />}
          {view === 'about' && <AboutView deployment={deployment} />}
          {view === 'settings' && workspace && (
            <SettingsView
              workspace={workspace}
              deployment={deployment}
              isDemo={isDemo}
              onWorkspaceUpdated={setWorkspace}
              onDataChanged={() => setRefreshKey((k) => k + 1)}
              onSignedOut={handleSignedOut}
            />
          )}
        </main>

        {/* Persistent Decision-Support Footer */}
        <footer className="mt-8 pt-4 border-t border-[#2E2E2E]/60 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[12px] text-[#8C8C8C]">
          <span>
            Decision support only — local service standards and human review remain necessary.
            {isDemo && ' · Viewing synthetic demonstration records.'}
          </span>
          <span className="tabular-nums">
            {activeDateLabel} · {filters.location_type} · {deployment?.mode === 'hosted' ? 'Hosted Mode' : 'Local SQLite Mode'}
          </span>
        </footer>
      </div>

      {/* Mobile Bottom Navigation Bar */}
      <nav
        aria-label="Mobile navigation"
        className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-[#1D1D1D]/95 border-t border-[#2E2E2E] px-2 py-2 flex items-center gap-1.5 overflow-x-auto no-scrollbar"
      >
        {NAV_ITEMS.slice(0, 7).map((item) => {
          const Icon = item.icon;
          const active = view === item.id;
          return (
            <button
              key={item.id}
              type="button"
              aria-label={item.label}
              onClick={() => setView(item.id)}
              className={`min-w-[44px] h-11 rounded-full flex items-center justify-center shrink-0 ${
                active ? 'bg-[#B9F54F] text-[#050505]' : 'text-[#8C8C8C]'
              }`}
            >
              <Icon className="w-5 h-5" />
            </button>
          );
        })}
        <button
          type="button"
          aria-label="Settings"
          onClick={() => setView('settings')}
          className={`min-w-[44px] h-11 rounded-full flex items-center justify-center shrink-0 ${
            view === 'settings' ? 'bg-[#B9F54F] text-[#050505]' : 'text-[#8C8C8C]'
          }`}
        >
          <SettingsIcon className="w-5 h-5" />
        </button>
        <button
          type="button"
          aria-label="Assistant"
          onClick={() => setAssistantOpen((o) => !o)}
          className={`ml-auto min-w-[44px] h-11 rounded-full flex items-center justify-center shrink-0 ${
            assistantOpen ? 'bg-[#B9F54F] text-[#050505]' : 'bg-[#262626] text-[#B9F54F]'
          }`}
        >
          <Bot className="w-5 h-5" />
        </button>
      </nav>

      {/* Docked Assistant Panel */}
      <AssistantPanel
        open={assistantOpen}
        onClose={() => setAssistantOpen(false)}
        filters={filters}
        isDemo={isDemo}
        onNavigate={(v) => {
          setView(v);
        }}
      />
    </div>
  );
}

export default App;
