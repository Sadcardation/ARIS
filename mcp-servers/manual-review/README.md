# Manual Review MCP Server

## What it does

A human-in-the-loop MCP server for ARIS cross-model review. Instead of calling Codex/GPT API automatically, it opens a browser page where you copy the review prompt to a **different** model family and paste the response back.

**Zero API cost.** Works with any text model ARIS can classify by family (OpenAI, Anthropic, Google, DeepSeek, Moonshot/Kimi, Qwen) — a name outside those cannot be shown to differ from the executor's, so it cannot acquit.

## When to use

- You don't have a Codex/GPT Plus subscription
- You want to use free models (ChatGPT free tier, DeepSeek, Kimi, Gemini, etc.)
- You prefer to choose which model reviews each time
- You're on a budget but still want cross-model review quality

## Installation

```bash
# Register with Claude Code
claude mcp add manual-review -s user -- python3 /path/to/mcp-servers/manual-review/server.py

# Then use in any skill:
/auto-review-loop "topic" — reviewer: manual
/research-review "paper/" — reviewer: manual
```

## Modes

### Browser mode (default)

Opens a local web page. Works on Windows, macOS, and Linux with a desktop environment.

### File mode (headless Linux)

For SSH/headless environments without a browser:

```bash
export MANUAL_REVIEW_MODE=file
```

The server writes the prompt to a per-thread directory with a **cross-model warning** at the top of `prompt.md`. Read `.aris/pending_review/pending_review.json` — the `prompt_file` field tells you where to read the prompt, the `response_file` field tells you where to write the model's response. The file must be non-empty and stable (unchanged across two reads) before it's accepted.

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MANUAL_REVIEW_SERVER_NAME` | `manual-review` | MCP server name |
| `MANUAL_REVIEW_TIMEOUT_SEC` | `86400` (24h) | Max wait time for response |
| `MANUAL_REVIEW_MODE` | `browser` | `browser` or `file` |
| `MANUAL_REVIEW_AUTO_OPEN` | `true` | Auto-open browser on review |
| `MANUAL_REVIEW_PORT` | `17900` | Fixed HTTP port (increments if occupied) |
| `MANUAL_REVIEW_PENDING_DIR` | `.aris/pending_review` | Directory for state/prompt/response files |
| `MANUAL_REVIEW_DEBUG_LOG` | (empty) | Debug log file path |

## Recovery

If you accidentally close the browser tab, open `.aris/pending_review/pending_review.json` and reopen the exact `url` value. It includes a one-session token — copy it in full (e.g., `http://127.0.0.1:17900?token=abc123`). Do not type the bare `http://127.0.0.1:17900` as it will return 403.

## Future Work

- Image generation support (manual alternative to `codex-image2`)
- Image review loop for paper illustrations
