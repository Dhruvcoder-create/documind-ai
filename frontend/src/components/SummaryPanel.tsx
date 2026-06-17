import React, { useState } from 'react';
import { FileText, Loader2, Sparkles, AlertCircle, Copy, Check } from 'lucide-react';
import axios from 'axios';

export interface SummaryPanelProps {
  provider: string;
  model: string;
  apiKey: string;
  temperature: number;
}

export const SummaryPanel: React.FC<SummaryPanelProps> = ({
  provider,
  model,
  apiKey,
  temperature
}) => {
  const [summary, setSummary] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const handleGenerate = async () => {
    setIsLoading(true);
    setError(null);
    setSummary(null);

    try {
      const response = await axios.post('http://localhost:8000/summary', {
        provider,
        model,
        api_key: apiKey || null,
        temperature
      });

      setSummary(response.data.summary);
    } catch (err: any) {
      const msg = err.response?.data?.detail || 'Failed to generate summary. Please check your model settings.';
      setError(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleCopy = () => {
    if (!summary) return;
    navigator.clipboard.writeText(summary);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="glass rounded-2xl p-6 border border-slate-200/20 dark:border-slate-800/30 shadow-xl min-h-[300px] flex flex-col justify-center animate-fadeIn">
      {!summary && !isLoading && (
        <div className="text-center max-w-md mx-auto py-8">
          <div className="p-4 rounded-full bg-emerald-500/10 text-emerald-500 dark:text-emerald-400 inline-block mb-4">
            <FileText className="w-8 h-8" />
          </div>
          <h3 className="font-semibold text-slate-800 dark:text-slate-100 text-lg mb-2">
            Generate Document Summary
          </h3>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">
            Click the button below to generate a structured, bullet-point summary based strictly on the extracted content of your document.
          </p>
          <button
            onClick={handleGenerate}
            className="px-6 py-3 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold shadow-md shadow-emerald-500/15 hover:shadow-lg transition-all flex items-center justify-center gap-2 mx-auto"
          >
            <Sparkles className="w-4 h-4" />
            Generate Summary
          </button>
        </div>
      )}

      {isLoading && (
        <div className="text-center py-12 flex flex-col items-center justify-center">
          <Loader2 className="w-10 h-10 text-emerald-500 animate-spin mb-4" />
          <h4 className="font-semibold text-slate-800 dark:text-slate-100 mb-1">
            Analyzing document structure...
          </h4>
          <p className="text-xs text-slate-400 dark:text-slate-500">
            This may take 15-30 seconds depending on the model speed.
          </p>
        </div>
      )}

      {summary && (
        <div className="space-y-4 animate-fadeIn">
          <div className="flex items-center justify-between border-b border-slate-200/10 dark:border-slate-800/30 pb-3">
            <h3 className="font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
              <FileText className="w-5 h-5 text-emerald-500" />
              Document Summary
            </h3>
            <div className="flex gap-2">
              <button
                onClick={handleCopy}
                className="p-2 rounded-lg bg-slate-100 dark:bg-slate-850 hover:bg-slate-200 dark:hover:bg-slate-750 text-slate-500 dark:text-slate-450 hover:text-slate-800 dark:hover:text-slate-200 transition-all flex items-center gap-1.5 text-xs font-semibold"
                title="Copy Summary"
              >
                {copied ? <Check className="w-4 h-4 text-emerald-500" /> : <Copy className="w-4 h-4" />}
                {copied ? 'Copied!' : 'Copy'}
              </button>
              <button
                onClick={handleGenerate}
                className="px-3 py-1.5 rounded-lg bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-xs font-semibold transition-all"
              >
                Regenerate
              </button>
            </div>
          </div>

          <div className="prose dark:prose-invert max-w-none text-slate-700 dark:text-slate-300 text-sm leading-relaxed whitespace-pre-wrap select-text bg-slate-50/50 dark:bg-slate-900/30 rounded-xl p-4 border border-slate-200/40 dark:border-slate-800/10">
            {summary}
          </div>
        </div>
      )}

      {error && (
        <div className="mt-4 p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-450 text-sm flex items-start gap-2.5 animate-fadeIn">
          <AlertCircle className="w-4.5 h-4.5 mt-0.5 flex-shrink-0" />
          <div>
            <p className="font-semibold">Summary Generation Failed</p>
            <p className="opacity-90">{error}</p>
          </div>
        </div>
      )}
    </div>
  );
};
