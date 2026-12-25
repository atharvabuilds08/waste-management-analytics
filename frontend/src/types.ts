export type ViewId =
  | 'overview'
  | 'compare'
  | 'data-hub'
  | 'data-quality'
  | 'segregation'
  | 'collection-planning'
  | 'forecast'
  | 'recommendations'
  | 'methodology'
  | 'about'
  | 'settings';

export interface DeploymentSummary {
  mode: 'local' | 'hosted';
  label: string;
  storage: string;
  auth: string;
  email_reset: string;
  ai_layer: string;
  google_sign_in?: boolean;
  durability_note: string;
}

export interface UserProfile {
  id: string;
  name: string;
  email: string;
  created_at: string;
}

export interface WorkspaceSettings {
  location_types: string[];
  categories: string[];
  unit_factors: Record<string, number>;
  segregation_values: string[];
  recyclable_within_dry: boolean;
  thresholds: {
    min_segregation_rate_pct: number;
    min_completeness_pct: number;
    min_collected_rate_pct: number;
    suspect_daily_location_kg: number;
    high_daily_avg_kg: number;
    forecast_min_days: number;
    forecast_holdout_days: number;
    forecast_horizon_days: number;
  };
  segregation_definitions: Record<string, string>;
  account_policy: {
    account_model: string;
    allow_open_signup: boolean;
    retention_policy: string;
    retention_note: string;
  };
}

export interface DatasetMetadata {
  source: string;
  collection_period: string;
  locations: string;
  category_definitions: string;
  units: string;
  data_owner: string;
  is_synthetic: boolean;
}

export interface Workspace {
  id: string;
  owner_id?: string;
  name: string;
  setup_completed: boolean;
  settings: WorkspaceSettings;
  dataset_metadata: DatasetMetadata;
  created_at?: string;
  updated_at?: string;
}

export interface FilterState {
  date_range: string;
  start_date?: string;
  end_date?: string;
  location_type: string;
  category: string;
  segregation_status: string;
  collected: string;
}

export interface DeltaIndicator {
  pct: number | null;
  direction: 'up' | 'down' | 'flat';
  favorable: boolean;
}

export interface ScopeMeta {
  date_range: string;
  date_label: string;
  start_date: string | null;
  end_date: string | null;
  location_type: string;
  category: string;
  segregation_status: string;
  collected: string;
  total_records: number;
  valid_records: number;
  invalid_records: number;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at?: string;
  metadata?: {
    scope_line?: string | null;
    actions?: Array<{ label: string; view: ViewId }>;
    caveats?: string[];
    intent?: string;
    data_source?: string;
    engine?: string;
  };
}
