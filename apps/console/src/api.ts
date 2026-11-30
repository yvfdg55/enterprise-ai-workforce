export type DataMode = 'demo' | 'live';
export type IntegrationState = 'ready' | 'degraded' | 'unavailable' | 'not_configured';

export interface SourceMetadata {
  name: string;
  id?: string;
  version?: string;
  checkedAt?: string;
}

export interface IntegrationStatus {
  status: IntegrationState;
  reason?: string;
  lastCheckedAt?: string;
}

export interface ApiEnvelope<T> {
  mode: DataMode;
  source: SourceMetadata;
  integrations: Record<string, IntegrationStatus>;
  data: T;
}

export interface HealthData {
  status: 'ok' | 'degraded';
}

export interface DashboardData {
  metrics?: Array<{
    key: string;
    label?: string;
    value: string | number;
    unit?: string;
    change?: string;
    direction?: 'up' | 'down' | 'flat';
  }>;
  summary?: string;
  activity?: Array<Record<string, unknown>>;
  notices?: Array<Record<string, unknown>>;
  [key: string]: unknown;
}

export interface EntityRecord extends Record<string, unknown> {
  id?: string | number;
  name?: string;
  title?: string;
  status?: string;
}

export type EntityCollection = EntityRecord[] | { items?: EntityRecord[]; total?: number };

export interface ApiResult<T> {
  value: ApiEnvelope<T> | null;
  error: 'offline' | 'invalid_response' | 'request_failed' | null;
}

const endpoints = {
  health: '/api/v1/health',
  dashboard: '/api/v1/dashboard',
  companies: '/api/v1/companies',
  agents: '/api/v1/agents',
  tasks: '/api/v1/tasks',
  approvals: '/api/v1/approvals',
  audit: '/api/v1/audit',
} as const;

export const endpointCatalog = Object.entries(endpoints).map(([key, path]) => ({
  key,
  path,
  method: 'GET' as const,
  scope: key === 'health' ? 'public' : 'tenant-scoped',
  destructive: false,
}));

let accessTokenProvider: (() => Promise<string | null>) | null = null;

export function setAccessTokenProvider(provider: (() => Promise<string | null>) | null) {
  accessTokenProvider = provider;
}

async function apiFetch(url: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  if (typeof window !== 'undefined' && accessTokenProvider) {
    const target = new URL(url, window.location.origin);
    if (target.origin === window.location.origin) {
      const token = await accessTokenProvider();
      if (token) headers.set('Authorization', `Bearer ${token}`);
    }
  }
  return fetch(url, { ...init, headers, credentials: 'same-origin' });
}

export async function probeApiEndpoint(path: string): Promise<{ status: number; body: string }> {
  try {
    const response = await apiFetch(path, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      credentials: 'same-origin',
      cache: 'no-store',
    });
    return { status: response.status, body: await response.text() };
  } catch (error) {
    return { status: 0, body: error instanceof Error ? error.message : 'Network request failed' };
  }
}

async function get<T>(url: string): Promise<ApiResult<T>> {
  try {
    const response = await apiFetch(url, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      credentials: 'same-origin',
      cache: 'no-store',
    });
    if (!response.ok) {
      return { value: null, error: response.status >= 500 ? 'offline' : 'request_failed' };
    }
    const payload: unknown = await response.json();
    if (!isEnvelope<T>(payload)) return { value: null, error: 'invalid_response' };
    return { value: payload, error: null };
  } catch (error) {
    return {
      value: null,
      error: error instanceof TypeError ? 'offline' : 'request_failed',
    };
  }
}

function isEnvelope<T>(value: unknown): value is ApiEnvelope<T> {
  if (!value || typeof value !== 'object') return false;
  const candidate = value as Partial<ApiEnvelope<T>>;
  return (
    (candidate.mode === 'demo' || candidate.mode === 'live') &&
    !!candidate.source && typeof candidate.source.name === 'string' &&
    !!candidate.integrations && typeof candidate.integrations === 'object' &&
    'data' in candidate
  );
}

export async function loadConsoleApi() {
  const [health, dashboard, companies, agents, tasks, approvals, audit] = await Promise.all([
    get<HealthData>(endpoints.health),
    get<DashboardData>(endpoints.dashboard),
    get<EntityCollection>(endpoints.companies),
    get<EntityCollection>(endpoints.agents),
    get<EntityCollection>(endpoints.tasks),
    get<EntityCollection>(endpoints.approvals),
    get<EntityCollection>(endpoints.audit),
  ]);
  return { health, dashboard, companies, agents, tasks, approvals, audit };
}

export async function submitDemoApprovalDecision(
  id: string | number,
  decision: 'approve' | 'reject',
): Promise<boolean> {
  try {
    const response = await apiFetch(`${endpoints.approvals}/${encodeURIComponent(String(id))}/decision`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision, simulation: true }),
    });
    return response.ok;
  } catch {
    return false;
  }
}

export async function createLiveAgent(payload: { name: string; role: string; title?: string }): Promise<boolean> {
  try {
    const response = await apiFetch(endpoints.agents, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        'Idempotency-Key': `console-agent-create-${crypto.randomUUID()}`,
        'X-Correlation-ID': `console-${crypto.randomUUID()}`,
      },
      body: JSON.stringify({ ...payload, confirmation: true }),
    });
    return response.ok;
  } catch {
    return false;
  }
}

export async function pauseLiveAgent(id: string | number): Promise<boolean> {
  try {
    const response = await apiFetch(`${endpoints.agents}/${encodeURIComponent(String(id))}/pause`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        'Idempotency-Key': `console-agent-pause-${String(id)}-${crypto.randomUUID()}`,
        'X-Correlation-ID': `console-${crypto.randomUUID()}`,
      },
      body: JSON.stringify({ confirmation: true }),
    });
    return response.ok;
  } catch {
    return false;
  }
}

export function collectionItems(value: EntityCollection | undefined): EntityRecord[] {
  if (Array.isArray(value)) return value;
  return value?.items ?? [];
}
