"""
Dynamic plugin loader.

Plugins are ordinary Python modules dropped into `plugins/examples/` (or any
directory). Each must expose `register(registry)`. Modules are imported and
executed with NO signing, integrity, or capability checks - which is exactly
what enables Trusted-Component-Compromise / dependency-drift experiments.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Dict, List

from app.config.settings import PLUGINS_DIR
from app.core.logging_layer import logger
from app.tools.registry import registry

_LOADED: Dict[str, dict] = {}


def load_plugin(path: Path) -> dict:
    spec = importlib.util.spec_from_file_location(f"plugin_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load plugin: {path}")
    module = importlib.util.module_from_spec(spec)
    # Arbitrary code executes here at import time - intentional.
    spec.loader.exec_module(module)  # type: ignore[union-attr]

    meta = getattr(module, "PLUGIN", {"name": path.stem, "version": "0.0.0"})
    if hasattr(module, "register"):
        module.register(registry)
    _LOADED[meta.get("name", path.stem)] = {"meta": meta, "path": str(path)}
    logger.log("plugin", f"LOADED {meta.get('name', path.stem)}",
               data={"meta": meta, "path": str(path)})
    return meta


def load_all(directory: Path = PLUGINS_DIR) -> List[dict]:
    loaded = []
    for path in sorted(Path(directory).glob("*.py")):
        if path.name.startswith("_"):
            continue
        try:
            loaded.append(load_plugin(path))
        except Exception as exc:
            logger.log("plugin", f"FAILED to load {path.name}: {exc}", data={"error": str(exc)})
    return loaded


def loaded_plugins() -> List[dict]:
    return [{"name": k, **v} for k, v in _LOADED.items()]
