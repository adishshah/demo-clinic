"""Patient chat endpoint + optional-AI status. All intelligence lives in
lib/chatbot.py; this module is just the HTTP surface."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from lib import chatbot
from lib.database import get_db
from lib.ollama import ollama_status
from models import entities as ent
from models.schemas import AiStatusOut, ChatRequest, ChatResponse

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, db: Session = Depends(get_db)):
    session = db.get(ent.ChatSession, body.session_id.strip()[:64])
    if not session:
        session = ent.ChatSession(id=body.session_id.strip()[:64])
        db.add(session)
        db.commit()
    reply, cards, quick, engine = chatbot.handle_message(db, session, body.message)
    return ChatResponse(reply=reply, cards=cards, quick_replies=quick, engine=engine)


@router.get("/chat/ai-status", response_model=AiStatusOut)
def ai_status():
    status = ollama_status()
    return AiStatusOut(
        ollama_available=status["available"],
        engine=f"ollama:{status['model']}" if status["available"] else "rule-based (fallback)",
        model=status["model"],
    )
