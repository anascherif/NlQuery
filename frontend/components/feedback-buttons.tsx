'use client';

import { useState } from 'react';
import { Check, Loader2, ThumbsDown, ThumbsUp } from 'lucide-react';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { describeError, postFeedback } from '@/lib/api';

type FeedbackState = { status: 'idle' } | { status: 'sending'; correct: boolean } | { status: 'sent'; correct: boolean };

/** One vote per result. Parents key this by query id so it resets per run. */
export function FeedbackButtons({ queryId }: { queryId: string }) {
  const [state, setState] = useState<FeedbackState>({ status: 'idle' });

  const send = async (correct: boolean) => {
    if (state.status !== 'idle') return;
    setState({ status: 'sending', correct });
    try {
      await postFeedback({ query_id: queryId, is_correct: correct });
      setState({ status: 'sent', correct });
    } catch (err) {
      setState({ status: 'idle' });
      toast.error(`Feedback not saved. ${describeError(err)}`);
    }
  };

  if (state.status === 'sent') {
    return (
      <p className="flex items-center gap-1.5 text-xs text-muted-foreground" role="status">
        <Check className="size-3.5 text-pass" aria-hidden />
        Thanks. Marked as {state.correct ? 'correct' : 'incorrect'}.
      </p>
    );
  }

  const busy = state.status === 'sending';
  return (
    <div className="flex items-center gap-1" role="group" aria-label="Was this answer correct?">
      <span className="mr-1 text-xs text-muted-foreground">Correct?</span>
      <Button variant="ghost" size="icon-sm" onClick={() => send(true)} disabled={busy} aria-label="Yes, the answer is correct">
        {busy && state.correct ? <Loader2 className="animate-spin" aria-hidden /> : <ThumbsUp aria-hidden />}
      </Button>
      <Button variant="ghost" size="icon-sm" onClick={() => send(false)} disabled={busy} aria-label="No, the answer is wrong">
        {busy && !state.correct ? <Loader2 className="animate-spin" aria-hidden /> : <ThumbsDown aria-hidden />}
      </Button>
    </div>
  );
}
