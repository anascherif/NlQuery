'use client';

import { AlertTriangle, CheckCircle, Shield } from 'lucide-react';
import { GuardrailStatus } from '@/lib/types';

interface GuardrailStatusProps {
  status: GuardrailStatus;
}

export function GuardrailStatusV2({ status }: GuardrailStatusProps) {
  const isBlocked = !status.passed;

  return (
    <div
      className={`glass-panel p-4 animate-fade-in-up space-y-3 border-l-4 ${
        isBlocked ? 'border-l-red-500 bg-red-500/5' : 'border-l-emerald-500 bg-emerald-500/5'
      }`}
    >
      <div className="flex items-center gap-3">
        {isBlocked ? (
          <AlertTriangle size={20} className="text-red-400 animate-pulse" />
        ) : (
          <CheckCircle size={20} className="text-emerald-400" />
        )}
        <div>
          <h4 className={`font-semibold ${isBlocked ? 'text-red-400' : 'text-emerald-400'}`}>
            {isBlocked ? 'Guardrail Triggered' : 'All Clear'}
          </h4>
          <p className="text-xs text-muted-foreground">Safety check complete</p>
        </div>
      </div>

      {isBlocked && status.blockedReason && (
        <div className="bg-red-500/10 rounded px-3 py-2 space-y-1">
          <p className="text-xs text-red-300 font-medium">Reason:</p>
          <p className="text-xs text-red-300/80">{status.blockedReason}</p>
        </div>
      )}

      {isBlocked && status.blockedOperations && status.blockedOperations.length > 0 && (
        <div className="bg-red-500/10 rounded px-3 py-2 space-y-1">
          <p className="text-xs text-red-300 font-medium">Rules triggered:</p>
          <ul className="text-xs text-red-300/80 space-y-0.5">
            {status.blockedOperations.map((op, idx) => (
              <li key={idx} className="flex items-center gap-2">
                <Shield size={12} />
                {op}
              </li>
            ))}
          </ul>
        </div>
      )}

      {!isBlocked && (
        <ul className="text-xs text-emerald-300/80 space-y-1 pl-7">
          <li>✓ No dangerous operations detected</li>
          <li>✓ Query scope verified</li>
          <li>✓ Permissions validated</li>
          {status.warnings && status.warnings.length > 0 && (
            status.warnings.map((w, i) => (
              <li key={i} className="text-amber-300/80">⚠ {w}</li>
            ))
          )}
        </ul>
      )}
    </div>
  );
}
