import React, { useState } from 'react';
import { Settings, Key, Sliders, Cpu } from 'lucide-react';

export interface ProviderSelectorProps {
  provider: string;
  setProvider: (p: string) => void;
  model: string;
  setModel: (m: string) => void;
  apiKey: string;
  setApiKey: (k: string) => void;
  temperature: number;
  setTemperature: (t: number) => void;
}

const PROVIDERS = [
  { id: 'ollama', name: 'Ollama (Local)' },
  { id: 'gemini', name: 'Google Gemini' },
  { id: 'openai', name: 'OpenAI' },
  { id: 'openrouter', name: 'OpenRouter' }
];

const PRESET_MODELS: Record<string, string[]> = {
  ollama: ['llama3.2:3b', 'llama3:latest', 'qwen3:4b'],
  gemini: ['gemini-2.5-flash'],
  openai: ['gpt-4o-mini'],
  openrouter: ['google/gemini-2.5-flash', 'openai/gpt-4o-mini', 'meta-llama/llama-3.2-3b-instruct:free']
};

export const ProviderSelector: React.FC<ProviderSelectorProps> = ({
  provider,
  setProvider,
  model,
  setModel,
  apiKey,
  setApiKey,
  temperature,
  setTemperature
}) => {
  const [showConfig, setShowConfig] = useState(false);
  const [customModel, setCustomModel] = useState('');

  const handleProviderChange = (newProvider: string) => {
    setProvider(newProvider);
    const defaults = PRESET_MODELS[newProvider] || [];
    if (defaults.length > 0) {
      setModel(defaults[0]);
    } else {
      setModel('');
    }
  };

  const isApiProvider = provider !== 'ollama';

  return (
    <div className="glass rounded-2xl p-6 border border-slate-200/20 dark:border-slate-800/30 shadow-xl transition-all duration-300">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Cpu className="w-5 h-5 text-indigo-400" />
          <h3 className="font-semibold text-slate-800 dark:text-slate-100">LLM Configuration</h3>
        </div>
        <button
          onClick={() => setShowConfig(!showConfig)}
          className="p-2 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300 transition-colors"
          title="Toggle Advanced Settings"
        >
          <Settings className="w-4 h-4" />
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Provider Select */}
        <div>
          <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
            Provider
          </label>
          <select
            value={provider}
            onChange={(e) => handleProviderChange(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
          >
            {PROVIDERS.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>

        {/* Model Select / Input */}
        <div>
          <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
            Model
          </label>
          <div className="relative">
            <select
              value={PRESET_MODELS[provider]?.includes(model) ? model : 'custom'}
              onChange={(e) => {
                if (e.target.value === 'custom') {
                  setModel(customModel || 'custom-model');
                } else {
                  setModel(e.target.value);
                }
              }}
              className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
            >
              {PRESET_MODELS[provider]?.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
              <option value="custom">Custom Model...</option>
            </select>
          </div>
        </div>
      </div>

      {/* Custom Model Input if Custom is selected */}
      {!PRESET_MODELS[provider]?.includes(model) && (
        <div className="mt-3">
          <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
            Custom Model Name
          </label>
          <input
            type="text"
            placeholder="e.g. qwen2.5:1.5b"
            value={model === 'custom-model' ? '' : model}
            onChange={(e) => {
              setCustomModel(e.target.value);
              setModel(e.target.value || 'custom-model');
            }}
            className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500/50"
          />
        </div>
      )}

      {/* API Key Field (API Providers Only) */}
      {isApiProvider && (
        <div className="mt-4 animate-fadeIn">
          <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1 flex items-center gap-1">
            <Key className="w-3.5 h-3.5" /> API Key
            <span className="text-slate-400 dark:text-slate-500 font-normal">
              (Optional if set in backend env)
            </span>
          </label>
          <input
            type="password"
            placeholder="Enter API key for this session..."
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 text-sm"
          />
        </div>
      )}

      {/* Advanced Config Dropdown */}
      {showConfig && (
        <div className="mt-4 pt-4 border-t border-slate-200/10 dark:border-slate-800/40 grid grid-cols-1 gap-3 animate-fadeIn">
          <div>
            <label className="block text-xs font-medium text-slate-500 dark:text-slate-400 mb-1 flex items-center justify-between">
              <span className="flex items-center gap-1">
                <Sliders className="w-3.5 h-3.5" /> Temperature
              </span>
              <span className="font-semibold text-slate-700 dark:text-slate-200">{temperature}</span>
            </label>
            <input
              type="range"
              min="0"
              max="1"
              step="0.1"
              value={temperature}
              onChange={(e) => setTemperature(parseFloat(e.target.value))}
              className="w-full accent-indigo-500 cursor-pointer h-1.5 bg-slate-200 dark:bg-slate-800 rounded-lg"
            />
            <div className="flex justify-between text-[10px] text-slate-400 mt-1">
              <span>Precise</span>
              <span>Creative</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
