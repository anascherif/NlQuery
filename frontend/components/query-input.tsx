'use client';

import { useState } from 'react';
import { Send } from 'lucide-react';

interface QueryInputProps {
  onSubmit: (query: string) => void;
  disabled?: boolean;
}

export function QueryInput({ onSubmit, disabled }: QueryInputProps) {
  const [query, setQuery] = useState('');

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) {
      onSubmit(query);
      setQuery('');
    }
  };

  return (
    <form onSubmit={handleSubmit} className="w-full">
      <div className="glass-panel p-6 glow-cyan">
        <div className="flex gap-3">
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask anything about your data... (e.g., 'Show me top 10 customers by spending')"
            disabled={disabled}
            className="flex-1 min-h-[80px] bg-black/40 border border-cyan-500/30 rounded-md p-4 text-foreground placeholder-muted-foreground font-mono text-sm focus:outline-none focus:ring-2 focus:ring-cyan-500 disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={disabled || !query.trim()}
            className="h-[80px] w-12 bg-gradient-to-br from-cyan-500/80 to-cyan-600/80 hover:from-cyan-500 hover:to-cyan-600 rounded-md flex items-center justify-center text-primary-foreground disabled:opacity-50 disabled:cursor-not-allowed transition-all"
          >
            <Send size={20} />
          </button>
        </div>
      </div>
    </form>
  );
}
