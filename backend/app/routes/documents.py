import os
import shutil
from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
from ..database import get_db, User, Document, Chunk, Analytics
from ..auth import get_current_user
from ..schemas import DocumentOut
from ..rag import parse_file, clean_text, chunk_text, FAISSIndexManager

router = APIRouter(prefix="/documents", tags=["Documents"])

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}

@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Verify file extension
    filename = file.filename
    _, ext = os.path.splitext(filename.lower())
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Supported formats: PDF, DOCX, TXT."
        )
        
    # Check file size (spool read to check length)
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)
    
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds the 10 MB limit."
        )
        
    # Create directories for saving files
    user_upload_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "data", f"user_{current_user.id}", "uploads")
    )
    os.makedirs(user_upload_dir, exist_ok=True)
    
    save_path = os.path.join(user_upload_dir, filename)
    
    # Save file to disk
    try:
        with open(save_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )
        
    # Parse file contents
    try:
        raw_text = parse_file(save_path)
        cleaned_text = clean_text(raw_text)
    except Exception as e:
        if os.path.exists(save_path):
            os.remove(save_path)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Failed to parse document content: {str(e)}"
        )
        
    if not cleaned_text or len(cleaned_text) < 10:
        if os.path.exists(save_path):
            os.remove(save_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded document contains insufficient extractable text."
        )
        
    # Intelligent chunking
    text_chunks = chunk_text(cleaned_text)
    if not text_chunks:
        if os.path.exists(save_path):
            os.remove(save_path)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not split the document into valid text chunks."
        )
        
    # Create database entry for Document
    new_doc = Document(
        user_id=current_user.id,
        filename=filename,
        file_path=save_path,
        file_size=file_size,
        chunk_count=len(text_chunks)
    )
    db.add(new_doc)
    db.commit()
    db.refresh(new_doc)
    
    # Create Chunk database entries
    db_chunks = []
    for idx, content in enumerate(text_chunks):
        db_chunk = Chunk(
            document_id=new_doc.id,
            content=content,
            chunk_index=idx,
            char_count=len(content)
        )
        db_chunks.append(db_chunk)
        
    db.add_all(db_chunks)
    db.commit()
    
    # Retrieve generated Chunk IDs
    chunk_ids = [c.id for c in db_chunks]
    
    # Index in FAISS
    try:
        faiss_manager = FAISSIndexManager(current_user.id)
        faiss_manager.add_chunks(text_chunks, chunk_ids)
    except Exception as e:
        # Rollback db entry if indexing fails
        db.delete(new_doc)
        db.commit()
        if os.path.exists(save_path):
            os.remove(save_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Indexing in vector database failed: {str(e)}"
        )
        
    # Record analytics upload event
    analytics_event = Analytics(
        user_id=current_user.id,
        event_type="upload",
        details=f'{{"document_id": {new_doc.id}, "filename": "{new_doc.filename}", "chunk_count": {new_doc.chunk_count}}}'
    )
    db.add(analytics_event)
    db.commit()
    
    return new_doc

@router.get("", response_model=List[DocumentOut])
def list_documents(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Document).filter(Document.user_id == current_user.id).all()

@router.delete("/{id}", status_code=status.HTTP_200_OK)
def delete_document(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    doc = db.query(Document).filter(Document.id == id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found."
        )
        
    # Get all chunk IDs associated with this document
    chunk_ids = [c.id for c in doc.chunks]
    
    # Remove from FAISS index
    try:
        faiss_manager = FAISSIndexManager(current_user.id)
        faiss_manager.remove_chunks(chunk_ids)
    except Exception as e:
        print(f"Warning: Failed to delete chunks from FAISS index: {str(e)}")
        
    # Delete uploaded file from disk
    if os.path.exists(doc.file_path):
        try:
            os.remove(doc.file_path)
        except Exception as e:
            print(f"Warning: Failed to delete file {doc.file_path} from disk: {str(e)}")
            
    # Delete from DB (cascades automatically to Chunks table)
    db.delete(doc)
    
    # Record analytics delete event
    analytics_event = Analytics(
        user_id=current_user.id,
        event_type="delete_document",
        details=f'{{"document_id": {id}, "filename": "{doc.filename}"}}'
    )
    db.add(analytics_event)
    db.commit()
    
    return {"detail": "Document successfully deleted."}

@router.post("/reindex", status_code=status.HTTP_200_OK)
def reindex_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Retrieve all documents for this user
    user_docs = db.query(Document).filter(Document.user_id == current_user.id).all()
    
    # Clear out FAISS file by creating a fresh FAISS manager and overwriting/saving
    faiss_manager = FAISSIndexManager(current_user.id)
    
    # Recreate index by creating a blank index flat
    import faiss
    flat_index = faiss.IndexFlatIP(faiss_manager.dimension)
    faiss_manager.index = faiss.IndexIDMap(flat_index)
    faiss_manager.save_index()
    
    # Gather chunks across all user documents
    all_chunks = []
    for doc in user_docs:
        all_chunks.extend(doc.chunks)
        
    if all_chunks:
        texts = [c.content for c in all_chunks]
        chunk_ids = [c.id for c in all_chunks]
        
        # Batch insert into FAISS
        try:
            faiss_manager.add_chunks(texts, chunk_ids)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Re-indexing failed during embedding generation: {str(e)}"
            )
            
    # Record analytics event
    analytics_event = Analytics(
        user_id=current_user.id,
        event_type="reindex",
        details=f'{{"documents_reindexed": {len(user_docs)}, "chunks_reindexed": {len(all_chunks)}}}'
    )
    db.add(analytics_event)
    db.commit()
    
    return {
        "detail": "Vector index successfully rebuilt.",
        "documents": len(user_docs),
        "chunks": len(all_chunks)
    }
