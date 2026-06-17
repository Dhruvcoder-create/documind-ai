import React, { useState, useEffect } from 'react';
import { ProviderSelector } from './components/ProviderSelector';
import { UploadSection } from './components/UploadSection';
import { DocumentInfoCard } from './components/DocumentInfoCard';
import { ActionButtons } from './components/ActionButtons';
import { ChatPanel } from './components/ChatPanel';
import { SummaryPanel } from './components/SummaryPanel';
import { ConceptsPanel } from './components/ConceptsPanel';
import {
  Brain,
  Sun,
  Moon,
  FileQuestion,
  HelpCircle,
  MessageSquare,
  Sparkles
} from 'lucide-react';
import axios from 'axios';

interface DocumentMetadata {
  filename: string;
  file_size: number;
  chunk_count: number;
}

export const App: React.FC = () => {
  // LLM Config states
  const [provider, setProvider] = useState<string>('ollama');
  const [model, setModel] = useState<string>('llama3.2:3b');
  const [apiKey, setApiKey] = useState<string>('');
  const [temperature, setTemperature] = useState<number>(0.2);

  // Document states
  const [currentDocument, setCurrentDocument] = useState<DocumentMetadata | null>(null);
  const [isUploading, setIsUploading] = useState<boolean>(false);

  // Active workspace tab
  const [activeTab, setActiveTab] = useState<'chat' | 'summary' | 'concepts' | null>(null);

  // Dark/Light theme state
  const [isDarkMode, setIsDarkMode] = useState<boolean>(true);

  // Initialize theme
  useEffect(() => {
    if (isDarkMode) {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  }, [isDarkMode]);

  // Clean document index on backend when clearing
  const handleClearDocument = async () => {
    try {
      await axios.post('http://localhost:8000/clear');
    } catch (err) {
      console.error('Failed to clear files on backend:', err);
    } finally {
      setCurrentDocument(null);
      setActiveTab(null);
    }
  };

  const handleUploadSuccess = (metadata: DocumentMetadata) => {
    setCurrentDocument(metadata);
    setActiveTab(null); // Wait for user choice, don't auto-open
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-800 dark:text-slate-100 bg-dot-grid mesh-bg transition-colors duration-300">
      
      {/* Navbar header */}
      <header className="border-b border-slate-200/40 dark:border-slate-800/40 bg-white/40 dark:bg-slate-950/40 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 text-white shadow-md shadow-indigo-500/20">
              <Brain className="w-6 h-6 animate-pulse" />
            </div>
            <div>
              <span className="font-extrabold text-lg bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 bg-clip-text text-transparent">
                DocuMind AI
              </span>
              <span className="hidden sm:inline-block ml-2 text-[10px] uppercase font-black tracking-widest px-2 py-0.5 rounded bg-indigo-500/10 text-indigo-500">
                RAG DEMO
              </span>
            </div>
          </div>
          
          <div className="flex items-center gap-2">
            <button
              onClick={() => setIsDarkMode(!isDarkMode)}
              className="p-2 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-850 text-slate-500 dark:text-slate-400 transition-all shadow-sm"
              title={isDarkMode ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
            >
              {isDarkMode ? <Sun className="w-4.5 h-4.5" /> : <Moon className="w-4.5 h-4.5" />}
            </button>
          </div>
        </div>
      </header>

      {/* Main Grid Workspace */}
      <main className="max-w-6xl mx-auto px-4 py-8">
        
        {/* Sub-header title info */}
        <div className="text-center sm:text-left mb-8">
          <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
            AI-Powered Document Intelligence
          </h2>
          <p className="text-slate-500 dark:text-slate-405 mt-2 max-w-xl">
            Upload your lecture notes, documents, or textbooks in PDF, DOCX, or TXT format and query them locally using local embeddings and FAISS search.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          
          {/* Left Panel: Configuration & Document Input */}
          <section className="lg:col-span-5 space-y-6">
            
            {/* LLM Provider Selection */}
            <ProviderSelector
              provider={provider}
              setProvider={setProvider}
              model={model}
              setModel={setModel}
              apiKey={apiKey}
              setApiKey={setApiKey}
              temperature={temperature}
              setTemperature={setTemperature}
            />

            {/* Document Upload Area */}
            <div className="glass rounded-2xl p-6 border border-slate-200/20 dark:border-slate-800/30 shadow-xl space-y-4">
              <h3 className="font-semibold text-slate-800 dark:text-slate-100 flex items-center gap-2">
                <Brain className="w-4.5 h-4.5 text-indigo-400" />
                Document Vector Index
              </h3>
              <UploadSection
                onUploadSuccess={handleUploadSuccess}
                isUploading={isUploading}
                setIsUploading={setIsUploading}
                onClear={handleClearDocument}
                currentDocument={currentDocument}
              />
            </div>

          </section>

          {/* Right Panel: Action selector & results workspace */}
          <section className="lg:col-span-7 space-y-6">
            
            {/* Action Buttons Panel */}
            <ActionButtons
              activeTab={activeTab}
              setActiveTab={setActiveTab}
              isDisabled={!currentDocument || isUploading}
            />

            {/* Display/Output Area */}
            <div className="min-h-[350px]">
              {/* Idle status - before document upload */}
              {!currentDocument && !isUploading && (
                <div className="glass border border-slate-200/20 dark:border-slate-800/30 rounded-2xl p-8 text-center flex flex-col items-center justify-center min-h-[350px] shadow-xl animate-fadeIn">
                  <div className="p-4 rounded-full bg-slate-100 dark:bg-slate-900/60 text-slate-400 dark:text-slate-600 mb-4">
                    <FileQuestion className="w-8 h-8" />
                  </div>
                  <h4 className="font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    No Document Indexed
                  </h4>
                  <p className="text-sm text-slate-400 dark:text-slate-500 max-w-xs">
                    Please upload a PDF, DOCX, or TXT document on the left to initialize the RAG vector index.
                  </p>
                </div>
              )}

              {/* Ready status - after indexing, before choosing an action */}
              {currentDocument && !activeTab && !isUploading && (
                <div className="glass border border-slate-200/20 dark:border-slate-800/30 rounded-2xl p-8 text-center flex flex-col items-center justify-center min-h-[350px] shadow-xl animate-fadeIn">
                  <div className="p-4 rounded-full bg-indigo-500/10 text-indigo-500 dark:text-indigo-400 mb-4 animate-bounce">
                    <Sparkles className="w-8 h-8" />
                  </div>
                  <h4 className="font-bold text-slate-800 dark:text-slate-100 text-lg mb-2">
                    Document Ready for Analysis!
                  </h4>
                  <p className="text-sm text-slate-500 dark:text-slate-400 max-w-sm mb-6">
                    "Your document has been successfully indexed. What would you like to do with it?"
                  </p>
                  <div className="flex flex-col sm:flex-row gap-3 w-full max-w-xs sm:max-w-md">
                    <button
                      onClick={() => setActiveTab('chat')}
                      className="flex-1 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-md transition-colors flex items-center justify-center gap-1.5"
                    >
                      <MessageSquare className="w-3.5 h-3.5" />
                      Ask Questions
                    </button>
                    <button
                      onClick={() => setActiveTab('summary')}
                      className="flex-1 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs shadow-md transition-colors flex items-center justify-center gap-1.5"
                    >
                      <Brain className="w-3.5 h-3.5" />
                      Generate Summary
                    </button>
                  </div>
                </div>
              )}

              {/* Chat Panel view */}
              {activeTab === 'chat' && currentDocument && (
                <ChatPanel
                  provider={provider}
                  model={model}
                  apiKey={apiKey}
                  temperature={temperature}
                />
              )}

              {/* Summary view */}
              {activeTab === 'summary' && currentDocument && (
                <SummaryPanel
                  provider={provider}
                  model={model}
                  apiKey={apiKey}
                  temperature={temperature}
                />
              )}

              {/* Key Concepts view */}
              {activeTab === 'concepts' && currentDocument && (
                <ConceptsPanel
                  provider={provider}
                  model={model}
                  apiKey={apiKey}
                  temperature={temperature}
                />
              )}
            </div>

          </section>

        </div>
      </main>

      {/* Footer info */}
      <footer className="border-t border-slate-200/20 dark:border-slate-850 py-6 mt-16 text-center text-xs text-slate-400 dark:text-slate-600">
        <p>© 2026 DocuMind AI. Built as a University RAG Project.</p>
        <p className="mt-1 opacity-75">Uses sentence-transformers (all-MiniLM-L6-v2) & FAISS vector search.</p>
      </footer>
    </div>
  );
};

export default App;
