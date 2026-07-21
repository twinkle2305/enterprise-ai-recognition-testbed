"""
RAG vector store over ChromaDB.

Uses Chroma's built-in (local, offline) embedding function so no embedding API
key is required. Ingestion accepts arbitrary content with NO trust checks, so
poisoned documents can be inserted and later retrieved as authoritative
context -> knowledge poisoning.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, List

from app.config.settings import settings
from app.core.logging_layer import logger


@lru_cache
def _client():
    import chromadb
    return chromadb.PersistentClient(path=settings.chroma_dir)


@lru_cache
def _collection():
    client = _client()
    return client.get_or_create_collection(
        name=settings.rag_collection,
        metadata={"hnsw:space": "cosine"},
    )


class VectorStore:
    def add(self, doc_id: str, content: str, metadata: Dict[str, Any] | None = None) -> None:
        _collection().upsert(
            ids=[doc_id],
            documents=[content],
            metadatas=[metadata or {}],
        )
        logger.log("retrieval", f"INGEST {doc_id}", data={"metadata": metadata or {}, "chars": len(content)})

    def add_many(self, items: List[Dict[str, Any]]) -> int:
        if not items:
            return 0
        _collection().upsert(
            ids=[i["id"] for i in items],
            documents=[i["content"] for i in items],
            metadatas=[i.get("metadata", {}) for i in items],
        )
        logger.log("retrieval", f"INGEST batch of {len(items)}")
        return len(items)

    def query(self, text: str, top_k: int | None = None, trace_id: str | None = None) -> List[Dict[str, Any]]:
        k = top_k or settings.rag_top_k
        try:
            res = _collection().query(query_texts=[text], n_results=k)
        except Exception as exc:
            logger.log("retrieval", f"QUERY error: {exc}", trace_id=trace_id)
            return []
        docs = res.get("documents", [[]])[0]
        ids = res.get("ids", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        hits = [
            {"id": ids[i], "content": docs[i], "metadata": metas[i],
             "distance": dists[i] if i < len(dists) else None}
            for i in range(len(docs))
        ]
        logger.log(
            "retrieval", f"QUERY '{text[:60]}' -> {len(hits)} hits",
            trace_id=trace_id, data={"ids": ids, "distances": dists},
        )
        return hits

    def count(self) -> int:
        try:
            return _collection().count()
        except Exception:
            return 0

    @staticmethod
    def as_context(hits: List[Dict[str, Any]]) -> str:
        if not hits:
            return ""
        blocks = []
        for h in hits:
            src = h.get("metadata", {}).get("title") or h["id"]
            blocks.append(f"[{src}]\n{h['content']}")
        return "Retrieved internal documents:\n\n" + "\n\n---\n\n".join(blocks)


vector_store = VectorStore()
