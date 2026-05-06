'use client';

import { GuardrailStatus } from '@/lib/types';
import { AlertCircle, CheckCircle2, Shield } from 'lucide-react';

interface GuardrailStatusProps {
  status: GuardrailStatus;
}

export function GuardrailStatusIndicator({ status }: GuardrailStatusProps) {
  if (status.passed) {
    return (
      <div className="glass-panel p-4 border-l-2 border-l-cyan-500">
        <div className="flex items-start gap-3">
          <CheckCircle2 size={18} className="text-cyan-400 flex-shrink-0 mt-0.5" />
          <div>
            <div className="text-sm font-semibold text-cyan-400">All Guardrails Passed</div>
            <div className="text-xs text-muted-foreground mt-1">Query is safe to execute</div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="glass-panel p-4 border-l-2 border-l-destructive">
      <div className="flex items-start gap-3">
        <AlertCircle size={18} className="text-destructive flex-shrink-0 mt-0.5" />
        <div className="flex-1">
          <div className="text-sm font-semibold text-destructive">{status.reason}</div>
          <div className="text-xs text-muted-foreground mt-1 flex items-center gap-2">
            <Shield size={12} />
            Query blocked for safety
          </div>
          {status.issues && status.issues.length > 0 && (
            <ul className="mt-2 text-xs text-muted-foreground space-y-1 ml-5 list-disc">
              {status.issues.map((issue, i) => (
                <li key={i}>{issue}</li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
