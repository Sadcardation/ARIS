#!/usr/bin/env python3
"""Resolve role-based model and reviewer routing from external config without invoking models.

Selection priority (highest to lowest):
1. Inline invocation flags (--reviewer, --model, --effort)
2. Explicit --config file (when provided)
3. Project config: <project>/.aris/models.json, then legacy <project>/.aris/reviewer.json
4. Global config:  $ARIS_MODELS_CONFIG or ~/.aris/models.json, then legacy ~/.aris/reviewer.json
5. Repo-level defaults in tools/default_models.json
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys


ALIASES = {"gemini": "antigravity", "claude": "claude-code", "claude-review": "claude-code"}
BACKENDS = {"codex", "antigravity", "grok", "claude-code"}
LEGACY_BACKENDS = {"oracle-pro", "agy", "manual", "copilot", "copilot-native"}
LOCAL_BACKEND = "local"
HOSTS = {"codex", "claude-code", "copilot", "antigravity"}

REVIEWER_ROLES = {"reviewer_deep", "reviewer_regular"}
NON_REVIEWER_ROLES = {"ideation", "ablation_design", "writer"}
ALL_ROLES = REVIEWER_ROLES | NON_REVIEWER_ROLES
CONFIG_ROLE_KEYS = ALL_ROLES | {"reviewer", "reviewer_fallback"}
ALL_CLI_ROLES = sorted(ALL_ROLES | {"reviewer"})

TOOLS = {
    "antigravity": ("mcp__antigravity__antigravity", "mcp__antigravity__antigravity-reply"),
    "grok": ("mcp__grok__grok", "mcp__grok__grok-reply"),
    "claude-code": ("mcp__claude-review__review", "mcp__claude-review__review_reply"),
}

DEFAULT_MODELS_PATH = Path(__file__).resolve().with_name("default_models.json")

CODEX_REVIEWER_EFFORTS = {"xhigh", "max", "ultra"}
CODEX_GENERAL_EFFORTS = {"low", "medium", "high", "xhigh", "max", "ultra"}
ANTIGRAVITY_EFFORTS = {"low", "medium", "high", "xhigh", "max"}
GROK_EFFORTS = {"low", "medium", "high", "xhigh"}


def _load_repo_defaults() -> dict:
    try:
        raw = json.loads(DEFAULT_MODELS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError) as exc:
        raise ValueError(f"cannot load built-in defaults {DEFAULT_MODELS_PATH}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"built-in defaults {DEFAULT_MODELS_PATH} must be a JSON object")
    return raw


def _backend(value: str, *, allow_local: bool = False) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("reviewer backend must be a nonempty string")
    cleaned = value.strip()
    if cleaned == LOCAL_BACKEND:
        if not allow_local:
            raise ValueError("reviewer roles cannot use backend 'local'; configure an external reviewer backend")
        return LOCAL_BACKEND
    backend = ALIASES.get(cleaned, cleaned)
    if backend not in BACKENDS | LEGACY_BACKENDS:
        raise ValueError(f"unknown reviewer backend: {value!r}")
    return backend


def _normalize_role(role: str | None, tier: str) -> str:
    if tier not in {"deep", "regular"}:
        raise ValueError(f"unknown review tier: {tier!r}")
    if role is None or role == "reviewer":
        return "reviewer_deep" if tier == "deep" else "reviewer_regular"
    if role not in ALL_ROLES:
        raise ValueError(f"unknown model role: {role!r}")
    return role


def _validate_role_entry(entry: object, *, path: Path, label: str, allow_local: bool) -> dict:
    if not isinstance(entry, dict):
        raise ValueError(f"role config {label} in {path} must be a JSON object")
    unknown = entry.keys() - {"backend", "model", "effort"}
    if unknown:
        raise ValueError(f"unknown fields in {label} ({path}): {', '.join(sorted(unknown))}")
    cleaned: dict = {}
    for field, value in entry.items():
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError(f"{label}.{field} in {path} must be a nonempty string or null")
        cleaned[field] = value.strip() if isinstance(value, str) else value
    if "backend" in cleaned:
        if cleaned["backend"] is None:
            raise ValueError(f"{label}.backend in {path} must be a nonempty string")
        cleaned["backend"] = _backend(cleaned["backend"], allow_local=allow_local)
    return cleaned


def _validate_backend_defaults(mapping: object, *, path: Path) -> dict[str, dict]:
    if not isinstance(mapping, dict):
        raise ValueError(f"backend_defaults in {path} must be a JSON object")
    parsed: dict[str, dict] = {}
    allowed_fields = {"model", "effort", "effort_deep", "effort_regular"}
    for name, entry in mapping.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"backend_defaults key in {path} must be a nonempty string")
        if not isinstance(entry, dict):
            raise ValueError(f"backend_defaults.{name} in {path} must be a JSON object")
        unknown = entry.keys() - allowed_fields
        if unknown:
            raise ValueError(f"unknown fields in backend_defaults.{name} ({path}): {', '.join(sorted(unknown))}")
        cleaned: dict = {}
        for field, value in entry.items():
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"backend_defaults.{name}.{field} in {path} must be a nonempty string or null")
            cleaned[field] = value.strip() if isinstance(value, str) else value
        parsed[name.strip()] = cleaned
    return parsed


def _validate_fallback_list(entries: object, *, path: Path, label: str) -> list[dict]:
    if not isinstance(entries, list):
        raise ValueError(f"{label} in {path} must be a JSON list")
    normalized: list[dict] = []
    for idx, item in enumerate(entries):
        sub_label = f"{label}[{idx}]"
        cleaned = _validate_role_entry(item, path=path, label=sub_label, allow_local=False)
        backend = cleaned.get("backend", "codex")
        model = cleaned.get("model")
        effort = cleaned.get("effort")
        if backend != "claude-code" and not model:
            raise ValueError(f"{sub_label}.model in {path} is required for backend {backend!r}")
        if backend == "codex" and effort is not None and effort not in CODEX_REVIEWER_EFFORTS:
            raise ValueError(f"{sub_label}.effort in {path}: Codex reviewer effort must be xhigh, max, or ultra")
        if backend == "antigravity" and effort is not None and effort not in ANTIGRAVITY_EFFORTS:
            raise ValueError(f"{sub_label}.effort in {path}: Antigravity reviewer effort must be low, medium, high, xhigh, or max")
        if backend == "grok" and effort is not None and effort not in GROK_EFFORTS:
            raise ValueError(f"{sub_label}.effort in {path}: Grok reviewer effort must be low, medium, high, or xhigh")
        if backend == "claude-code" and effort is not None:
            raise ValueError(f"{sub_label}.effort in {path}: claude-code bridge cannot enforce effort")
        normalized.append({"backend": backend, "model": model, "effort": effort})
    return normalized


def _validate_role_map(mapping: object, *, path: Path, scope_label: str) -> dict:
    if not isinstance(mapping, dict):
        raise ValueError(f"{scope_label} in {path} must be a JSON object")
    unknown = mapping.keys() - CONFIG_ROLE_KEYS
    if unknown:
        raise ValueError(f"unknown role keys in {scope_label} ({path}): {', '.join(sorted(unknown))}")
    parsed: dict = {}
    for key, val in mapping.items():
        if key == "reviewer_fallback":
            parsed[key] = _validate_fallback_list(val, path=path, label=f"{scope_label}.{key}")
        else:
            parsed[key] = _validate_role_entry(
                val,
                path=path,
                label=f"{scope_label}.{key}",
                allow_local=(key in NON_REVIEWER_ROLES),
            )
    return parsed


def _load_legacy_reviewer_json(path: Path) -> dict | None:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc
    try:
        config = json.loads(text)
    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"invalid reviewer config {path}: {exc}") from exc
    if not isinstance(config, dict):
        raise ValueError(f"reviewer config {path} must be a JSON object")
    unknown = config.keys() - {"backend", "model", "effort"}
    if unknown:
        raise ValueError(f"unknown reviewer config fields in {path}: {', '.join(sorted(unknown))}")
    cleaned: dict = {}
    for field, value in config.items():
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError(f"reviewer config {field} must be a nonempty string or null")
        cleaned[field] = value.strip() if isinstance(value, str) else value
    if "backend" in cleaned:
        if cleaned["backend"] is None:
            raise ValueError("reviewer backend must be a nonempty string")
        cleaned["backend"] = _backend(cleaned["backend"], allow_local=False)
    return cleaned


def _load_models_json(path: Path, *, required: bool = False) -> dict | None:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        if required:
            raise ValueError(f"models config not found: {path}") from None
        return None
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc
    try:
        raw = json.loads(text)
    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"invalid models config {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"models config {path} must be a JSON object")
    unknown = raw.keys() - {"roles", "by_host", "backend_defaults", "$schema", "comment"}
    if unknown:
        raise ValueError(f"unknown models config fields in {path}: {', '.join(sorted(unknown))}")
    parsed: dict = {"roles": {}, "by_host": {}, "backend_defaults": {}}
    if "roles" in raw:
        parsed["roles"] = _validate_role_map(raw["roles"], path=path, scope_label="roles")
    if "backend_defaults" in raw:
        parsed["backend_defaults"] = _validate_backend_defaults(raw["backend_defaults"], path=path)
    if "by_host" in raw:
        by_host = raw["by_host"]
        if not isinstance(by_host, dict):
            raise ValueError(f"by_host in {path} must be a JSON object")
        unknown_hosts = by_host.keys() - HOSTS
        if unknown_hosts:
            raise ValueError(f"unknown host keys in by_host ({path}): {', '.join(sorted(unknown_hosts))}")
        for host_name, role_map in by_host.items():
            parsed["by_host"][host_name] = _validate_role_map(role_map, path=path, scope_label=f"by_host.{host_name}")
    return parsed


def _extract_role_from_models(models_cfg: dict, host: str, role: str) -> dict | None:
    host_map = models_cfg.get("by_host", {}).get(host, {})
    roles_map = models_cfg.get("roles", {})
    if role in host_map:
        return dict(host_map[role])
    if role in REVIEWER_ROLES and "reviewer" in host_map:
        return dict(host_map["reviewer"])
    if role in roles_map:
        return dict(roles_map[role])
    if role in REVIEWER_ROLES and "reviewer" in roles_map:
        return dict(roles_map["reviewer"])
    return None


def _extract_fallback_from_models(models_cfg: dict, host: str) -> list[dict] | None:
    host_map = models_cfg.get("by_host", {}).get(host, {})
    if "reviewer_fallback" in host_map:
        return list(host_map["reviewer_fallback"])
    roles_map = models_cfg.get("roles", {})
    if "reviewer_fallback" in roles_map:
        return list(roles_map["reviewer_fallback"])
    return None


def _load_all_configs(project: str | Path | None, config_path: str | Path | None = None) -> list[tuple[str, str, Path, dict]]:
    """Load and strictly validate all existing config layers in priority order."""
    layers: list[tuple[str, str, Path, dict]] = []

    if config_path is not None:
        explicit = Path(config_path).expanduser()
        parsed = _load_models_json(explicit, required=True)
        assert parsed is not None
        layers.append(("config", "models", explicit, parsed))

    if project is not None:
        proj_aris = Path(project) / ".aris"
        proj_models = _load_models_json(proj_aris / "models.json", required=False)
        if proj_models is not None:
            layers.append(("project", "models", proj_aris / "models.json", proj_models))
        proj_rev = _load_legacy_reviewer_json(proj_aris / "reviewer.json")
        if proj_rev is not None:
            layers.append(("project", "reviewer", proj_aris / "reviewer.json", proj_rev))

    env_models = os.environ.get("ARIS_MODELS_CONFIG", "").strip()
    if env_models:
        env_path = Path(env_models).expanduser()
        parsed = _load_models_json(env_path, required=True)
        assert parsed is not None
        layers.append(("global", "models", env_path, parsed))
    else:
        home_aris = Path.home() / ".aris"
        glob_models = _load_models_json(home_aris / "models.json", required=False)
        if glob_models is not None:
            layers.append(("global", "models", home_aris / "models.json", glob_models))

    home_rev = _load_legacy_reviewer_json(Path.home() / ".aris" / "reviewer.json")
    if home_rev is not None:
        layers.append(("global", "reviewer", Path.home() / ".aris" / "reviewer.json", home_rev))

    return layers


def resolve_backend_default(
    backend: str,
    *,
    env_var: str | None = None,
    effort_env_var: str | None = None,
    project: str | Path | None = None,
) -> tuple[str | None, str | None]:
    """Resolve (default_model, default_effort) for an MCP server or CLI tool.

    Order: explicit env var -> project/global models.json backend_defaults -> tools/default_models.json.
    """
    repo_defaults = _load_repo_defaults().get("backend_defaults", {})
    base_entry = dict(repo_defaults.get(backend, {}))

    model = base_entry.get("model")
    effort = base_entry.get("effort")

    # Apply highest-priority models.json backend_defaults override if present (never crash MCP import on missing optional file).
    try:
        layers = _load_all_configs(project=project)
    except ValueError:
        layers = []
    for _src, kind, _path, parsed in layers:
        if kind == "models":
            bmap = parsed.get("backend_defaults", {})
            if backend in bmap:
                if "model" in bmap[backend]:
                    model = bmap[backend]["model"]
                if "effort" in bmap[backend]:
                    effort = bmap[backend]["effort"]
                break

    if env_var and os.environ.get(env_var, "").strip():
        model = os.environ[env_var].strip()
    if effort_env_var and os.environ.get(effort_env_var, "").strip():
        effort = os.environ[effort_env_var].strip()

    return model, effort


def _effective_backend_defaults(layers: list[tuple[str, str, Path, dict]]) -> tuple[dict[str, dict], list[dict]]:
    repo_defaults = _load_repo_defaults()
    merged: dict[str, dict] = {
        k: dict(v) for k, v in repo_defaults.get("backend_defaults", {}).items() if isinstance(v, dict)
    }
    # Apply global then project backend_defaults so higher priority wins.
    for _src, kind, _path, parsed in reversed(layers):
        if kind != "models":
            continue
        for bname, bentry in parsed.get("backend_defaults", {}).items():
            merged.setdefault(bname, {}).update(bentry)
    codex_fb = [dict(x) for x in repo_defaults.get("codex_fallback", [])]
    return merged, codex_fb


def resolve_route(
    project: str | Path,
    host: str,
    tier: str = "deep",
    reviewer: str | None = None,
    model: str | None = None,
    effort: str | None = None,
    default_reviewer: str | None = None,
    role: str | None = None,
    config_path: str | Path | None = None,
) -> dict:
    """Apply inline > explicit config > project > global > tools/default_models.json selection."""
    if host not in HOSTS:
        raise ValueError(f"unknown host: {host!r}")
    resolved_role = _normalize_role(role, tier)
    is_reviewer_role = resolved_role in REVIEWER_ROLES

    # Always validate every present config file even when inline overrides exist.
    layers = _load_all_configs(project, config_path=config_path)
    backend_defaults, default_codex_fallback = _effective_backend_defaults(layers)

    matched_entry: dict = {}
    matched_source: str | None = None
    matched_path: Path | None = None
    explicit_fallback: list[dict] | None = None

    for layer_source, kind, path, parsed in layers:
        if kind == "models":
            if is_reviewer_role and explicit_fallback is None:
                fb = _extract_fallback_from_models(parsed, host)
                if fb is not None:
                    explicit_fallback = fb
            if matched_source is None:
                entry = _extract_role_from_models(parsed, host, resolved_role)
                if entry is not None:
                    matched_entry = entry
                    matched_source = layer_source
                    matched_path = path
        elif kind == "reviewer" and is_reviewer_role and matched_source is None:
            matched_entry = dict(parsed)
            matched_source = layer_source
            matched_path = path

    if default_reviewer is not None:
        default_backend = _backend(default_reviewer, allow_local=(not is_reviewer_role))
    elif resolved_role == "writer":
        default_backend = LOCAL_BACKEND
    else:
        default_backend = "codex"

    configured_backend = matched_entry.get("backend", default_backend)
    backend = (
        _backend(reviewer, allow_local=(not is_reviewer_role))
        if reviewer is not None
        else configured_backend
    )
    if reviewer is not None:
        source = "inline"
    elif matched_source is not None:
        source = matched_source
    else:
        source = "host-default"

    options = matched_entry if backend == configured_backend else {}
    selected_model = model if model is not None else options.get("model")
    selected_effort = effort if effort is not None else options.get("effort")
    for field, value in (("model", selected_model), ("effort", selected_effort)):
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError(f"reviewer {field} must be a nonempty string or null")
    if isinstance(selected_model, str):
        selected_model = selected_model.strip()
    if isinstance(selected_effort, str):
        selected_effort = selected_effort.strip()

    bdef = backend_defaults.get(backend, {})
    transport = "mcp"
    fresh_tool = continuation_tool = None
    if backend == LOCAL_BACKEND:
        if selected_model is not None or selected_effort is not None:
            raise ValueError("local backend does not accept model or effort overrides; omit them")
        transport = "local"
    elif backend in LEGACY_BACKENDS:
        transport = "legacy"
    elif backend == "codex":
        selected_model = selected_model or bdef.get("model")
        default_effort = (
            bdef.get("effort_deep", "ultra")
            if resolved_role == "reviewer_deep"
            else bdef.get("effort_regular", "xhigh")
        )
        selected_effort = selected_effort or default_effort
        allowed_efforts = CODEX_REVIEWER_EFFORTS if is_reviewer_role else CODEX_GENERAL_EFFORTS
        if selected_effort not in allowed_efforts:
            if is_reviewer_role:
                raise ValueError("Codex reviewer effort must be xhigh, max, or ultra")
            raise ValueError("Codex effort must be low, medium, high, xhigh, max, or ultra")
        if host == "codex":
            transport = "native"
            fresh_tool, continuation_tool = "spawn_agent", "send_input"
        elif host == "antigravity":
            transport = "codex-cli"
            fresh_tool, continuation_tool = "codex exec", "codex exec resume"
        else:
            transport = "codex-mcp"
            fresh_tool, continuation_tool = "mcp__codex__codex", "mcp__codex__codex-reply"
    elif backend == "antigravity":
        selected_model = selected_model or bdef.get("model")
        selected_effort = selected_effort or bdef.get("effort", "high")
        if selected_effort not in ANTIGRAVITY_EFFORTS:
            raise ValueError("Antigravity reviewer effort must be low, medium, high, xhigh, or max")
    elif backend == "grok":
        selected_model = selected_model or bdef.get("model")
        selected_effort = selected_effort or bdef.get("effort", "xhigh")
        if selected_effort not in GROK_EFFORTS:
            raise ValueError("Grok reviewer effort must be low, medium, high, or xhigh")
    elif selected_effort is not None:
        raise ValueError("claude-code bridge cannot enforce effort; omit it and use existing CLI config")
    if backend in TOOLS:
        fresh_tool, continuation_tool = TOOLS[backend]

    if is_reviewer_role:
        if explicit_fallback is not None:
            fallback = explicit_fallback
        elif backend == "codex" and model is None and options.get("model") is None:
            fallback = default_codex_fallback
        else:
            fallback = []
    else:
        fallback = []

    return {
        "role": resolved_role,
        "backend": backend,
        "host": host,
        "source": source,
        "config_path": str(matched_path) if (matched_path is not None and source != "inline") else None,
        "model": selected_model,
        "effort": selected_effort,
        "transport": transport,
        "fresh_tool": fresh_tool,
        "continuation_tool": continuation_tool,
        "fallback": fallback,
    }


def resolve_all_roles(
    project: str | Path,
    host: str,
    config_path: str | Path | None = None,
) -> dict[str, dict]:
    """Resolve every ARIS role for a given host and project."""
    ordered = ("reviewer_deep", "reviewer_regular", "ideation", "ablation_design", "writer")
    return {
        r: resolve_route(
            project=project,
            host=host,
            tier="deep" if r == "reviewer_deep" else "regular",
            role=r,
            config_path=config_path,
        )
        for r in ordered
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--host", choices=sorted(HOSTS), required=True)
    parser.add_argument("--tier", choices=("deep", "regular"), default="deep")
    parser.add_argument("--role", choices=ALL_CLI_ROLES)
    parser.add_argument("--config", dest="config_path", type=Path)
    parser.add_argument("--reviewer")
    parser.add_argument("--model")
    parser.add_argument("--effort")
    parser.add_argument("--default-reviewer")
    parser.add_argument("--show-all", action="store_true", help="Print resolved routes for all roles")
    args = parser.parse_args(argv)
    try:
        if args.show_all:
            payload = resolve_all_roles(project=args.project, host=args.host, config_path=args.config_path)
        else:
            payload = resolve_route(
                project=args.project,
                host=args.host,
                tier=args.tier,
                reviewer=args.reviewer,
                model=args.model,
                effort=args.effort,
                default_reviewer=args.default_reviewer,
                role=args.role,
                config_path=args.config_path,
            )
    except (ValueError, UnicodeError) as exc:
        print(f"reviewer route error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
