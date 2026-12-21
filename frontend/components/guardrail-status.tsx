'use client';

import { AlertTriangle, ShieldCheck, ShieldX } from 'lucide-react';
import type { GuardrailResponse } from '@/lib/api';
import { GUARDRAIL_RULES, guardrailRule } from '@/lib/guardrails';
import { cn } from '@/lib/utils';

export function GuardrailBadge({ passed, warnings = 0 }: { passed: boolean; warnings?: number }) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium',
        !passed && 'border-block/40 bg-block/10 text-block',
        passed && warnings === 0 && 'border-pass/40 bg-pass/10 text-pass',
        passed && warnings > 0 && 'border-caution/40 bg-caution/10 text-caution',
      )}
    >
      {passed ? <ShieldCheck className="size-3.5" aria-hidden /> : <ShieldX className="size-3.5" aria-hidden />}
      {!passed ? 'Blocked by guardrails' : warnings > 0 ? 'Guardrails passed with warnings' : 'Guardrails passed'}
    </span>
  );
}

export function RuleList({ rules, tone }: { rules: string[]; tone: 'neutral' | 'block' }) {
  if (rules.length === 0) return null;
  return (
    <ul className="space-y-2">
      {rules.map((name) => {
        const info = guardrailRule(name);
        return (
          <li
            key={name}
            className={cn(
              'rounded-lg border px-3 py-2',
              tone === 'block' ? 'border-block/30 bg-block/5' : 'border-border bg-raised/40',
            )}
          >
            <p className={cn('text-sm font-medium', tone === 'block' ? 'text-block' : 'text-foreground')}>
              {info.label}
              <code className="ml-2 font-mono text-2xs font-normal text-muted-foreground">{name}</code>
            </p>
            {info.description && <p className="mt-0.5 text-xs text-muted-foreground">{info.description}</p>}
          </li>
        );
      })}
    </ul>
  );
}

function Warnings({ warnings }: { warnings: string[] }) {
  if (warnings.length === 0) return null;
  return (
    <div className="rounded-lg border border-caution/30 bg-caution/5 p-3">
      <p className="text-sm font-medium text-caution">Warnings</p>
      <ul className="mt-1.5 space-y-1">
        {warnings.map((w, i) => (
          <li key={i} className="flex gap-2 text-xs text-foreground/90">
            <AlertTriangle className="mt-0.5 size-3.5 shrink-0 text-caution" aria-hidden />
            {w}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Full guardrail report for a query that passed. */
export function GuardrailStatus({ guardrail }: { guardrail: GuardrailResponse }) {
  const all = Object.entries(GUARDRAIL_RULES);
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <GuardrailBadge passed={guardrail.passed} warnings={guardrail.warnings.length} />
        <p className="text-xs text-muted-foreground">
          The statement was checked before it ran. Only read-only SQL reaches the database.
        </p>
      </div>

      <Warnings warnings={guardrail.warnings} />

      <section aria-labelledby="gr-applied" className="space-y-2">
        <h3 id="gr-applied" className="text-sm font-medium text-foreground">
          Applied to this query
        </h3>
        {guardrail.rules_applied.length > 0 ? (
          <RuleList rules={guardrail.rules_applied} tone="neutral" />
        ) : (
          <p className="text-xs text-muted-foreground">No rewrites were needed. Every check passed as written.</p>
        )}
      </section>

      <details className="group rounded-lg border border-border">
        <summary className="cursor-pointer list-none px-3 py-2 text-sm text-muted-foreground hover:text-foreground [&::-webkit-details-marker]:hidden">
          <span className="mr-1 inline-block transition-transform group-open:rotate-90">›</span>
          Every check NLQuery runs ({all.length})
        </summary>
        <ul className="grid gap-x-6 gap-y-2 border-t border-border px-3 py-3 sm:grid-cols-2">
          {all.map(([name, info]) => (
            <li key={name}>
              <p className="text-xs font-medium text-foreground">{info.label}</p>
              <p className="text-xs text-muted-foreground">{info.description}</p>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

export { Warnings as GuardrailWarnings };
