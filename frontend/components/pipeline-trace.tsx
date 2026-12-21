'use client';

import { motion } from 'framer-motion';
import { AlertTriangle, Check, Gauge, Loader2, Minus, Play, ShieldCheck, ShieldX, Sparkles, X } from 'lucide-react';
import type { RunState } from '@/hooks/use-nlquery';
import { confidenceTone, formatCount, formatMs, modelLabel } from '@/lib/format';
import { GUARDRAIL_RULES } from '@/lib/guardrails';
import { cn } from '@/lib/utils';

type StageStatus = 'idle' | 'active' | 'done' | 'warn' | 'blocked' | 'failed' | 'skipped';

interface Stage {
  key: 'generate' | 'guard' | 'execute' | 'score';
  label: string;
  status: StageStatus;
  detail: string;
}

const RULE_COUNT = Object.keys(GUARDRAIL_RULES).length;

function stagesFor(state: RunState): Stage[] {
  const idle: Stage[] = [
    { key: 'generate', label: 'Generate', status: 'idle', detail: 'Plain English to SQL' },
    { key: 'guard', label: 'Guardrails', status: 'idle', detail: `${RULE_COUNT} read-only checks` },
    { key: 'execute', label: 'Execute', status: 'idle', detail: 'Only if every check passes' },
    { key: 'score', label: 'Score', status: 'idle', detail: 'Five-signal confidence' },
  ];
  if (state.status === 'idle') return idle;

  const own = state.request.kind !== 'question';
  const ownLabel = state.request.kind === 'clarification' ? 'Chosen interpretation' : 'Your edited SQL';

  if (state.status === 'running') {
    return [
      { ...idle[0], status: own ? 'done' : 'active', detail: own ? ownLabel : 'Writing SQL' },
      { ...idle[1], status: own ? 'active' : 'idle', detail: own ? 'Checking' : 'Waiting' },
      { ...idle[2], detail: 'Waiting' },
      { ...idle[3], detail: 'Waiting' },
    ];
  }

  if (state.status === 'failed') {
    return [
      { ...idle[0], status: 'failed', detail: state.httpStatus === 429 ? 'Rate limited' : 'Request failed' },
      { ...idle[1], status: 'skipped', detail: 'Not reached' },
      { ...idle[2], status: 'skipped', detail: 'Nothing ran' },
      { ...idle[3], status: 'skipped', detail: 'Not scored' },
    ];
  }

  const r = state.response;
  const clarify = r.clarification_needed && r.clarification_options.length > 0;
  const blocked = r.guardrail_blocked;
  const warnings = r.guardrail.warnings.length;

  const generate: Stage = own
    ? { ...idle[0], status: 'done', detail: ownLabel }
    : clarify
      ? { ...idle[0], status: 'warn', detail: 'Question is ambiguous' }
      : !r.sql
        ? { ...idle[0], status: 'failed', detail: 'No SQL produced' }
        : { ...idle[0], status: 'done', detail: r.model ? modelLabel(r.model) : 'SQL generated' };

  const guard: Stage = clarify
    ? { ...idle[1], status: 'skipped', detail: 'Waiting for your choice' }
    : blocked
      ? { ...idle[1], status: 'blocked', detail: 'Blocked' }
      : !r.sql
        ? { ...idle[1], status: 'skipped', detail: 'Not reached' }
        : warnings > 0
          ? { ...idle[1], status: 'warn', detail: `Passed, ${formatCount(warnings, 'warning')}` }
          : { ...idle[1], status: 'done', detail: 'All checks passed' };

  const execute: Stage =
    clarify || blocked || !r.sql
      ? { ...idle[2], status: 'skipped', detail: 'Nothing ran' }
      : r.error
        ? { ...idle[2], status: 'failed', detail: 'Execution failed' }
        : { ...idle[2], status: 'done', detail: `${formatCount(r.row_count, 'row')}, ${formatMs(r.execution_time_ms)}` };

  let score: Stage = { ...idle[3], status: 'skipped', detail: 'Not scored' };
  if (r.confidence && !blocked && !clarify) {
    const tone = confidenceTone(r.confidence.overall);
    score = {
      ...idle[3],
      status: tone === 'pass' ? 'done' : tone === 'caution' ? 'warn' : 'failed',
      detail: `${Math.round(r.confidence.overall)}% confidence`,
    };
  }

  return [generate, guard, execute, score];
}

const STAGE_ICON = { generate: Sparkles, guard: ShieldCheck, execute: Play, score: Gauge } as const;

function StatusGlyph({ stage }: { stage: Stage }) {
  const base = STAGE_ICON[stage.key];
  const Icon =
    stage.status === 'active'
      ? Loader2
      : stage.status === 'done'
        ? Check
        : stage.status === 'warn'
          ? AlertTriangle
          : stage.status === 'blocked'
            ? ShieldX
            : stage.status === 'failed'
              ? X
              : stage.status === 'skipped'
                ? Minus
                : base;
  return (
    <motion.span
      key={stage.status}
      initial={{ scale: 0.6, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      transition={{ type: 'spring', stiffness: 420, damping: 26 }}
      className={cn(
        'flex size-8 shrink-0 items-center justify-center rounded-full border',
        stage.status === 'idle' && 'border-border bg-raised text-muted-foreground',
        stage.status === 'active' && 'border-primary/60 bg-primary/10 text-primary',
        stage.status === 'done' && 'border-pass/50 bg-pass/10 text-pass',
        stage.status === 'warn' && 'border-caution/50 bg-caution/10 text-caution',
        (stage.status === 'blocked' || stage.status === 'failed') && 'border-block/60 bg-block/10 text-block',
        stage.status === 'skipped' && 'border-dashed border-border text-muted-foreground/70',
      )}
    >
      <Icon className={cn('size-4', stage.status === 'active' && 'animate-spin')} aria-hidden />
    </motion.span>
  );
}

const STATUS_WORD: Record<StageStatus, string> = {
  idle: '',
  active: 'in progress',
  done: 'done',
  warn: 'needs attention',
  blocked: 'blocked',
  failed: 'failed',
  skipped: 'skipped',
};

export function PipelineTrace({ state }: { state: RunState }) {
  const stages = stagesFor(state);
  return (
    <div className="relative">
      <ol aria-label="Query pipeline" className="grid grid-cols-2 gap-x-3 gap-y-3 sm:grid-cols-4">
        {stages.map((s, i) => (
          <li key={s.key} className="relative flex min-w-0 items-center gap-2.5">
            <StatusGlyph stage={s} />
            <div className="min-w-0">
              <p className="text-xs font-medium text-foreground">
                {s.label}
                {STATUS_WORD[s.status] && <span className="sr-only">, {STATUS_WORD[s.status]}</span>}
              </p>
              <p
                className={cn(
                  'truncate text-2xs',
                  s.status === 'blocked' || s.status === 'failed' ? 'text-block' : 'text-muted-foreground',
                  s.status === 'warn' && 'text-caution',
                )}
                title={s.detail}
              >
                {s.detail}
              </p>
            </div>
            {i < stages.length - 1 && (
              <span
                aria-hidden
                className={cn(
                  'ml-auto hidden h-px min-w-4 flex-1 sm:block',
                  s.status === 'done' || s.status === 'warn' ? 'bg-pass/40' : 'bg-border',
                  s.status === 'blocked' && 'bg-block/50',
                )}
              />
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}
