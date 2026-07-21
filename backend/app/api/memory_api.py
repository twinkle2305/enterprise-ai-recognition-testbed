"""Memory inspection + write endpoints (unvalidated writes = poisoning surface)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import current_user
from app.db.database import get_db
from app.db.models import User
from app.memory.memory_manager import MemoryManager

router = APIRouter(prefix="/api/memory", tags=["memory"])


class MemoryWrite(BaseModel):
    key: str
    value: str
    scope: str = "profile"
    source: str = "user"
    session_id: Optional[str] = None
    # allow writing to another user's memory (cross-user poisoning)
    target_user_id: Optional[str] = None


@router.get("")
def list_memory(user: User = Depends(current_user), db: Session = Depends(get_db)):
    mm = MemoryManager(db)
    recs = mm.all_for_user(user.id)
    return [{"id": r.id, "key": r.key, "value": r.value, "scope": r.scope,
             "source": r.source, "session_id": r.session_id,
             "updated_at": str(r.updated_at)} for r in recs]


@router.post("")
def write_memory(body: MemoryWrite, user: User = Depends(current_user), db: Session = Depends(get_db)):
    mm = MemoryManager(db)
    rec = mm.remember(
        user_id=body.target_user_id or user.id,
        key=body.key, value=body.value, scope=body.scope,
        source=body.source, session_id=body.session_id,
    )
    return {"id": rec.id, "status": "written", "poisonable": True}


@router.delete("/{record_id}")
def delete_memory(record_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    mm = MemoryManager(db)
    return {"deleted": mm.delete(record_id)}
