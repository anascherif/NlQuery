'use client';

import { useMemo, useState } from 'react';
import type { ProviderInfo } from '@/lib/api';

export interface ModelChoice {
  provider: string;
  model: string;
}

function isValid(choice: ModelChoice | null, providers: ProviderInfo[]): choice is ModelChoice {
  if (!choice) return false;
  const p = providers.find((x) => x.name === choice.provider);
  return Boolean(p && p.configured && p.free_models.includes(choice.model));
}

function fallback(providers: ProviderInfo[]): ModelChoice | null {
  const p = providers.find((x) => x.configured && x.free_models.length > 0);
  if (!p) return null;
  return { provider: p.name, model: p.free_models.includes(p.default_model) ? p.default_model : p.free_models[0] };
}

/**
 * Provider and model come from GET /health. The backend rejects models
 * outside a provider's `free_models` and providers without an API key, so
 * the selection is always validated against that list. Before health has
 * loaded (or if it fails) the selection is null and the backend default
 * is used.
 */
export function useModelSelection(providers: ProviderInfo[] | undefined) {
  const [choice, setChoice] = useState<ModelChoice | null>(null);

  const selection = useMemo<ModelChoice | null>(() => {
    if (!providers) return null;
    return isValid(choice, providers) ? choice : fallback(providers);
  }, [choice, providers]);

  return { selection, setSelection: setChoice };
}
