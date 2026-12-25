import { FilterState } from './types';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function buildFilterParams(filters: FilterState, isDemo: boolean): string {
  const sp = new URLSearchParams();
  if (isDemo) sp.set('demo', 'true');
  if (filters.date_range) sp.set('date_range', filters.date_range);
  if (filters.start_date) sp.set('start_date', filters.start_date);
  if (filters.end_date) sp.set('end_date', filters.end_date);
  if (filters.location_type && filters.location_type !== 'All') sp.set('location_type', filters.location_type);
  if (filters.category && filters.category !== 'All') sp.set('category', filters.category);
  if (filters.segregation_status && filters.segregation_status !== 'All') {
    sp.set('segregation_status', filters.segregation_status);
  }
  if (filters.collected && filters.collected !== 'All') sp.set('collected', filters.collected);
  return sp.toString();
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  isDemo = false
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (isDemo) headers.set('X-Demo-Mode', 'true');
  if (!(options.body instanceof FormData) && options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(path, {
    ...options,
    headers,
    credentials: 'include',
  });

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      msg = data.detail || data.message || msg;
    } catch {
      // keep default message
    }
    throw new ApiError(res.status, msg);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export function exportRowsToCsv(filename: string, rows: Record<string, any>[]): void {
  if (!rows.length) return;
  const cols = Object.keys(rows[0]);
  const esc = (v: any) => {
    const s = v === null || v === undefined ? '' : String(v);
    if (s.includes(',') || s.includes('"') || s.includes('\n')) {
      return `"${s.replace(/"/g, '""')}"`;
    }
    return s;
  };
  const lines = [cols.join(','), ...rows.map((r) => cols.map((c) => esc(r[c])).join(','))];
  const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
