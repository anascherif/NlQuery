'use client';

import Link from 'next/link';
import { PanelRight, Plug } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { BrandMark } from '@/components/brand-mark';
import { ConnectionSelector } from '@/components/connection-manager';
import { ModelPicker } from '@/components/model-picker';
import { StatusIndicator } from '@/components/status-indicator';
import type { ModelChoice } from '@/hooks/use-model-selection';
import type { ConnectionInfo, HealthResponse } from '@/lib/api';

interface Props {
  health: { data: HealthResponse | undefined; error: string | undefined; loading: boolean };
  connections: ConnectionInfo[];
  connectionId: string | null;
  onConnectionChange: (id: string | null) => void;
  onManageConnections: () => void;
  model: ModelChoice | null;
  onModelChange: (choice: ModelChoice) => void;
  onTogglePanel: () => void;
  panelOpen: boolean;
  busy: boolean;
}

export function TopBar({
  health,
  connections,
  connectionId,
  onConnectionChange,
  onManageConnections,
  model,
  onModelChange,
  onTogglePanel,
  panelOpen,
  busy,
}: Props) {
  return (
    <header className="sticky top-0 z-30 border-b border-border bg-background/85 backdrop-blur-md">
      <div className="mx-auto flex max-w-[96rem] flex-wrap items-center gap-x-3 gap-y-2 px-4 py-2.5 sm:px-6">
        <Link href="/" className="rounded-md" aria-label="NLQuery home">
          <BrandMark />
        </Link>
        <StatusIndicator health={health.data} error={health.error} loading={health.loading} />

        <div className="order-last flex w-full min-w-0 items-center gap-2 md:order-none md:ml-auto md:w-auto">
          <ConnectionSelector
            connections={connections}
            selectedId={connectionId}
            onChange={onConnectionChange}
            disabled={busy}
          />
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="ghost" size="icon-sm" onClick={onManageConnections} aria-label="Manage connections">
                <Plug aria-hidden />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="bottom">Manage connections</TooltipContent>
          </Tooltip>
          <ModelPicker providers={health.data?.providers} selection={model} onChange={onModelChange} disabled={busy} />
        </div>

        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={onTogglePanel}
              aria-label={panelOpen ? 'Hide schema and history' : 'Show schema and history'}
              aria-pressed={panelOpen}
              className="ml-auto md:ml-0"
            >
              <PanelRight aria-hidden />
            </Button>
          </TooltipTrigger>
          <TooltipContent side="bottom">Schema and history</TooltipContent>
        </Tooltip>
      </div>
    </header>
  );
}
