'use client';

import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import type { HealthResponse } from '@/lib/api';
import { cn } from '@/lib/utils';

interface Props {
  health: HealthResponse | undefined;
  error: string | undefined;
  loading: boolean;
}

export function StatusIndicator({ health, error, loading }: Props) {
  let tone: 'pass' | 'caution' | 'block' | 'idle' = 'idle';
  let label = 'Checking API';
  let detail = 'Contacting the backend.';

  if (health) {
    if (health.status === 'ok' && health.database) {
      tone = 'pass';
      label = 'API online';
      detail = 'Backend and database are reachable.';
    } else {
      tone = 'caution';
      label = 'API degraded';
      detail = health.database ? 'The backend reports a degraded state.' : 'The backend is up but the database is unreachable.';
    }
  } else if (error && !loading) {
    tone = 'block';
    label = 'API offline';
    detail = error;
  }

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          className="flex h-8 items-center gap-2 rounded-md px-2 text-xs text-muted-foreground hover:bg-accent hover:text-foreground"
          aria-label={`${label}. ${detail}`}
        >
          <span className="relative flex size-2.5" aria-hidden>
            {tone === 'pass' && (
              <span className="absolute inline-flex size-full animate-ping rounded-full bg-pass opacity-40 motion-reduce:hidden" />
            )}
            <span
              className={cn(
                'relative inline-flex size-2.5 rounded-full',
                tone === 'pass' && 'bg-pass',
                tone === 'caution' && 'bg-caution',
                tone === 'block' && 'bg-block',
                tone === 'idle' && 'bg-muted-foreground/60',
              )}
            />
          </span>
          <span className="hidden xl:inline">{label}</span>
        </button>
      </TooltipTrigger>
      <TooltipContent side="bottom" className="max-w-64">
        <p className="font-medium">{label}</p>
        <p className="opacity-80">{detail}</p>
      </TooltipContent>
    </Tooltip>
  );
}
