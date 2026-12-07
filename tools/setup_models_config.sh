#!/usr/bin/env bash
# setup_models_config.sh — Initialize external ARIS model routing config
# (~/.aris/models.json and/or <project>/.aris/models.json).
#
# Usage:
#   bash tools/setup_models_config.sh [--global] [--project <dir>] [--force]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ARIS_REPO="$(cd "$SCRIPT_DIR/.." && pwd)"
TEMPLATE_JSON="$ARIS_REPO/templates/MODELS_CONFIG_TEMPLATE.json"

DO_GLOBAL=false
PROJECT_DIR=""
FORCE=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        --global) DO_GLOBAL=true; shift ;;
        --project) PROJECT_DIR="$2"; shift 2 ;;
        --force) FORCE=true; shift ;;
        -h|--help)
            sed -n '2,7p' "$0"
            exit 0
            ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done

if ! $DO_GLOBAL && [[ -z "$PROJECT_DIR" ]]; then
    DO_GLOBAL=true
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

if $DO_GLOBAL; then
    install_json "$HOME/.aris/models.json"
fi

if [[ -n "$PROJECT_DIR" ]]; then
    install_json "$PROJECT_DIR/.aris/models.json"
fi
