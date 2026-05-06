'use client';

import { Lightbulb } from 'lucide-react';

interface QueryExplanationProps {
  explanation: string;
}

export function QueryExplanation({ explanation }: QueryExplanationProps) {
  return (
    <div className="glass-panel p-6">
      <div className="flex items-start gap-3">
        <Lightbulb size={20} className="text-yellow-400 flex-shrink-0 mt-0.5" />
        <div className="flex-1">
          <h3 className="text-sm font-semibold text-foreground mb-2">Plain English Explanation</h3>
          <p className="text-sm text-muted-foreground leading-relaxed">{explanation}</p>
        </div>
      </div>
    </div>
  );
}
