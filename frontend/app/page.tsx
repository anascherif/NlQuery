'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { MotionConfig } from 'framer-motion';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet';
import { ConnectionManager } from '@/components/connection-manager';
import { PipelineTrace } from '@/components/pipeline-trace';
import { QueryComposer } from '@/components/query-composer';
import { ResultView } from '@/components/result-view';
import { SidePanel, type SidePanelTab } from '@/components/side-panel';
import { TopBar } from '@/components/top-bar';
import { useApiResource } from '@/hooks/use-api-resource';
import { useCountdown } from '@/hooks/use-countdown';
import { useModelSelection } from '@/hooks/use-model-selection';
import { useNlQuery, type RunKind, type RunState } from '@/hooks/use-nlquery';
import {
  getConnections,
  getHealth,
  getHistory,
  getSchema,
  type ClarificationOption,
  type HistoryItem,
} from '@/lib/api';
import { GUARDRAIL_RULES } from '@/lib/guardrails';

const IDLE: RunState = { status: 'idle' };

function announce(state: RunState): string {
  if (state.status === 'running') return 'Running query.';
  if (state.status === 'failed') return `Query failed. ${state.message}`;
  if (state.status !== 'done') return '';
  const r = state.response;
  if (r.clarification_needed && r.clarification_options.length > 0) return 'The question is ambiguous. Choose an interpretation.';
  if (r.guardrail_blocked) return 'Query blocked by guardrails. Nothing was executed.';
  if (r.error) return `Query failed. ${r.error}`;
  return `Query returned ${r.row_count} rows.`;
}
const DESKTOP_QUERY = '(min-width: 1024px)';

export default function Home() {
  // ── Server state ──
  const health = useApiResource('health', getHealth, { pollMs: 60_000 });
  const connectionsRes = useApiResource('connections', getConnections);
  const history = useApiResource('history', (signal) => getHistory(25, signal));
  const connections = connectionsRes.data?.connections ?? [];

  // `undefined` means "not chosen yet": fall back to the connection marked
  // as default, or the server database.
  const [chosenConnection, setChosenConnection] = useState<string | null | undefined>(undefined);
  const connectionId =
    chosenConnection === undefined
      ? (connections.find((c) => c.is_default)?.id ?? null)
      : chosenConnection && connections.some((c) => c.id === chosenConnection)
        ? chosenConnection
        : null;
  const activeConnection = connections.find((c) => c.id === connectionId);

  const schema = useApiResource(`schema:${connectionId ?? 'server'}`, (signal) => getSchema(connectionId, signal));

  const { selection: model, setSelection: setModel } = useModelSelection(health.data?.providers);

  // ── Query state ──
  const query = useNlQuery(history.reload);
  const retryIn = useCountdown(query.retryAt);
  const [question, setQuestion] = useState('');
  const [multiQuery, setMultiQuery] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // A result belongs to the connection it ran on; never show it under another one.
  const state: RunState =
    query.state.status !== 'idle' && query.state.request.connectionId !== connectionId ? IDLE : query.state;
  const running = state.status === 'running';

  // ── Layout state ──
  const [panelTab, setPanelTab] = useState<SidePanelTab>('schema');
  const [panelHidden, setPanelHidden] = useState(false);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [connectionsOpen, setConnectionsOpen] = useState(false);

  const { run } = query;
  const startRun = useCallback(
    (kind: RunKind, q: string, sqlOverride?: string) => {
      const text = q.trim() || 'Run edited SQL';
      run({
        kind,
        question: text,
        sqlOverride,
        connectionId,
        provider: model?.provider ?? null,
        model: model?.model ?? null,
        multiQuery: kind === 'question' ? multiQuery : false,
      });
    },
    [run, connectionId, model, multiQuery],
  );

  const lastQuestion = state.status === 'idle' ? question : state.request.question;

  const submit = () => startRun('question', question);
  const runEdited = (sql: string) => startRun('edited-sql', lastQuestion, sql);
  const chooseClarification = (opt: ClarificationOption) => startRun('clarification', lastQuestion, opt.example_sql);
  const retry = () => {
    if (state.status === 'idle') return;
    const { kind, question: q, sqlOverride } = state.request;
    startRun(kind, q, sqlOverride);
  };
  const focusComposer = () => {
    const el = textareaRef.current;
    if (!el) return;
    el.focus();
    el.setSelectionRange(el.value.length, el.value.length);
    el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  };
  const pickExample = (q: string) => {
    setQuestion(q);
    startRun('question', q);
  };
  const selectHistory = (item: HistoryItem) => {
    setQuestion(item.question);
    setSheetOpen(false);
    startRun('question', item.question);
  };
  const changeConnection = (id: string | null) => {
    setChosenConnection(id);
    query.reset();
  };
  const togglePanel = () => {
    if (window.matchMedia(DESKTOP_QUERY).matches) setPanelHidden((h) => !h);
    else setSheetOpen(true);
  };

  // "/" focuses the question box from anywhere that is not a text field.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== '/' || e.metaKey || e.ctrlKey || e.altKey) return;
      const t = e.target as HTMLElement | null;
      if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return;
      e.preventDefault();
      textareaRef.current?.focus();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const sourceLabel = activeConnection ? activeConnection.name : 'the server database';
  const panel = (
    <SidePanel
      tab={panelTab}
      onTabChange={setPanelTab}
      schema={{
        tables: schema.data?.tables,
        loading: schema.loading,
        error: schema.error,
        onReload: schema.reload,
        sourceLabel,
      }}
      history={{
        items: history.data?.items,
        loading: history.loading,
        error: history.error,
        onReload: history.reload,
        onSelect: selectHistory,
        disabled: running || retryIn > 0,
      }}
    />
  );

  return (
    <MotionConfig reducedMotion="user">
      <a
        href="#composer"
        className="sr-only z-50 rounded-md bg-primary px-3 py-2 text-primary-foreground focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        Skip to the question box
      </a>
      <div className="flex min-h-dvh flex-col">
        <TopBar
          health={health}
          connections={connections}
          connectionId={connectionId}
          onConnectionChange={changeConnection}
          onManageConnections={() => setConnectionsOpen(true)}
          model={model}
          onModelChange={setModel}
          onTogglePanel={togglePanel}
          panelOpen={!panelHidden}
          busy={running}
        />

        <div
          className={`mx-auto grid w-full max-w-[96rem] flex-1 gap-6 px-4 py-5 sm:px-6 ${
            panelHidden ? '' : 'lg:grid-cols-[minmax(0,1fr)_21rem]'
          }`}
        >
          <main className="min-w-0 space-y-4">
            {state.status === 'idle' && (
              <div className="max-w-3xl pt-1">
                <h1 className="text-[1.75rem] leading-tight font-semibold tracking-[-0.02em] text-foreground sm:text-3xl">
                  Ask your database a question.
                </h1>
                <p className="mt-2 max-w-[62ch] text-[15px] leading-relaxed text-muted-foreground">
                  NLQuery writes the MySQL, checks it against {Object.keys(GUARDRAIL_RULES).length} read-only
                  guardrails, runs it, and scores how far to trust the answer.
                  {activeConnection ? ` Connected to ${activeConnection.name}.` : ''}
                </p>
              </div>
            )}

            <div id="composer" className="scroll-mt-24">
              <QueryComposer
                value={question}
                onChange={setQuestion}
                onSubmit={submit}
                onCancel={query.cancel}
                running={running}
                retryIn={retryIn}
                multiQuery={multiQuery}
                onMultiQueryChange={setMultiQuery}
                textareaRef={textareaRef}
              />
            </div>

            <div className="panel px-4 py-3">
              <PipelineTrace state={state} />
            </div>

            <p className="sr-only" role="status" aria-live="polite">
              {announce(state)}
            </p>
            <div>
              <ResultView
                state={state}
                retryIn={retryIn}
                onRunEdited={runEdited}
                onChooseClarification={chooseClarification}
                onRephrase={focusComposer}
                onRetry={retry}
                onPickExample={pickExample}
              />
            </div>
          </main>

          {!panelHidden && (
            <aside
              aria-label="Schema and history"
              className="panel sticky top-[4.5rem] hidden h-[calc(100dvh-6rem)] min-h-[28rem] flex-col overflow-hidden lg:flex"
            >
              {panel}
            </aside>
          )}
        </div>
      </div>

      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetContent side="right" className="w-[min(92vw,24rem)] gap-0 border-border bg-card p-0 sm:max-w-sm">
          <SheetHeader className="sr-only">
            <SheetTitle>Schema and history</SheetTitle>
            <SheetDescription>Browse tables and re-run recent questions.</SheetDescription>
          </SheetHeader>
          <div className="flex h-full min-h-0 flex-col pt-8">{panel}</div>
        </SheetContent>
      </Sheet>

      <ConnectionManager
        open={connectionsOpen}
        onOpenChange={setConnectionsOpen}
        connections={connections}
        loading={connectionsRes.loading}
        error={connectionsRes.error}
        onChanged={connectionsRes.reload}
      />
    </MotionConfig>
  );
}
