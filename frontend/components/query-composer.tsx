'use client';

import { useId, type KeyboardEvent, type Ref } from 'react';
import { Clock, Play, Square } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Kbd } from '@/components/ui/kbd';
import { Switch } from '@/components/ui/switch';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { QUESTION_MAX_LENGTH } from '@/lib/api';
import { cn } from '@/lib/utils';

interface Props {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onCancel: () => void;
  running: boolean;
  /** Seconds until the rate limit lifts, 0 when not limited. */
  retryIn: number;
  multiQuery: boolean;
  onMultiQueryChange: (on: boolean) => void;
  textareaRef?: Ref<HTMLTextAreaElement>;
}

export function QueryComposer({
  value,
  onChange,
  onSubmit,
  onCancel,
  running,
  retryIn,
  multiQuery,
  onMultiQueryChange,
  textareaRef,
}: Props) {
  const id = useId();
  const trimmed = value.trim();
  const tooLong = value.length > QUESTION_MAX_LENGTH;
  const canSubmit = trimmed.length > 0 && !tooLong && !running && retryIn === 0;
  const nearLimit = value.length > QUESTION_MAX_LENGTH * 0.8;

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key !== 'Enter' || e.nativeEvent.isComposing) return;
    // Enter or Cmd/Ctrl+Enter runs; Shift+Enter inserts a newline.
    if (e.shiftKey && !(e.metaKey || e.ctrlKey)) return;
    e.preventDefault();
    if (canSubmit) onSubmit();
  };

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (canSubmit) onSubmit();
      }}
      className="panel group relative overflow-hidden focus-within:border-primary/60 focus-within:shadow-[0_0_0_3px_rgb(76_201_232/0.12)]"
      aria-busy={running}
    >
      <label htmlFor={`${id}-q`} className="sr-only">
        Ask a question about your data
      </label>
      <textarea
        ref={textareaRef}
        id={`${id}-q`}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={onKeyDown}
        rows={2}
        placeholder="Which five customers spent the most this year?"
        aria-describedby={`${id}-hint`}
        aria-invalid={tooLong}
        className="field-sizing-content block max-h-60 min-h-[4.5rem] w-full resize-none bg-transparent px-4 pt-3.5 pb-2 text-base leading-relaxed text-foreground placeholder:text-muted-foreground/70 focus:outline-none focus-visible:outline-none"
        spellCheck
        autoFocus
      />

      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-border/70 px-3 py-2">
        <Tooltip>
          <TooltipTrigger asChild>
            <label className="flex cursor-pointer items-center gap-2 text-xs text-muted-foreground hover:text-foreground">
              <Switch checked={multiQuery} onCheckedChange={onMultiQueryChange} aria-describedby={`${id}-mq`} />
              Cross-check
              <span id={`${id}-mq`} className="sr-only">
                Runs a second, independent query to verify the answer. Slower.
              </span>
            </label>
          </TooltipTrigger>
          <TooltipContent side="bottom" className="max-w-64">
            Generate a second, independent query and compare results. Slower, but it gives the confidence score a
            real cross-check signal.
          </TooltipContent>
        </Tooltip>

        {nearLimit && (
          <span className={cn('tabular text-xs', tooLong ? 'text-block' : 'text-muted-foreground')} aria-live="polite">
            {value.length.toLocaleString()} / {QUESTION_MAX_LENGTH.toLocaleString()}
          </span>
        )}

        <span id={`${id}-hint`} className="ml-auto hidden items-center gap-1 text-2xs text-muted-foreground sm:flex">
          <Kbd>Enter</Kbd> to run, <Kbd>Shift</Kbd>+<Kbd>Enter</Kbd> for a new line
        </span>

        {running ? (
          <Button type="button" variant="outline" size="sm" onClick={onCancel} className="ml-auto sm:ml-0">
            <Square className="fill-current" aria-hidden /> Stop
          </Button>
        ) : retryIn > 0 ? (
          <Button type="button" size="sm" disabled className="ml-auto sm:ml-0" aria-live="polite">
            <Clock aria-hidden /> Try again in {retryIn}s
          </Button>
        ) : (
          <Button type="submit" size="sm" disabled={!canSubmit} className="ml-auto font-semibold sm:ml-0">
            <Play className="fill-current" aria-hidden /> Run query
          </Button>
        )}
      </div>
      {running && <div className="rail-sweep absolute inset-x-0 bottom-0 h-0.5" aria-hidden />}
    </form>
  );
}
