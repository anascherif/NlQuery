'use client';

import { SchemaTable } from '@/lib/types';
import { ChevronDown, ChevronRight } from 'lucide-react';
import { useState } from 'react';

interface SchemaExplorerProps {
  schema: SchemaTable[];
}

export function SchemaExplorer({ schema }: SchemaExplorerProps) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  const toggleTable = (tableName: string) => {
    const newExpanded = new Set(expanded);
    if (newExpanded.has(tableName)) {
      newExpanded.delete(tableName);
    } else {
      newExpanded.add(tableName);
    }
    setExpanded(newExpanded);
  };

  return (
    <div className="glass-panel p-6 h-full overflow-y-auto">
      <h3 className="text-sm font-semibold text-foreground mb-4">Database Schema</h3>
      
      <div className="space-y-2">
        {schema.map((table) => (
          <div key={table.name}>
            <button
              onClick={() => toggleTable(table.name)}
              className="w-full flex items-center gap-2 px-3 py-2 hover:bg-white/5 rounded transition-colors text-left"
            >
              {expanded.has(table.name) ? (
                <ChevronDown size={16} className="text-cyan-400" />
              ) : (
                <ChevronRight size={16} className="text-cyan-400" />
              )}
              <span className="font-mono text-sm text-cyan-400">{table.name}</span>
            </button>

            {expanded.has(table.name) && (
              <div className="ml-4 space-y-1 mt-1">
                {table.columns.map((column) => (
                  <div
                    key={column.name}
                    className="flex items-center gap-2 px-3 py-1 text-xs font-mono text-muted-foreground hover:text-foreground transition-colors"
                  >
                    <div className="w-1.5 h-1.5 rounded-full bg-purple-500"></div>
                    <span className="flex-1">{column.name}</span>
                    <span className="text-muted-foreground text-[10px]">{column.type}</span>
                    {column.isPrimary && (
                      <span className="text-[10px] px-1.5 py-0.5 bg-cyan-500/20 text-cyan-400 rounded">PK</span>
                    )}
                    {column.isForeign && (
                      <span className="text-[10px] px-1.5 py-0.5 bg-purple-500/20 text-purple-400 rounded">FK</span>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
