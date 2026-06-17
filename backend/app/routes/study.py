import io
import re
import json
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel

from ..database import get_db, User, Document, Chunk, Setting, Analytics
from ..auth import get_current_user
from ..schemas import (
    SummaryRequest, SummaryResponse, Citation,
    QuizRequest, QuizResponse, QuizQuestion,
    FlashcardRequest, FlashcardResponse, Flashcard
)
from ..llm import generate_llm_response, SYSTEM_PROMPT_SUMMARY, SYSTEM_PROMPT_QUIZ, SYSTEM_PROMPT_STUDY

# ReportLab imports for PDF generation
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfgen import canvas

router = APIRouter(prefix="/study", tags=["Study Assistant"])

class ExportPdfRequest(BaseModel):
    title: str
    content: str  # Markdown text

# NumberedCanvas helper for "Page X of Y" footers
class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_number(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 9)
        self.setFillColor(colors.HexColor("#475569")) # slate-600
        
        # Header
        self.drawString(54, 750, "DocuMind AI - Study Companion")
        self.setStrokeColor(colors.HexColor("#cbd5e1")) # slate-300
        self.setLineWidth(0.5)
        self.line(54, 742, 558, 742)
        
        # Footer
        page_text = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(558, 40, page_text)
        self.drawString(54, 40, "Generated strictly from uploaded documents.")
        self.line(54, 52, 558, 52)
        
        self.restoreState()


def get_combined_text(db: Session, document_ids: List[int], current_user_id: int, max_chars: int = 50000) -> Tuple[str, List[Citation]]:
    """
    Fetches chunks for the documents, orders them, and combines text up to max_chars.
    Also returns matching Citations for context representation.
    """
    docs = db.query(Document).filter(Document.id.in_(document_ids), Document.user_id == current_user_id).all()
    if not docs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching documents found."
        )
        
    combined_chunks = []
    for doc in docs:
        for chunk in doc.chunks:
            combined_chunks.append((doc, chunk))
            
    # Sort by document name then chunk index
    combined_chunks.sort(key=lambda x: (x[0].filename, x[1].chunk_index))
    
    text_parts = []
    citations = []
    current_length = 0
    
    for doc, chunk in combined_chunks:
        if current_length + len(chunk.content) > max_chars:
            break
        text_parts.append(chunk.content)
        current_length += len(chunk.content)
        
        citations.append(Citation(
            document_id=doc.id,
            filename=doc.filename,
            content=chunk.content,
            similarity_score=1.0,
            confidence_score=100.0,
            chunk_id=chunk.id
        ))
        
    return "\n\n".join(text_parts), citations[:5] # Return top 5 as primary reference citations


@router.post("/summary", response_model=SummaryResponse)
def generate_summary(
    request: SummaryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Fetch settings
    settings = db.query(Setting).filter(Setting.user_id == current_user.id).first()
    if not settings:
        settings = Setting(user_id=current_user.id)
        
    # Get text context
    context_text, citations = get_combined_text(db, request.document_ids, current_user.id)
    
    # Customize prompt based on summary type
    prompt_types = {
        "full": "Provide a comprehensive, in-depth academic summary of the document, explaining all major concepts in detail.",
        "executive": "Provide a high-level executive summary highlighting the primary arguments, central themes, and core takeaways.",
        "bullet": "Provide a detailed summary structured completely as bullet points, grouped logically by major subtopics.",
        "chapter": "Provide a structured breakdown summarizing the contents like chapters or major thematic sections.",
        "takeaways": "Extract and explain the top key takeaways, core findings, and primary lessons learned.",
        "one_page": "Synthesize a highly condensed, high-yield one-page study guide highlighting only the most critical information.",
        "revision": "Generate revision study notes including summaries of key formulas/theories, core logic explanation, and a short review quiz."
    }
    
    summary_instr = prompt_types.get(request.summary_type, prompt_types["full"])
    user_prompt = (
        f"Context from uploaded files:\n"
        f"---------------------\n"
        f"{context_text}\n"
        f"---------------------\n\n"
        f"Request: {summary_instr}"
    )
    
    try:
        summary_text = generate_llm_response(
            provider=settings.provider,
            model_name=settings.model_name,
            api_key=settings.api_key_hash,
            system_prompt=SYSTEM_PROMPT_SUMMARY,
            user_prompt=user_prompt,
            temperature=settings.temperature
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI Summary generation failed: {str(e)}"
        )
        
    # Save analytics
    analytics_event = Analytics(
        user_id=current_user.id,
        event_type="summary",
        details=f'{{"document_ids": {request.document_ids}, "summary_type": "{request.summary_type}"}}'
    )
    db.add(analytics_event)
    db.commit()
    
    return SummaryResponse(summary=summary_text, citations=citations)


@router.post("/quiz", response_model=QuizResponse)
def generate_quiz(
    request: QuizRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    settings = db.query(Setting).filter(Setting.user_id == current_user.id).first()
    if not settings:
        settings = Setting(user_id=current_user.id)
        
    # Gather context
    context_text, _ = get_combined_text(db, request.document_ids, current_user.id)
    
    type_descriptions = {
        "mcq": "Only multiple-choice questions (MCQ) with 4 options each.",
        "tf": "Only True/False questions.",
        "short": "Only Short Answer questions (requiring a sentence or two).",
        "all": "A balanced mix of Multiple Choice (MCQ), True/False (TF), and Short Answer questions."
    }
    
    user_prompt = (
        f"Context from uploaded files:\n"
        f"---------------------\n"
        f"{context_text}\n"
        f"---------------------\n\n"
        f"Task: Generate a quiz with exactly {request.count} questions.\n"
        f"Question type: {type_descriptions.get(request.question_type, type_descriptions['all'])}\n"
        f"Difficulty: {request.difficulty.capitalize()}"
    )
    
    try:
        quiz_json_text = generate_llm_response(
            provider=settings.provider,
            model_name=settings.model_name,
            api_key=settings.api_key_hash,
            system_prompt=SYSTEM_PROMPT_QUIZ,
            user_prompt=user_prompt,
            temperature=settings.temperature
        )
        
        # Clean response if LLM wrapped it in markdown code blocks
        clean_json = quiz_json_text.strip()
        if clean_json.startswith("```"):
            # Strip ```json or ```
            lines = clean_json.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines[-1].startswith("```"):
                lines = lines[:-1]
            clean_json = "\n".join(lines).strip()
            
        quiz_data = json.loads(clean_json)
        questions_list = []
        for idx, q in enumerate(quiz_data.get("questions", [])):
            questions_list.append(QuizQuestion(
                id=q.get("id", idx + 1),
                type=q.get("type", "mcq"),
                question=q.get("question", ""),
                options=q.get("options"),
                correct_answer=str(q.get("correct_answer", "")),
                explanation=q.get("explanation")
            ))
            
        # Log analytics
        analytics_event = Analytics(
            user_id=current_user.id,
            event_type="quiz",
            details=f'{{"document_ids": {request.document_ids}, "questions_count": {len(questions_list)}, "difficulty": "{request.difficulty}"}}'
        )
        db.add(analytics_event)
        db.commit()
        
        return QuizResponse(questions=questions_list)
        
    except json.JSONDecodeError as je:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI returned invalid JSON formatting. Please retry. Error: {str(je)}. Text: {quiz_json_text[:200]}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI Quiz generation failed: {str(e)}"
        )


@router.post("/flashcards", response_model=FlashcardResponse)
def generate_flashcards(
    request: FlashcardRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    settings = db.query(Setting).filter(Setting.user_id == current_user.id).first()
    if not settings:
        settings = Setting(user_id=current_user.id)
        
    context_text, _ = get_combined_text(db, request.document_ids, current_user.id)
    
    user_prompt = (
        f"Context from uploaded files:\n"
        f"---------------------\n"
        f"{context_text}\n"
        f"---------------------\n\n"
        f"Task: Extract exactly {request.count} key terms/concepts and define them as flashcards."
    )
    
    try:
        flash_json_text = generate_llm_response(
            provider=settings.provider,
            model_name=settings.model_name,
            api_key=settings.api_key_hash,
            system_prompt=SYSTEM_PROMPT_STUDY,
            user_prompt=user_prompt,
            temperature=settings.temperature
        )
        
        # Clean markdown formatting if present
        clean_json = flash_json_text.strip()
        if clean_json.startswith("```"):
            lines = clean_json.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines[-1].startswith("```"):
                lines = lines[:-1]
            clean_json = "\n".join(lines).strip()
            
        flash_data = json.loads(clean_json)
        flashcards_list = []
        for idx, fc in enumerate(flash_data.get("flashcards", [])):
            flashcards_list.append(Flashcard(
                front=fc.get("front", ""),
                back=fc.get("back", ""),
                concept=fc.get("concept", f"Concept {idx+1}")
            ))
            
        return FlashcardResponse(flashcards=flashcards_list)
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI Flashcards generation failed: {str(e)}"
        )


@router.post("/export-pdf")
def export_pdf(request: ExportPdfRequest):
    """
    Compiles raw markdown content and returns a beautifully structured PDF stream.
    """
    buffer = io.BytesIO()
    
    # Setup document geometry (Margins: 0.75 in = 54 pt)
    # Page height = 792 pt, width = 612 pt
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=72, # Extra space for custom header
        bottomMargin=72
    )
    
    # Custom styles definitions
    styles = getSampleStyleSheet()
    
    # Create unified primary color palette (Slate/Navy theme)
    primary_color = colors.HexColor("#1e293b") # slate-800
    secondary_color = colors.HexColor("#0f172a") # slate-900
    body_color = colors.HexColor("#334155") # slate-700
    
    # Modifying default styles
    styles['Normal'].textColor = body_color
    styles['Normal'].fontSize = 10
    styles['Normal'].leading = 14
    
    styles['Title'].fontSize = 24
    styles['Title'].leading = 30
    styles['Title'].textColor = primary_color
    styles['Title'].spaceAfter = 15
    styles['Title'].alignment = 0 # Left align
    
    styles['Heading1'].fontSize = 15
    styles['Heading1'].leading = 19
    styles['Heading1'].textColor = primary_color
    styles['Heading1'].spaceBefore = 14
    styles['Heading1'].spaceAfter = 6
    styles['Heading1'].keepWithNext = True
    
    styles['Heading2'].fontSize = 12
    styles['Heading2'].leading = 16
    styles['Heading2'].textColor = secondary_color
    styles['Heading2'].spaceBefore = 10
    styles['Heading2'].spaceAfter = 4
    styles['Heading2'].keepWithNext = True
    
    # Bullet styles
    bullet_style = ParagraphStyle(
        'BulletStyle',
        parent=styles['Normal'],
        leftIndent=15,
        firstLineIndent=-10,
        spaceBefore=3,
        spaceAfter=3
    )
    
    story = []
    
    # Add title
    story.append(Paragraph(request.title, styles['Title']))
    story.append(Spacer(1, 10))
    
    # Translate markdown to ReportLab flowables
    lines = request.content.split("\n")
    in_code_block = False
    
    for line in lines:
        line_str = line.strip()
        
        # Handle code blocks
        if line_str.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            # Inline raw code style
            code_line = f"<font name='Courier' size='9'>{line}</font>"
            story.append(Paragraph(code_line, styles['Normal']))
            continue
            
        if not line_str:
            story.append(Spacer(1, 6))
            continue
            
        # Parse inline markdown formatting (bold, italic, code tags)
        # Bold: **text**
        line_str = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', line_str)
        # Italic: *text* or _text_
        line_str = re.sub(r'\*(.*?)\*', r'<i>\1</i>', line_str)
        # Monospace code: `code`
        line_str = re.sub(r'`(.*?)`', r"<font name='Courier'>\1</font>", line_str)
        
        # Headers
        if line.startswith("# "):
            # Skip if it is duplicating main title
            if line[2:].strip().lower() == request.title.strip().lower():
                continue
            story.append(Paragraph(line_str[2:], styles['Heading1']))
        elif line.startswith("## "):
            story.append(Paragraph(line_str[3:], styles['Heading1']))
        elif line.startswith("### "):
            story.append(Paragraph(line_str[4:], styles['Heading2']))
        # Lists
        elif line.startswith("- ") or line.startswith("* "):
            story.append(Paragraph(f"&bull; {line_str[2:]}", bullet_style))
        elif re.match(r'^\d+\.\s+', line):
            # Ordered numbered list
            match = re.match(r'^(\d+\.)\s+(.*)', line_str)
            num = match.group(1)
            text = match.group(2)
            story.append(Paragraph(f"{num} {text}", bullet_style))
        else:
            story.append(Paragraph(line_str, styles['Normal']))
            
    # Build Document using NumberedCanvas
    doc.build(story, canvasmaker=NumberedCanvas)
    
    buffer.seek(0)
    
    # Return streaming PDF file response
    sanitized_filename = re.sub(r'[^a-zA-Z0-9_\-]', '_', request.title.lower())
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={sanitized_filename}.pdf"}
    )
