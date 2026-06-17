import React from 'react';
import { FileText, Database, Layers, Trash2 } from 'lucide-react';

export interface DocumentInfoCardProps {
  filename: string;
  fileSize: number;
  chunkCount: number;
  onClear: () => void;
}

export const DocumentInfoCard: React.FC<DocumentInfoCardProps> = ({
  filename,
  fileSize,
  chunkCount,
  onClear
}) => {
  const formatBytes = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  return (
    <div className="glass rounded-2xl p-6 border border-slate-200/20 dark:border-slate-800/30 shadow-xl flex flex-col md:flex-row md:items-center justify-between gap-4 animate-fadeIn">
      <div className="flex items-start gap-4">
        <div className="p-3.5 rounded-xl bg-indigo-500/10 text-indigo-500 dark:text-indigo-400">
          <FileText className="w-6 h-6" />
        </div>
        
        <div>
          <h4 className="font-semibold text-slate-800 dark:text-slate-100 text-lg leading-tight truncate max-w-[280px] md:max-w-[400px]">
            {filename}
          </h4>
          
          <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-xs text-slate-500 dark:text-slate-400">
            <span className="flex items-center gap-1.5">
              <Database className="w-3.5 h-3.5 text-indigo-400" />
              {formatBytes(fileSize)}
            </span>
            <span className="flex items-center gap-1.5">
              <Layers className="w-3.5 h-3.5 text-emerald-400" />
              {chunkCount} text chunks indexed
            </span>
          </div>
        </div>
      </div>

      <button
        onClick={onClear}
        className="flex items-center justify-center gap-2 px-4 py-2 rounded-xl border border-rose-500/30 hover:border-rose-500 text-rose-500 hover:bg-rose-500/10 dark:border-rose-500/20 dark:hover:border-rose-500/40 text-sm font-semibold transition-all duration-200"
      >
        <Trash2 className="w-4 h-4" />
        Clear Document
      </button>
    </div>
  );
};
