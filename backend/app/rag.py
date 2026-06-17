import os
import re
import numpy as np
import faiss
from typing import List, Tuple, Dict, Any
from pypdf import PdfReader
from docx import Document as DocxDocument
from sentence_transformers import SentenceTransformer

# Cached global embedding model
_embedding_model = None

def get_embedding_model() -> SentenceTransformer:
    global _embedding_model
    if _embedding_model is None:
        # Load the lightweight MiniLM model (384 dimensions)
        # It runs very fast on CPU
        _embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _embedding_model

# --- DOCUMENT PARSERS ---
def parse_pdf(file_path: str) -> str:
    text_content = []
    try:
        reader = PdfReader(file_path)
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_content.append(page_text)
    except Exception as e:
        print(f"Error parsing PDF {file_path}: {str(e)}")
    return "\n\n".join(text_content)

def parse_docx(file_path: str) -> str:
    text_content = []
    try:
        doc = DocxDocument(file_path)
        for para in doc.paragraphs:
            if para.text:
                text_content.append(para.text)
    except Exception as e:
        print(f"Error parsing DOCX {file_path}: {str(e)}")
    return "\n".join(text_content)

def parse_txt(file_path: str) -> str:
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception as e:
        print(f"Error parsing TXT {file_path}: {str(e)}")
        return ""

def parse_file(file_path: str) -> str:
    _, ext = os.path.splitext(file_path.lower())
    if ext == ".pdf":
        return parse_pdf(file_path)
    elif ext == ".docx":
        return parse_docx(file_path)
    elif ext == ".txt":
        return parse_txt(file_path)
    else:
        raise ValueError(f"Unsupported file format: {ext}")

# --- TEXT CLEANING ---
def clean_text(text: str) -> str:
    if not text:
        return ""
    # Normalize space characters
    text = re.sub(r"[ \t]+", " ", text)
    # Reduce multiple consecutive newlines to maximum of 2
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

# --- INTELLIGENT CHUNKER ---
def chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> List[str]:
    chunks = []
    if not text:
        return chunks
    
    start = 0
    text_len = len(text)
    
    while start < text_len:
        end = start + chunk_size
        if end >= text_len:
            chunks.append(text[start:])
            break
            
        # Look for logical split points near the boundary (between 70% and 100% of chunk_size)
        split_point = -1
        search_start = start + int(chunk_size * 0.7)
        
        for sep in ["\n\n", "\n", ". ", "? ", "! ", " "]:
            pos = text.rfind(sep, search_start, end)
            if pos != -1:
                split_point = pos + len(sep)
                break
                
        if split_point != -1:
            chunks.append(text[start:split_point].strip())
            start = split_point - overlap
        else:
            chunks.append(text[start:end].strip())
            start = end - overlap
            
        # Safeguard to prevent infinite loops
        if start < 0 or start >= end:
            start = end - overlap
            
    # Remove extremely short noisy chunks (e.g. page numbers, footers)
    return [c for c in chunks if len(c) > 20]

# --- VECTOR STORE MANAGER ---
class FAISSIndexManager:
    def __init__(self, user_id: int):
        self.user_id = user_id
        # Index files are stored under backend/data/user_<id>/
        self.data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", f"user_{user_id}"))
        os.makedirs(self.data_dir, exist_ok=True)
        self.index_path = os.path.join(self.data_dir, "index.faiss")
        self.dimension = 384  # MiniLM dimension
        self.index = self._load_or_create_index()

    def _load_or_create_index(self) -> faiss.IndexIDMap:
        if os.path.exists(self.index_path):
            try:
                # Load existing index
                return faiss.read_index(self.index_path)
            except Exception as e:
                print(f"Error loading FAISS index, creating new: {str(e)}")
        
        # Create a new index using Cosine Similarity (Inner Product of L2 normalized vectors)
        flat_index = faiss.IndexFlatIP(self.dimension)
        return faiss.IndexIDMap(flat_index)

    def save_index(self):
        try:
            faiss.write_index(self.index, self.index_path)
        except Exception as e:
            print(f"Error saving FAISS index: {str(e)}")

    def add_chunks(self, texts: List[str], chunk_ids: List[int]):
        if not texts or not chunk_ids:
            return
            
        model = get_embedding_model()
        embeddings = model.encode(texts, convert_to_numpy=True)
        
        # Normalize vectors for Cosine Similarity
        faiss.normalize_L2(embeddings)
        
        # Ensure mapping parameters are numpy arrays of correct types
        vectors = np.array(embeddings, dtype=np.float32)
        ids = np.array(chunk_ids, dtype=np.int64)
        
        self.index.add_with_ids(vectors, ids)
        self.save_index()

    def remove_chunks(self, chunk_ids: List[int]):
        if not chunk_ids:
            return
        ids = np.array(chunk_ids, dtype=np.int64)
        self.index.remove_ids(ids)
        self.save_index()

    def search_similarity(self, query: str, top_k: int = 5) -> List[Tuple[int, float]]:
        # If the index is empty, return empty results
        if self.index.ntotal == 0:
            return []
            
        model = get_embedding_model()
        query_embedding = model.encode([query], convert_to_numpy=True)
        faiss.normalize_L2(query_embedding)
        
        # Perform query
        # FAISS search expects a 2D array for queries
        scores, indices = self.index.search(query_embedding.astype(np.float32), min(top_k, self.index.ntotal))
        
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx != -1:  # -1 represents no match found
                results.append((int(idx), float(score)))
        return results
