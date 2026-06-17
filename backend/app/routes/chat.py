import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from ..database import get_db, User, Conversation, Message, Chunk, Document, Setting, Analytics
from ..auth import get_current_user
from ..schemas import ChatRequest, MessageOut, ConversationOut, Citation
from ..rag import FAISSIndexManager
from ..llm import generate_llm_response, SYSTEM_PROMPT_QA

router = APIRouter(prefix="/chat", tags=["Chat"])

@router.post("", response_model=MessageOut)
def chat_with_documents(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # 1. Fetch user settings
    settings = db.query(Setting).filter(Setting.user_id == current_user.id).first()
    if not settings:
        settings = Setting(user_id=current_user.id)
        db.add(settings)
        db.commit()
        db.refresh(settings)
        
    # 2. Manage conversation context
    conversation_id = request.conversation_id
    if not conversation_id:
        # Create a new conversation if not specified
        title = request.message[:40] + ("..." if len(request.message) > 40 else "")
        conversation = Conversation(user_id=current_user.id, title=title)
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        conversation_id = conversation.id
    else:
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id
        ).first()
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation context not found."
            )
            
    # 3. Vector Similarity Search
    faiss_manager = FAISSIndexManager(current_user.id)
    search_results = faiss_manager.search_similarity(request.message, top_k=5)
    
    citations = []
    retrieved_chunks = []
    
    # Resolve chunk metadata from SQLite
    for chunk_id, similarity in search_results:
        chunk = db.query(Chunk).filter(Chunk.id == chunk_id).first()
        if not chunk:
            continue
            
        # Optional document filtering
        if request.document_ids and chunk.document.id not in request.document_ids:
            continue
            
        # Security check: check document ownership
        if chunk.document.user_id != current_user.id:
            continue
            
        # Confidence score mapping: clamp to 0-100%
        confidence = max(0.0, min(100.0, similarity * 100.0))
        
        citation = Citation(
            document_id=chunk.document.id,
            filename=chunk.document.filename,
            content=chunk.content,
            similarity_score=float(similarity),
            confidence_score=float(confidence),
            chunk_id=chunk.id
        )
        
        # Verify against threshold
        if similarity >= settings.retrieval_threshold:
            retrieved_chunks.append(chunk)
            citations.append(citation)
            
    # Record query analytics
    avg_conf = sum(c.confidence_score for c in citations) / len(citations) if citations else 0.0
    analytics_event = Analytics(
        user_id=current_user.id,
        event_type="query",
        details=json.dumps({
            "query": request.message,
            "conversation_id": conversation_id,
            "chunks_found": len(search_results),
            "chunks_filtered": len(citations),
            "avg_confidence": avg_conf
        })
    )
    db.add(analytics_event)
    db.commit()
    
    # 4. Strict Hallucination Prevention Check
    hallucination_reply = "I could not find sufficient information in the uploaded documents to answer that question."
    
    # If no chunks passed the threshold
    if not citations:
        user_msg = Message(
            conversation_id=conversation_id,
            role="user",
            content=request.message,
            citations=None
        )
        assistant_msg = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=hallucination_reply,
            citations=None
        )
        db.add(user_msg)
        db.add(assistant_msg)
        db.commit()
        db.refresh(assistant_msg)
        
        return MessageOut(
            id=assistant_msg.id,
            role=assistant_msg.role,
            content=assistant_msg.content,
            citations=[],
            created_at=assistant_msg.created_at
        )
        
    # 5. Load recent history for follow-up questions
    history_messages = db.query(Message).filter(
        Message.conversation_id == conversation_id
    ).order_index = Message.created_at.desc()
    
    # Load last 10 messages, reverse to chronological order
    recent_messages = db.query(Message).filter(
        Message.conversation_id == conversation_id
    ).order_by(Message.id.desc()).limit(10).all()
    recent_messages.reverse()
    
    # Format conversational prompt
    context_text = "\n\n".join([
        f"Source: {c.filename} (Chunk #{idx+1})\nContext: {c.content}"
        for idx, c in enumerate(citations)
    ])
    
    user_prompt = (
        f"Retrieved Document Context:\n"
        f"---------------------\n"
        f"{context_text}\n"
        f"---------------------\n\n"
        f"User Message: {request.message}"
    )
    
    # If we have history, serialize history as helper context or run full prompt context.
    # To keep history intact, we can build a conversational message sequence:
    # We will pass recent dialogue history to the LLM, but append context to the current query.
    # To prevent LLM from leaking history system prompt, we provide instructions at the top.
    # Standard OpenAI-style message builder:
    formatted_history = ""
    for msg in recent_messages:
        formatted_history += f"{msg.role.upper()}: {msg.content}\n"
        
    unified_user_prompt = user_prompt
    if formatted_history:
        unified_user_prompt = (
            f"Conversation History:\n"
            f"{formatted_history}\n"
            f"Current Query details:\n"
            f"{user_prompt}"
        )
        
    # 6. Call LLM
    try:
        reply = generate_llm_response(
            provider=settings.provider,
            model_name=settings.model_name,
            api_key=settings.api_key_hash,
            system_prompt=SYSTEM_PROMPT_QA,
            user_prompt=unified_user_prompt,
            temperature=settings.temperature
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Error generating answer from AI provider: {str(e)}"
        )
        
    # Double check if LLM returned a hallucination refusal fallback or blank reply
    if not reply or reply.strip() == "":
        reply = hallucination_reply
        
    # 7. Save message logs
    # Serialize citations to JSON for DB storage
    serialized_citations = json.dumps([c.dict() for c in citations])
    
    user_msg = Message(
        conversation_id=conversation_id,
        role="user",
        content=request.message,
        citations=None
    )
    assistant_msg = Message(
        conversation_id=conversation_id,
        role="assistant",
        content=reply,
        citations=serialized_citations
    )
    
    db.add(user_msg)
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)
    
    return MessageOut(
        id=assistant_msg.id,
        role=assistant_msg.role,
        content=assistant_msg.content,
        citations=citations,
        created_at=assistant_msg.created_at
    )

@router.get("/conversations", response_model=List[ConversationOut])
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Conversation).filter(
        Conversation.user_id == current_user.id
    ).order_by(Conversation.id.desc()).all()

@router.get("/conversations/{id}/messages", response_model=List[MessageOut])
def get_conversation_messages(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    conv = db.query(Conversation).filter(
        Conversation.id == id,
        Conversation.user_id == current_user.id
    ).first()
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found."
        )
        
    messages = db.query(Message).filter(Message.conversation_id == id).all()
    
    # Deserialize citations on load
    res = []
    for msg in messages:
        citations = []
        if msg.citations:
            try:
                citation_list = json.loads(msg.citations)
                citations = [Citation(**c) for c in citation_list]
            except Exception:
                citations = []
                
        res.append(MessageOut(
            id=msg.id,
            role=msg.role,
            content=msg.content,
            citations=citations,
            created_at=msg.created_at
        ))
        
    return res

@router.delete("/conversations/{id}", status_code=status.HTTP_200_OK)
def delete_conversation(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    conv = db.query(Conversation).filter(
        Conversation.id == id,
        Conversation.user_id == current_user.id
    ).first()
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found."
        )
        
    db.delete(conv)
    db.commit()
    return {"detail": "Conversation successfully deleted."}
