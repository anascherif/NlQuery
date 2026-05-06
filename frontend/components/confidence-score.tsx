'use client';

import { ConfidenceScore } from '@/lib/types';
import { Zap } from 'lucide-react';

interface ConfidenceScoreDisplayProps {
  score: ConfidenceScore;
}

export function ConfidenceScoreDisplay({ score }: ConfidenceScoreDisplayProps) {
  return (
    <div className="glass-panel p-6">
      <h3 className="text-sm font-semibold text-foreground mb-6">Confidence Score</h3>
      
      <div className="flex items-end justify-center mb-8">
        <div className="relative w-32 h-32">
          <div className="absolute inset-0 rounded-full border-4 border-cyan-500/20"></div>
          <div 
            className="absolute inset-0 rounded-full border-4 border-transparent border-t-cyan-500 border-r-cyan-500"
            style={{
              transform: `rotate(${(score.overall / 100) * 360}deg)`,
              transition: 'transform 0.6s ease-out',
            }}
          ></div>
          <div className="absolute inset-1 rounded-full bg-black/60 flex items-center justify-center flex-col">
            <div className="text-3xl font-bold text-cyan-400">{score.overall}%</div>
            <div className="text-xs text-muted-foreground">Overall</div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div className="bg-black/40 rounded p-3">
          <div className="text-xs text-muted-foreground mb-1">SQL Correctness</div>
          <div className="text-lg font-semibold text-cyan-400">{score.sqlCorrectness}%</div>
        </div>
        <div className="bg-black/40 rounded p-3">
          <div className="text-xs text-muted-foreground mb-1">Semantic Match</div>
          <div className="text-lg font-semibold text-cyan-400">{score.semanticMatch}%</div>
        </div>
        <div className="bg-black/40 rounded p-3">
          <div className="text-xs text-muted-foreground mb-1">Business Logic</div>
          <div className="text-lg font-semibold text-purple-400">{score.businessLogic}%</div>
        </div>
        <div className="bg-black/40 rounded p-3">
          <div className="text-xs text-muted-foreground mb-1">Safety</div>
          <div className="text-lg font-semibold text-purple-400">{score.safety}%</div>
        </div>
      </div>

      <div className="mt-4 flex items-center gap-2 text-xs text-cyan-400">
        <Zap size={14} />
        <span>High confidence query</span>
      </div>
    </div>
  );
}
