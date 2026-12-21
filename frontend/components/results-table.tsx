'use client';

import { useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronLeft, ChevronRight, Download, Info } from 'lucide-react';
import { Button } from '@/components/ui/button';
import type { CellValue, ResultRow } from '@/lib/api';
import { downloadCsv } from '@/lib/csv';
import { formatCount, formatMs } from '@/lib/format';
import { cn } from '@/lib/utils';

interface Props {
  columns: string[];
  rows: ResultRow[];
  rowCount: number;
  executionMs: number;
  /** Shown when a guardrail capped or limited the rows. */
  truncationNote?: string | null;
}

type SortDir = 'asc' | 'desc';
const PAGE_SIZES = [25, 50, 100] as const;
const NUMERIC_STRING = /^-?\d+(\.\d+)?(e[+-]?\d+)?$/i;
const numberFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 6, useGrouping: false });

function isNumericColumn(rows: ResultRow[], col: string): boolean {
  let seen = 0;
  for (const row of rows) {
    const v = row[col];
    if (v === null || v === undefined || v === '') continue;
    if (typeof v === 'number') seen++;
    else if (typeof v === 'string' && NUMERIC_STRING.test(v.trim())) seen++;
    else return false;
    if (seen > 200) break;
  }
  return seen > 0;
}

function compare(a: CellValue | undefined, b: CellValue | undefined, numeric: boolean): number {
  const an = a === null || a === undefined;
  const bn = b === null || b === undefined;
  if (an || bn) return an === bn ? 0 : an ? 1 : -1; // nulls last
  if (numeric) return Number(a) - Number(b);
  const as = typeof a === 'object' ? JSON.stringify(a) : String(a);
  const bs = typeof b === 'object' ? JSON.stringify(b) : String(b);
  return as.localeCompare(bs, undefined, { numeric: true, sensitivity: 'base' });
}

function Cell({ value, numeric }: { value: CellValue | undefined; numeric: boolean }) {
  if (value === null || value === undefined) {
    return <span className="text-muted-foreground/70 italic">null</span>;
  }
  if (typeof value === 'boolean') return <span className="text-primary">{String(value)}</span>;
  if (typeof value === 'number') return <>{numberFormat.format(value)}</>;
  const text = typeof value === 'object' ? JSON.stringify(value) : String(value);
  if (text === '') return <span className="text-muted-foreground/70 italic">empty</span>;
  return (
    <span className={cn(!numeric && 'block max-w-[28rem] truncate')} title={text.length > 60 ? text : undefined}>
      {text}
    </span>
  );
}

function timestampSlug() {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
}

export function ResultsTable({ columns, rows, rowCount, executionMs, truncationNote }: Props) {
  const [sort, setSort] = useState<{ col: string; dir: SortDir } | null>(null);
  const [pageSize, setPageSize] = useState<number>(50);
  const [page, setPage] = useState(0);

  const numeric = useMemo(() => {
    const out: Record<string, boolean> = {};
    for (const c of columns) out[c] = isNumericColumn(rows, c);
    return out;
  }, [columns, rows]);

  const sorted = useMemo(() => {
    if (!sort) return rows;
    const dir = sort.dir === 'asc' ? 1 : -1;
    return rows
      .map((row, i) => ({ row, i }))
      .sort((a, b) => compare(a.row[sort.col], b.row[sort.col], numeric[sort.col]) * dir || a.i - b.i)
      .map((x) => x.row);
  }, [rows, sort, numeric]);

  const pageCount = Math.max(1, Math.ceil(sorted.length / pageSize));
  const current = Math.min(page, pageCount - 1);
  const start = current * pageSize;
  const visible = sorted.slice(start, start + pageSize);

  const toggleSort = (col: string) => {
    setSort((s) => (s?.col !== col ? { col, dir: 'asc' } : s.dir === 'asc' ? { col, dir: 'desc' } : null));
    setPage(0);
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <p className="tabular text-sm text-foreground">
          <span className="font-semibold">{formatCount(rowCount, 'row')}</span>
          <span className="text-muted-foreground"> in {formatMs(executionMs)}</span>
        </p>
        {truncationNote && (
          <p className="flex items-center gap-1.5 text-xs text-caution">
            <Info className="size-3.5 shrink-0" aria-hidden /> {truncationNote}
          </p>
        )}
        <Button
          variant="outline"
          size="sm"
          className="ml-auto"
          onClick={() => downloadCsv(`nlquery-results-${timestampSlug()}.csv`, columns, sorted)}
          disabled={rows.length === 0}
        >
          <Download aria-hidden /> Export CSV
        </Button>
      </div>

      <div className="max-h-[min(62vh,40rem)] overflow-auto rounded-lg border border-border" tabIndex={0} role="region" aria-label="Query results">
        <table className="w-full border-collapse text-[13px]">
          <thead className="sticky top-0 z-10 bg-[#121a2b] shadow-[0_1px_0_var(--border)]">
            <tr>
              <th scope="col" className="w-12 px-3 py-2 text-right text-2xs font-normal text-muted-foreground">
                <span className="sr-only">Row number</span>#
              </th>
              {columns.map((col) => {
                const active = sort?.col === col;
                const SortIcon = !active ? ArrowUpDown : sort.dir === 'asc' ? ArrowUp : ArrowDown;
                return (
                  <th
                    key={col}
                    scope="col"
                    aria-sort={active ? (sort.dir === 'asc' ? 'ascending' : 'descending') : 'none'}
                    className={cn('px-1 py-1 font-medium whitespace-nowrap', numeric[col] ? 'text-right' : 'text-left')}
                  >
                    <button
                      type="button"
                      onClick={() => toggleSort(col)}
                      className={cn(
                        'inline-flex items-center gap-1.5 rounded px-2 py-1 font-mono text-xs text-muted-foreground hover:bg-accent hover:text-foreground',
                        active && 'text-foreground',
                        numeric[col] && 'flex-row-reverse',
                      )}
                    >
                      {col}
                      <SortIcon className={cn('size-3', !active && 'opacity-40')} aria-hidden />
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {visible.map((row, i) => (
              <tr key={start + i} className="border-t border-border/60 odd:bg-white/[0.015] hover:bg-accent/60">
                <td className="tabular px-3 py-2 text-right text-2xs text-muted-foreground/80">{start + i + 1}</td>
                {columns.map((col) => (
                  <td
                    key={col}
                    className={cn(
                      'px-3 py-2 align-top font-mono text-[12.5px] text-foreground',
                      numeric[col] ? 'tabular text-right whitespace-nowrap' : 'text-left',
                    )}
                  >
                    <Cell value={row[col]} numeric={numeric[col]} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {sorted.length > PAGE_SIZES[0] && (
        <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-muted-foreground">
          <p className="tabular" aria-live="polite">
            Rows {(start + 1).toLocaleString()}–{Math.min(start + pageSize, sorted.length).toLocaleString()} of{' '}
            {sorted.length.toLocaleString()}
          </p>
          <div className="flex items-center gap-2">
            <label className="flex items-center gap-2">
              Rows per page
              <select
                value={pageSize}
                onChange={(e) => {
                  setPageSize(Number(e.target.value));
                  setPage(0);
                }}
                className="h-8 rounded-md border border-input bg-raised px-2 text-xs text-foreground"
              >
                {PAGE_SIZES.map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={() => setPage(current - 1)}
              disabled={current === 0}
              aria-label="Previous page"
            >
              <ChevronLeft aria-hidden />
            </Button>
            <span className="tabular min-w-14 text-center">
              {current + 1} / {pageCount}
            </span>
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={() => setPage(current + 1)}
              disabled={current >= pageCount - 1}
              aria-label="Next page"
            >
              <ChevronRight aria-hidden />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
