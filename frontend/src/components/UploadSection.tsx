import React, { useState, useRef } from 'react';
import { Upload, FileText, CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';
import axios from 'axios';

export interface UploadSectionProps {
  onUploadSuccess: (metadata: { filename: string; file_size: number; chunk_count: number }) => void;
  isUploading: boolean;
  setIsUploading: (u: boolean) => void;
  onClear: () => void;
  currentDocument: { filename: string; file_size: number; chunk_count: number } | null;
}

export const UploadSection: React.FC<UploadSectionProps> = ({
  onUploadSuccess,
  isUploading,
  setIsUploading,
  onClear,
  currentDocument
}) => {
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [indexingStep, setIndexingStep] = useState<number>(0); // 0 = idle, 1 = uploading, 2 = parsing, 3 = indexing, 4 = success
  const fileInputRef = useRef<HTMLInputElement>(null);

  const validateFile = (file: File): boolean => {
    setError(null);
    const allowedExtensions = ['pdf', 'docx', 'txt'];
    const extension = file.name.split('.').pop()?.toLowerCase() || '';
    
    if (!allowedExtensions.includes(extension)) {
      setError(`Unsupported file format (.${extension}). Please upload PDF, DOCX, or TXT.`);
      return false;
    }

    if (file.size > 10 * 1024 * 1024) {
      setError('File size exceeds the 10 MB limit. Please upload a smaller file.');
      return false;
    }

    return true;
  };

  const handleUpload = async (file: File) => {
    if (!validateFile(file)) return;

    setIsUploading(true);
    setError(null);
    setIndexingStep(1); // Uploading

    const formData = new FormData();
    formData.append('file', file);

    try {
      // Simulate step transitions for smooth UI feedback during fast processing
      setTimeout(() => setIndexingStep(2), 800); // Parsing text
      setTimeout(() => setIndexingStep(3), 1600); // Embeddings & FAISS

      const response = await axios.post('http://localhost:8000/upload', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      setIndexingStep(4); // Success
      setTimeout(() => {
        onUploadSuccess(response.data);
        setIsUploading(false);
      }, 500);
    } catch (err: any) {
      setIsUploading(false);
      setIndexingStep(0);
      const msg = err.response?.data?.detail || 'An error occurred during upload. Please try again.';
      setError(msg);
    }
  };

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleUpload(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      handleUpload(e.target.files[0]);
    }
  };

  const onButtonClick = () => {
    fileInputRef.current?.click();
  };

  return (
    <div className="w-full">
      {!currentDocument && !isUploading && (
        <div
          onDragEnter={handleDrag}
          onDragOver={handleDrag}
          onDragLeave={handleDrag}
          onDrop={handleDrop}
          onClick={onButtonClick}
          className={`relative group cursor-pointer border-2 border-dashed rounded-2xl p-8 text-center transition-all duration-300 flex flex-col items-center justify-center min-h-[200px] bg-slate-50/50 hover:bg-slate-50 dark:bg-slate-900/40 dark:hover:bg-slate-900/60 ${
            dragActive
              ? 'border-indigo-500 bg-indigo-50/30 dark:bg-indigo-950/20'
              : 'border-slate-300 dark:border-slate-800 hover:border-indigo-400 dark:hover:border-indigo-600'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            className="hidden"
            accept=".pdf,.docx,.txt"
            onChange={handleFileChange}
          />
          
          <div className="p-4 rounded-full bg-indigo-50 dark:bg-indigo-950/40 text-indigo-500 dark:text-indigo-400 group-hover:scale-110 transition-transform duration-300 mb-4">
            <Upload className="w-8 h-8" />
          </div>

          <h3 className="font-medium text-slate-800 dark:text-slate-200 mb-1">
            Drag and drop your file here, or <span className="text-indigo-500 dark:text-indigo-400 font-semibold group-hover:underline">browse</span>
          </h3>
          <p className="text-xs text-slate-400 dark:text-slate-500 mt-1">
            Supports PDF, DOCX, TXT up to 10 MB
          </p>
        </div>
      )}

      {/* Uploading / Processing Stage */}
      {isUploading && (
        <div className="glass border border-slate-200/20 dark:border-slate-800/30 rounded-2xl p-6 shadow-xl flex flex-col items-center text-center animate-fadeIn">
          <Loader2 className="w-10 h-10 text-indigo-500 animate-spin mb-4" />
          <h4 className="font-semibold text-slate-800 dark:text-slate-100 mb-4">
            Processing and Indexing Document...
          </h4>
          
          <div className="w-full max-w-md space-y-3 text-left">
            <div className="flex items-center justify-between text-sm">
              <span className="flex items-center gap-2">
                {indexingStep >= 2 ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                ) : (
                  <Loader2 className="w-4 h-4 text-indigo-500 animate-spin" />
                )}
                <span className={indexingStep >= 2 ? 'text-slate-400 line-through dark:text-slate-500' : 'text-slate-700 dark:text-slate-200 font-medium'}>
                  Uploading document file
                </span>
              </span>
            </div>

            <div className="flex items-center justify-between text-sm">
              <span className="flex items-center gap-2">
                {indexingStep >= 3 ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                ) : indexingStep === 2 ? (
                  <Loader2 className="w-4 h-4 text-indigo-500 animate-spin" />
                ) : (
                  <div className="w-4 h-4 rounded-full border border-slate-300 dark:border-slate-700" />
                )}
                <span className={indexingStep >= 3 ? 'text-slate-400 line-through dark:text-slate-500' : indexingStep === 2 ? 'text-slate-700 dark:text-slate-200 font-medium' : 'text-slate-400 dark:text-slate-600'}>
                  Extracting document text content
                </span>
              </span>
            </div>

            <div className="flex items-center justify-between text-sm">
              <span className="flex items-center gap-2">
                {indexingStep >= 4 ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                ) : indexingStep === 3 ? (
                  <Loader2 className="w-4 h-4 text-indigo-500 animate-spin" />
                ) : (
                  <div className="w-4 h-4 rounded-full border border-slate-300 dark:border-slate-700" />
                )}
                <span className={indexingStep >= 4 ? 'text-slate-400 line-through dark:text-slate-500' : indexingStep === 3 ? 'text-slate-700 dark:text-slate-200 font-medium' : 'text-slate-400 dark:text-slate-600'}>
                  Generating vector embeddings and building FAISS index
                </span>
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Success Banner */}
      {currentDocument && (
        <div className="glass border border-slate-200/20 dark:border-slate-800/30 rounded-2xl p-6 shadow-xl text-center animate-fadeIn">
          <div className="inline-flex items-center justify-center p-3 rounded-full bg-emerald-500/10 text-emerald-500 dark:text-emerald-400 mb-4">
            <CheckCircle2 className="w-8 h-8" />
          </div>
          
          <div className="space-y-1 mb-4">
            <p className="text-emerald-500 dark:text-emerald-400 font-semibold text-sm flex items-center justify-center gap-1.5">
              <span>✓</span> Document uploaded successfully
            </p>
            <p className="text-emerald-500 dark:text-emerald-400 font-semibold text-sm flex items-center justify-center gap-1.5">
              <span>✓</span> Document indexed successfully
            </p>
            <p className="text-emerald-500 dark:text-emerald-400 font-semibold text-sm flex items-center justify-center gap-1.5">
              <span>✓</span> Ready for analysis
            </p>
          </div>

          <h4 className="font-semibold text-slate-800 dark:text-slate-100 text-lg mb-4">
            "What would you like to do with this document?"
          </h4>

          <div className="flex items-center justify-center gap-3">
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800/60 text-slate-600 dark:text-slate-300 text-sm">
              <FileText className="w-4 h-4 text-indigo-400" />
              <span className="font-medium truncate max-w-[150px]">{currentDocument.filename}</span>
            </div>
            <button
              onClick={onClear}
              className="text-xs font-semibold text-red-500 hover:text-red-600 dark:text-red-400 dark:hover:text-red-300 hover:underline transition-colors"
            >
              Clear Document
            </button>
          </div>
        </div>
      )}

      {/* Error Output */}
      {error && (
        <div className="mt-4 p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-sm flex items-start gap-2.5 animate-fadeIn">
          <AlertCircle className="w-4.5 h-4.5 mt-0.5 flex-shrink-0" />
          <div>
            <p className="font-medium">Upload failed</p>
            <p className="opacity-90">{error}</p>
          </div>
        </div>
      )}
    </div>
  );
};
