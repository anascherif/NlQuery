'use client';

import { useId, useState, type FormEvent } from 'react';
import { CheckCircle2, Database, Eye, EyeOff, Loader2, Plus, Server, Star, Trash2, Wifi, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectSeparator,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  createConnection,
  deleteConnection,
  describeError,
  setDefaultConnection,
  testConnection,
  type ConnectionInfo,
} from '@/lib/api';
import { formatMs } from '@/lib/format';
import { cn } from '@/lib/utils';

const SERVER_DB = '__server__';

// ── Selector in the top bar ──

interface SelectorProps {
  connections: ConnectionInfo[];
  selectedId: string | null;
  onChange: (id: string | null) => void;
  disabled?: boolean;
}

function statusDot(status: ConnectionInfo['status']) {
  return cn(
    'inline-block size-2 shrink-0 rounded-full',
    status === 'connected' && 'bg-pass',
    status === 'failed' && 'bg-block',
    status === 'untested' && 'bg-caution',
  );
}

export function ConnectionSelector({ connections, selectedId, onChange, disabled }: SelectorProps) {
  const selected = connections.find((c) => c.id === selectedId);
  return (
    <Select
      value={selectedId ?? SERVER_DB}
      onValueChange={(v) => onChange(v === SERVER_DB ? null : v)}
      disabled={disabled}
    >
      <SelectTrigger size="sm" aria-label="Database connection" className="h-8 max-w-[14rem] min-w-0 bg-raised/60 text-xs">
        <Database className="text-primary" aria-hidden />
        <SelectValue>
          <span className="truncate">{selected ? selected.name : 'Server database'}</span>
        </SelectValue>
      </SelectTrigger>
      <SelectContent className="min-w-[16rem]">
        <SelectItem value={SERVER_DB} className="text-xs">
          <Server aria-hidden />
          Server database
        </SelectItem>
        {connections.length > 0 && <SelectSeparator />}
        {connections.map((c) => (
          <SelectItem key={c.id} value={c.id} className="text-xs">
            <span className={statusDot(c.status)} aria-hidden />
            <span className="truncate">{c.name}</span>
            <span className="sr-only">, status {c.status}</span>
            {c.is_default && <span className="ml-auto pl-2 text-2xs text-muted-foreground">default</span>}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

// ── Manager dialog ──

interface ManagerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  connections: ConnectionInfo[];
  loading: boolean;
  error: string | undefined;
  onChanged: () => void;
}

interface FormState {
  name: string;
  host: string;
  port: string;
  database: string;
  username: string;
  password: string;
}

const emptyForm: FormState = { name: '', host: '', port: '3306', database: '', username: '', password: '' };

type TestResult = { state: 'testing' } | { state: 'ok' | 'failed'; message: string; ms?: number };

export function ConnectionManager({ open, onOpenChange, connections, loading, error, onChanged }: ManagerProps) {
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState<FormState>(emptyForm);
  const [showPassword, setShowPassword] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [tests, setTests] = useState<Record<string, TestResult>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);
  const formId = useId();

  const port = Number(form.port);
  const portValid = Number.isInteger(port) && port >= 1 && port <= 65535;
  const canSave =
    !saving && form.name.trim() && form.host.trim() && form.database.trim() && form.username.trim() && form.password && portValid;

  const closeForm = () => {
    setAdding(false);
    setForm(emptyForm);
    setSaveError('');
    setShowPassword(false);
  };

  const onSave = async (e: FormEvent) => {
    e.preventDefault();
    if (!canSave) return;
    setSaving(true);
    setSaveError('');
    try {
      const created = await createConnection({
        name: form.name.trim(),
        host: form.host.trim(),
        port,
        database: form.database.trim(),
        username: form.username.trim(),
        password: form.password,
      });
      toast.success(`Saved connection “${created.name}”`);
      closeForm();
      onChanged();
    } catch (err) {
      setSaveError(describeError(err));
    } finally {
      setSaving(false);
    }
  };

  const onTest = async (id: string) => {
    setTests((t) => ({ ...t, [id]: { state: 'testing' } }));
    try {
      const r = await testConnection(id);
      setTests((t) => ({ ...t, [id]: { state: r.success ? 'ok' : 'failed', message: r.message, ms: r.response_time_ms } }));
      onChanged();
    } catch (err) {
      setTests((t) => ({ ...t, [id]: { state: 'failed', message: describeError(err) } }));
    }
  };

  const onDelete = async (conn: ConnectionInfo) => {
    setBusyId(conn.id);
    try {
      await deleteConnection(conn.id);
      toast.success(`Deleted connection “${conn.name}”`);
      setConfirmDelete(null);
      onChanged();
    } catch (err) {
      toast.error(describeError(err));
    } finally {
      setBusyId(null);
    }
  };

  const onSetDefault = async (conn: ConnectionInfo) => {
    setBusyId(conn.id);
    try {
      await setDefaultConnection(conn.id);
      toast.success(`“${conn.name}” is now your default connection`);
      onChanged();
    } catch (err) {
      toast.error(describeError(err));
    } finally {
      setBusyId(null);
    }
  };

  const field = (key: keyof FormState) => ({
    id: `${formId}-${key}`,
    value: form[key],
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [key]: e.target.value })),
    className:
      'h-9 w-full rounded-md border border-input bg-raised px-3 text-sm text-foreground placeholder:text-muted-foreground/70 focus-visible:border-ring',
  });

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        onOpenChange(o);
        if (!o) {
          closeForm();
          setConfirmDelete(null);
        }
      }}
    >
      <DialogContent className="max-h-[90dvh] gap-0 overflow-hidden border-border bg-card p-0 sm:max-w-xl">
        <DialogHeader className="border-b border-border px-5 py-4 text-left">
          <DialogTitle className="text-base">Database connections</DialogTitle>
          <DialogDescription className="text-xs">
            Saved for this browser. Passwords are sent once to the server and never shown again. Queries on every
            connection go through the same read-only guardrails.
          </DialogDescription>
        </DialogHeader>

        <div className="max-h-[60dvh] overflow-y-auto px-5 py-4">
          {loading && connections.length === 0 ? (
            <div className="flex items-center gap-2 py-8 text-muted-foreground" role="status">
              <Loader2 className="size-4 animate-spin" aria-hidden /> Loading connections
            </div>
          ) : error && connections.length === 0 ? (
            <p className="rounded-md border border-block/30 bg-block/10 px-3 py-2 text-xs text-block">{error}</p>
          ) : connections.length === 0 && !adding ? (
            <div className="py-6 text-center">
              <p className="font-medium text-foreground">No saved connections</p>
              <p className="mt-1 text-xs text-muted-foreground">
                Queries run against the server database until you add your own MySQL connection.
              </p>
            </div>
          ) : (
            <ul className="space-y-2">
              {connections.map((c) => {
                const test = tests[c.id];
                const busy = busyId === c.id;
                return (
                  <li key={c.id} className="rounded-lg border border-border bg-raised/50 px-3 py-2.5">
                    <div className="flex items-start gap-3">
                      <span className={cn(statusDot(c.status), 'mt-1.5')} aria-hidden />
                      <div className="min-w-0 flex-1">
                        <p className="flex items-center gap-2 font-medium text-foreground">
                          <span className="truncate">{c.name}</span>
                          {c.is_default && (
                            <span className="inline-flex items-center gap-1 rounded bg-primary/10 px-1.5 text-2xs text-primary">
                              <Star className="size-3" aria-hidden /> Default
                            </span>
                          )}
                        </p>
                        <p className="truncate font-mono text-xs text-muted-foreground">
                          {c.username}@{c.host}:{c.port}/{c.database}
                        </p>
                        <p className="sr-only">Status: {c.status}</p>
                      </div>
                    </div>

                    {test && (
                      <p
                        role="status"
                        className={cn(
                          'mt-2 flex items-center gap-1.5 text-xs',
                          test.state === 'testing' && 'text-muted-foreground',
                          test.state === 'ok' && 'text-pass',
                          test.state === 'failed' && 'text-block',
                        )}
                      >
                        {test.state === 'testing' ? (
                          <>
                            <Loader2 className="size-3.5 animate-spin" aria-hidden /> Testing connection
                          </>
                        ) : (
                          <>
                            {test.state === 'ok' ? <CheckCircle2 className="size-3.5" aria-hidden /> : <XCircle className="size-3.5" aria-hidden />}
                            <span className="min-w-0 truncate">
                              {test.message}
                              {test.ms !== undefined && test.state === 'ok' ? ` (${formatMs(test.ms)})` : ''}
                            </span>
                          </>
                        )}
                      </p>
                    )}

                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <Button size="sm" variant="ghost" onClick={() => onTest(c.id)} disabled={test?.state === 'testing'}>
                        <Wifi aria-hidden /> Test
                      </Button>
                      {!c.is_default && (
                        <Button size="sm" variant="ghost" onClick={() => onSetDefault(c)} disabled={busy}>
                          <Star aria-hidden /> Make default
                        </Button>
                      )}
                      <span className="flex-1" />
                      {confirmDelete === c.id ? (
                        <span className="flex items-center gap-1.5">
                          <span className="text-xs text-muted-foreground">Delete this connection?</span>
                          <Button size="sm" variant="ghost" onClick={() => setConfirmDelete(null)}>
                            Keep
                          </Button>
                          <Button size="sm" variant="destructive" onClick={() => onDelete(c)} disabled={busy}>
                            {busy ? <Loader2 className="animate-spin" aria-hidden /> : <Trash2 aria-hidden />} Delete
                          </Button>
                        </span>
                      ) : (
                        <Button
                          size="icon-sm"
                          variant="ghost"
                          onClick={() => setConfirmDelete(c.id)}
                          aria-label={`Delete connection ${c.name}`}
                          className="text-muted-foreground hover:text-block"
                        >
                          <Trash2 aria-hidden />
                        </Button>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}

          {adding && (
            <form onSubmit={onSave} className="mt-4 space-y-3 rounded-lg border border-border p-4" aria-label="New connection">
              <p className="font-medium text-foreground">New MySQL connection</p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-6">
                <label className="space-y-1 sm:col-span-6" htmlFor={`${formId}-name`}>
                  <span className="text-xs text-muted-foreground">Name</span>
                  <input {...field('name')} placeholder="Analytics replica" maxLength={100} required autoComplete="off" />
                </label>
                <label className="space-y-1 sm:col-span-4" htmlFor={`${formId}-host`}>
                  <span className="text-xs text-muted-foreground">Host</span>
                  <input {...field('host')} placeholder="db.example.com" required autoComplete="off" spellCheck={false} />
                </label>
                <label className="space-y-1 sm:col-span-2" htmlFor={`${formId}-port`}>
                  <span className="text-xs text-muted-foreground">Port</span>
                  <input
                    {...field('port')}
                    inputMode="numeric"
                    pattern="[0-9]*"
                    required
                    aria-invalid={!portValid}
                  />
                </label>
                <label className="space-y-1 sm:col-span-6" htmlFor={`${formId}-database`}>
                  <span className="text-xs text-muted-foreground">Database</span>
                  <input {...field('database')} placeholder="sales" required autoComplete="off" spellCheck={false} />
                </label>
                <label className="space-y-1 sm:col-span-3" htmlFor={`${formId}-username`}>
                  <span className="text-xs text-muted-foreground">Username</span>
                  <input {...field('username')} placeholder="readonly_user" required autoComplete="off" spellCheck={false} />
                </label>
                <label className="space-y-1 sm:col-span-3" htmlFor={`${formId}-password`}>
                  <span className="text-xs text-muted-foreground">Password</span>
                  <span className="relative block">
                    <input
                      {...field('password')}
                      type={showPassword ? 'text' : 'password'}
                      required
                      autoComplete="new-password"
                      className={cn(field('password').className, 'pr-10')}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((s) => !s)}
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                      aria-pressed={showPassword}
                      className="absolute top-1/2 right-1.5 -translate-y-1/2 rounded p-1.5 text-muted-foreground hover:text-foreground"
                    >
                      {showPassword ? <EyeOff className="size-4" aria-hidden /> : <Eye className="size-4" aria-hidden />}
                    </button>
                  </span>
                </label>
              </div>
              <p className="text-xs text-muted-foreground">
                Tip: use a MySQL user with read-only grants. The guardrails block writes, and least-privilege
                credentials make that a second line of defence.
              </p>
              {saveError && (
                <p role="alert" className="flex items-center gap-1.5 text-xs text-block">
                  <XCircle className="size-3.5 shrink-0" aria-hidden /> {saveError}
                </p>
              )}
              <div className="flex justify-end gap-2">
                <Button type="button" variant="ghost" size="sm" onClick={closeForm}>
                  Cancel
                </Button>
                <Button type="submit" size="sm" disabled={!canSave}>
                  {saving ? <Loader2 className="animate-spin" aria-hidden /> : <CheckCircle2 aria-hidden />}
                  {saving ? 'Saving' : 'Save connection'}
                </Button>
              </div>
            </form>
          )}
        </div>

        {!adding && (
          <div className="flex justify-end border-t border-border px-5 py-3">
            <Button size="sm" onClick={() => setAdding(true)}>
              <Plus aria-hidden /> Add connection
            </Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
