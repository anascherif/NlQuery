'use client';

import { Clock, Trash2 } from 'lucide-react';
import { QueryHistory } from '@/lib/types';

interface QueryHistoryPanelProps {
  history: QueryHistory[];
  onSelect: (query: QueryHistory) => void;
  onDelete: (id: string) => void;
}

export function QueryHistoryPanelV2({ history, onSelect, onDelete }: QueryHistoryPanelProps) {
  const formatTime = (date: Date) => {
    const now = new Date();
    const diff = now.getTime() - date.getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return 'just now';
    if (mins < 60) return `${mins}m ago`;
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  };

  return (
    <div className="glass-panel-accent p-6 animate-fade-in-up space-y-4 max-h-80 overflow-y-auto">
      <div className="flex items-center gap-2 mb-4">
        <Clock size={18} className="text-cyan-400" />
        <h3 className="text-lg font-semibold text-foreground">Query History</h3>
      </div>

      {history.length === 0 ? (
        <p className="text-xs text-muted-foreground text-center py-4">No queries yet</p>
      ) : (
        <div className="space-y-2">
          {history.map((item, idx) => (
            <div
              key={item.id}
              className="p-3 rounded-lg border border-white/10 hover:border-white/20 hover:bg-white/5 transition-all cursor-pointer group animate-stagger-in"
              style={{ animationDelay: `${idx * 30}ms` }}
              onClick={() => onSelect(item)}
            >
              <p className="text-xs text-foreground font-mono mb-2 line-clamp-2 group-hover:text-cyan-400 transition-colors">
                {item.naturalLanguage}
              </p>
              <div className="flex items-center justify-between text-xs">
                <span className="text-muted-foreground">{formatTime(item.timestamp)}</span>
                <div className="flex items-center gap-2">
                  {item.status === 'success' && (
                    <span className="px-2 py-0.5 bg-emerald-500/20 text-emerald-400 rounded text-xs">
                      ✓ Success
                    </span>
                  )}
                  {item.status === 'blocked' && (
                    <span className="px-2 py-0.5 bg-red-500/20 text-red-400 rounded text-xs">
                      ✗ Blocked
                    </span>
                  )}
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onDelete(item.id);
                    }}
                    className="p-1 opacity-0 group-hover:opacity-100 transition-opacity hover:bg-red-500/20 rounded"
                  >
                    <Trash2 size={12} className="text-red-400" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
