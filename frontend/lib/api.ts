/**
 * NLQuery API client.
 *
 * Every /v1 call carries the browser's `X-Session-ID`. Non-2xx responses
 * are turned into `ApiError`s that carry the backend's human-readable
 * `detail` and, for HTTP 429, the `Retry-After` delay.
 */

import { getSessionId } from './session';

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').replace(/\/+$/, '');

export const QUESTION_MAX_LENGTH = 2000;
export const SQL_OVERRIDE_MAX_LENGTH = 10000;

export class ApiError extends Error {
  readonly status: number;
  /** Seconds to wait before retrying, set for HTTP 429. */
  readonly retryAfter: number | null;

  constructor(message: string, status: number, retryAfter: number | null = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.retryAfter = retryAfter;
  }

  get isRateLimited() {
    return this.status === 429;
  }
}

export function isAbortError(err: unknown): boolean {
  return err instanceof DOMException && err.name === 'AbortError';
}

/** A friendly message for anything thrown by the client. */
export function describeError(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof TypeError) {
    return `Can't reach the NLQuery API at ${API_URL}. Check that the backend is running.`;
  }
  if (err instanceof Error && err.message) return err.message;
  return 'Something went wrong. Try again.';
}

function parseRetryAfter(value: string | null): number | null {
  if (!value) return null;
  const seconds = Number(value);
  if (Number.isFinite(seconds)) return Math.max(0, Math.ceil(seconds));
  const date = Date.parse(value);
  if (!Number.isNaN(date)) return Math.max(0, Math.ceil((date - Date.now()) / 1000));
  return null;
}

function detailFrom(body: unknown): string | null {
  if (!body || typeof body !== 'object') return null;
  const detail = (body as { detail?: unknown }).detail;
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((d) => (d && typeof d === 'object' && 'msg' in d ? String((d as { msg: unknown }).msg) : null))
      .filter((m): m is string => Boolean(m));
    if (messages.length) return messages.join('; ');
  }
  return null;
}

function fallbackMessage(status: number): string {
  if (status === 400) return 'The request was rejected. Check your input and try again.';
  if (status === 401 || status === 403) return 'This action is not allowed.';
  if (status === 404) return 'That item no longer exists.';
  if (status === 413) return 'The request is too large.';
  if (status === 422) return 'Some fields are invalid.';
  if (status === 429) return 'Too many requests.';
  if (status >= 500) return 'The server ran into a problem. Try again in a moment.';
  return `Request failed (HTTP ${status}).`;
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'DELETE';
  body?: unknown;
  signal?: AbortSignal;
  /** Health is not under /v1 and does not need a session. */
  session?: boolean;
}

async function request<T>(path: string, { method = 'GET', body, signal, session = true }: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (session) {
    const id = getSessionId();
    if (id) headers['X-Session-ID'] = id;
  }

  const res = await fetch(`${API_URL}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
    credentials: 'omit',
    cache: 'no-store',
  });

  if (!res.ok) {
    const payload = await res.json().catch(() => null);
    const retryAfter = res.status === 429 ? parseRetryAfter(res.headers.get('Retry-After')) : null;
    const message = detailFrom(payload) ?? fallbackMessage(res.status);
    throw new ApiError(message, res.status, retryAfter);
  }

  if (res.status === 204) return undefined as T;
  const text = await res.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

// ── Queries ──

export interface QueryParams {
  question: string;
  provider?: string | null;
  model?: string | null;
  enable_multi_query?: boolean;
  sql_override?: string | null;
  connection_id?: string | null;
}

/** POST /v1/query — generate (or take an override), guard, execute and score. */
export function postQuery(params: QueryParams, signal?: AbortSignal): Promise<QueryResponse> {
  return request<QueryResponse>('/v1/query', {
    method: 'POST',
    signal,
    body: {
      question: params.question.slice(0, QUESTION_MAX_LENGTH),
      provider: params.provider || undefined,
      model: params.model || undefined,
      enable_multi_query: Boolean(params.enable_multi_query),
      sql_override: params.sql_override || undefined,
      connection_id: params.connection_id || undefined,
    },
  });
}

/** GET /v1/schema — schema of the selected connection (or the default one). */
export function getSchema(connectionId?: string | null, signal?: AbortSignal): Promise<SchemaResponse> {
  const qs = connectionId ? `?connection_id=${encodeURIComponent(connectionId)}` : '';
  return request<SchemaResponse>(`/v1/schema${qs}`, { signal });
}

/** GET /v1/history — this session's recent queries. */
export function getHistory(limit = 25, signal?: AbortSignal): Promise<HistoryResponse> {
  return request<HistoryResponse>(`/v1/history?limit=${encodeURIComponent(String(limit))}`, { signal });
}

/** POST /v1/feedback — mark a result as correct or not. */
export function postFeedback(params: { query_id: string; is_correct: boolean; comment?: string }): Promise<FeedbackResponse> {
  return request<FeedbackResponse>('/v1/feedback', { method: 'POST', body: params });
}

/** GET /health — API, database and provider status. */
export function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return request<HealthResponse>('/health', { signal, session: false });
}

// ── Connections ──

export interface ConnectionCreateParams {
  name: string;
  host: string;
  port: number;
  database: string;
  username: string;
  password: string;
  is_default?: boolean;
}

export function createConnection(params: ConnectionCreateParams): Promise<ConnectionInfo> {
  return request<ConnectionInfo>('/v1/connections', {
    method: 'POST',
    body: { ...params, is_default: Boolean(params.is_default) },
  });
}

export function getConnections(signal?: AbortSignal): Promise<ConnectionListResponse> {
  return request<ConnectionListResponse>('/v1/connections', { signal });
}

export function deleteConnection(id: string): Promise<void> {
  return request<void>(`/v1/connections/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

export function testConnection(id: string): Promise<ConnectionTestResponse> {
  return request<ConnectionTestResponse>(`/v1/connections/${encodeURIComponent(id)}/test`, { method: 'POST' });
}

export function setDefaultConnection(id: string): Promise<void> {
  return request<void>(`/v1/connections/${encodeURIComponent(id)}/set-default`, { method: 'POST' });
}

// ── Response types ──

export type CellValue = string | number | boolean | null | Record<string, unknown> | unknown[];
export type ResultRow = Record<string, CellValue>;

export interface ConfidenceBreakdown {
  syntax_validity: number;
  generation_confidence: number;
  back_translation_alignment: number;
  sanity_check_score: number;
  multi_query_agreement: number;
}

export interface ConfidenceResponse {
  /** 0–100 */
  overall: number;
  /** each 0–1 */
  breakdown: ConfidenceBreakdown;
  flags: string[];
}

export interface GuardrailResponse {
  passed: boolean;
  warnings: string[];
  blocked_reason: string | null;
  rules_applied: string[];
}

export interface ClarificationOption {
  description: string;
  example_sql: string;
}

export interface QueryResponse {
  query_id: string;
  sql: string | null;
  explanation: string | null;
  results: ResultRow[] | null;
  columns: string[];
  row_count: number;
  execution_time_ms: number;
  confidence: ConfidenceResponse | null;
  guardrail: GuardrailResponse;
  guardrail_blocked: boolean;
  clarification_needed: boolean;
  clarification_options: ClarificationOption[];
  provider: string | null;
  model: string | null;
  error: string | null;
}

export interface SchemaColumn {
  name: string;
  type: string;
  nullable: boolean;
  is_primary_key: boolean;
  is_foreign_key: boolean;
  foreign_key_ref: string | null;
  sample_values: string[];
}

export interface SchemaTable {
  name: string;
  columns: SchemaColumn[];
  primary_keys: string[];
  row_count: number;
  foreign_keys: {
    constrained_columns: string[];
    referred_table: string;
    referred_columns: string[];
  }[];
}

export interface SchemaResponse {
  tables: SchemaTable[];
}

export interface HistoryItem {
  query_id: string;
  question: string;
  sql: string | null;
  /** 0–100 */
  confidence: number | null;
  status: string;
  timestamp: string;
  execution_time_ms: number | null;
  row_count: number | null;
}

export interface HistoryResponse {
  items: HistoryItem[];
  total: number;
}

export interface FeedbackResponse {
  success: boolean;
  message: string;
}

export interface ProviderInfo {
  name: string;
  configured: boolean;
  default_model: string;
  free_models: string[];
  description: string;
}

export interface HealthResponse {
  status: string;
  database: boolean;
  providers: ProviderInfo[];
}

export interface ConnectionInfo {
  id: string;
  name: string;
  host: string;
  port: number;
  database: string;
  username: string;
  is_default: boolean;
  status: 'connected' | 'failed' | 'untested';
  last_tested: string | null;
  created_at: string | null;
}

export interface ConnectionListResponse {
  connections: ConnectionInfo[];
  total: number;
}

export interface ConnectionTestResponse {
  success: boolean;
  message: string;
  response_time_ms: number;
  status: string;
}
