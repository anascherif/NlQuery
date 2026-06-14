'use client';

import { useState } from 'react';
import { ChevronDown, Zap } from 'lucide-react';

interface QueryInputProps {
  onSubmit: (query: string) => void;
  disabled?: boolean;
}

const providers = [
  { id: 'openrouter', label: 'OpenRouter', models: [
    { id: 'deepseek/deepseek-chat-v3-0324:free', label: 'DeepSeek V3 (Free)' },
    { id: 'meta-llama/llama-3.3-70b-instruct:free', label: 'Llama 3.3 70B (Free)' },
    { id: 'google/gemma-3-27b-it:free', label: 'Gemma 3 27B (Free)' },
    { id: 'mistralai/mistral-7b-instruct:free', label: 'Mistral 7B (Free)' },
    { id: 'qwen/qwen3-coder:free', label: 'Qwen3 Coder (Free)' },
    { id: 'deepseek/deepseek-r1:free', label: 'DeepSeek R1 (Free)' },
    { id: 'google/gemma-4-31b-it:free', label: 'Gemma 4 31B (Free)' },
    { id: 'openai/gpt-oss-120b:free', label: 'GPT OSS 120B (Free)' },
    { id: 'meta-llama/llama-3.2-3b-instruct:free', label: 'Llama 3.2 3B (Free)' },
    { id: 'nousresearch/hermes-3-llama-3.1-405b:free', label: 'Hermes 3 405B (Free)' },
  ]},
  { id: 'nvidia', label: 'NVIDIA NIM', models: [
    { id: 'meta/llama-3.3-70b-instruct', label: 'Llama 3.3 70B' },
    { id: 'mistralai/mistral-7b-instruct-v0.3', label: 'Mistral 7B v0.3' },
    { id: 'google/gemma-2-27b-it', label: 'Gemma 2 27B' },
    { id: 'microsoft/phi-3-medium-128k-instruct', label: 'Phi-3 Medium 128K' },
    { id: 'nvidia/nemotron-3-nano-30b-a3b', label: 'Nemotron 30B' },
  ]},
  { id: 'deepseek', label: 'DeepSeek', models: [
    { id: 'deepseek-chat', label: 'DeepSeek Chat' },
  ]},
];

export function QueryInputV2({ onSubmit, disabled }: QueryInputProps) {
  const [query, setQuery] = useState('');
  const [selectedProvider, setSelectedProvider] = useState('openrouter');
  const [selectedModel, setSelectedModel] = useState('deepseek/deepseek-chat-v3-0324:free');

  const currentProvider = providers.find(p => p.id === selectedProvider);
  const currentModels = currentProvider?.models || [];

  const handleProviderChange = (providerId: string) => {
    setSelectedProvider(providerId);
    const newProvider = providers.find(p => p.id === providerId);
    if (newProvider && newProvider.models.length > 0) {
      setSelectedModel(newProvider.models[0].id);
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
      <div className="flex gap-4 items-center flex-wrap">
        <div className="relative">
          <select
            value={selectedProvider}
            onChange={(e) => handleProviderChange(e.target.value)}
            className="appearance-none bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-foreground cursor-pointer input-glow pr-8"
          >
            {providers.map((p) => (
              <option key={p.id} value={p.id} className="bg-background">
                {p.label}
              </option>
            ))}
          </select>
          <ChevronDown size={16} className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground pointer-events-none" />
        </div>

        <div className="relative">
          <select
            value={selectedModel}
            onChange={(e) => setSelectedModel(e.target.value)}
            className="appearance-none bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-sm text-foreground cursor-pointer input-glow pr-8"
          >
            {currentModels.map((m) => (
              <option key={m.id} value={m.id} className="bg-background">
                {m.label}
              </option>
            ))}
          </select>
          <ChevronDown size={16} className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground pointer-events-none" />
        </div>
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
