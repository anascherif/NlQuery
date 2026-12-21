'use client';

import { useId, useState } from 'react';
import { Pencil, Play, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { CopyButton } from '@/components/copy-button';
import { SqlCode } from '@/components/sql-code';
import { SQL_OVERRIDE_MAX_LENGTH } from '@/lib/api';
import { cn } from '@/lib/utils';

interface Props {
  sql: string;
  /** Re-run edited SQL. Omit to make the panel read-only. */
  onRun?: (sql: string) => void;
  runDisabled?: boolean;
  startEditing?: boolean;
}

/**
 * Shows SQL with copy and an "edit and re-run" mode. Edited SQL is sent as
 * `sql_override`, which the backend still runs through every guardrail.
 */
export function SqlPanel({ sql, onRun, runDisabled, startEditing = false }: Props) {
  const [editing, setEditing] = useState(startEditing && Boolean(onRun));
  const [draft, setDraft] = useState(sql);
  const id = useId();
  const tooLong = draft.length > SQL_OVERRIDE_MAX_LENGTH;
  const canRun = Boolean(onRun) && !runDisabled && draft.trim().length > 0 && !tooLong;

  const run = () => {
    if (canRun && onRun) onRun(draft.trim());
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        {editing ? (
          <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
            <ShieldCheck className="size-3.5 text-pass" aria-hidden />
            Edited SQL goes through the same guardrails before it runs.
          </p>
        ) : (
          <span className="text-xs text-muted-foreground">MySQL</span>
        )}
        <span className="ml-auto flex items-center gap-1">
          {!editing && <CopyButton text={sql} label="Copy SQL" />}
          {onRun && !editing && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setDraft(sql);
                setEditing(true);
              }}
            >
              <Pencil aria-hidden /> Edit and re-run
            </Button>
          )}
        </span>
      </div>

      {editing ? (
        <div className="space-y-2">
          <label htmlFor={`${id}-sql`} className="sr-only">
            Edit SQL
          </label>
          <textarea
            id={`${id}-sql`}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
                e.preventDefault();
                run();
              }
              if (e.key === 'Escape') setEditing(false);
            }}
            spellCheck={false}
            autoFocus
            aria-invalid={tooLong}
            className="field-sizing-content block max-h-[50vh] min-h-32 w-full resize-y rounded-lg border border-input bg-[#0a0f1b] px-4 py-3 font-mono text-[13px] leading-6 text-foreground focus-visible:border-ring"
          />
          <div className="flex flex-wrap items-center gap-2">
            <span className={cn('tabular text-2xs', tooLong ? 'text-block' : 'text-muted-foreground')}>
              {draft.length.toLocaleString()} / {SQL_OVERRIDE_MAX_LENGTH.toLocaleString()} characters
            </span>
            <span className="ml-auto flex gap-2">
              <Button variant="ghost" size="sm" onClick={() => setEditing(false)}>
                Cancel
              </Button>
              <Button size="sm" onClick={run} disabled={!canRun}>
                <Play className="fill-current" aria-hidden /> Run edited SQL
              </Button>
            </span>
          </div>
        </div>
      ) : (
        <SqlCode sql={sql} />
      )}
    </div>
  );
}
