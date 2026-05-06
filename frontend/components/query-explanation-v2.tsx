'use client';

import { Lightbulb } from 'lucide-react';

interface QueryExplanationProps {
  explanation: string;
}

export function QueryExplanationV2({ explanation }: QueryExplanationProps) {
  return (
    <div className="glass-panel-accent p-5 animate-fade-in-up flex gap-4">
      <Lightbulb size={20} className="text-amber-400 flex-shrink-0 mt-0.5" />
      <div>
        <h4 className="text-sm font-semibold text-foreground mb-2">What This Query Does</h4>
        <p className="text-sm text-muted-foreground leading-relaxed">{explanation}</p>
      </div>
    </div>
  );
}
