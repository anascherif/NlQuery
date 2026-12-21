'use client';

import { Ban, MessageSquareText } from 'lucide-react';

export const EXAMPLE_QUESTIONS = [
  'Top 10 customers by total spending this year',
  'Which products earned the most revenue last quarter?',
  'Customers who ordered more than 5 times',
  'Average order value by customer tier',
  'How many orders are in each status?',
];

export function Welcome({ onPick }: { onPick: (question: string) => void }) {
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_17rem]">
      <section className="panel p-5" aria-labelledby="examples-title">
        <h2 id="examples-title" className="flex items-center gap-2 text-sm font-medium text-foreground">
          <MessageSquareText className="size-4 text-primary" aria-hidden />
          Try a question
        </h2>
        <ul className="mt-3 flex flex-wrap gap-2">
          {EXAMPLE_QUESTIONS.map((q) => (
            <li key={q}>
              <button
                type="button"
                onClick={() => onPick(q)}
                className="rounded-full border border-border bg-raised/60 px-3 py-1.5 text-left text-sm text-foreground/90 transition-colors hover:border-primary/50 hover:bg-primary/5 hover:text-foreground"
              >
                {q}
              </button>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-xs text-muted-foreground">
          Open the schema panel to see which tables and columns you can ask about.
        </p>
      </section>

      <aside className="panel p-5" aria-labelledby="never-title">
        <h2 id="never-title" className="flex items-center gap-2 text-sm font-medium text-foreground">
          <Ban className="size-4 text-block" aria-hidden />
          Never runs
        </h2>
        <ul className="mt-3 space-y-1.5 text-sm text-muted-foreground">
          <li>INSERT, UPDATE or DELETE</li>
          <li>CREATE, ALTER or DROP</li>
          <li>Stacked statements</li>
          <li>File reads and writes</li>
          <li>SLEEP and other server-stalling functions</li>
        </ul>
      </aside>
    </div>
  );
}
