/**
 * Frontend-specific types used by UI components.
 * API types are defined in lib/api.ts.
 */

export interface ConfidenceScore {
  overall: number;
  sqlSyntax: number;
  semanticMatch: number;
  resultSanity: number;
  multiQuery: number;
}

export interface QueryResult {
  columns: string[];
  rows: Record<string, any>[];
  executionTime: number;
}

export interface QueryHistory {
  id: string;
  naturalLanguage: string;
  sql: string;
  timestamp: Date;
  status: 'success' | 'blocked' | 'error';
  confidence?: number;
}

export interface SchemaTable {
  name: string;
  columns: SchemaColumn[];
  rowCount?: number;
}

export interface SchemaColumn {
  name: string;
  type: string;
  isPrimary?: boolean;
  isForeign?: boolean;
  isPrimaryKey?: boolean;
  isForeignKey?: boolean;
  foreignKeyRef?: string;
  sampleValues?: string[];
}

export interface DatabaseSchema {
  tables: SchemaTable[];
}

export type AppState = 'initial' | 'loading' | 'success' | 'blocked' | 'clarification' | 'error' | 'empty';

export interface GuardrailStatus {
  passed: boolean;
  status?: 'passed' | 'blocked';
  reason?: string;
  issues?: string[];
  warnings?: string[];
  blockedOperations?: string[];
  blockedReason?: string;
}

export interface ClarificationOption {
  description: string;
  exampleSql: string;
}
