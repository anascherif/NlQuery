'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import { QueryInputV2 } from '@/components/query-input-v2';
import { SqlDisplayV2 } from '@/components/sql-display-v2';
import { ConfidenceScoreDisplayV2 } from '@/components/confidence-score-v2';
import { ResultsTableV2 } from '@/components/results-table-v2';
import { SchemaExplorerV2 } from '@/components/schema-explorer-v2';
import { QueryHistoryPanelV2 } from '@/components/query-history-v2';
import { GuardrailStatusV2 } from '@/components/guardrail-status-v2';
import { QueryExplanationV2 } from '@/components/query-explanation-v2';
import { CyberBackground } from '@/components/cyber-background';
import { ScrollProgress } from '@/components/scroll-progress';
import { ScrollReveal } from '@/components/scroll-reveal';
import { LandingHero } from '@/components/landing-hero';
import { AppState, QueryHistory, ConfidenceScore, QueryResult, GuardrailStatus, SchemaTable } from '@/lib/types';
import {
  postQuery, getSchema, getHistory, postFeedback, getConnections,
  QueryResponse, SchemaResponse, HistoryResponse, ConnectionInfo,
} from '@/lib/api';
import { ConnectionManager, ConnectionSelector } from '@/components/connection-manager';
import { Loader2, Zap, Shield, ThumbsUp, ThumbsDown, AlertTriangle, HelpCircle, Database } from 'lucide-react';

/** Generate a stable session ID per browser tab */
function getSessionId(): string {
  if (typeof window === 'undefined') return 'server';
  let id = sessionStorage.getItem('nlquery-session-id');
  if (!id) {
    id = crypto.randomUUID();
    sessionStorage.setItem('nlquery-session-id', id);
  }
  return id;
}

export default function Home() {
  const [state, setState] = useState<AppState>('initial');
  const [history, setHistory] = useState<QueryHistory[]>([]);
  const [schema, setSchema] = useState<SchemaTable[]>([]);
  const [mounted, setMounted] = useState(false);

  // Current query response data
  const [queryId, setQueryId] = useState<string | null>(null);
  const [sql, setSql] = useState<string>('');
  const [explanation, setExplanation] = useState<string>('');
  const [results, setResults] = useState<QueryResult | null>(null);
  const [confidence, setConfidence] = useState<ConfidenceScore | null>(null);
  const [guardrail, setGuardrail] = useState<GuardrailStatus | null>(null);
  const [errorMsg, setErrorMsg] = useState<string>('');
  const [clarificationOptions, setClarificationOptions] = useState<{ description: string; example_sql: string }[]>([]);
  const [currentQuestion, setCurrentQuestion] = useState('');

  // Connection state
  const [showConnections, setShowConnections] = useState(false);
  const [connections, setConnections] = useState<ConnectionInfo[]>([]);
  const [selectedConnectionId, setSelectedConnectionId] = useState<string | null>(null);

  // Provider/model state
  const [provider, setProvider] = useState<string>('openrouter');
  const [model, setModel] = useState<string>('deepseek/deepseek-chat-v3-0324:free');

  const sessionId = useRef<string>('');

  useEffect(() => {
    setMounted(true);
    sessionId.current = getSessionId();

    // Load schema on mount
    getSchema()
      .then((data: SchemaResponse) => {
        const tables: SchemaTable[] = data.tables.map((t) => ({
          name: t.name,
          columns: t.columns.map((c) => ({
            name: c.name,
            type: c.type,
            isPrimary: c.is_primary_key,
            isForeign: c.is_foreign_key,
            isPrimaryKey: c.is_primary_key,
            isForeignKey: c.is_foreign_key,
            foreignKeyRef: c.foreign_key_ref || undefined,
            sampleValues: c.sample_values,
          })),
          rowCount: t.row_count,
        }));
        setSchema(tables);
      })
      .catch((err) => console.error('Failed to load schema:', err));

    // Load history on mount
    refreshHistory();

    // Load connections on mount
    refreshConnections();
  }, []);

  const refreshConnections = useCallback(async () => {
    try {
      const data = await getConnections({ sessionId: sessionId.current });
      setConnections(data.connections);
    } catch (err) {
      console.error('Failed to load connections:', err);
    }
  }, []);

  const refreshHistory = useCallback(() => {
    getHistory({ limit: 20, sessionId: sessionId.current })
      .then((data: HistoryResponse) => {
        const items: QueryHistory[] = data.items.map((item) => ({
          id: item.query_id,
          naturalLanguage: item.question,
          sql: item.sql || '',
          timestamp: new Date(item.timestamp),
          status: item.status as 'success' | 'blocked' | 'error',
          confidence: item.confidence ?? undefined,
        }));
        setHistory(items);
      })
      .catch((err) => console.error('Failed to load history:', err));
  }, []);

  const handleQuery = useCallback(async (question: string) => {
    setState('loading');
    setCurrentQuestion(question);
    setErrorMsg('');
    setClarificationOptions([]);

    try {
      const response: QueryResponse = await postQuery({
        question,
        provider,
        model,
        sessionId: sessionId.current,
        connection_id: selectedConnectionId || undefined,
      });

      setQueryId(response.query_id);

      // Handle clarification
      if (response.clarification_needed && response.clarification_options.length > 0) {
        setClarificationOptions(response.clarification_options);
        setState('clarification');
        refreshHistory();
        return;
      }

      // Handle guardrail block
      if (response.guardrail_blocked) {
        setSql(response.sql || '');
        setGuardrail({
          passed: false,
          status: 'blocked',
          blockedReason: response.guardrail.blocked_reason || 'Query was blocked by safety guardrails',
          warnings: response.guardrail.warnings,
          blockedOperations: response.guardrail.rules_applied,
        });
        setState('blocked');
        refreshHistory();
        return;
      }

      // Handle error
      if (response.error) {
        setErrorMsg(response.error);
        setState('error');
        refreshHistory();
        return;
      }

      // Success
      setSql(response.sql || '');
      setExplanation(response.explanation || '');
      setResults({
        columns: response.columns,
        rows: response.results || [],
        executionTime: response.execution_time_ms,
      });

      if (response.confidence) {
        setConfidence({
          overall: response.confidence.overall,
          sqlSyntax: Math.round(response.confidence.breakdown.syntax_validity * 100),
          semanticMatch: Math.round(response.confidence.breakdown.back_translation_alignment * 100),
          resultSanity: Math.round(response.confidence.breakdown.sanity_check_score * 100),
          multiQuery: Math.round(response.confidence.breakdown.multi_query_agreement * 100),
        });
      }

      setGuardrail({
        passed: true,
        status: 'passed',
        warnings: response.guardrail.warnings,
      });

      setState(response.row_count === 0 ? 'empty' : 'success');
      refreshHistory();
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to connect to the API');
      setState('error');
    }
  }, [provider, model, selectedConnectionId, refreshHistory]);

  const handleSqlOverride = useCallback(async (editedSql: string) => {
    setState('loading');
    setErrorMsg('');

    try {
      const response: QueryResponse = await postQuery({
        question: currentQuestion || 'User-edited SQL',
        sql_override: editedSql,
        sessionId: sessionId.current,
      });

      setQueryId(response.query_id);

      if (response.guardrail_blocked) {
        setGuardrail({
          passed: false,
          status: 'blocked',
          blockedReason: response.guardrail.blocked_reason || 'Blocked',
          blockedOperations: response.guardrail.rules_applied,
        });
        setState('blocked');
        return;
      }

      if (response.error) {
        setErrorMsg(response.error);
        setState('error');
        return;
      }

      setSql(editedSql);
      setResults({
        columns: response.columns,
        rows: response.results || [],
        executionTime: response.execution_time_ms,
      });
      setState(response.row_count === 0 ? 'empty' : 'success');
      refreshHistory();
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to execute SQL');
      setState('error');
    }
  }, [currentQuestion, refreshHistory]);

  const handleFeedback = useCallback(async (isCorrect: boolean) => {
    if (!queryId) return;
    try {
      await postFeedback({ query_id: queryId, is_correct: isCorrect });
    } catch (err) {
      console.error('Failed to submit feedback:', err);
    }
  }, [queryId]);

  const handleHistorySelect = useCallback((item: QueryHistory) => {
    setCurrentQuestion(item.naturalLanguage);
    handleQuery(item.naturalLanguage);
  }, [handleQuery]);

  const handleHistoryDelete = useCallback((id: string) => {
    setHistory((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const handleExampleClick = useCallback((question: string) => {
    handleQuery(question);
  }, [handleQuery]);

  if (!mounted) return null;

  return (
    <div className="min-h-screen relative overflow-hidden">
      {/* Animated cyber background + scroll progress */}
      <CyberBackground />
      <ScrollProgress />

      {/* Content */}
      <div className="relative z-10">
        {/* Header — visible after initial state */}
        {state !== 'initial' && (
          <header className="border-b border-white/10 backdrop-blur-sm sticky top-0 z-20">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 sm:py-6">
              <div className="flex items-center justify-between">
                <div className="cursor-pointer" onClick={() => setState('initial')}>
                  <h1 className="text-3xl sm:text-4xl font-black bg-gradient-to-r from-cyan-400 via-purple-400 to-cyan-400 bg-clip-text text-transparent">
                    NLQuery
                  </h1>
                  <p className="text-xs sm:text-sm text-muted-foreground mt-1">
                    Natural Language to SQL with AI Confidence &amp; Guardrails
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <button
                    onClick={() => setShowConnections(true)}
                    className="flex items-center gap-2 px-3 py-1.5 bg-white/5 hover:bg-white/10 border border-white/10 hover:border-cyan-500/30 rounded-full transition-all"
                    id="connections-btn"
                  >
                    <Database size={14} className="text-cyan-400" />
                    <span className="text-xs font-medium text-muted-foreground">Connections</span>
                    {connections.length > 0 && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-cyan-500/10 text-cyan-400 font-semibold">
                        {connections.length}
                      </span>
                    )}
                  </button>
                  <div className="flex items-center gap-2 px-3 py-1.5 bg-emerald-500/10 border border-emerald-500/30 rounded-full">
                    <Shield size={14} className="text-emerald-400" />
                    <span className="text-xs font-medium text-emerald-300">Guardrails Active</span>
                  </div>
                </div>
              </div>

              {/* Persistent query input in header */}
              <div className="mt-4 flex gap-3 items-start">
                <div className="flex-1">
                  <QueryInputV2
                    onSubmit={handleQuery}
                    disabled={state === 'loading'}
                    provider={provider}
                    model={model}
                    onProviderChange={setProvider}
                    onModelChange={setModel}
                  />
                </div>
                {connections.length > 0 && (
                  <div className="pt-[42px]">
                    <ConnectionSelector
                      connections={connections}
                      selectedId={selectedConnectionId}
                      onChange={setSelectedConnectionId}
                      loading={state === 'loading'}
                    />
                  </div>
                )}
              </div>
            </div>
          </header>
        )}

        {/* Main content */}
        <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-10">

          {/* ── INITIAL STATE ── */}
          {state === 'initial' && (
            <div className="space-y-8">
              <LandingHero />
              <ScrollReveal>
              <div className="glass-panel p-8 sm:p-10">
                <div className="mb-6">
                  <div className="flex items-center gap-2 mb-3">
                    <Zap size={20} className="text-cyan-400" />
                    <h2 className="text-3xl font-bold bg-gradient-to-r from-cyan-400 to-purple-400 bg-clip-text text-transparent">
                      What would you like to know?
                    </h2>
                  </div>
                  <p className="text-muted-foreground text-sm max-w-2xl">
                    Ask natural language questions about your database. NLQuery converts them to
                    optimized SQL with confidence scoring and safety guardrails.
                  </p>
                </div>

                {/* Connection controls in initial state */}
                <div className="flex items-center gap-3 mb-4 flex-wrap">
                  <button
                    onClick={() => setShowConnections(true)}
                    className="flex items-center gap-2 px-3 py-1.5 bg-white/5 hover:bg-white/10 border border-white/10 hover:border-cyan-500/30 rounded-full transition-all"
                    id="connections-btn-initial"
                  >
                    <Database size={14} className="text-cyan-400" />
                    <span className="text-xs font-medium text-muted-foreground">Connections</span>
                    {connections.length > 0 && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-cyan-500/10 text-cyan-400 font-semibold">
                        {connections.length}
                      </span>
                    )}
                  </button>
                  {connections.length > 0 && (
                    <ConnectionSelector
                      connections={connections}
                      selectedId={selectedConnectionId}
                      onChange={setSelectedConnectionId}
                    />
                  )}
                </div>

                <QueryInputV2
                    onSubmit={handleQuery}
                    disabled={false}
                    provider={provider}
                    model={model}
                    onProviderChange={setProvider}
                    onModelChange={setModel}
                  />
              </div>
              </ScrollReveal>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <ScrollReveal direction="right" className="lg:col-span-1">
                  <SchemaExplorerV2 schema={schema} />
                </ScrollReveal>
                <ScrollReveal direction="left" delay={0.1} className="lg:col-span-2 space-y-6">
                  <QueryHistoryPanelV2 history={history} onSelect={handleHistorySelect} onDelete={handleHistoryDelete} />
                  <div className="glass-panel p-6">
                    <h4 className="text-sm font-semibold text-foreground mb-4">Example queries:</h4>
                    <ul className="space-y-3">
                      {[
                        'Show me top 10 customers by total spending this year',
                        'What products had the highest revenue last quarter?',
                        'Find customers who bought more than 5 times',
                        'Average order value by customer tier',
                        'How many orders per status?',
                      ].map((q) => (
                        <li
                          key={q}
                          onClick={() => handleExampleClick(q)}
                          className="text-xs text-muted-foreground hover:text-cyan-400 cursor-pointer transition-colors flex items-start gap-2"
                        >
                          <span className="text-cyan-400 mt-0.5">→</span>
                          <span>{q}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </ScrollReveal>
              </div>
            </div>
          )}

          {/* ── LOADING STATE ── */}
          {state === 'loading' && (
            <div className="flex items-center justify-center py-24">
              <div className="glass-panel p-12 flex flex-col items-center gap-6 animate-fade-in-up">
                <div className="relative w-16 h-16">
                  <Loader2 size={64} className="text-cyan-400 animate-spin absolute" />
                  <div className="absolute inset-0 bg-gradient-to-r from-cyan-500/0 via-cyan-500/10 to-cyan-500/0 rounded-full animate-pulse" />
                </div>
                <div className="text-center">
                  <p className="text-foreground font-semibold mb-2">Analyzing your query...</p>
                  <p className="text-xs text-muted-foreground">Generating SQL • Running guardrails • Computing confidence</p>
                </div>
              </div>
            </div>
          )}

          {/* ── SUCCESS STATE ── */}
          {state === 'success' && (
            <div className="grid grid-cols-1 lg:grid-cols-4 gap-6 auto-rows-max">
              {/* Confidence panel */}
              <div className="lg:col-span-1 animate-fade-in-up" style={{ animationDelay: '50ms' }}>
                {confidence && <ConfidenceScoreDisplayV2 score={confidence} />}
                {/* Feedback buttons */}
                {queryId && (
                  <div className="glass-panel p-4 mt-4 animate-fade-in-up">
                    <p className="text-xs text-muted-foreground mb-3">Was this result correct?</p>
                    <div className="flex gap-3">
                      <button onClick={() => handleFeedback(true)} className="flex-1 flex items-center justify-center gap-2 px-3 py-2 bg-emerald-500/10 hover:bg-emerald-500/20 border border-emerald-500/30 rounded-lg text-emerald-400 text-sm transition-all">
                        <ThumbsUp size={14} /> Yes
                      </button>
                      <button onClick={() => handleFeedback(false)} className="flex-1 flex items-center justify-center gap-2 px-3 py-2 bg-red-500/10 hover:bg-red-500/20 border border-red-500/30 rounded-lg text-red-400 text-sm transition-all">
                        <ThumbsDown size={14} /> No
                      </button>
                    </div>
                  </div>
                )}
              </div>

              {/* Main content */}
              <div className="lg:col-span-3 space-y-6">
                <div className="animate-fade-in-up" style={{ animationDelay: '100ms' }}>
                  <SqlDisplayV2 sql={sql} onExecute={handleSqlOverride} executionTimeMs={results?.executionTime} />
                </div>
                {guardrail && (
                  <div className="animate-fade-in-up" style={{ animationDelay: '150ms' }}>
                    <GuardrailStatusV2 status={guardrail} />
                  </div>
                )}
                <div className="animate-fade-in-up" style={{ animationDelay: '200ms' }}>
                  <QueryExplanationV2 explanation={explanation} />
                </div>
                {results && (
                  <ScrollReveal>
                    <ResultsTableV2 result={results} />
                  </ScrollReveal>
                )}
              </div>

              {/* Sidebar */}
              <div className="lg:col-span-1 space-y-6 lg:row-span-5">
                <div className="animate-fade-in-up" style={{ animationDelay: '300ms' }}>
                  <SchemaExplorerV2 schema={schema} />
                </div>
                <div className="animate-fade-in-up" style={{ animationDelay: '350ms' }}>
                  <QueryHistoryPanelV2 history={history} onSelect={handleHistorySelect} onDelete={handleHistoryDelete} />
                </div>
              </div>
            </div>
          )}

          {/* ── EMPTY RESULTS STATE ── */}
          {state === 'empty' && (
            <div className="space-y-6">
              <div className="glass-panel p-8 animate-fade-in-up text-center">
                <HelpCircle size={48} className="text-amber-400 mx-auto mb-4" />
                <h2 className="text-xl font-bold text-foreground mb-2">No Results Found</h2>
                <p className="text-sm text-muted-foreground mb-4">
                  The query executed successfully but returned no rows. Try broadening your search criteria.
                </p>
                {sql && (
                  <div className="mt-4">
                    <SqlDisplayV2 sql={sql} onExecute={handleSqlOverride} />
                  </div>
                )}
                <button onClick={() => setState('initial')} className="mt-6 px-6 py-2 bg-cyan-500 hover:bg-cyan-400 text-background font-semibold rounded-lg transition-all">
                  Try Another Query
                </button>
              </div>
            </div>
          )}

          {/* ── BLOCKED STATE ── */}
          {state === 'blocked' && (
            <div className="space-y-6">
              <div className="glass-panel border-l-4 border-l-red-500 bg-red-500/10 p-8 animate-fade-in-up">
                <div className="flex items-start gap-4">
                  <Shield size={24} className="text-red-400 mt-1 animate-pulse" />
                  <div>
                    <h2 className="text-2xl font-bold text-red-400 mb-2">Guardrail Triggered</h2>
                    <p className="text-muted-foreground mb-4">
                      {guardrail?.blockedReason || 'This query was blocked by safety guardrails to protect your database.'}
                    </p>
                    {guardrail?.blockedOperations && guardrail.blockedOperations.length > 0 && (
                      <div className="space-y-2 mb-6">
                        <p className="text-sm text-red-300">Rules triggered:</p>
                        <ul className="text-sm text-red-300/80 space-y-1 pl-4">
                          {guardrail.blockedOperations.map((op, i) => (
                            <li key={i}>→ {op}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    <button onClick={() => setState('initial')} className="px-6 py-2 bg-cyan-500 hover:bg-cyan-400 text-background font-semibold rounded-lg transition-all glow-pulse">
                      Try Another Query
                    </button>
                  </div>
                </div>
              </div>
              <div className="lg:w-1/3 animate-fade-in-up" style={{ animationDelay: '100ms' }}>
                <SchemaExplorerV2 schema={schema} />
              </div>
            </div>
          )}

          {/* ── CLARIFICATION STATE ── */}
          {state === 'clarification' && (
            <div className="space-y-6">
              <div className="glass-panel p-8 animate-fade-in-up">
                <div className="flex items-start gap-4 mb-6">
                  <AlertTriangle size={24} className="text-amber-400 mt-1" />
                  <div>
                    <h2 className="text-2xl font-bold text-amber-400 mb-2">Clarification Needed</h2>
                    <p className="text-muted-foreground">
                      Your question "{currentQuestion}" could be interpreted in multiple ways.
                      Please choose the interpretation that best matches your intent:
                    </p>
                  </div>
                </div>
                <div className="space-y-4">
                  {clarificationOptions.map((opt, i) => (
                    <div
                      key={i}
                      onClick={() => handleQuery(opt.description)}
                      className="glass-panel-accent p-4 cursor-pointer hover:border-cyan-500/50 transition-all"
                    >
                      <p className="text-sm text-foreground font-medium mb-2">{opt.description}</p>
                      <code className="text-xs text-muted-foreground font-mono block bg-black/30 p-2 rounded">
                        {opt.example_sql}
                      </code>
                    </div>
                  ))}
                </div>
                <button onClick={() => setState('initial')} className="mt-6 px-4 py-2 text-sm text-muted-foreground hover:text-foreground transition-colors">
                  ← Back to query input
                </button>
              </div>
            </div>
          )}

          {/* ── ERROR STATE ── */}
          {state === 'error' && (
            <div className="space-y-6">
              <div className="glass-panel border-l-4 border-l-red-500 bg-red-500/5 p-8 animate-fade-in-up">
                <div className="flex items-start gap-5">
                  <div className="shrink-0 w-10 h-10 rounded-full bg-red-500/10 flex items-center justify-center">
                    <AlertTriangle size={20} className="text-red-400" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <h2 className="text-lg font-bold text-red-400 mb-2">
                      Something went wrong
                    </h2>
                    <p className="text-sm text-muted-foreground/90 leading-relaxed mb-6">
                      {errorMsg}
                    </p>
                    <button
                      onClick={() => setState('initial')}
                      className="inline-flex items-center gap-2 px-5 py-2.5 bg-red-500/10 hover:bg-red-500/20 border border-red-500/30 text-red-300 hover:text-red-200 font-medium rounded-lg transition-all text-sm"
                    >
                      Try Again
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </main>
      </div>

      {/* Connection Manager Modal */}
      <ConnectionManager
        isOpen={showConnections}
        onClose={() => setShowConnections(false)}
        sessionId={sessionId.current}
        onConnectionsChanged={refreshConnections}
      />
    </div>
  );
}
