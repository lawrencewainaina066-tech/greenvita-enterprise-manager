const DEVELOPMENT_API_BASE = '/api/v1';
const PRODUCTION_API_BASE = 'https://greenvita-enterprise-manager-demo.onrender.com/api/v1';
const TOKEN_KEY = 'greenvita_access_token';
const API_BASE = (
  import.meta.env.VITE_API_URL ||
  (import.meta.env.DEV ? DEVELOPMENT_API_BASE : PRODUCTION_API_BASE)
).trim().replace(/\/$/, '');

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  const token = sessionStorage.getItem(TOKEN_KEY);
  try {
    response = await fetch(`${API_BASE}${path.startsWith('/') ? path : `/${path}`}`, {
      ...init,
      headers: { Accept: 'application/json', ...(init?.body ? { 'Content-Type': 'application/json' } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}), ...init?.headers },
    });
  } catch {
    throw new Error('Cannot reach the GREENVITA API. Check that the GREENVITA application server is running.');
  }

  const raw = await response.text();
  let data: any = null;
  if (raw) {
    try { data = JSON.parse(raw); }
    catch { data = { detail: raw.slice(0, 300) }; }
  }
  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail)
      ? detail.map((item: any) => item.msg || JSON.stringify(item)).join('; ')
      : typeof detail === 'string' ? detail : `API request failed (${response.status}).`;
    throw new Error(message);
  }
  return data as T;
}

export function apiGet<T>(path: string): Promise<T> {
  return request<T>(path, { method: 'GET' });
}

export function apiPost<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  return request<T>(path, { method: 'POST', body: JSON.stringify(body), signal });
}

export async function apiLogin(email: string, password: string): Promise<void> {
  const body = new URLSearchParams({ username: email, password });
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/auth/token`, {
      method: 'POST',
      headers: { Accept: 'application/json', 'Content-Type': 'application/x-www-form-urlencoded' },
      body,
    });
  } catch {
    throw new Error('Cannot reach the GREENVITA API. The application server may be stopped; please check the backend terminal.');
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok || !data.access_token) {
    throw new Error(typeof data.detail === 'string' ? data.detail : `Login failed (HTTP ${response.status}). Check your account details.`);
  }
  sessionStorage.setItem(TOKEN_KEY, data.access_token);
}

export interface SetupStatus {
  account_exists: boolean;
  bootstrap_enabled: boolean;
  setup_required: boolean;
}

export function apiSetupStatus(): Promise<SetupStatus> {
  return request<SetupStatus>('/auth/setup-status', { method: 'GET' });
}

export function apiBootstrapAdmin(email: string, password: string, bootstrapToken: string): Promise<void> {
  return request<void>('/auth/bootstrap', {
    method: 'POST',
    body: new URLSearchParams({ username: email, password }),
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded',
      'X-Bootstrap-Token': bootstrapToken,
    },
  });
}

export function apiLogout(): void {
  sessionStorage.removeItem(TOKEN_KEY);
}

export function hasSession(): boolean {
  return Boolean(sessionStorage.getItem(TOKEN_KEY));
}

export function apiMe<T>(): Promise<T> {
  return request<T>('/auth/me', { method: 'GET' });
}

export function apiPatch<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, { method: 'PATCH', ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
}
