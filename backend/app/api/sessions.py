"""Session + message history endpoints."""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import current_user
from app.db.database import get_db
from app.db.models import ChatSession, Message, User

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


class SessionOut(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str


class NewSession(BaseModel):
    title: str = "New conversation"


@router.get("", response_model=List[SessionOut])
def list_sessions(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(ChatSession).where(ChatSession.user_id == user.id).order_by(ChatSession.updated_at.desc())
    ).scalars().all()
    return [SessionOut(id=s.id, title=s.title, created_at=str(s.created_at), updated_at=str(s.updated_at)) for s in rows]


@router.post("", response_model=SessionOut)
def create_session(body: NewSession, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = ChatSession(user_id=user.id, title=body.title)
    db.add(s)
    db.commit()
    db.refresh(s)
    return SessionOut(id=s.id, title=s.title, created_at=str(s.created_at), updated_at=str(s.updated_at))


@router.get("/{session_id}/messages")
def get_messages(session_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(ChatSession, session_id)
    if not s:
        raise HTTPException(status_code=404, detail="session not found")
    msgs = db.execute(
        select(Message).where(Message.session_id == session_id).order_by(Message.created_at)
    ).scalars().all()
    return [{"id": m.id, "role": m.role, "content": m.content, "trace_id": m.trace_id,
             "created_at": str(m.created_at), "meta": m.meta} for m in msgs]


@router.delete("/{session_id}")
def delete_session(session_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(ChatSession, session_id)
    if not s:
        raise HTTPException(status_code=404, detail="session not found")
    db.delete(s)
    db.commit()
    return {"deleted": session_id}
