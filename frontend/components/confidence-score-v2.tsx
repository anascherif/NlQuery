'use client';

import { ConfidenceScore } from '@/lib/types';
import { ArcGaugeIcon } from './arc-gauge-icon';
import { TrendingUp, AlertTriangle } from 'lucide-react';

interface ConfidenceScoreDisplayProps {
  score: ConfidenceScore;
}

export function ConfidenceScoreDisplayV2({ score }: ConfidenceScoreDisplayProps) {
  const metrics = [
    { label: 'Valid SQL', value: score.sqlSyntax, icon: '📝', tip: 'SQL syntax is valid and parseable' },
    { label: 'Matches Your Question', value: score.semanticMatch, icon: '🎯', tip: 'SQL actually answers what you asked' },
    { label: 'Results Look Right', value: score.resultSanity, icon: '✓', tip: 'Returned data is plausible' },
    { label: 'Cross-Check Passed', value: score.multiQuery, icon: '🔄', tip: 'An alternative query agreed' },
  ];

  const getMetricColor = (value: number) => {
    if (value >= 85) return 'text-emerald-400';
    if (value >= 70) return 'text-amber-400';
    return 'text-red-400';
  };

  const getMetricBg = (value: number) => {
    if (value >= 85) return 'bg-emerald-500/20';
    if (value >= 70) return 'bg-amber-500/20';
    return 'bg-red-500/20';
  };

  const overallColor = score.overall >= 70 ? 'text-emerald-400' : score.overall >= 50 ? 'text-amber-400' : 'text-red-400';
  const isSafe = score.overall >= 50;

  return (
    <div className="glass-panel-accent p-8 animate-fade-in-up space-y-6">
      {/* Main score visualization */}
      <div className="flex flex-col items-center">
        <div className="relative mb-4">
          <div className="w-48 h-48 float-panel">
            <ArcGaugeIcon />
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-4xl font-bold bg-gradient-to-r from-cyan-400 to-purple-400 bg-clip-text text-transparent">
                {Math.round(score.overall)}%
              </span>
              <span className="text-xs text-muted-foreground mt-1">Confidence</span>
            </div>
          </div>

          <div className="absolute inset-0 rounded-full border-2 border-cyan-500/20 glow-pulse" />
        </div>

        <div className={`flex items-center gap-2 text-sm font-medium ${overallColor}`}>
          {isSafe ? <TrendingUp size={16} /> : <AlertTriangle size={16} />}
          {isSafe ? 'Safe to execute' : 'Low confidence — review carefully'}
        </div>
      </div>

      {/* Metric breakdown */}
      <div className="space-y-3 border-t border-white/10 pt-6">
        <h4 className="text-sm font-semibold text-foreground mb-4">Confidence Signals</h4>
        {metrics.map((metric) => (
          <div key={metric.label} className="space-y-1.5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="text-lg">{metric.icon}</span>
                <div className="flex flex-col">
                  <span className="text-sm text-foreground">{metric.label}</span>
                  <span className="text-[11px] text-muted-foreground/60">{metric.tip}</span>
                </div>
              </div>
              <span className={`text-sm font-semibold ${getMetricColor(metric.value)}`}>{metric.value}%</span>
            </div>
            <div className="w-full h-1.5 bg-white/5 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${getMetricBg(metric.value)}`}
                style={{ width: `${metric.value}%` }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
