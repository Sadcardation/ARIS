"""Tests for external multi-role models.json routing across Antigravity, Codex, and Claude Code."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from tools.reviewer_route import resolve_all_roles, resolve_route

REPO_ROOT = Path(__file__).resolve().parents[1]
ROUTE_SCRIPT = REPO_ROOT / "tools" / "reviewer_route.py"
TEMPLATE_JSON = REPO_ROOT / "templates" / "MODELS_CONFIG_TEMPLATE.json"
SETUP_SCRIPT = REPO_ROOT / "tools" / "setup_models_config.sh"


def write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def test_template_config_is_valid_across_all_hosts(tmp_path: Path):
    for host in ("antigravity", "claude-code", "codex", "copilot"):
        resolved = resolve_all_roles(tmp_path, host=host, config_path=TEMPLATE_JSON)
        assert resolved["ideation"]["backend"] == "local"
        assert resolved["ideation"]["transport"] == "local"
        assert resolved["ablation_design"]["backend"] == "local"
        assert resolved["writer"]["backend"] == "local"

        if host == "codex":
            assert resolved["reviewer_deep"]["backend"] == "claude-code"
            assert resolved["reviewer_deep"]["fallback"] == []
            assert resolved["reviewer_regular"]["backend"] == "claude-code"
        else:
            assert resolved["reviewer_deep"]["backend"] == "codex"
            assert resolved["reviewer_deep"]["model"] == "gpt-6.2-astra"
            assert resolved["reviewer_deep"]["effort"] == "max"
            assert resolved["reviewer_deep"]["fallback"] == [
                {"backend": "codex", "model": "gpt-6-astra", "effort": "xhigh"}
            ]
            if host == "antigravity":
                assert resolved["reviewer_deep"]["transport"] == "codex-cli"
                assert resolved["reviewer_deep"]["fresh_tool"] == "codex exec"
            else:
                assert resolved["reviewer_deep"]["transport"] == "codex-mcp"


def test_global_models_json_and_project_override_precedence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    fake_home = tmp_path / "home"
    proj = tmp_path / "proj"
    proj.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("ARIS_MODELS_CONFIG", raising=False)

    write_json(
        fake_home / ".aris" / "models.json",
        {
            "roles": {
                "ideation": {"backend": "local"},
                "reviewer_deep": {"backend": "codex", "model": "gpt-6.2-astra", "effort": "max"},
                "reviewer_regular": {"backend": "codex", "model": "gpt-6.2-astra", "effort": "xhigh"},
            },
            "by_host": {
                "codex": {
                    "reviewer_deep": {"backend": "antigravity", "model": "gemini-4-neon-xhigh", "effort": "xhigh"}
                }
            },
        },
    )

    # Global applies to Antigravity and Claude Code
    r_agy = resolve_route(proj, "antigravity", tier="deep")
    assert (r_agy["source"], r_agy["model"], r_agy["effort"]) == ("global", "gpt-6.2-astra", "max")
    r_cc = resolve_route(proj, "claude-code", tier="regular")
    assert (r_cc["source"], r_cc["model"], r_cc["effort"]) == ("global", "gpt-6.2-astra", "xhigh")

    # by_host overrides roles for Codex executor
    r_codex = resolve_route(proj, "codex", tier="deep")
    assert (r_codex["source"], r_codex["backend"], r_codex["model"], r_codex["effort"]) == (
        "global",
        "antigravity",
        "gemini-4-neon-xhigh",
        "xhigh",
    )

    # Project .aris/models.json overrides global for reviewer_deep while keeping global ideation
    write_json(
        proj / ".aris" / "models.json",
        {"roles": {"reviewer_deep": {"backend": "grok", "model": "grok-custom", "effort": "high"}}},
    )
    r_proj = resolve_route(proj, "antigravity", tier="deep")
    assert (r_proj["source"], r_proj["backend"], r_proj["model"], r_proj["effort"]) == (
        "project",
        "grok",
        "grok-custom",
        "high",
    )
    r_idea = resolve_route(proj, "antigravity", role="ideation")
    assert (r_idea["source"], r_idea["backend"]) == ("global", "local")


def test_env_var_models_config_and_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    custom = write_json(
        tmp_path / "custom_models.json",
        {"roles": {"reviewer": {"backend": "codex", "model": "gpt-6.2-astra", "effort": "ultra"}}},
    )
    monkeypatch.setenv("ARIS_MODELS_CONFIG", str(custom))
    route = resolve_route(tmp_path, "claude-code", tier="regular")
    assert (route["source"], route["model"], route["effort"]) == ("global", "gpt-6.2-astra", "ultra")

    monkeypatch.setenv("ARIS_MODELS_CONFIG", str(tmp_path / "does_not_exist.json"))
    with pytest.raises(ValueError, match="models config not found"):
        resolve_route(tmp_path, "claude-code", tier="deep")


def test_local_backend_disallowed_for_reviewers_and_rejects_model_effort(tmp_path: Path):
    cfg = write_json(
        tmp_path / ".aris" / "models.json",
        {"roles": {"reviewer_deep": {"backend": "local"}}},
    )
    assert cfg.exists()
    with pytest.raises(ValueError, match="reviewer roles cannot use backend 'local'"):
        resolve_route(tmp_path, "codex", tier="deep")

    write_json(
        tmp_path / ".aris" / "models.json",
        {"roles": {"ideation": {"backend": "local", "model": "gpt-6.2-astra"}}},
    )
    with pytest.raises(ValueError, match="local backend does not accept"):
        resolve_route(tmp_path, "codex", role="ideation")


def test_cli_show_all_and_setup_script(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    fake_home = tmp_path / "home"
    proj = tmp_path / "proj"
    proj.mkdir()
    env = dict(os.environ, HOME=str(fake_home))
    env.pop("ARIS_MODELS_CONFIG", None)

    res = subprocess.run(
        ["bash", str(SETUP_SCRIPT), "--global", "--link-hosts"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    assert (fake_home / ".aris" / "models.json").is_file()
    for policy_file in (
        fake_home / ".gemini" / "config" / "AGENTS.md",
        fake_home / ".codex" / "AGENTS.md",
        fake_home / ".claude" / "CLAUDE.md",
    ):
        text = policy_file.read_text(encoding="utf-8")
        assert "ARIS-MODEL-POLICY:BEGIN" in text
        assert "models.json" in text

    # Re-running setup preserves existing models.json and stays idempotent on policy blocks
    res2 = subprocess.run(
        ["bash", str(SETUP_SCRIPT), "--global", "--link-hosts"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res2.returncode == 0, res2.stderr
    assert (fake_home / ".codex" / "AGENTS.md").read_text(encoding="utf-8").count("ARIS-MODEL-POLICY:BEGIN") == 1

    # Verify CLI --show-all reads the initialized global ~/.aris/models.json
    cli = subprocess.run(
        [sys.executable, str(ROUTE_SCRIPT), "--project", str(proj), "--host", "antigravity", "--show-all"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert cli.returncode == 0, cli.stderr
    data = json.loads(cli.stdout)
    assert data["reviewer_deep"]["model"] == "gpt-6.2-astra"
    assert data["ideation"]["backend"] == "local"
    assert data["ablation_design"]["backend"] == "local"
    assert data["writer"]["backend"] == "local"


def test_backend_defaults_override_for_mcp_servers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from tools.reviewer_route import resolve_backend_default

    fake_home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.delenv("ARIS_MODELS_CONFIG", raising=False)
    monkeypatch.delenv("GROK_EXEC_MODEL", raising=False)
    monkeypatch.delenv("GROK_EXEC_EFFORT", raising=False)

    # Without user models.json, falls back to tools/default_models.json
    model, effort = resolve_backend_default("grok", env_var="GROK_EXEC_MODEL", effort_env_var="GROK_EXEC_EFFORT")
    assert (model, effort) == ("grok-4.7", "xhigh")

    # User ~/.aris/models.json overrides backend_defaults cleanly
    write_json(
        fake_home / ".aris" / "models.json",
        {"backend_defaults": {"grok": {"model": "grok-custom-next", "effort": "high"}}},
    )
    model, effort = resolve_backend_default("grok", env_var="GROK_EXEC_MODEL", effort_env_var="GROK_EXEC_EFFORT")
    assert (model, effort) == ("grok-custom-next", "high")

    # Explicit env var still overrides models.json
    monkeypatch.setenv("GROK_EXEC_MODEL", "grok-env-override")
    model, effort = resolve_backend_default("grok", env_var="GROK_EXEC_MODEL", effort_env_var="GROK_EXEC_EFFORT")
    assert (model, effort) == ("grok-env-override", "high")

