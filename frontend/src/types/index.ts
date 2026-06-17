export interface User {
  id: number;
  email: string;
  created_at: string;
}

export interface Document {
  id: number;
  filename: string;
  file_size: number;
  chunk_count: number;
  created_at: string;
}

export interface Citation {
  document_id: number;
  filename: string;
  content: string;
  similarity_score: number;
  confidence_score: number;
  chunk_id: number;
}

export interface Message {
  id: number;
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  created_at: string;
}

export interface Conversation {
  id: number;
  title: string;
  created_at: string;
}

export interface Setting {
  provider: 'openai' | 'gemini' | 'openrouter';
  model_name: string;
  api_key_masked: string;
  temperature: number;
  retrieval_threshold: number;
}

export interface DocumentQueryCount {
  document_id: number;
  filename: string;
  query_count: number;
}

export interface AnalyticsSummary {
  total_documents: number;
  total_chunks: number;
  total_embeddings: number;
  questions_asked: number;
  average_confidence_score: number;
  most_queried_documents: DocumentQueryCount[];
  upload_statistics: { date: string; count: number }[];
}

export interface QuizQuestion {
  id: number;
  type: 'mcq' | 'tf' | 'short';
  question: string;
  options?: string[];
  correct_answer: string;
  explanation?: string;
}

export interface Flashcard {
  front: string;
  back: string;
  concept: string;
}
