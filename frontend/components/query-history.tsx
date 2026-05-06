'use client';

import { QueryHistory } from '@/lib/types';
import { Check, X, Clock } from 'lucide-react';

interface QueryHistoryPanelProps {
  history: QueryHistory[];
  onSelect: (query: QueryHistory) => void;
}

export function QueryHistoryPanel({ history, onSelect }: QueryHistoryPanelProps) {
  const formatTime = (date: Date) => {
    const now = new Date();
    const diff = Math.floor((now.getTime() - date.getTime()) / 60000);
    if (diff < 1) return 'Just now';
    if (diff < 60) return `${diff}m ago`;
    return `${Math.floor(diff / 60)}h ago`;
  };

  return (
    <div className="glass-panel p-6 h-full overflow-y-auto">
      <h3 className="text-sm font-semibold text-foreground mb-4">Query History</h3>
      
      <div className="space-y-2">
        {history.map((item) => (
          <button
            key={item.id}
            onClick={() => onSelect(item)}
            className="w-full text-left p-3 bg-black/40 hover:bg-black/60 border border-border hover:border-cyan-500/50 rounded transition-all group cursor-pointer"
          >
            <div className="flex items-start gap-2 mb-2">
              {item.status === 'success' ? (
                <Check size={16} className="text-cyan-400 flex-shrink-0 mt-0.5" />
              ) : item.status === 'blocked' ? (
                <X size={16} className="text-destructive flex-shrink-0 mt-0.5" />
              ) : (
                <Clock size={16} className="text-muted-foreground flex-shrink-0 mt-0.5" />
              )}
              <span className="text-xs text-muted-foreground group-hover:text-foreground transition-colors flex-1">
                {formatTime(item.timestamp)}
              </span>
            </div>
            <p className="text-xs text-foreground line-clamp-2 group-hover:text-cyan-400 transition-colors">
              {item.naturalLanguage}
            </p>
          </button>
        ))}
      </div>
    </div>
  );
}
