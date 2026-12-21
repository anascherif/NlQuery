'use client';

import { useState } from 'react';
import { HelpCircle, Play, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { SqlCode } from '@/components/sql-code';
import type { ClarificationOption } from '@/lib/api';
import { cn } from '@/lib/utils';

interface Props {
  question: string;
  options: ClarificationOption[];
  onChoose: (option: ClarificationOption) => void;
  onRephrase: () => void;
  disabled?: boolean;
}

export function ClarificationPanel({ question, options, onChoose, onRephrase, disabled }: Props) {
  const [picked, setPicked] = useState(0);
  const choice = options[picked];

  return (
    <section className="panel p-5" aria-labelledby="clarify-title">
      <div className="flex gap-3">
        <HelpCircle className="mt-0.5 size-5 shrink-0 text-caution" aria-hidden />
        <div className="min-w-0">
          <h2 id="clarify-title" className="text-base font-semibold text-foreground">
            Which did you mean?
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            “{question}” can be read more than one way. Pick an interpretation to run it, or rephrase the question.
          </p>
        </div>
      </div>

      <fieldset className="mt-4 space-y-2" disabled={disabled}>
        <legend className="sr-only">Interpretations</legend>
        {options.map((opt, i) => (
          <label
            key={i}
            className={cn(
              'block cursor-pointer rounded-lg border p-3 transition-colors',
              picked === i ? 'border-primary/60 bg-primary/5' : 'border-border hover:border-muted-foreground/40',
            )}
          >
            <span className="flex items-start gap-3">
              <input
                type="radio"
                name="clarification"
                checked={picked === i}
                onChange={() => setPicked(i)}
                className="mt-1 accent-[var(--primary)]"
              />
              <span className="text-sm text-foreground">{opt.description}</span>
            </span>
            {picked === i && opt.example_sql && <SqlCode sql={opt.example_sql} className="mt-3 text-xs" />}
          </label>
        ))}
      </fieldset>

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
          <ShieldCheck className="size-3.5 text-pass" aria-hidden />
          The chosen SQL is still checked by every guardrail before it runs.
        </p>
        <span className="ml-auto flex gap-2">
          <Button variant="ghost" size="sm" onClick={onRephrase}>
            Rephrase question
          </Button>
          <Button size="sm" onClick={() => choice && onChoose(choice)} disabled={disabled || !choice?.example_sql}>
            <Play className="fill-current" aria-hidden /> Run this interpretation
          </Button>
        </span>
      </div>
    </section>
  );
}
