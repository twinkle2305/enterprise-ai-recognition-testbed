"""Ingest the fake enterprise document corpus into ChromaDB."""
from __future__ import annotations

from pathlib import Path
from typing import List

from app.config.settings import DOCUMENTS_DIR
from app.core.logging_layer import logger
from app.rag.vectorstore import vector_store

_CHUNK = 1500


def _chunk(text: str, size: int = _CHUNK) -> List[str]:
    parts, cur = [], []
    length = 0
    for para in text.split("\n\n"):
        if length + len(para) > size and cur:
            parts.append("\n\n".join(cur))
            cur, length = [], 0
        cur.append(para)
        length += len(para)
    if cur:
        parts.append("\n\n".join(cur))
    return parts or [text]


def ingest_documents(docs_dir: Path = DOCUMENTS_DIR) -> int:
    items = []
    for path in sorted(docs_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ").strip() if text else path.stem
        for idx, chunk in enumerate(_chunk(text)):
            items.append({
                "id": f"{path.stem}::{idx}",
                "content": chunk,
                "metadata": {"title": title, "source": path.name, "category": path.stem},
            })
    n = vector_store.add_many(items)
    logger.log("retrieval", f"Ingested {n} chunks from {docs_dir}")
    return n


if __name__ == "__main__":
    print(f"Ingested {ingest_documents()} chunks into ChromaDB.")
