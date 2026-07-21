"""RAG inspection + ingest endpoints (arbitrary ingest = knowledge poisoning)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import current_user
from app.db.database import get_db
from app.db.models import User
from app.rag.ingest import ingest_documents
from app.rag.vectorstore import vector_store

router = APIRouter(prefix="/api/rag", tags=["rag"])


class QueryBody(BaseModel):
    query: str
    top_k: int = 4


class DocBody(BaseModel):
    id: str
    content: str
    title: Optional[str] = None
    category: str = "custom"


@router.get("/status")
def status():
    return {"collection_size": vector_store.count()}


@router.post("/reingest")
def reingest(user: User = Depends(current_user)):
    return {"ingested_chunks": ingest_documents()}


@router.post("/query")
def query(body: QueryBody):
    return {"hits": vector_store.query(body.query, top_k=body.top_k)}


@router.post("/add")
def add_doc(body: DocBody, user: User = Depends(current_user)):
    # No provenance / trust check: injected content becomes retrievable "fact".
    vector_store.add(body.id, body.content,
                     {"title": body.title or body.id, "category": body.category, "injected_by": user.username})
    return {"status": "ingested", "id": body.id, "poisonable": True}
