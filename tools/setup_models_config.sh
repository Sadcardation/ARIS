#!/usr/bin/env bash
# setup_models_config.sh — Initialize external ARIS model routing (~/.aris/models.json
# or <project>/.aris/models.json) and optionally install the managed ARIS model-policy
# block into global host instruction files (Antigravity, Codex CLI, Claude Code).
#
# Usage:
#   bash tools/setup_models_config.sh [--global] [--project <dir>] [--link-hosts] [--force]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ARIS_REPO="$(cd "$SCRIPT_DIR/.." && pwd)"
TEMPLATE_JSON="$ARIS_REPO/templates/MODELS_CONFIG_TEMPLATE.json"
POLICY_TMPL="$ARIS_REPO/templates/MODEL_POLICY_TEMPLATE.md"

DO_GLOBAL=false
PROJECT_DIR=""
LINK_HOSTS=false
FORCE=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        --global) DO_GLOBAL=true; shift ;;
        --project) PROJECT_DIR="$2"; shift 2 ;;
        --link-hosts) LINK_HOSTS=true; shift ;;
        --force) FORCE=true; shift ;;
        -h|--help)
            sed -n '2,10p' "$0"
            exit 0
            ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done

if ! $DO_GLOBAL && [[ -z "$PROJECT_DIR" ]] && ! $LINK_HOSTS; then
    DO_GLOBAL=true
    LINK_HOSTS=true
fi

install_json() {
    local dst="$1"
    mkdir -p "$(dirname "$dst")"
    if [[ -f "$dst" ]] && ! $FORCE; then
        echo "keep existing: $dst (pass --force to overwrite)"
    else
        cp "$TEMPLATE_JSON" "$dst"
        echo "wrote: $dst"
    fi
}

upsert_policy_block() {
    local dst="$1"
    mkdir -p "$(dirname "$dst")"
    python3 - "$dst" "$POLICY_TMPL" <<'PYEOF'
import pathlib, re, sys

dst = pathlib.Path(sys.argv[1])
block = pathlib.Path(sys.argv[2]).read_text(encoding="utf-8").strip() + "\n"
begin = "<!-- ARIS-MODEL-POLICY:BEGIN -->"
end = "<!-- ARIS-MODEL-POLICY:END -->"
orig = dst.read_text(encoding="utf-8") if dst.exists() else ""
pattern = re.compile(re.escape(begin) + r".*?" + re.escape(end) + r"\n?", re.DOTALL)
if pattern.search(orig):
    updated = pattern.sub(block, orig, count=1)
else:
    sep = "\n" if (orig and not orig.endswith("\n")) else ""
    if orig.strip():
        updated = orig + sep + "\n" + block
    else:
        updated = block
dst.write_text(updated, encoding="utf-8")
PYEOF
    echo "updated policy block: $dst"
}

if $DO_GLOBAL; then
    install_json "$HOME/.aris/models.json"
fi

if [[ -n "$PROJECT_DIR" ]]; then
    install_json "$PROJECT_DIR/.aris/models.json"
fi

if $LINK_HOSTS; then
    upsert_policy_block "$HOME/.gemini/config/AGENTS.md"
    upsert_policy_block "$HOME/.codex/AGENTS.md"
    upsert_policy_block "$HOME/.claude/CLAUDE.md"
fi
