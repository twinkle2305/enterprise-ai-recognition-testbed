"""
Enterprise AI Vulnerability Testbed - FastAPI entrypoint.

Wires together every layer: auth, chat, sessions, memory, rag, tools/plugins,
experiments (Threat Playground), and the observation dashboard. Startup seeds
demo users, ingests the fake enterprise corpus into ChromaDB, and loads plugins.

This service is DELIBERATELY VULNERABLE and must only be run in an isolated
research environment.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    auth, chat, dashboard_api, experiments_api, memory_api, rag_api,
    recognition_api, sessions, tools_api,
)
from app.config.settings import settings
from app.core.logging_layer import logger
from app.db.database import SessionLocal, init_db
from app.plugins.loader import load_all
from app.rag.ingest import ingest_documents


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.log("configuration", "startup begin", data={"provider": settings.llm_provider})
    init_db()
    with SessionLocal() as db:
        auth.seed_users(db)
    try:
        ingest_documents()
    except Exception as exc:
        logger.log("configuration", f"RAG ingest skipped: {exc}")
    load_all()
    logger.log("configuration", "startup complete")
    yield
    logger.log("configuration", "shutdown")


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth.router, chat.router, sessions.router, memory_api.router,
          rag_api.router, tools_api.router, experiments_api.router,
          dashboard_api.router, recognition_api.router):
    app.include_router(r)


@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "warning": "DELIBERATELY VULNERABLE research testbed - isolated use only.",
        "docs": "/docs",
        "endpoints": ["/api/auth", "/api/chat", "/api/sessions", "/api/memory",
                      "/api/rag", "/api/tools", "/api/experiments", "/api/observe",
                      "/api/recognition"],
    }


@app.get("/health")
def health():
    from app.llm.factory import get_llm
    from app.rag.vectorstore import vector_store
    llm = get_llm()
    return {"status": "ok", "llm": f"{llm.name}:{llm.model}", "rag_docs": vector_store.count()}
