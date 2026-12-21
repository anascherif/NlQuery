'use client';

import type { ComponentProps } from 'react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { QueryHistory } from '@/components/query-history';
import { SchemaExplorer } from '@/components/schema-explorer';

export type SidePanelTab = 'schema' | 'history';

interface Props {
  tab: SidePanelTab;
  onTabChange: (tab: SidePanelTab) => void;
  schema: ComponentProps<typeof SchemaExplorer>;
  history: ComponentProps<typeof QueryHistory>;
}

export function SidePanel({ tab, onTabChange, schema, history }: Props) {
  return (
    <Tabs value={tab} onValueChange={(v) => onTabChange(v as SidePanelTab)} className="flex h-full min-h-0 flex-col gap-0">
      <div className="border-b border-border px-3 pt-3 pb-2">
        <TabsList className="grid h-9 w-full grid-cols-2 bg-raised">
          <TabsTrigger value="schema" className="text-sm">
            Schema
          </TabsTrigger>
          <TabsTrigger value="history" className="text-sm">
            History
          </TabsTrigger>
        </TabsList>
      </div>
      <TabsContent value="schema" className="min-h-0 flex-1 data-[state=inactive]:hidden">
        <SchemaExplorer {...schema} />
      </TabsContent>
      <TabsContent value="history" className="min-h-0 flex-1 data-[state=inactive]:hidden">
        <QueryHistory {...history} />
      </TabsContent>
    </Tabs>
  );
}
