'use client';

import { ShieldX } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { GuardrailWarnings, RuleList } from '@/components/guardrail-status';
import { SqlPanel } from '@/components/sql-panel';
import type { QueryResponse } from '@/lib/api';

interface Props {
  response: QueryResponse;
  onRephrase: () => void;
  onRunEdited: (sql: string) => void;
  runDisabled?: boolean;
}

export function BlockedNotice({ response, onRephrase, onRunEdited, runDisabled }: Props) {
  const g = response.guardrail;
  return (
    <section className="panel overflow-hidden border-block/40" aria-labelledby="blocked-title">
      <div className="border-b border-block/25 bg-block/[0.07] px-5 py-4">
        <div className="flex gap-3">
          <ShieldX className="mt-0.5 size-5 shrink-0 text-block" aria-hidden />
          <div className="min-w-0">
            <h2 id="blocked-title" className="text-base font-semibold text-foreground">
              Blocked before it ran
            </h2>
            <p className="mt-1 text-sm text-foreground/90">
              {g.blocked_reason || 'The generated SQL failed a safety check.'}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">Nothing was executed against your database.</p>
          </div>
        </div>
      </div>

      <div className="space-y-5 px-5 py-4">
        {g.rules_applied.length > 0 && (
          <div className="space-y-2">
            <h3 className="text-sm font-medium text-foreground">Rules that fired</h3>
            <RuleList rules={g.rules_applied} tone="block" />
          </div>
        )}
        <GuardrailWarnings warnings={g.warnings} />
        {response.sql && (
          <div className="space-y-2">
            <h3 className="text-sm font-medium text-foreground">Blocked SQL</h3>
            <SqlPanel key={response.query_id} sql={response.sql} onRun={onRunEdited} runDisabled={runDisabled} />
          </div>
        )}
        <div className="flex justify-end">
          <Button variant="outline" size="sm" onClick={onRephrase}>
            Rephrase question
          </Button>
        </div>
      </div>
    </section>
  );
}
