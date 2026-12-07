# MiniMax MCP Integration Guide

This guide explains how to use the MiniMax API instead of OpenAI Codex MCP for research reviews in ARIS.

## Background

OpenAI Codex CLI uses the **Responses API** (`/v1/responses`), while many third-party providers such as MiniMax expose the **Chat Completions API** (`/v1/chat/completions`). The custom `minimax-chat` MCP server calls MiniMax's Chat Completions API directly.

Related discussion: [GitHub #7782](https://github.com/openai/codex/discussions/7782)

## Review Loop Variants

| Variant | Skill | Trigger | External Reviewer |
|---|---|---|---|
| Standard | `auto-review-loop` | `"auto review loop"` | Configured backend via `~/.aris/models.json` |
| MiniMax | `auto-review-loop-minimax` | `"auto review loop minimax"` | MiniMax API (`minimax-chat` MCP) |

## Setup

### 1. Install Dependencies

```bash
pip3 install -r mcp-servers/minimax-chat/requirements.txt
```

### 2. Configure External Model Defaults

Set the `minimax-chat` default model in `~/.aris/models.json` (under `backend_defaults.minimax-chat.model`) or via the `MINIMAX_MODEL` environment variable. Repo-level defaults live in `tools/default_models.json`.

### 3. Register the MCP Server in `~/.claude/settings.json`

```json
{
  "env": {
    "MINIMAX_API_KEY": "your-minimax-api-key"
  },
  "mcpServers": {
    "minimax-chat": {
      "command": "/usr/bin/python3",
      "args": ["/path/to/ARIS/mcp-servers/minimax-chat/server.py"],
      "env": {
        "MINIMAX_API_KEY": "your-minimax-api-key",
        "MINIMAX_BASE_URL": "https://api.minimax.io/v1",
        "MINIMAX_MODEL": "<configured-minimax-model>"
      }
    }
  }
}
```

Restart Claude Code after updating `settings.json`.

## Usage

```text
/auto-review-loop-minimax
```

If MCP is unavailable, the skill falls back to calling the MiniMax API directly via `curl` using `MINIMAX_API_KEY` and `MINIMAX_MODEL`.

## Verification

```bash
echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' | \
  MINIMAX_API_KEY="your-key" \
  python3 /path/to/ARIS/mcp-servers/minimax-chat/server.py
```

Expected response contains `"protocolVersion":"2024-11-05"`.

## Troubleshooting

- **MCP tool missing**: check `minimax-mcp-debug.log` in your system temp directory, verify `python3` path and absolute script path in `settings.json`, and restart Claude Code.
- **API request fails**: verify `MINIMAX_API_KEY`, network reachability to `https://api.minimax.io/v1`, and account quota.
