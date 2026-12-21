'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { describeError, isAbortError } from '@/lib/api';

interface ResourceState<T> {
  key: string;
  data?: T;
  error?: string;
}

export interface ApiResource<T> {
  data: T | undefined;
  error: string | undefined;
  loading: boolean;
  reload: () => void;
}

/**
 * Fetch a resource identified by `key`. Changing the key aborts the old
 * request and ignores its response, so results from a previous connection
 * can never land on the current one. `reload()` refetches the same key and
 * keeps the previous data visible while it loads.
 */
export function useApiResource<T>(
  key: string | null,
  fetcher: (signal: AbortSignal) => Promise<T>,
  options: { pollMs?: number } = {},
): ApiResource<T> {
  const [nonce, setNonce] = useState(0);
  const [state, setState] = useState<ResourceState<T> | null>(null);
  const fetcherRef = useRef(fetcher);
  const fullKey = key === null ? null : `${key}#${nonce}`;

  useEffect(() => {
    fetcherRef.current = fetcher;
  });

  useEffect(() => {
    if (fullKey === null) return;
    const controller = new AbortController();
    fetcherRef.current(controller.signal).then(
      (data) => setState({ key: fullKey, data }),
      (err: unknown) => {
        if (isAbortError(err)) return;
        setState((prev) => ({
          key: fullKey,
          // Keep showing what we had for the same resource if a refresh fails.
          data: prev && key !== null && prev.key.startsWith(`${key}#`) ? prev.data : undefined,
          error: describeError(err),
        }));
      },
    );
    return () => controller.abort();
  }, [fullKey, key]);

  const { pollMs } = options;
  useEffect(() => {
    if (!pollMs || key === null) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === 'visible') setNonce((n) => n + 1);
    }, pollMs);
    return () => window.clearInterval(id);
  }, [pollMs, key]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);

  const sameResource = state !== null && key !== null && state.key.startsWith(`${key}#`);
  return {
    data: sameResource ? state.data : undefined,
    error: state !== null && state.key === fullKey ? state.error : undefined,
    loading: key !== null && state?.key !== fullKey,
    reload,
  };
}
