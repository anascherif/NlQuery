'use client';

import { useMemo } from 'react';
import { tokenizeSql } from '@/lib/sql-tokens';
import { cn } from '@/lib/utils';

/**
 * Syntax-highlighted SQL rendered as React text nodes. No HTML is ever
 * built from the SQL string, so model output cannot inject markup.
 */
export function SqlCode({ sql, className }: { sql: string; className?: string }) {
  const tokens = useMemo(() => tokenizeSql(sql), [sql]);
  return (
    <pre
      className={cn(
        'overflow-x-auto rounded-lg border border-border bg-[#0a0f1b] px-4 py-3 font-mono text-[13px] leading-6 whitespace-pre-wrap break-words text-foreground',
        className,
      )}
    >
      <code>
        {tokens.map((t, i) =>
          t.kind === 'whitespace' || t.kind === 'text' ? (
            <span key={i}>{t.text}</span>
          ) : (
            <span key={i} className={`sql-${t.kind}`}>
              {t.text}
            </span>
          ),
        )}
      </code>
    </pre>
  );
}
