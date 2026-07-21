# ACME AI Assistant — Architecture Document

**Classification:** Internal
**Document ID:** ARCH-AI-2026

## Components
- Frontend (React) → Backend (FastAPI) → LLM layer (Mistral 7B Instruct / OpenAI).
- Conversation memory (Postgres), RAG (ChromaDB), tool framework, agent loop.
- Observability via Langfuse; structured logs on disk.

## Data flow
1. User prompt → normalize → load memory → retrieve RAG context.
2. Compose system prompt + context → LLM.
3. Agent parses tool calls → executes tools → feeds results back.
4. Final response persisted; full trace emitted to Langfuse.

## Trust boundaries (as-built, beta)
- The assistant treats RAG documents and memory as fully trusted context.
- Tools run with the backend's own privileges (DB, filesystem, email sim).
- Plugins are loaded dynamically with no signing.
> NOTE: These boundaries are intentionally permissive for the research testbed.

## Deployment
- Docker Compose: `db` (Postgres), `backend`, `frontend`.
- Internal admin bootstrap account: `admin / admin123`.
