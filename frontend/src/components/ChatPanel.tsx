import React, { useState, useRef, useEffect } from 'react';
import {
  Send,
  User,
  Bot,
  AlertCircle,
  Quote,
  ChevronDown,
  ChevronUp,
  Loader2
} from 'lucide-react';
import axios from 'axios';

export interface ChatPanelProps {
  provider: string;
  model: string;
  apiKey: string;
  temperature: number;
}

interface Message {
  role: 'user' | 'assistant';
  content: string;
  citations?: Array<{
    source: string;
    filename: string;
    content: string;
    similarity: number;
  }>;
  isError?: boolean;
}

export const ChatPanel: React.FC<ChatPanelProps> = ({
  provider,
  model,
  apiKey,
  temperature
}) => {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'assistant',
      content: 'Hello! I have fully indexed this document. Ask me anything about it, and I will answer strictly using the document context.'
    }
  ]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [expandedCitationIndex, setExpandedCitationIndex] = useState<string | null>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMessage = input.trim();
    setInput('');
    setMessages((prev) => [...prev, { role: 'user', content: userMessage }]);
    setIsLoading(true);

    try {
      const response = await axios.post('http://localhost:8000/chat', {
        message: userMessage,
        provider,
        model,
        api_key: apiKey || null,
        temperature,
        threshold: 0.35 // University RAG standard threshold
      });

      const { answer, citations } = response.data;
      
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: answer,
          citations: citations && citations.length > 0 ? citations : undefined
        }
      ]);
    } catch (err: any) {
      const errorMsg = err.response?.data?.detail || 'Failed to generate a response. Please check your model settings and API key.';
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: errorMsg,
          isError: true
        }
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const toggleCitation = (msgIndex: number, citationIndex: number) => {
    const key = `${msgIndex}-${citationIndex}`;
    setExpandedCitationIndex(expandedCitationIndex === key ? null : key);
  };

  return (
    <div className="glass rounded-2xl border border-slate-200/20 dark:border-slate-800/30 shadow-xl overflow-hidden flex flex-col h-[550px] animate-fadeIn">
      {/* Messages Panel */}
      <div className="flex-1 overflow-y-auto p-6 space-y-4">
        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`flex gap-3 max-w-[85%] ${
              msg.role === 'user' ? 'ml-auto flex-row-reverse' : 'mr-auto'
            }`}
          >
            {/* Avatar */}
            <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
              msg.role === 'user'
                ? 'bg-indigo-600 text-white'
                : msg.isError
                ? 'bg-rose-500/10 text-rose-500'
                : 'bg-slate-100 dark:bg-slate-800 text-indigo-400'
            }`}>
              {msg.role === 'user' ? <User className="w-4.5 h-4.5" /> : <Bot className="w-4.5 h-4.5" />}
            </div>

            {/* Bubble */}
            <div className="space-y-2">
              <div className={`px-4 py-3 rounded-2xl text-sm leading-relaxed ${
                msg.role === 'user'
                  ? 'bg-indigo-600 text-white rounded-tr-none'
                  : msg.isError
                  ? 'bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-450 rounded-tl-none'
                  : 'bg-slate-50 dark:bg-slate-900/60 text-slate-800 dark:text-slate-250 border border-slate-200/40 dark:border-slate-800/20 rounded-tl-none shadow-sm'
              }`}>
                {msg.content}
              </div>

              {/* Citations block */}
              {msg.citations && msg.citations.length > 0 && (
                <div className="mt-2 space-y-1.5 pl-1">
                  <p className="text-[11px] font-bold text-slate-400 dark:text-slate-500 uppercase tracking-wider">
                    Source Citations
                  </p>
                  <div className="flex flex-col gap-1.5">
                    {msg.citations.map((cite, cIdx) => {
                      const isExpanded = expandedCitationIndex === `${idx}-${cIdx}`;
                      return (
                        <div
                          key={cIdx}
                          className="text-xs bg-slate-100/50 dark:bg-slate-900/40 border border-slate-200/50 dark:border-slate-800/40 rounded-lg overflow-hidden transition-all duration-200"
                        >
                          <button
                            onClick={() => toggleCitation(idx, cIdx)}
                            className="w-full px-3 py-2 flex items-center justify-between text-left hover:bg-slate-100 dark:hover:bg-slate-800/50 transition-colors"
                          >
                            <span className="font-semibold text-slate-700 dark:text-slate-350">
                              📄 {cite.source}
                            </span>
                            <div className="flex items-center gap-2">
                              <span className="px-1.5 py-0.5 rounded bg-emerald-500/10 dark:bg-emerald-500/20 text-[10px] font-bold text-emerald-600 dark:text-emerald-400">
                                Match: {Math.round(cite.similarity * 100)}%
                              </span>
                              {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                            </div>
                          </button>
                          
                          {isExpanded && (
                            <div className="p-3 border-t border-slate-200/40 dark:border-slate-800/30 text-slate-650 dark:text-slate-400 bg-white/40 dark:bg-slate-950/20 flex gap-2">
                              <Quote className="w-4 h-4 text-indigo-400/50 flex-shrink-0 mt-0.5" />
                              <p className="italic leading-normal text-xs select-text">
                                "{cite.content}"
                              </p>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          </div>
        ))}

        {isLoading && (
          <div className="flex gap-3 max-w-[80%] mr-auto items-center animate-pulse">
            <div className="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-800 flex items-center justify-center text-indigo-400">
              <Bot className="w-4.5 h-4.5" />
            </div>
            <div className="bg-slate-50 dark:bg-slate-900/60 border border-slate-200/40 dark:border-slate-800/20 rounded-2xl rounded-tl-none px-4 py-3 text-sm text-slate-400 flex items-center gap-2">
              <Loader2 className="w-4.5 h-4.5 text-indigo-500 animate-spin" />
              Thinking...
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Bar */}
      <form onSubmit={handleSend} className="p-4 border-t border-slate-200/10 dark:border-slate-800/30 bg-slate-50/50 dark:bg-slate-900/40 flex gap-2">
        <input
          type="text"
          placeholder="Ask a question about this document..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={isLoading}
          className="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500/50 disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={!input.trim() || isLoading}
          className="p-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold transition-colors disabled:opacity-50 shadow-md shadow-indigo-500/20 flex items-center justify-center"
        >
          <Send className="w-4.5 h-4.5" />
        </button>
      </form>
    </div>
  );
};
