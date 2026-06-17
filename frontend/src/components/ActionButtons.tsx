import React from 'react';
import { HelpCircle, FileSpreadsheet, Key } from 'lucide-react';

export interface ActionButtonsProps {
  activeTab: 'chat' | 'summary' | 'concepts' | null;
  setActiveTab: (tab: 'chat' | 'summary' | 'concepts') => void;
  isDisabled: boolean;
}

export const ActionButtons: React.FC<ActionButtonsProps> = ({
  activeTab,
  setActiveTab,
  isDisabled
}) => {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 w-full">
      {/* Ask Questions */}
      <button
        disabled={isDisabled}
        onClick={() => setActiveTab('chat')}
        className={`relative flex items-center justify-center gap-3 px-6 py-4 rounded-2xl font-semibold text-sm transition-all duration-300 ${
          isDisabled
            ? 'bg-slate-100 dark:bg-slate-900/40 text-slate-400 dark:text-slate-600 border border-slate-200/50 dark:border-slate-800/40 cursor-not-allowed'
            : activeTab === 'chat'
            ? 'bg-indigo-600 text-white border border-indigo-500 shadow-lg shadow-indigo-500/30 scale-[1.02]'
            : 'bg-white dark:bg-slate-900 text-slate-750 dark:text-slate-200 border border-slate-200 dark:border-slate-800 hover:border-indigo-400 dark:hover:border-indigo-500/50 hover:shadow-md dark:hover:shadow-indigo-500/5'
        }`}
      >
        <HelpCircle className={`w-5 h-5 ${isDisabled ? 'text-slate-400 dark:text-slate-600' : activeTab === 'chat' ? 'text-white' : 'text-indigo-500'}`} />
        <span>Ask Questions</span>
        {!isDisabled && activeTab !== 'chat' && (
          <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-indigo-500 animate-pulse" />
        )}
      </button>

      {/* Generate Summary */}
      <button
        disabled={isDisabled}
        onClick={() => setActiveTab('summary')}
        className={`relative flex items-center justify-center gap-3 px-6 py-4 rounded-2xl font-semibold text-sm transition-all duration-300 ${
          isDisabled
            ? 'bg-slate-100 dark:bg-slate-900/40 text-slate-400 dark:text-slate-600 border border-slate-200/50 dark:border-slate-800/40 cursor-not-allowed'
            : activeTab === 'summary'
            ? 'bg-emerald-600 text-white border border-emerald-500 shadow-lg shadow-emerald-500/30 scale-[1.02]'
            : 'bg-white dark:bg-slate-900 text-slate-750 dark:text-slate-200 border border-slate-200 dark:border-slate-800 hover:border-emerald-400 dark:hover:border-emerald-500/50 hover:shadow-md dark:hover:shadow-emerald-500/5'
        }`}
      >
        <FileSpreadsheet className={`w-5 h-5 ${isDisabled ? 'text-slate-400 dark:text-slate-600' : activeTab === 'summary' ? 'text-white' : 'text-emerald-500'}`} />
        <span>Generate Summary</span>
        {!isDisabled && activeTab !== 'summary' && (
          <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
        )}
      </button>

      {/* Key Concepts */}
      <button
        disabled={isDisabled}
        onClick={() => setActiveTab('concepts')}
        className={`relative flex items-center justify-center gap-3 px-6 py-4 rounded-2xl font-semibold text-sm transition-all duration-300 ${
          isDisabled
            ? 'bg-slate-100 dark:bg-slate-900/40 text-slate-400 dark:text-slate-600 border border-slate-200/50 dark:border-slate-800/40 cursor-not-allowed'
            : activeTab === 'concepts'
            ? 'bg-amber-600 text-white border border-amber-500 shadow-lg shadow-amber-500/30 scale-[1.02]'
            : 'bg-white dark:bg-slate-900 text-slate-750 dark:text-slate-200 border border-slate-200 dark:border-slate-800 hover:border-amber-400 dark:hover:border-amber-500/50 hover:shadow-md dark:hover:shadow-amber-500/5'
        }`}
      >
        <Key className={`w-5 h-5 ${isDisabled ? 'text-slate-400 dark:text-slate-600' : activeTab === 'concepts' ? 'text-white' : 'text-amber-500'}`} />
        <span>Key Concepts</span>
        {!isDisabled && activeTab !== 'concepts' && (
          <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-amber-500 animate-pulse" />
        )}
      </button>
    </div>
  );
};
