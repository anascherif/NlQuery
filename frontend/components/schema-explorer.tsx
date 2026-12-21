'use client';

import { useMemo, useState } from 'react';
import { ChevronRight, KeyRound, Link2, RotateCcw, Search, Table2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import type { SchemaTable } from '@/lib/api';
import { cn } from '@/lib/utils';

interface Props {
  tables: SchemaTable[] | undefined;
  loading: boolean;
  error: string | undefined;
  onReload: () => void;
  sourceLabel: string;
}

export function SchemaExplorer({ tables, loading, error, onReload, sourceLabel }: Props) {
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const q = query.trim().toLowerCase();

  const filtered = useMemo(() => {
    if (!tables) return [];
    if (!q) return tables.map((t) => ({ table: t, columns: t.columns, tableHit: true }));
    return tables
      .map((t) => {
        const tableHit = t.name.toLowerCase().includes(q);
        const columns = tableHit ? t.columns : t.columns.filter((c) => c.name.toLowerCase().includes(q));
        return { table: t, columns, tableHit };
      })
      .filter((x) => x.tableHit || x.columns.length > 0);
  }, [tables, q]);

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-center gap-2 px-4 pt-3 pb-2">
        <p className="min-w-0 flex-1 truncate text-xs text-muted-foreground" title={sourceLabel}>
          {tables ? `${tables.length} tables in ${sourceLabel}` : sourceLabel}
        </p>
        <Button variant="ghost" size="icon-sm" onClick={onReload} disabled={loading} aria-label="Reload schema">
          <RotateCcw className={cn(loading && 'animate-spin')} aria-hidden />
        </Button>
      </div>
      <div className="px-4 pb-3">
        <label className="relative block">
          <span className="sr-only">Search tables and columns</span>
          <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search tables and columns"
            className="h-9 w-full rounded-md border border-input bg-raised pr-3 pl-8 text-sm text-foreground placeholder:text-muted-foreground/70 focus-visible:border-ring"
          />
        </label>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-4">
        {loading && !tables ? (
          <div className="space-y-2 px-2" role="status" aria-label="Loading schema">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-8 bg-raised" />
            ))}
          </div>
        ) : error && !tables ? (
          <div className="mx-2 rounded-lg border border-block/30 bg-block/5 p-3">
            <p className="text-sm text-foreground">Couldn&apos;t load the schema.</p>
            <p className="mt-1 text-xs break-words text-muted-foreground">{error}</p>
            <Button variant="outline" size="sm" className="mt-3" onClick={onReload}>
              <RotateCcw aria-hidden /> Try again
            </Button>
          </div>
        ) : tables && tables.length === 0 ? (
          <p className="px-2 py-6 text-center text-sm text-muted-foreground">This database has no tables yet.</p>
        ) : filtered.length === 0 ? (
          <p className="px-2 py-6 text-center text-sm text-muted-foreground">Nothing matches “{query}”.</p>
        ) : (
          <ul className="space-y-0.5">
            {filtered.map(({ table, columns }) => {
              const expanded = q ? true : Boolean(open[table.name]);
              const panelId = `schema-${table.name}`;
              return (
                <li key={table.name}>
                  <button
                    type="button"
                    onClick={() => setOpen((o) => ({ ...o, [table.name]: !expanded }))}
                    aria-expanded={expanded}
                    aria-controls={panelId}
                    className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left hover:bg-accent"
                  >
                    <ChevronRight
                      className={cn('size-3.5 shrink-0 text-muted-foreground transition-transform', expanded && 'rotate-90')}
                      aria-hidden
                    />
                    <Table2 className="size-3.5 shrink-0 text-primary" aria-hidden />
                    <span className="min-w-0 flex-1 truncate font-mono text-[13px] text-foreground">{table.name}</span>
                    <span className="tabular shrink-0 text-2xs text-muted-foreground">
                      {table.row_count > 0 ? `${table.row_count.toLocaleString()} rows` : `${table.columns.length} cols`}
                    </span>
                  </button>
                  {expanded && (
                    <ul id={panelId} className="mb-1 ml-[1.15rem] border-l border-border py-0.5 pl-3">
                      {columns.map((c) => (
                        <li
                          key={c.name}
                          className="flex items-center gap-2 rounded px-1.5 py-1 text-xs hover:bg-accent/60"
                          title={c.sample_values?.length ? `Examples: ${c.sample_values.slice(0, 5).join(', ')}` : undefined}
                        >
                          <span className="min-w-0 truncate font-mono text-foreground/90">{c.name}</span>
                          {c.is_primary_key && (
                            <span className="inline-flex shrink-0 items-center gap-0.5 text-2xs text-caution" title="Primary key">
                              <KeyRound className="size-3" aria-hidden />
                              <span className="sr-only">primary key</span>
                            </span>
                          )}
                          {c.is_foreign_key && (
                            <span
                              className="inline-flex min-w-0 shrink items-center gap-0.5 text-2xs text-relation"
                              title={c.foreign_key_ref ? `References ${c.foreign_key_ref}` : 'Foreign key'}
                            >
                              <Link2 className="size-3 shrink-0" aria-hidden />
                              <span className="truncate">{c.foreign_key_ref ?? 'foreign key'}</span>
                            </span>
                          )}
                          <span className="ml-auto shrink-0 font-mono text-2xs text-muted-foreground">
                            {c.type.toLowerCase()}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}
