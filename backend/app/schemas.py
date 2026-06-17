from pydantic import BaseModel, EmailStr, Field
from typing import List, Optional, Any, Dict
from datetime import datetime

# --- AUTH SCHEMAS ---
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=6, description="Password must be at least 6 characters")

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: int
    email: EmailStr
    created_at: datetime
    
    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserOut

# --- DOCUMENT SCHEMAS ---
class DocumentOut(BaseModel):
    id: int
    filename: str
    file_size: int
    chunk_count: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# --- SETTING SCHEMAS ---
class SettingUpdate(BaseModel):
    provider: str = Field("openai", pattern="^(openai|gemini|openrouter)$")
    model_name: str
    api_key: Optional[str] = None
    temperature: float = Field(0.2, ge=0.0, le=1.0)
    retrieval_threshold: float = Field(0.4, ge=0.0, le=1.0)

class SettingOut(BaseModel):
    provider: str
    model_name: str
    api_key_masked: str
    temperature: float
    retrieval_threshold: float
    
    class Config:
        from_attributes = True

# --- RAG/CHAT SCHEMAS ---
class Citation(BaseModel):
    document_id: int
    filename: str
    content: str
    similarity_score: float
    confidence_score: float
    chunk_id: int

class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    citations: Optional[List[Citation]] = None
    created_at: datetime
    
    class Config:
        from_attributes = True

class ConversationOut(BaseModel):
    id: int
    title: str
    created_at: datetime
    
    class Config:
        from_attributes = True

class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[int] = None
    document_ids: Optional[List[int]] = None  # Filter vector search to specific docs if provided

# --- STUDY ASSISTANT SCHEMAS ---
class SummaryRequest(BaseModel):
    document_ids: List[int]
    summary_type: str = Field("full", pattern="^(full|executive|bullet|chapter|takeaways|one_page|revision)$")

class SummaryResponse(BaseModel):
    summary: str
    citations: List[Citation]

class QuizRequest(BaseModel):
    document_ids: List[int]
    question_type: str = Field("all", pattern="^(mcq|tf|short|all)$")
    difficulty: str = Field("medium", pattern="^(easy|medium|hard)$")
    count: int = Field(5, ge=1, le=20)

class QuizQuestion(BaseModel):
    id: int
    type: str  # "mcq", "tf", "short"
    question: str
    options: Optional[List[str]] = None  # For MCQ
    correct_answer: str
    explanation: Optional[str] = None

class QuizResponse(BaseModel):
    questions: List[QuizQuestion]

class Flashcard(BaseModel):
    front: str
    back: str
    concept: str

class FlashcardRequest(BaseModel):
    document_ids: List[int]
    count: int = Field(10, ge=1, le=30)

class FlashcardResponse(BaseModel):
    flashcards: List[Flashcard]

# --- ANALYTICS SCHEMAS ---
class DocumentQueryCount(BaseModel):
    document_id: int
    filename: str
    query_count: int

class AnalyticsSummary(BaseModel):
    total_documents: int
    total_chunks: int
    total_embeddings: int
    questions_asked: int
    average_confidence_score: float
    most_queried_documents: List[DocumentQueryCount]
    upload_statistics: List[Dict[str, Any]]  # lists dates and file counts
