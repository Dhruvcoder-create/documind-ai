import json
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..database import get_db, User, Document, Chunk, Message, Conversation, Analytics
from ..auth import get_current_user
from ..schemas import AnalyticsSummary, DocumentQueryCount

router = APIRouter(prefix="/analytics", tags=["Analytics"])

@router.get("", response_model=AnalyticsSummary)
def get_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # 1. Total Documents
    total_docs = db.query(Document).filter(Document.user_id == current_user.id).count()
    
    # 2. Total Chunks
    total_chunks = db.query(Chunk).join(Document).filter(Document.user_id == current_user.id).count()
    
    # 3. Total Embeddings (1 embedding per chunk)
    total_embeddings = total_chunks
    
    # 4. Questions Asked
    questions_asked = db.query(Message).join(Conversation).filter(
        Conversation.user_id == current_user.id,
        Message.role == "user"
    ).count()
    
    # 5. Average Confidence Score (from Query Analytics Events)
    query_events = db.query(Analytics).filter(
        Analytics.user_id == current_user.id,
        Analytics.event_type == "query"
    ).all()
    
    total_confidence = 0.0
    query_count = 0
    
    for event in query_events:
        if event.details:
            try:
                details_json = json.loads(event.details)
                # Ensure it has average confidence key
                if "avg_confidence" in details_json:
                    total_confidence += float(details_json["avg_confidence"])
                    query_count += 1
            except Exception:
                continue
                
    avg_confidence_score = (total_confidence / query_count) if query_count > 0 else 0.0
    
    # 6. Most Queried Documents (Calculated from citations in assistant replies)
    assistant_messages = db.query(Message).join(Conversation).filter(
        Conversation.user_id == current_user.id,
        Message.role == "assistant"
    ).all()
    
    doc_query_tallies = {}
    for msg in assistant_messages:
        if msg.citations:
            try:
                citation_list = json.loads(msg.citations)
                for cit in citation_list:
                    doc_id = cit.get("document_id")
                    filename = cit.get("filename")
                    if doc_id:
                        if doc_id not in doc_query_tallies:
                            doc_query_tallies[doc_id] = {"filename": filename, "count": 0}
                        doc_query_tallies[doc_id]["count"] += 1
            except Exception:
                continue
                
    sorted_docs = sorted(doc_query_tallies.items(), key=lambda x: x[1]["count"], reverse=True)
    most_queried = [
        DocumentQueryCount(document_id=doc_id, filename=data["filename"], query_count=data["count"])
        for doc_id, data in sorted_docs[:5]
    ]
    
    # 7. Upload Statistics (Grouped by Date for the last 30 days)
    # Using SQLite strftime to group by YYYY-MM-DD
    upload_stats_query = db.query(
        func.strftime("%Y-%m-%d", Document.created_at).label("upload_date"),
        func.count(Document.id).label("upload_count")
    ).filter(
        Document.user_id == current_user.id
    ).group_by(
        "upload_date"
    ).order_by(
        "upload_date"
    ).limit(30).all()
    
    upload_statistics = [
        {"date": date, "count": count}
        for date, count in upload_stats_query
    ]
    
    # If upload statistics is empty, inject a default entry representing today
    if not upload_statistics:
        import datetime
        today_str = datetime.date.today().strftime("%Y-%m-%d")
        upload_statistics = [{"date": today_str, "count": 0}]
        
    return AnalyticsSummary(
        total_documents=total_docs,
        total_chunks=total_chunks,
        total_embeddings=total_embeddings,
        questions_asked=questions_asked,
        average_confidence_score=avg_confidence_score,
        most_queried_documents=most_queried,
        upload_statistics=upload_statistics
    )
