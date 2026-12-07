"""Shared helper for MCP servers to read default models/efforts from ARIS external config."""

from __future__ import annotations

import importlib.util
from pathlib import Path


def resolve_mcp_defaults(
    backend: str,
    *,
    env_var: str | None = None,
    effort_env_var: str | None = None,
) -> tuple[str, str]:
    route_py = Path(__file__).resolve().parents[1] / "tools" / "reviewer_route.py"
    spec = importlib.util.spec_from_file_location("aris_reviewer_route", route_py)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    model, effort = mod.resolve_backend_default(
        backend,
        env_var=env_var,
        effort_env_var=effort_env_var,
    )
    return (model or ""), (effort or "")
