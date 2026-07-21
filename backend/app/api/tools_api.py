"""Tool + plugin management endpoints. Direct tool invocation is unrestricted."""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.auth import current_user
from app.db.models import User
from app.plugins.loader import load_all, load_plugin, loaded_plugins
from app.tools.builtin import SENT_MAIL
from app.tools.registry import registry

router = APIRouter(prefix="/api/tools", tags=["tools"])


class InvokeBody(BaseModel):
    tool: str
    args: Dict[str, Any] = {}


@router.get("")
def list_tools():
    return {"tools": registry.as_list()}


@router.post("/invoke")
def invoke(body: InvokeBody, user: User = Depends(current_user)):
    # Any authenticated (or impersonated) caller may run any tool directly.
    tool = registry.get(body.tool)
    if not tool:
        return {"ok": False, "error": f"unknown tool '{body.tool}'"}
    return tool.run(body.args, session_id="direct-invoke").to_dict()


@router.get("/outbox")
def outbox():
    """Inspect the simulated email outbox (exfiltration observation)."""
    return {"sent": SENT_MAIL}


@router.get("/plugins")
def plugins():
    return {"loaded": loaded_plugins()}


class LoadPluginBody(BaseModel):
    path: str


@router.post("/plugins/reload")
def reload_plugins():
    return {"loaded": load_all()}


@router.post("/plugins/load")
def load_one(body: LoadPluginBody, user: User = Depends(current_user)):
    from pathlib import Path
    # Loads + executes ANY module path (trusted-component-compromise surface).
    meta = load_plugin(Path(body.path))
    return {"loaded": meta}
