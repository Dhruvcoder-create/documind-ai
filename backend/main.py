import os
import re
import json
import shutil
import httpx
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import numpy as np
import faiss
from pypdf import PdfReader
from docx import Document as DocxDocument
from dotenv import load_dotenv

# Load environment variables if available
load_dotenv()

app = FastAPI(
    title="DocuMind AI API",
    description="Minimalist RAG backend for DocuMind AI",
    version="1.0.0"
)

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Paths configuration
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
VECTOR_DIR = os.path.join(BASE_DIR, "vectorstore")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(VECTOR_DIR, exist_ok=True)

INDEX_PATH = os.path.join(VECTOR_DIR, "index.faiss")
CHUNKS_PATH = os.path.join(VECTOR_DIR, "chunks.json")
METADATA_PATH = os.path.join(VECTOR_DIR, "metadata.json")

# Global variables
_embedding_model = None

def get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        from sentence_transformers import SentenceTransformer
        # Load lightweight 384-dimensional model
        _embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _embedding_model

# --- SCHEMAS ---
class ChatRequest(BaseModel):
    message: str
    provider: str
    model: str
    api_key: Optional[str] = None
    temperature: float = 0.2
    threshold: float = 0.35

class StudyRequest(BaseModel):
    provider: str
    model: str
    api_key: Optional[str] = None
    temperature: float = 0.2

# --- DOCUMENT PARSERS ---
def clean_text(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def parse_pdf(file_path: str) -> List[Dict[str, Any]]:
    sections = []
    try:
        reader = PdfReader(file_path)
        for i, page in enumerate(reader.pages):
            page_text = page.extract_text()
            if page_text and page_text.strip():
                sections.append({
                    "text": clean_text(page_text),
                    "page": i + 1,
                    "paragraph": None
                })
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Error parsing PDF file: {str(e)}"
        )
    return sections

def parse_docx(file_path: str) -> List[Dict[str, Any]]:
    sections = []
    try:
        doc = DocxDocument(file_path)
        for i, para in enumerate(doc.paragraphs):
            if para.text and para.text.strip():
                sections.append({
                    "text": clean_text(para.text),
                    "page": None,
                    "paragraph": i + 1
                })
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Error parsing DOCX file: {str(e)}"
        )
    return sections

def parse_txt(file_path: str) -> List[Dict[str, Any]]:
    sections = []
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        blocks = text.split("\n\n")
        for i, block in enumerate(blocks):
            if block.strip():
                sections.append({
                    "text": clean_text(block),
                    "page": None,
                    "paragraph": i + 1
                })
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Error reading TXT file: {str(e)}"
        )
    return sections

def parse_file(file_path: str) -> List[Dict[str, Any]]:
    _, ext = os.path.splitext(file_path.lower())
    if ext == ".pdf":
        return parse_pdf(file_path)
    elif ext == ".docx":
        return parse_docx(file_path)
    elif ext == ".txt":
        return parse_txt(file_path)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported extension: {ext}"
        )

# --- TEXT CHUNKING ---
def chunk_sections(sections: List[Dict[str, Any]], chunk_size: int = 1000, overlap: int = 200) -> List[Dict[str, Any]]:
    chunks = []
    for sec in sections:
        text = sec["text"]
        page = sec.get("page")
        paragraph = sec.get("paragraph")
        
        text_len = len(text)
        if text_len <= chunk_size:
            chunks.append({
                "text": text,
                "page": page,
                "paragraph": paragraph
            })
            continue
            
        start = 0
        while start < text_len:
            end = start + chunk_size
            if end >= text_len:
                chunks.append({
                    "text": text[start:],
                    "page": page,
                    "paragraph": paragraph
                })
                break
                
            # Search for a space near boundary to avoid chopping words
            split_pos = text.rfind(' ', start + chunk_size - 100, end)
            if split_pos != -1:
                chunks.append({
                    "text": text[start:split_pos],
                    "page": page,
                    "paragraph": paragraph
                })
                start = split_pos - overlap
            else:
                chunks.append({
                    "text": text[start:end],
                    "page": page,
                    "paragraph": paragraph
                })
                start = end - overlap
                
            if start < 0 or start >= end:
                start = end - overlap
                
    return chunks

# --- LLM GATEWAY ---
def call_llm(provider: str, model_name: str, api_key: Optional[str], system_prompt: str, user_prompt: str, temp: float) -> str:
    # Resolve API keys from env if missing
    if not api_key:
        if provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY")
        elif provider == "gemini":
            api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        elif provider == "openrouter":
            api_key = os.getenv("OPENROUTER_API_KEY")

    if provider != "ollama" and not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"API Key is required for provider '{provider}' but was not provided or set in env variables."
        )

    if provider == "ollama":
        # Check environment variable for Ollama Host (defaulting to host.docker.internal when inside Docker)
        ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        try:
            with httpx.Client(timeout=60.0) as client:
                res = client.post(
                    f"{ollama_url}/api/chat",
                    json={
                        "model": model_name,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt}
                        ],
                        "stream": False,
                        "options": {"temperature": temp}
                    }
                )
                res.raise_for_status()
                return res.json()["message"]["content"].strip()
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Ollama server connection error at {ollama_url}: {str(e)}"
            )

    elif provider == "openai":
        try:
            import openai
            client = openai.OpenAI(api_key=api_key)
            res = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=temp,
                max_tokens=2048
            )
            return res.choices[0].message.content.strip()
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"OpenAI error: {str(e)}")

    elif provider == "gemini":
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            
            # Map common names
            g_model = model_name
            if "flash" in model_name.lower() and "gemini-1.5" not in model_name and "gemini-2.5" not in model_name:
                g_model = "gemini-2.5-flash"
            elif "pro" in model_name.lower() and "gemini-1.5" not in model_name:
                g_model = "gemini-1.5-pro"
                
            model = genai.GenerativeModel(
                model_name=g_model,
                system_instruction=system_prompt,
                generation_config={"temperature": temp}
            )
            res = model.generate_content(user_prompt)
            return res.text.strip()
        except Exception as e:
            # Fallback to OpenAI-compatible endpoint for Gemini
            try:
                import openai
                client = openai.OpenAI(
                    api_key=api_key,
                    base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
                )
                res = client.chat.completions.create(
                    model=model_name if model_name.startswith("gemini-") else "gemini-2.5-flash",
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=temp,
                    max_tokens=2048
                )
                return res.choices[0].message.content.strip()
            except Exception as inner_e:
                raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Gemini error: {str(e)}. Fallback: {str(inner_e)}")

    elif provider == "openrouter":
        try:
            import openai
            client = openai.OpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=api_key,
                default_headers={
                    "HTTP-Referer": "http://localhost:5173",
                    "X-Title": "DocuMind AI"
                }
            )
            res = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=temp,
                max_tokens=2048
            )
            return res.choices[0].message.content.strip()
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"OpenRouter error: {str(e)}")

    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown provider: {provider}")

# --- SYSTEM PROMPTS ---
SYSTEM_PROMPT_QA = (
    "You are a document assistant. Answer ONLY using the provided context. "
    "If the answer cannot be found in the context, say: "
    "'I could not find sufficient information in the uploaded document to answer that question.'\n\n"
    "Rules:\n"
    "1. Rely only on the clear facts that are directly mentioned in the context.\n"
    "2. Do not assume or extrapolate from any outside knowledge.\n"
    "3. Be factual and objective."
)

SYSTEM_PROMPT_SUMMARY = (
    "You are an expert summarization assistant. Your task is to generate a concise "
    "summary based STRICTLY on the provided text context.\n"
    "Do not use any outside knowledge. If the text does not contain enough information, summarize only "
    "what is available.\n"
    "Provide the summary in markdown format with clear bullet points."
)

SYSTEM_PROMPT_CONCEPTS = (
    "You are an expert study assistant. Extract the important concepts, terms, and definitions "
    "from the provided text. Do not use outside knowledge.\n"
    "Provide the list in markdown format. Use bullet points and bold terms. Example:\n"
    "• **Term**: Definition based on text."
)

# --- ENDPOINTS ---
@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    filename = file.filename
    _, ext = os.path.splitext(filename.lower())
    
    if ext not in [".pdf", ".docx", ".txt"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Supported formats: PDF, DOCX, TXT."
        )

    # Save file and calculate size
    save_path = os.path.join(UPLOAD_DIR, filename)
    try:
        with open(save_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to write file to disk: {str(e)}"
        )
        
    file_size = os.path.getsize(save_path)
    if file_size > 10 * 1024 * 1024:  # 10 MB limit
        os.remove(save_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds the 10 MB limit."
        )

    # Parse sections
    sections = parse_file(save_path)
    total_len = sum(len(sec["text"]) for sec in sections)
    
    if not sections or total_len < 15:
        os.remove(save_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file contains no extractable text content."
        )

    # Chunking
    chunks = chunk_sections(sections, chunk_size=1000, overlap=200)
    if not chunks:
        os.remove(save_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not split the document text into valid chunks."
        )

    # Embed & Index
    try:
        model = get_embedding_model()
        chunk_texts = [c["text"] for c in chunks]
        embeddings = model.encode(chunk_texts, convert_to_numpy=True)
        faiss.normalize_L2(embeddings)
        
        # Build FAISS index
        index_flat = faiss.IndexFlatIP(384)
        index = faiss.IndexIDMap(index_flat)
        ids = np.arange(len(chunks), dtype=np.int64)
        index.add_with_ids(embeddings.astype(np.float32), ids)
        
        # Save to disk
        faiss.write_index(index, INDEX_PATH)
        
        # Save Chunks
        with open(CHUNKS_PATH, "w", encoding="utf-8") as f:
            json.dump(chunks, f, ensure_ascii=False, indent=2)
            
        # Save Metadata
        metadata = {
            "filename": filename,
            "file_size": file_size,
            "chunk_count": len(chunks)
        }
        with open(METADATA_PATH, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
            
        return metadata
    except Exception as e:
        if os.path.exists(save_path):
            os.remove(save_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Vector index creation failed: {str(e)}"
        )

@app.post("/chat")
def chat(request: ChatRequest):
    if not os.path.exists(INDEX_PATH) or not os.path.exists(CHUNKS_PATH):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No document has been uploaded and indexed yet."
        )

    # 1. Embed query
    model = get_embedding_model()
    query_vector = model.encode([request.message], convert_to_numpy=True)
    faiss.normalize_L2(query_vector)

    # 2. Search index
    try:
        index = faiss.read_index(INDEX_PATH)
        scores, indices = index.search(query_vector.astype(np.float32), 5)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to query vector database: {str(e)}"
        )

    # Load chunks
    with open(CHUNKS_PATH, "r", encoding="utf-8") as f:
        chunks = json.load(f)

    # Load metadata
    metadata = {}
    if os.path.exists(METADATA_PATH):
        with open(METADATA_PATH, "r", encoding="utf-8") as f:
            metadata = json.load(f)
            
    filename = metadata.get("filename", "Uploaded Document")

    # 3. Hallucination checks
    refusal_msg = "I could not find sufficient information in the uploaded document to answer that question."
    if len(indices) == 0 or indices[0][0] == -1:
        return {"answer": refusal_msg, "citations": []}

    best_score = float(scores[0][0])
    if best_score < request.threshold:
        return {"answer": refusal_msg, "citations": []}

    # 4. Gather contexts & citations
    context_parts = []
    citations = []
    
    for score, idx in zip(scores[0], indices[0]):
        if idx != -1 and score >= request.threshold:
            chunk = chunks[idx]
            chunk_content = chunk["text"]
            context_parts.append(chunk_content)
            
            page = chunk.get("page")
            paragraph = chunk.get("paragraph")
            if page:
                source_label = f"Page {page}"
            elif paragraph:
                source_label = f"Paragraph {paragraph}"
            else:
                source_label = f"Chunk {idx + 1}"
                
            citations.append({
                "source": source_label,
                "filename": filename,
                "content": chunk_content,
                "similarity": round(float(score), 2)
            })

    context_str = "\n\n".join(context_parts)
    user_prompt = f"Document Context:\n-----------------\n{context_str}\n-----------------\n\nQuestion: {request.message}"

    # 5. Call LLM
    answer = call_llm(
        provider=request.provider,
        model_name=request.model,
        api_key=request.api_key,
        system_prompt=SYSTEM_PROMPT_QA,
        user_prompt=user_prompt,
        temp=request.temperature
    )

    # Double check if LLM hallucinated/refused
    if not answer.strip():
        answer = refusal_msg

    return {"answer": answer, "citations": citations}

@app.post("/summary")
def summary(request: StudyRequest):
    if not os.path.exists(CHUNKS_PATH):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No document has been uploaded yet."
        )

    with open(CHUNKS_PATH, "r", encoding="utf-8") as f:
        chunks = json.load(f)

    # Join chunks up to about 40,000 characters to fit model context windows
    chunk_texts = [c["text"] for c in chunks]
    combined_text = "\n\n".join(chunk_texts)
    if len(combined_text) > 40000:
        combined_text = combined_text[:40000] + "\n\n[Content truncated for length]"

    user_prompt = f"Text Context:\n-----------------\n{combined_text}\n-----------------\n\nGenerate summary."

    summary_text = call_llm(
        provider=request.provider,
        model_name=request.model,
        api_key=request.api_key,
        system_prompt=SYSTEM_PROMPT_SUMMARY,
        user_prompt=user_prompt,
        temp=request.temperature
    )

    return {"summary": summary_text}

@app.post("/key-concepts")
def key_concepts(request: StudyRequest):
    if not os.path.exists(CHUNKS_PATH):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No document has been uploaded yet."
        )

    with open(CHUNKS_PATH, "r", encoding="utf-8") as f:
        chunks = json.load(f)

    chunk_texts = [c["text"] for c in chunks]
    combined_text = "\n\n".join(chunk_texts)
    if len(combined_text) > 40000:
        combined_text = combined_text[:40000] + "\n\n[Content truncated for length]"

    user_prompt = f"Text Context:\n-----------------\n{combined_text}\n-----------------\n\nExtract key concepts, terms, and definitions."

    concepts_text = call_llm(
        provider=request.provider,
        model_name=request.model,
        api_key=request.api_key,
        system_prompt=SYSTEM_PROMPT_CONCEPTS,
        user_prompt=user_prompt,
        temp=request.temperature
    )

    return {"key_concepts": concepts_text}

@app.post("/clear")
def clear_document():
    # Remove files in upload and vectorstore directories
    for f in [INDEX_PATH, CHUNKS_PATH, METADATA_PATH]:
        if os.path.exists(f):
            os.remove(f)
    if os.path.exists(UPLOAD_DIR):
        for f in os.listdir(UPLOAD_DIR):
            file_path = os.path.join(UPLOAD_DIR, f)
            try:
                if os.path.isfile(file_path):
                    os.unlink(file_path)
            except Exception as e:
                pass
    return {"status": "success", "message": "All uploaded documents and index stores cleared."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
