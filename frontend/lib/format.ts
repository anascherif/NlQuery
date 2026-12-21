export function formatMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || !Number.isFinite(ms)) return '—';
  if (ms < 1) return '<1 ms';
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(ms < 10000 ? 2 : 1)} s`;
}

export function formatCount(n: number, singular: string, plural = `${singular}s`): string {
  return `${n.toLocaleString()} ${n === 1 ? singular : plural}`;
}

export function relativeTime(iso: string, now = Date.now()): string {
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return '';
  const diff = Math.max(0, now - t);
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return 'just now';
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} h ago`;
  return new Date(t).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

/** Turn a model id like `meta-llama/llama-3.3-70b-instruct:free` into a short label. */
export function modelLabel(id: string): string {
  const base = id.split('/').pop() ?? id;
  return base.replace(/:free$/, '');
}

export function providerLabel(name: string): string {
  const known: Record<string, string> = { openrouter: 'OpenRouter', nvidia: 'NVIDIA NIM', deepseek: 'DeepSeek' };
  return known[name] ?? name.charAt(0).toUpperCase() + name.slice(1);
}

export type ConfidenceTone = 'pass' | 'caution' | 'block';

/** Display bands for the 0–100 confidence score. */
export function confidenceTone(score: number): ConfidenceTone {
  if (score >= 75) return 'pass';
  if (score >= 50) return 'caution';
  return 'block';
}
