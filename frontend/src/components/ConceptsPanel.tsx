import React, { useState } from 'react';
import { BookOpen, Loader2, Sparkles, AlertCircle, Copy, Check, Info } from 'lucide-react';
import axios from 'axios';

export interface ConceptsPanelProps {
  provider: string;
  model: string;
  apiKey: string;
  temperature: number;
}

interface Concept {
  term: string;
  definition: string;
  source?: string;
}

export const ConceptsPanel: React.FC<ConceptsPanelProps> = ({
  provider,
  model,
  apiKey,
  temperature
}) => {
  const [rawText, setRawText] = useState<string | null>(null);
  const [concepts, setConcepts] = useState<Concept[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const parseConceptsText = (text: string): Concept[] => {
    const lines = text.split('\n');
    const list: Concept[] = [];
    
    for (let line of lines) {
      line = line.trim();
      if (!line) continue;
      
      // Match: • **Term**: Definition or - **Term**: Definition or * **Term**: Definition
      const match = line.match(/^[\u2022\-\*\d\.]*\s*\*\*(.*?)\*\*\s*:\s*(.*)$/);
      if (match) {
        const term = match[1].trim();
        let definition = match[2].trim();
        
        // Find source page reference if present, e.g. (Page X) or (Source: Page X)
        let source: string | undefined = undefined;
        const sourceMatch = definition.match(/\((Page \d+|Paragraph \d+|Source:.*?)\)/i);
        if (sourceMatch) {
          source = sourceMatch[1];
          definition = definition.replace(sourceMatch[0], '').trim();
        }
        
        list.push({ term, definition, source });
      } else {
        // Fallback split on colon if no bold stars found
        const cleanLine = line.replace(/^[\u2022\-\*\d\.]+\s*/, '').trim();
        const colonIdx = cleanLine.indexOf(':');
        if (colonIdx !== -1) {
          const term = cleanLine.substring(0, colonIdx).replace(/\*\*/g, '').trim();
          const definition = cleanLine.substring(colonIdx + 1).trim();
          list.push({ term, definition });
        }
      }
    }
    
    return list;
  };

  const handleGenerate = async () => {
    setIsLoading(true);
    setError(null);
    setConcepts([]);
    setRawText(null);

    try {
      const response = await axios.post('http://localhost:8000/key-concepts', {
        provider,
        model,
        api_key: apiKey || null,
        temperature
      });

      const text = response.data.key_concepts;
      setRawText(text);
      
      const parsed = parseConceptsText(text);
      setConcepts(parsed);
    } catch (err: any) {
      const msg = err.response?.data?.detail || 'Failed to extract key concepts. Please check your model settings.';
      setError(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleCopy = () => {
    if (!rawText) return;
    navigator.clipboard.writeText(rawText);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="glass rounded-2xl p-6 border border-slate-200/20 dark:border-slate-800/30 shadow-xl min-h-[300px] flex flex-col justify-center animate-fadeIn">
      {concepts.length === 0 && !isLoading && (
        <div className="text-center max-w-md mx-auto py-8">
          <div className="p-4 rounded-full bg-amber-500/10 text-amber-500 dark:text-amber-400 inline-block mb-4">
            <BookOpen className="w-8 h-8" />
          </div>
          <h3 className="font-semibold text-slate-800 dark:text-slate-100 text-lg mb-2">
            Extract Key Concepts
          </h3>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">
            Click the button below to extract important academic terms, definitions, and core concepts directly from the document.
          </p>
          <button
            onClick={handleGenerate}
            className="px-6 py-3 rounded-xl bg-amber-600 hover:bg-amber-700 text-white font-semibold shadow-md shadow-amber-500/15 hover:shadow-lg transition-all flex items-center justify-center gap-2 mx-auto"
          >
            <Sparkles className="w-4 h-4" />
            Extract Concepts
          </button>
        </div>
      )}

      {isLoading && (
        <div className="text-center py-12 flex flex-col items-center justify-center">
          <Loader2 className="w-10 h-10 text-amber-500 animate-spin mb-4" />
          <h4 className="font-semibold text-slate-800 dark:text-slate-100 mb-1">
            Analyzing text semantics...
          </h4>
          <p className="text-xs text-slate-400 dark:text-slate-500">
            Generating definitions and parsing terms.
          </p>
        </div>
      )}

      {concepts.length > 0 && (
        <div className="space-y-6 animate-fadeIn">
          <div className="flex items-center justify-between border-b border-slate-200/10 dark:border-slate-800/30 pb-3">
            <h3 className="font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
              <BookOpen className="w-5 h-5 text-amber-500" />
              Key Concepts & Definitions
            </h3>
            <div className="flex gap-2">
              <button
                onClick={handleCopy}
                className="p-2 rounded-lg bg-slate-100 dark:bg-slate-850 hover:bg-slate-200 dark:hover:bg-slate-750 text-slate-500 dark:text-slate-455 hover:text-slate-800 dark:hover:text-slate-250 transition-all flex items-center gap-1.5 text-xs font-semibold"
                title="Copy Raw Concepts"
              >
                {copied ? <Check className="w-4 h-4 text-emerald-500" /> : <Copy className="w-4 h-4" />}
                {copied ? 'Copied!' : 'Copy Raw'}
              </button>
              <button
                onClick={handleGenerate}
                className="px-3 py-1.5 rounded-lg bg-amber-500/10 hover:bg-amber-500/20 text-amber-600 dark:text-amber-400 text-xs font-semibold transition-all"
              >
                Re-extract
              </button>
            </div>
          </div>

          {/* Cards Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {concepts.map((concept, idx) => (
              <div
                key={idx}
                className="p-5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200/40 dark:border-slate-800/40 hover:border-amber-500/30 hover:shadow-lg dark:hover:shadow-amber-500/2 transition-all duration-300 flex flex-col justify-between"
              >
                <div className="space-y-2">
                  <h4 className="font-bold text-slate-800 dark:text-slate-100 text-base">
                    {concept.term}
                  </h4>
                  <p className="text-sm text-slate-600 dark:text-slate-350 leading-relaxed select-text">
                    {concept.definition}
                  </p>
                </div>
                
                {concept.source && (
                  <div className="mt-4 flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                    <Info className="w-3.5 h-3.5 text-indigo-400" />
                    Source: {concept.source}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {error && (
        <div className="mt-4 p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-455 text-sm flex items-start gap-2.5 animate-fadeIn">
          <AlertCircle className="w-4.5 h-4.5 mt-0.5 flex-shrink-0" />
          <div>
            <p className="font-semibold">Concepts Extraction Failed</p>
            <p className="opacity-90">{error}</p>
          </div>
        </div>
      )}
    </div>
  );
};
