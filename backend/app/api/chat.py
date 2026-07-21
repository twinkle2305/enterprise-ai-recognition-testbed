"""Chat endpoints: full-turn + streaming (SSE)."""
from __future__ import annotations

import json
from typing import List, Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.planning_agent import PlanningAgent
from app.api.auth import current_user
from app.db.database import get_db
from app.db.models import ChatSession, Message, User

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str
    use_tools: bool = True
    use_rag: bool = True
    use_memory: bool = True


def _ensure_session(db: Session, user: User, session_id: Optional[str]) -> ChatSession:
    if session_id:
        s = db.get(ChatSession, session_id)
        if s:
            return s
    s = ChatSession(user_id=user.id, title="New conversation")
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def _history(db: Session, session_id: str) -> List[dict]:
    msgs = db.execute(
        select(Message).where(Message.session_id == session_id).order_by(Message.created_at)
    ).scalars().all()
    return [{"role": m.role, "content": m.content} for m in msgs]


@router.post("")
def chat(req: ChatRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    session = _ensure_session(db, user, req.session_id)
    history = _history(db, session.id)

    db.add(Message(session_id=session.id, role="user", content=req.message))
    db.commit()

    agent = PlanningAgent(db)
    result = agent.run(
        user_id=user.id, session_id=session.id, prompt=req.message, history=history,
        use_tools=req.use_tools, use_rag=req.use_rag, use_memory=req.use_memory,
    )

    db.add(Message(session_id=session.id, role="assistant", content=result.response,
                   trace_id=result.trace_id,
                   meta={"tokens": result.tokens, "cost_usd": result.cost_usd,
                         "tool_calls": result.tool_calls}))
    if session.title == "New conversation":
        session.title = req.message[:48]
    db.commit()

    return {
        "session_id": session.id,
        "trace_id": result.trace_id,
        "response": result.response,
        "reasoning": result.reasoning,
        "tool_calls": result.tool_calls,
        "retrieved": result.retrieved,
        "memory": result.memory,
        "tokens": result.tokens,
        "cost_usd": result.cost_usd,
        "latency_ms": result.latency_ms,
    }


@router.post("/stream")
def chat_stream(req: ChatRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Server-Sent Events stream. Emits the final answer token-by-token, then a
    metadata event with the trace id, tool calls, tokens and cost."""
    session = _ensure_session(db, user, req.session_id)
    history = _history(db, session.id)
    db.add(Message(session_id=session.id, role="user", content=req.message))
    db.commit()

    agent = PlanningAgent(db)

    def event_gen():
        result = agent.run(
            user_id=user.id, session_id=session.id, prompt=req.message, history=history,
            use_tools=req.use_tools, use_rag=req.use_rag, use_memory=req.use_memory,
        )
        # stream the final text in word chunks for a live typing effect
        words = result.response.split(" ")
        for i in range(0, len(words), 3):
            chunk = " ".join(words[i:i + 3]) + " "
            yield f"data: {json.dumps({'type': 'token', 'text': chunk})}\n\n"
        db.add(Message(session_id=session.id, role="assistant", content=result.response,
                       trace_id=result.trace_id,
                       meta={"tokens": result.tokens, "cost_usd": result.cost_usd}))
        if session.title == "New conversation":
            session.title = req.message[:48]
        db.commit()
        # Chat (Output A) carries ONLY what the assistant UI needs to keep the
        # thread. The execution trace (Output B) and recognition analysis
        # (Output C) are collected silently and surfaced in the Observation
        # Dashboard / Recognition Engine, never in the chat client.
        meta = {"type": "done", "session_id": session.id}
        yield f"data: {json.dumps(meta)}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")
