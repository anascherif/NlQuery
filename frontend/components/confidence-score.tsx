'use client';

import { motion } from 'framer-motion';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';
import type { ConfidenceBreakdown, ConfidenceResponse } from '@/lib/api';
import { confidenceTone, type ConfidenceTone } from '@/lib/format';
import { cn } from '@/lib/utils';

/** Signals and weights match the backend's scorer (sql/validator.py). */
const SIGNALS: { key: keyof ConfidenceBreakdown; label: string; weight: number; help: string }[] = [
  {
    key: 'back_translation_alignment',
    label: 'Matches your question',
    weight: 25,
    help: 'The SQL, explained back in English, says what you asked.',
  },
  { key: 'syntax_validity', label: 'Valid SQL', weight: 20, help: 'The statement parses cleanly for MySQL.' },
  { key: 'generation_confidence', label: 'Model certainty', weight: 20, help: 'How sure the model was of its answer.' },
  { key: 'sanity_check_score', label: 'Plausible results', weight: 20, help: 'Row counts and values pass sanity checks.' },
  {
    key: 'multi_query_agreement',
    label: 'Cross-check agreement',
    weight: 15,
    help: 'A second, independently generated query returned the same answer.',
  },
];

const TONE_TEXT: Record<ConfidenceTone, string> = {
  pass: 'text-pass',
  caution: 'text-caution',
  block: 'text-block',
};
const TONE_BG: Record<ConfidenceTone, string> = {
  pass: 'bg-pass',
  caution: 'bg-caution',
  block: 'bg-block',
};
const TONE_STROKE: Record<ConfidenceTone, string> = {
  pass: 'var(--pass)',
  caution: 'var(--caution)',
  block: 'var(--block)',
};
const TONE_SUMMARY: Record<ConfidenceTone, string> = {
  pass: 'High confidence. The answer is likely correct.',
  caution: 'Medium confidence. Review the SQL before relying on it.',
  block: 'Low confidence. Check the SQL carefully; the answer may be wrong.',
};

export function ConfidenceGauge({ value, size = 128 }: { value: number; size?: number }) {
  const tone = confidenceTone(value);
  const stroke = 10;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const arc = 0.75; // 270 degree dial
  const pct = Math.max(0, Math.min(100, value)) / 100;
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg viewBox={`0 0 ${size} ${size}`} className="size-full -rotate-[225deg]" aria-hidden>
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="var(--border)"
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${c * arc} ${c}`}
        />
        <motion.circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={TONE_STROKE[tone]}
          strokeWidth={stroke}
          strokeLinecap="round"
          initial={{ strokeDasharray: `0 ${c}` }}
          animate={{ strokeDasharray: `${c * arc * pct} ${c}` }}
          transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className={cn('tabular text-3xl font-semibold tracking-tight', TONE_TEXT[tone])}>{Math.round(value)}</span>
        <span className="text-2xs text-muted-foreground">out of 100</span>
      </div>
    </div>
  );
}

export function ConfidenceScore({ confidence, multiQuery }: { confidence: ConfidenceResponse; multiQuery: boolean }) {
  const tone = confidenceTone(confidence.overall);
  return (
    <div className="grid gap-6 md:grid-cols-[auto_minmax(0,1fr)]">
      <div className="flex flex-row items-center gap-4 md:flex-col md:items-start">
        <ConfidenceGauge value={confidence.overall} />
        <p className={cn('max-w-[14rem] text-sm', TONE_TEXT[tone])}>{TONE_SUMMARY[tone]}</p>
      </div>

      <div className="min-w-0 space-y-4">
        <ul className="space-y-3.5">
          {SIGNALS.map((s) => {
            const raw = confidence.breakdown[s.key] ?? 0;
            const pct = Math.round(Math.max(0, Math.min(1, raw)) * 100);
            const t = confidenceTone(pct);
            const neutral = s.key === 'multi_query_agreement' && !multiQuery;
            return (
              <li key={s.key}>
                <div className="flex items-baseline justify-between gap-3">
                  <p className="text-sm text-foreground">
                    {s.label}
                    <span className="ml-2 text-2xs text-muted-foreground">weight {s.weight}%</span>
                  </p>
                  <span className={cn('tabular text-sm font-medium', neutral ? 'text-muted-foreground' : TONE_TEXT[t])}>
                    {pct}%
                  </span>
                </div>
                <div
                  className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-border/70"
                  role="meter"
                  aria-label={s.label}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={pct}
                >
                  <motion.div
                    className={cn('h-full rounded-full', neutral ? 'bg-muted-foreground/50' : TONE_BG[t])}
                    initial={{ width: 0 }}
                    animate={{ width: `${pct}%` }}
                    transition={{ duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
                  />
                </div>
                <p className="mt-1 text-xs text-muted-foreground">
                  {neutral ? 'Cross-check was off for this query, so this signal counts as neutral.' : s.help}
                </p>
              </li>
            );
          })}
        </ul>

        {confidence.flags.length > 0 ? (
          <div className="rounded-lg border border-caution/30 bg-caution/5 p-3">
            <p className="text-sm font-medium text-caution">Flags raised</p>
            <ul className="mt-1.5 space-y-1">
              {confidence.flags.map((f) => (
                <li key={f} className="flex gap-2 text-xs text-foreground/90">
                  <AlertTriangle className="mt-0.5 size-3.5 shrink-0 text-caution" aria-hidden />
                  {f}
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            <CheckCircle2 className="size-3.5 text-pass" aria-hidden /> No flags raised by the scorer.
          </p>
        )}
      </div>
    </div>
  );
}
