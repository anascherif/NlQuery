/**
 * NLQuery API Client
 *
 * All API calls to the FastAPI backend. Uses fetch directly
 * for simplicity. React Query wrappers are in the hooks.
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

/** POST /v1/query — Execute a natural language query */
export async function postQuery(params: {
  question: string;
  provider?: string | null;
  model?: string | null;
  enable_multi_query?: boolean;
  sql_override?: string | null;
  sessionId?: string;
}): Promise<QueryResponse> {
  const res = await fetch(`${API_URL}/v1/query`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(params.sessionId ? { 'X-Session-ID': params.sessionId } : {}),
    },
    body: JSON.stringify({
      question: params.question,
      provider: params.provider || undefined,
      model: params.model || undefined,
      enable_multi_query: params.enable_multi_query || false,
      sql_override: params.sql_override || undefined,
    }),
  });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

/** GET /v1/schema — Fetch database schema */
export async function getSchema(): Promise<SchemaResponse> {
  const res = await fetch(`${API_URL}/v1/schema`);
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

/** GET /v1/history — Fetch query history */
export async function getHistory(params?: {
  limit?: number;
  sessionId?: string;
}): Promise<HistoryResponse> {
  const url = new URL(`${API_URL}/v1/history`);
  if (params?.limit) url.searchParams.set('limit', String(params.limit));
  const res = await fetch(url.toString(), {
    headers: params?.sessionId ? { 'X-Session-ID': params.sessionId } : {},
  });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

/** POST /v1/feedback — Submit feedback */
export async function postFeedback(params: {
  query_id: string;
  is_correct: boolean;
  comment?: string;
}): Promise<FeedbackResponse> {
  const res = await fetch(`${API_URL}/v1/feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

/** GET /health — Check API health */
export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_URL}/health`);
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

// ── API Response Types ──

export interface ConfidenceBreakdown {
  syntax_validity: number;
  generation_confidence: number;
  back_translation_alignment: number;
  sanity_check_score: number;
  multi_query_agreement: number;
}

export interface ConfidenceResponse {
  overall: number;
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
  results: Record<string, any>[] | null;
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

export interface HealthResponse {
  status: string;
  database: boolean;
  providers: {
    name: string;
    configured: boolean;
    default_model: string;
    free_models: string[];
    description: string;
  }[];
}
