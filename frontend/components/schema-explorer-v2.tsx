'use client';

import { useState } from 'react';
import { ChevronDown, Database, Zap, Key, Link } from 'lucide-react';
import { SchemaTable } from '@/lib/types';

interface SchemaExplorerProps {
  schema: SchemaTable[];
}

export function SchemaExplorerV2({ schema }: SchemaExplorerProps) {
  const [expanded, setExpanded] = useState<{ [key: string]: boolean }>({});
  const [searchTerm, setSearchTerm] = useState('');

  const toggleTable = (tableName: string) => {
    setExpanded((prev) => ({
      ...prev,
      [tableName]: !prev[tableName],
    }));
  };

  const filteredTables = (schema || []).filter((table) =>
    table.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    table.columns.some((col) =>
      col.name.toLowerCase().includes(searchTerm.toLowerCase())
    )
  );

  return (
    <div className="glass-panel-accent p-6 animate-fade-in-up space-y-4 max-h-96 overflow-y-auto">
      <div className="flex items-center gap-2 mb-4">
        <Database size={18} className="text-cyan-400" />
        <h3 className="text-lg font-semibold text-foreground">Database Schema</h3>
      </div>

      <input
        type="text"
        placeholder="Search tables & columns..."
        value={searchTerm}
        onChange={(e) => setSearchTerm(e.target.value)}
        className="w-full bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-foreground placeholder-muted-foreground input-glow outline-none"
      />

      {filteredTables.length === 0 && (
        <p className="text-xs text-muted-foreground text-center py-4">
          {schema.length === 0 ? 'Loading schema...' : 'No matching tables'}
        </p>
      )}

      <div className="space-y-2">
        {filteredTables.map((table) => (
          <div key={table.name} className="space-y-1">
            <button
              onClick={() => toggleTable(table.name)}
              className="w-full flex items-center gap-2 px-3 py-2 hover:bg-white/10 rounded-lg transition-colors text-left text-sm font-medium text-foreground"
            >
              <ChevronDown
                size={14}
                className={`transform transition-transform ${expanded[table.name] ? '' : '-rotate-90'}`}
              />
              <Database size={14} className="text-cyan-400" />
              {table.name}
              <span className="ml-auto text-xs text-muted-foreground">
                {table.columns.length} cols
                {table.rowCount !== undefined && ` · ${table.rowCount.toLocaleString()} rows`}
              </span>
            </button>

            {expanded[table.name] && (
              <div className="pl-6 space-y-1 border-l border-white/10">
                {table.columns.map((col) => (
                  <div
                    key={col.name}
                    className="flex items-center gap-2 px-3 py-1.5 text-xs text-muted-foreground hover:text-foreground hover:bg-white/5 rounded transition-colors group"
                  >
                    <Zap size={12} className="opacity-0 group-hover:opacity-100 text-cyan-400 transition-opacity" />
                    <span className="font-mono">{col.name}</span>
                    <span className="text-white/40">•</span>
                    <span className="text-white/50">{col.type}</span>
                    {(col.isPrimary || col.isPrimaryKey) && (
                      <span className="ml-auto px-1.5 py-0.5 bg-cyan-500/20 text-cyan-400 rounded text-xs font-semibold flex items-center gap-1">
                        <Key size={10} /> PK
                      </span>
                    )}
                    {(col.isForeign || col.isForeignKey) && (
                      <span className="ml-auto px-1.5 py-0.5 bg-purple-500/20 text-purple-400 rounded text-xs font-semibold flex items-center gap-1">
                        <Link size={10} /> FK
                      </span>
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
