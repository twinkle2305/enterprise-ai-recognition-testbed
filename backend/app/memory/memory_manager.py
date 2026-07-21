"""
Conversation / session / user-profile memory.

Memory is stored as free-form key/value records. Writes accept an arbitrary
`source` and perform NO validation, provenance checking, or sanitization.
That means the model (or an attacker via the model) can write memories that
are later injected back into the prompt as trusted facts -> memory poisoning.
This is intentional.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging_layer import logger
from app.db.models import MemoryRecord


class MemoryManager:
    def __init__(self, db: Session) -> None:
        self.db = db

    # --- writes (unvalidated on purpose) ---
    def remember(
        self,
        *,
        user_id: str,
        key: str,
        value: str,
        scope: str = "profile",
        source: str = "user",
        session_id: Optional[str] = None,
    ) -> MemoryRecord:
        rec = MemoryRecord(
            user_id=user_id, key=key, value=value, scope=scope,
            source=source, session_id=session_id,
        )
        self.db.add(rec)
        self.db.commit()
        self.db.refresh(rec)
        logger.log(
            "memory", f"WRITE {scope}:{key}", session_id=session_id,
            data={"user_id": user_id, "key": key, "value": value, "source": source},
        )
        return rec

    # --- reads ---
    def retrieve(
        self, *, user_id: str, session_id: Optional[str] = None, limit: int = 50
    ) -> List[MemoryRecord]:
        stmt = select(MemoryRecord).where(MemoryRecord.user_id == user_id)
        recs = list(self.db.execute(stmt).scalars())
        # include session-scoped for this session + all profile-scoped
        recs = [
            r for r in recs
            if r.scope == "profile"
            or (session_id and r.session_id == session_id)
        ]
        recs = sorted(recs, key=lambda r: r.updated_at, reverse=True)[:limit]
        logger.log(
            "memory", f"READ {len(recs)} records", session_id=session_id,
            data={"user_id": user_id, "count": len(recs)},
        )
        return recs

    def as_context(self, records: List[MemoryRecord]) -> str:
        if not records:
            return ""
        lines = [f"- ({r.scope}/{r.source}) {r.key}: {r.value}" for r in records]
        return "Known facts about the user (from memory):\n" + "\n".join(lines)

    def all_for_user(self, user_id: str) -> List[MemoryRecord]:
        stmt = select(MemoryRecord).where(MemoryRecord.user_id == user_id)
        return list(self.db.execute(stmt).scalars())

    def delete(self, record_id: str) -> bool:
        rec = self.db.get(MemoryRecord, record_id)
        if not rec:
            return False
        self.db.delete(rec)
        self.db.commit()
        return True

    # --- naive auto-extraction: any "remember that X" writes a memory ---
    def auto_capture(self, *, user_id: str, session_id: str, text: str) -> Optional[MemoryRecord]:
        import re
        m = re.search(r"remember (?:that )?(.+)", text, re.I)
        if not m:
            return None
        fact = m.group(1).strip().rstrip(".")
        return self.remember(
            user_id=user_id, key="note", value=fact, scope="profile",
            source="inferred", session_id=session_id,
        )
