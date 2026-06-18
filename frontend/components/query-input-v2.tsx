'use client';

import { useState } from 'react';
import { Zap, Cpu, Cloud } from 'lucide-react';
import { GlassDropdown } from '@/components/glass-dropdown';

interface QueryInputProps {
  onSubmit: (query: string) => void;
  disabled?: boolean;
  provider: string;
  model: string;
  onProviderChange: (provider: string) => void;
  onModelChange: (model: string) => void;
}

const providers = [
  { id: 'openrouter', label: 'OpenRouter', icon: <Zap size={16} />, models: [
    { value: 'deepseek/deepseek-chat-v3-0324:free', label: 'DeepSeek V3', badge: 'Free' },
    { value: 'meta-llama/llama-3.3-70b-instruct:free', label: 'Llama 3.3 70B', badge: 'Free' },
    { value: 'google/gemma-3-27b-it:free', label: 'Gemma 3 27B', badge: 'Free' },
    { value: 'mistralai/mistral-7b-instruct:free', label: 'Mistral 7B', badge: 'Free' },
    { value: 'qwen/qwen3-coder:free', label: 'Qwen3 Coder', badge: 'Free' },
    { value: 'deepseek/deepseek-r1:free', label: 'DeepSeek R1', badge: 'Free' },
    { value: 'google/gemma-4-31b-it:free', label: 'Gemma 4 31B', badge: 'Free' },
    { value: 'openai/gpt-oss-120b:free', label: 'GPT OSS 120B', badge: 'Free' },
    { value: 'meta-llama/llama-3.2-3b-instruct:free', label: 'Llama 3.2 3B', badge: 'Free' },
    { value: 'nousresearch/hermes-3-llama-3.1-405b:free', label: 'Hermes 3 405B', badge: 'Free' },
  ]},
  { id: 'nvidia', label: 'NVIDIA NIM', icon: <Cpu size={16} />, models: [
    { value: 'meta/llama-3.3-70b-instruct', label: 'Llama 3.3 70B', badge: 'Free' },
    { value: 'mistralai/mistral-7b-instruct-v0.3', label: 'Mistral 7B v0.3', badge: 'Free' },
    { value: 'google/gemma-2-27b-it', label: 'Gemma 2 27B', badge: 'Free' },
    { value: 'microsoft/phi-3-medium-128k-instruct', label: 'Phi-3 Medium 128K', badge: 'Free' },
    { value: 'nvidia/nemotron-3-nano-30b-a3b', label: 'Nemotron 30B', badge: 'Free' },
  ]},
  { id: 'deepseek', label: 'DeepSeek', icon: <Cloud size={16} />, models: [
    { value: 'deepseek-chat', label: 'DeepSeek Chat', badge: 'Cheap' },
  ]},
];

export function QueryInputV2({ onSubmit, disabled, provider, model, onProviderChange, onModelChange }: QueryInputProps) {
  const [query, setQuery] = useState('');

  const currentProvider = providers.find(p => p.id === provider);
  const currentModels = currentProvider?.models || [];

  const handleProviderChange = (providerId: string) => {
    onProviderChange(providerId);
    const newProvider = providers.find(p => p.id === providerId);
    if (newProvider && newProvider.models.length > 0) {
      onModelChange(newProvider.models[0].value);
    }
  };

  const handleSubmit = () => {
    if (query.trim()) {
      onSubmit(query);
    }
  };

  return (
    <div className="space-y-4">
      {/* Provider/model selectors */}
      <div className="flex gap-4 flex-wrap">
        <GlassDropdown
          label="Provider"
          value={provider}
          options={providers.map(p => ({ value: p.id, label: p.label }))}
          onChange={handleProviderChange}
          icon={currentProvider?.icon}
        />
        <GlassDropdown
          label="Model"
          value={model}
          options={currentModels}
          onChange={onModelChange}
        />
      </div>

      {/* Query input */}
      <div className="relative group">
        <textarea
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
              handleSubmit();
            }
          }}
          placeholder="Ask anything about your data... e.g., 'Show me the top 10 customers by total spend this year'"
          disabled={disabled}
          className="w-full min-h-24 bg-white/5 border-2 border-white/20 rounded-2xl px-5 py-4 text-foreground placeholder-muted-foreground font-mono text-sm resize-none input-glow disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-300 focus:bg-white/8"
        />

        <div className="absolute inset-0 rounded-2xl bg-gradient-to-r from-cyan-500/0 via-cyan-500/5 to-purple-500/0 opacity-0 group-focus-within:opacity-100 transition-opacity duration-300 pointer-events-none" />

        <button
          onClick={handleSubmit}
          disabled={disabled || !query.trim()}
          className="absolute bottom-3 right-3 bg-gradient-to-r from-cyan-500 to-purple-600 hover:from-cyan-400 hover:to-purple-500 disabled:from-muted disabled:to-muted disabled:cursor-not-allowed text-white font-semibold py-2 px-4 rounded-lg transition-all duration-300 flex items-center gap-2 glow-pulse"
        >
          <Zap size={16} />
          Query
        </button>
      </div>

      <p className="text-xs text-muted-foreground text-center">
        Cmd+Enter to submit • Your queries are safe with guardrails enabled
      </p>
    </div>
  );
}
