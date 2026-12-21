'use client';

import { Sparkles } from 'lucide-react';
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectSeparator,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import type { ProviderInfo } from '@/lib/api';
import { modelLabel, providerLabel } from '@/lib/format';
import type { ModelChoice } from '@/hooks/use-model-selection';

interface Props {
  providers: ProviderInfo[] | undefined;
  selection: ModelChoice | null;
  onChange: (choice: ModelChoice) => void;
  disabled?: boolean;
}

const SEP = '::';

export function ModelPicker({ providers, selection, onChange, disabled }: Props) {
  const none = !providers || !providers.some((p) => p.configured && p.free_models.length > 0);
  const value = selection ? `${selection.provider}${SEP}${selection.model}` : undefined;

  return (
    <Select
      value={value}
      onValueChange={(v) => {
        const i = v.indexOf(SEP);
        if (i > 0) onChange({ provider: v.slice(0, i), model: v.slice(i + SEP.length) });
      }}
      disabled={disabled || none}
    >
      <SelectTrigger size="sm" aria-label="Language model" className="h-8 max-w-[15rem] min-w-0 bg-raised/60 text-xs">
        <Sparkles className="text-primary" aria-hidden />
        <SelectValue placeholder={providers ? 'No model available' : 'Loading models'}>
          {selection ? (
            <span className="truncate">
              {modelLabel(selection.model)}
              <span className="ml-1.5 text-muted-foreground">{providerLabel(selection.provider)}</span>
            </span>
          ) : null}
        </SelectValue>
      </SelectTrigger>
      <SelectContent className="max-h-80 min-w-[18rem]">
        {providers?.map((p, idx) => (
          <SelectGroup key={p.name}>
            {idx > 0 && <SelectSeparator />}
            <SelectLabel className="flex items-baseline justify-between gap-3">
              <span className="font-medium text-foreground">{providerLabel(p.name)}</span>
              {!p.configured && <span className="text-2xs text-caution">Needs an API key</span>}
            </SelectLabel>
            {p.configured ? (
              p.free_models.map((m) => (
                <SelectItem key={m} value={`${p.name}${SEP}${m}`} className="text-xs">
                  {modelLabel(m)}
                  {m === p.default_model && <span className="ml-auto pl-2 text-2xs text-muted-foreground">default</span>}
                </SelectItem>
              ))
            ) : (
              <SelectItem value={`__unconfigured${SEP}${p.name}`} disabled className="text-xs">
                Set the provider key on the server to enable it
              </SelectItem>
            )}
          </SelectGroup>
        ))}
      </SelectContent>
    </Select>
  );
}
