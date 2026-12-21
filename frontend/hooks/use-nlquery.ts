'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, describeError, isAbortError, postQuery, type QueryResponse } from '@/lib/api';

export type RunKind = 'question' | 'edited-sql' | 'clarification';

export interface RunRequest {
  kind: RunKind;
  question: string;
  sqlOverride?: string;
  connectionId: string | null;
  provider: string | null;
  model: string | null;
  multiQuery: boolean;
}

export type RunState =
  | { status: 'idle' }
  | { status: 'running'; request: RunRequest }
  | { status: 'done'; request: RunRequest; response: QueryResponse }
  | { status: 'failed'; request: RunRequest; message: string; httpStatus: number | null };

/**
 * Owns the lifecycle of a query run. A new run aborts the one in flight,
 * and responses from superseded runs are ignored, so a slow first request
 * can never overwrite a newer answer.
 */
export function useNlQuery(onSettled?: () => void) {
  const [state, setState] = useState<RunState>({ status: 'idle' });
  const [retryAt, setRetryAt] = useState<number | null>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const runIdRef = useRef(0);
  const onSettledRef = useRef(onSettled);

  useEffect(() => {
    onSettledRef.current = onSettled;
  });

  useEffect(() => () => controllerRef.current?.abort(), []);

  const run = useCallback((request: RunRequest) => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    const runId = ++runIdRef.current;

    setState({ status: 'running', request });

    postQuery(
      {
        question: request.question,
        sql_override: request.sqlOverride ?? null,
        connection_id: request.connectionId,
        provider: request.provider,
        model: request.model,
        enable_multi_query: request.multiQuery,
      },
      controller.signal,
    ).then(
      (response) => {
        if (runId !== runIdRef.current) return;
        setState({ status: 'done', request, response });
        setRetryAt(null);
        onSettledRef.current?.();
      },
      (err: unknown) => {
        if (isAbortError(err) || runId !== runIdRef.current) return;
        const status = err instanceof ApiError ? err.status : null;
        if (err instanceof ApiError && err.isRateLimited) {
          setRetryAt(Date.now() + (err.retryAfter ?? 10) * 1000);
        }
        setState({ status: 'failed', request, message: describeError(err), httpStatus: status });
        onSettledRef.current?.();
      },
    );
  }, []);

  const cancel = useCallback(() => {
    runIdRef.current += 1;
    controllerRef.current?.abort();
    controllerRef.current = null;
    setState({ status: 'idle' });
  }, []);

  const reset = cancel;

  return { state, run, cancel, reset, retryAt };
}
