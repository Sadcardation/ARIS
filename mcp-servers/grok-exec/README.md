# Grok CLI -> MCP Bridge

Exposes Grok CLI headless mode as a standalone MCP reviewer bridge (`grok` and `grok-reply`), reusing the stdio framing, progress notifications, cancellation, and session persistence design of `codex-exec/server.py`. Requires Python 3.9+ with no third-party dependencies.

Default model and reasoning effort are resolved from `GROK_EXEC_MODEL` / `GROK_EXEC_EFFORT` -> `~/.aris/models.json` -> `tools/default_models.json`. Results report both requested and CLI-observed values separately.

## Registration

Install Grok CLI and run `grok login`. The bridge reuses the existing CLI login without copying credentials or requiring extra API keys.

Claude Code:

```bash
claude mcp add grok -s user -- python3 /absolute/path/to/aris/mcp-servers/grok-exec/server.py
```

Codex:

```bash
codex mcp add grok --env GROK_BIN=/absolute/path/to/grok -- python3 /absolute/path/to/aris/mcp-servers/grok-exec/server.py
```

In Codex `~/.codex/config.toml` under `[mcp_servers.grok]`, set `tool_timeout_sec = 3660`. See [Codex MCP docs](https://learn.chatgpt.com/docs/extend/mcp?surface=cli). If your network requires a proxy, set `http_proxy` / `https_proxy` explicitly in `[mcp_servers.grok.env]`.

## Invocation

First round (`grok`):

```json
{
  "name": "grok",
  "arguments": {
    "prompt": "Read the listed files and review them for evidence-backed issues.",
    "cwd": "/absolute/path/to/project",
    "model": "<configured-grok-model>",
    "effort": "xhigh"
  }
}
```

Continuation (`grok-reply`):

```json
{
  "name": "grok-reply",
  "arguments": {
    "threadId": "<UUID returned from first round>",
    "prompt": "I updated these files; please re-check."
  }
}
```

`grok-reply` uses Grok's native `--resume` and replays the initial `model`, `effort`, `cwd`, `sandbox`, `tools`, and `max_turns` from persisted state across bridge restarts. Unknown session IDs fail explicitly.

| Argument | Default | Meaning |
|---|---|---|
| `model` | resolved from `models.json` / `tools/default_models.json` | Grok CLI model name |
| `effort` | `xhigh` | `low` / `medium` / `high` / `xhigh` |
| `cwd` | server startup directory | Target project directory |
| `sandbox` | `read-only` | `read-only` / `workspace` / `strict` / `off` |
| `tools` | `read_file,grep,list_dir` | Allowed built-in tools (empty disables tools) |
| `max_turns` | `50` | Max tool turns per call |

Success `structuredContent`:

```json
{
  "threadId": "...",
  "content": "Final response",
  "model": "<reported-grok-model>",
  "effort": "xhigh",
  "stopReason": "end_turn",
  "requestedModel": "<configured-grok-model>",
  "requestedEffort": "xhigh"
}
```

Actual `effort` is read from the session's `summary.json` (or `null` if unavailable) and never fabricated from the request; mismatches return `isError: true`.

## Execution and Failure Semantics

- Long prompts are passed via a `0600` temp file (deleted on exit) with no shell interpolation.
- Forwards native events as `grok/event`, sends progress heartbeats every 15s, and handles ping/cancel cleanly.
- Fails with `isError: true` on CLI errors, truncation, turn exhaustion, missing final result, or non-zero exit.
- Cleans up subprocess groups on timeout, cancel, or stdin close; executes queued calls sequentially.

| Environment Variable | Default |
|---|---|
| `GROK_BIN` | `grok` on `PATH` |
| `GROK_EXEC_MODEL` | resolved from `models.json` / `tools/default_models.json` |
| `GROK_EXEC_EFFORT` | `xhigh` |
| `GROK_EXEC_TIMEOUT_SEC` | `3600` |
| `GROK_EXEC_PROGRESS_INTERVAL_SEC` | `15` |
| `GROK_EXEC_STATE_DIR` | `~/.codex/state/grok-exec` |
| `GROK_EXEC_DEBUG_LOG` | disabled |

## Verification

Offline protocol regression suite:

```bash
python3 -m unittest discover -s tests -p 'test_grok_exec_bridge.py' -v
```

## Troubleshooting Model Catalog Refresh & Proxies

If Grok CLI reports `unknown model id`, check `grok models`, `~/.grok/models_cache.json`, `~/.grok/logs/unified.jsonl`, `GROK_HOME`, and proxy environment variables in `[mcp_servers.grok.env]`. Never downgrade models silently or disable sandboxing to work around network errors.
