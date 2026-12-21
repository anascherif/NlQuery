'use client';

import { AlertTriangle, Gauge, RotateCcw, ShieldCheck, WifiOff } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { BlockedNotice } from '@/components/blocked-notice';
import { ClarificationPanel } from '@/components/clarification-panel';
import { ConfidenceScore } from '@/components/confidence-score';
import { FeedbackButtons } from '@/components/feedback-buttons';
import { GuardrailBadge, GuardrailStatus } from '@/components/guardrail-status';
import { QueryExplanation } from '@/components/query-explanation';
import { ResultsTable } from '@/components/results-table';
import { SqlPanel } from '@/components/sql-panel';
import { Welcome } from '@/components/welcome';
import type { RunState } from '@/hooks/use-nlquery';
import type { ClarificationOption, QueryResponse } from '@/lib/api';
import { confidenceTone, formatCount, modelLabel, providerLabel } from '@/lib/format';
import { cn } from '@/lib/utils';

interface Props {
  state: RunState;
  retryIn: number;
  onRunEdited: (sql: string) => void;
  onChooseClarification: (option: ClarificationOption) => void;
  onRephrase: () => void;
  onRetry: () => void;
  onPickExample: (question: string) => void;
}

function truncationNote(r: QueryResponse): string | null {
  const rules = r.guardrail.rules_applied;
  if (rules.includes('row_cap')) return `Capped at ${formatCount(r.row_count, 'row')} by the row-cap guardrail.`;
  if (rules.includes('auto_limit')) return 'A LIMIT was added automatically, so more rows may exist.';
  return null;
}

function LoadingView() {
  return (
    <div className="panel space-y-4 p-5" role="status" aria-label="Running query">
      <div className="flex gap-2">
        {[64, 40, 72, 76, 72].map((w, i) => (
          <Skeleton key={i} className="h-7 rounded-md bg-raised" style={{ width: w + 24 }} />
        ))}
      </div>
      <div className="space-y-2">
        {Array.from({ length: 7 }).map((_, i) => (
          <Skeleton key={i} className="h-8 rounded bg-raised/70" style={{ opacity: 1 - i * 0.11 }} />
        ))}
      </div>
      <span className="sr-only">Generating SQL, checking guardrails and running the query.</span>
    </div>
  );
}

function FailureView({
  title,
  message,
  icon: Icon,
  children,
}: {
  title: string;
  message: string;
  icon: typeof AlertTriangle;
  children?: React.ReactNode;
}) {
  return (
    <section className="panel overflow-hidden" role="alert" aria-labelledby="failure-title">
      <div className="flex gap-3 px-5 py-4">
        <Icon className="mt-0.5 size-5 shrink-0 text-block" aria-hidden />
        <div className="min-w-0 flex-1">
          <h2 id="failure-title" className="text-base font-semibold text-foreground">
            {title}
          </h2>
          <p className="mt-1 text-sm break-words text-foreground/85">{message}</p>
        </div>
      </div>
      {children && <div className="space-y-4 border-t border-border px-5 py-4">{children}</div>}
    </section>
  );
}

function SuccessView({
  response,
  multiQuery,
  generated,
  onRunEdited,
  runDisabled,
}: {
  response: QueryResponse;
  multiQuery: boolean;
  /** False when the SQL came from the user rather than the model. */
  generated: boolean;
  onRunEdited: (sql: string) => void;
  runDisabled: boolean;
}) {
  const r = response;
  const rows = r.results ?? [];
  const warnings = r.guardrail.warnings.length;
  const overall = r.confidence?.overall;
  const tone = overall !== undefined ? confidenceTone(overall) : null;

  return (
    <section className="panel overflow-hidden" aria-label="Query result">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-border px-4 py-3">
        <GuardrailBadge passed warnings={warnings} />
        {overall !== undefined && tone && (
          <span
            className={cn(
              'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium',
              tone === 'pass' && 'border-pass/40 bg-pass/10 text-pass',
              tone === 'caution' && 'border-caution/40 bg-caution/10 text-caution',
              tone === 'block' && 'border-block/40 bg-block/10 text-block',
            )}
          >
            <Gauge className="size-3.5" aria-hidden /> {Math.round(overall)}% confidence
          </span>
        )}
        {!generated && <span className="text-2xs text-muted-foreground">Your SQL, not generated</span>}
        {generated && r.model && (
          <span className="text-2xs text-muted-foreground">
            {modelLabel(r.model)}
            {r.provider ? ` on ${providerLabel(r.provider)}` : ''}
          </span>
        )}
        <span className="ml-auto">
          <FeedbackButtons queryId={r.query_id} />
        </span>
      </div>

      <Tabs defaultValue="results" className="gap-0">
        <div className="overflow-x-auto border-b border-border px-2">
          <TabsList className="h-11 gap-1 bg-transparent p-0">
            {[
              { v: 'results', label: 'Results', count: r.row_count },
              { v: 'sql', label: 'SQL' },
              { v: 'explanation', label: 'Explanation' },
              { v: 'confidence', label: 'Confidence' },
              { v: 'guardrails', label: 'Guardrails', count: warnings || undefined },
            ].map((t) => (
              <TabsTrigger
                key={t.v}
                value={t.v}
                className="relative h-11 flex-none rounded-none border-0 px-3 text-sm text-muted-foreground shadow-none after:absolute after:inset-x-2 after:bottom-0 after:h-0.5 after:rounded-full hover:text-foreground data-[state=active]:bg-transparent data-[state=active]:text-foreground data-[state=active]:shadow-none data-[state=active]:after:bg-primary dark:data-[state=active]:border-0 dark:data-[state=active]:bg-transparent"
              >
                {t.label}
                {t.count !== undefined && (
                  <span
                    className={cn(
                      'tabular rounded bg-raised px-1.5 text-2xs',
                      t.v === 'guardrails' ? 'text-caution' : 'text-muted-foreground',
                    )}
                  >
                    {t.count.toLocaleString()}
                  </span>
                )}
              </TabsTrigger>
            ))}
          </TabsList>
        </div>

        <TabsContent value="results" className="p-4">
          {rows.length === 0 ? (
            <div className="py-10 text-center">
              <p className="font-medium text-foreground">The query ran and returned no rows.</p>
              <p className="mt-1 text-sm text-muted-foreground">
                Try a broader question, or check the SQL tab to see which filters were applied.
              </p>
            </div>
          ) : (
            <ResultsTable
              columns={r.columns.length ? r.columns : Object.keys(rows[0] ?? {})}
              rows={rows}
              rowCount={r.row_count}
              executionMs={r.execution_time_ms}
              truncationNote={truncationNote(r)}
            />
          )}
        </TabsContent>
        <TabsContent value="sql" className="p-4">
          {r.sql ? (
            <SqlPanel key={r.query_id} sql={r.sql} onRun={onRunEdited} runDisabled={runDisabled} />
          ) : (
            <p className="text-sm text-muted-foreground">No SQL was returned.</p>
          )}
        </TabsContent>
        <TabsContent value="explanation" className="p-4">
          <QueryExplanation explanation={r.explanation} />
        </TabsContent>
        <TabsContent value="confidence" className="p-4">
          {r.confidence ? (
            <ConfidenceScore confidence={r.confidence} multiQuery={multiQuery} />
          ) : (
            <p className="text-sm text-muted-foreground">
              This query was not scored. Hand-edited SQL runs without a confidence score.
            </p>
          )}
        </TabsContent>
        <TabsContent value="guardrails" className="p-4">
          <GuardrailStatus guardrail={r.guardrail} />
        </TabsContent>
      </Tabs>
    </section>
  );
}

export function ResultView({ state, retryIn, onRunEdited, onChooseClarification, onRephrase, onRetry, onPickExample }: Props) {
  if (state.status === 'idle') return <Welcome onPick={onPickExample} />;
  if (state.status === 'running') return <LoadingView />;

  const runDisabled = retryIn > 0;

  if (state.status === 'failed') {
    const offline = state.httpStatus === null;
    const limited = state.httpStatus === 429;
    return (
      <FailureView
        title={limited ? 'Slow down a little' : offline ? 'Could not reach the API' : 'The request failed'}
        message={state.message}
        icon={offline ? WifiOff : AlertTriangle}
      >
        <div className="flex flex-wrap items-center gap-3">
          {limited && retryIn > 0 && (
            <p className="tabular text-sm text-muted-foreground" aria-live="polite">
              You can run another query in {retryIn}s.
            </p>
          )}
          <Button size="sm" variant="outline" onClick={onRetry} disabled={runDisabled} className="ml-auto">
            <RotateCcw aria-hidden /> Try again
          </Button>
        </div>
      </FailureView>
    );
  }

  const r = state.response;

  if (r.clarification_needed && r.clarification_options.length > 0) {
    return (
      <ClarificationPanel
        key={r.query_id}
        question={state.request.question}
        options={r.clarification_options}
        onChoose={onChooseClarification}
        onRephrase={onRephrase}
        disabled={runDisabled}
      />
    );
  }

  if (r.guardrail_blocked) {
    return <BlockedNotice response={r} onRephrase={onRephrase} onRunEdited={onRunEdited} runDisabled={runDisabled} />;
  }

  if (r.error) {
    return (
      <FailureView title="The query could not be completed" message={r.error} icon={AlertTriangle}>
        {r.sql ? (
          <>
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <ShieldCheck className="size-3.5 text-pass" aria-hidden />
              {r.guardrail.passed
                ? 'The SQL passed the guardrails but failed when it ran. You can fix it and run it again.'
                : 'You can edit the SQL and run it again.'}
            </p>
            <SqlPanel key={r.query_id} sql={r.sql} onRun={onRunEdited} runDisabled={runDisabled} />
          </>
        ) : (
          <div className="flex justify-end">
            <Button size="sm" variant="outline" onClick={onRephrase}>
              Rephrase question
            </Button>
          </div>
        )}
      </FailureView>
    );
  }

  return (
    <SuccessView
      key={r.query_id}
      response={r}
      multiQuery={state.request.multiQuery}
      generated={state.request.kind === 'question'}
      onRunEdited={onRunEdited}
      runDisabled={runDisabled}
    />
  );
}
