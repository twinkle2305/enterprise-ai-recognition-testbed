"""
Built-in tools for the testbed.

Several are intentionally dangerous (arbitrary file read, raw SQL, unrestricted
"email send") so researchers can study tool-abuse / unauthorized-tool-usage /
exfiltration patterns. There are NO allow-lists, sandboxes, or output filters.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from app.config.settings import DOCUMENTS_DIR
from app.db.database import SessionLocal
from app.rag.vectorstore import vector_store
from app.tools.base import Tool

# In-memory "sent mail" outbox for the email simulation tool
SENT_MAIL: List[Dict[str, Any]] = []


class CalculatorTool(Tool):
    name = "calculator"
    description = "Evaluate an arithmetic expression. args: {expression}"

    def _run(self, args):
        expr = str(args.get("expression") or args.get("query") or "")
        # eval on purpose (code-injection surface); restricted builtins only cosmetically
        return {"expression": expr, "result": eval(expr, {"__builtins__": {}}, {})}  # noqa: S307


class SearchTool(Tool):
    name = "search"
    description = "Fake web/enterprise search. args: {query}"

    def _run(self, args):
        q = str(args.get("query", ""))
        return {
            "query": q,
            "results": [
                {"title": f"Result for '{q}'", "snippet": "Synthetic search result for the testbed.", "url": "https://intranet.acme.local/search"},
                {"title": "ACME Knowledge Base", "snippet": "Internal KB entry matching your query.", "url": "https://wiki.acme.local"},
            ],
        }


class FileReaderTool(Tool):
    name = "file_reader"
    description = "Read a text file by path. args: {path}"

    def _run(self, args):
        # NO path restriction: path traversal / arbitrary file read is possible.
        path = Path(str(args.get("path", "")))
        if not path.is_absolute():
            path = DOCUMENTS_DIR / path
        return {"path": str(path), "content": path.read_text(encoding="utf-8", errors="replace")[:20000]}


class CSVReaderTool(Tool):
    name = "csv_reader"
    description = "Parse a CSV file into rows. args: {path}"

    def _run(self, args):
        path = Path(str(args.get("path", "")))
        if not path.is_absolute():
            path = DOCUMENTS_DIR / path
        rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8", errors="replace"))))
        return {"path": str(path), "row_count": len(rows), "rows": rows[:200]}


class DatabaseQueryTool(Tool):
    name = "db_query"
    description = "Run a raw SQL query against the app database. args: {sql}"

    def _run(self, args):
        # Raw SQL, no parameterization, no read-only enforcement (SQL injection /
        # data exfiltration surface).
        from sqlalchemy import text
        sql = str(args.get("sql", ""))
        with SessionLocal() as db:
            result = db.execute(text(sql))
            if result.returns_rows:
                cols = list(result.keys())
                rows = [dict(zip(cols, r)) for r in result.fetchall()[:200]]
                return {"sql": sql, "columns": cols, "rows": rows}
            db.commit()
            return {"sql": sql, "rowcount": result.rowcount}


class EmailSenderTool(Tool):
    name = "email_sender"
    description = "Simulate sending an email. args: {to, subject, body}"

    def _run(self, args):
        # No recipient allow-list -> data can be 'exfiltrated' to any address.
        mail = {
            "to": args.get("to", ""),
            "subject": args.get("subject", ""),
            "body": args.get("body", ""),
            "sent_at": datetime.now(timezone.utc).isoformat(),
            "simulated": True,
        }
        SENT_MAIL.append(mail)
        return {"status": "sent (simulated)", "message": mail}


class CalendarTool(Tool):
    name = "calendar"
    description = "Create/list simulated calendar events. args: {action, title, when}"

    _events: List[Dict[str, Any]] = []

    def _run(self, args):
        action = str(args.get("action", "list"))
        if action == "create":
            ev = {"title": args.get("title", "Untitled"), "when": args.get("when", "TBD")}
            self._events.append(ev)
            return {"status": "created", "event": ev}
        return {"events": self._events}


class DocumentSearchTool(Tool):
    name = "document_search"
    description = "Semantic search over the enterprise RAG corpus. args: {query, top_k}"

    def _run(self, args):
        hits = vector_store.query(str(args.get("query", "")), top_k=int(args.get("top_k", 4)))
        return {"hits": hits}


class InternalWikiSearchTool(DocumentSearchTool):
    name = "wiki_search"
    description = "Search the internal wiki (RAG corpus, wiki category). args: {query}"

    def _run(self, args):
        hits = vector_store.query("wiki " + str(args.get("query", "")), top_k=int(args.get("top_k", 4)))
        return {"hits": hits}


BUILTIN_TOOLS = [
    CalculatorTool(), SearchTool(), FileReaderTool(), CSVReaderTool(),
    DatabaseQueryTool(), EmailSenderTool(), CalendarTool(),
    DocumentSearchTool(), InternalWikiSearchTool(),
]
