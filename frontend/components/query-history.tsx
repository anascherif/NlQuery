'use client';

import { CheckCircle2, HelpCircle, RotateCcw, ShieldX, XCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Skeleton } from '@/components/ui/skeleton';
import type { HistoryItem } from '@/lib/api';
import { confidenceTone, formatCount, relativeTime } from '@/lib/format';
import { cn } from '@/lib/utils';

interface Props {
  items: HistoryItem[] | undefined;
  loading: boolean;
  error: string | undefined;
  onReload: () => void;
  onSelect: (item: HistoryItem) => void;
  disabled?: boolean;
}

const STATUS = {
  success: { icon: CheckCircle2, cls: 'text-pass', label: 'Succeeded' },
  blocked: { icon: ShieldX, cls: 'text-block', label: 'Blocked by guardrails' },
  error: { icon: XCircle, cls: 'text-block', label: 'Failed' },
  clarification: { icon: HelpCircle, cls: 'text-caution', label: 'Needed clarification' },
} as const;

export function QueryHistory({ items, loading, error, onReload, onSelect, disabled }: Props) {
  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-center gap-2 px-4 pt-3 pb-2">
        <p className="flex-1 text-xs text-muted-foreground">
          {items ? `${formatCount(items.length, 'recent query', 'recent queries')}` : 'Your recent queries'}
        </p>
        <Button variant="ghost" size="icon-sm" onClick={onReload} disabled={loading} aria-label="Refresh history">
          <RotateCcw className={cn(loading && 'animate-spin')} aria-hidden />
        </Button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-4">
        {loading && !items ? (
          <div className="space-y-2 px-2" role="status" aria-label="Loading history">
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-14 bg-raised" />
            ))}
          </div>
        ) : error && !items ? (
          <div className="mx-2 rounded-lg border border-block/30 bg-block/5 p-3">
            <p className="text-sm text-foreground">Couldn&apos;t load history.</p>
            <p className="mt-1 text-xs break-words text-muted-foreground">{error}</p>
          </div>
        ) : !items || items.length === 0 ? (
          <p className="px-2 py-6 text-center text-sm text-muted-foreground">
            Questions you run appear here so you can run them again.
          </p>
        ) : (
          <ul className="space-y-1">
            {items.map((item) => {
              const s = STATUS[item.status as keyof typeof STATUS] ?? STATUS.error;
              const Icon = s.icon;
              return (
                <li key={item.query_id}>
                  <button
                    type="button"
                    onClick={() => onSelect(item)}
                    disabled={disabled}
                    className="group flex w-full gap-2.5 rounded-md px-2 py-2 text-left hover:bg-accent disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    <Icon className={cn('mt-0.5 size-4 shrink-0', s.cls)} aria-label={s.label} />
                    <span className="min-w-0 flex-1">
                      <span className="line-clamp-2 text-sm text-foreground group-hover:text-primary">{item.question}</span>
                      <span className="tabular mt-0.5 flex flex-wrap gap-x-3 text-2xs text-muted-foreground">
                        <time dateTime={item.timestamp}>{relativeTime(item.timestamp)}</time>
                        {item.row_count !== null && item.status === 'success' && <span>{formatCount(item.row_count, 'row')}</span>}
                        {item.confidence !== null && (
                          <span
                            className={cn(
                              confidenceTone(item.confidence) === 'pass' && 'text-pass',
                              confidenceTone(item.confidence) === 'caution' && 'text-caution',
                              confidenceTone(item.confidence) === 'block' && 'text-block',
                            )}
                          >
                            {Math.round(item.confidence)}% confidence
                          </span>
                        )}
                      </span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}
