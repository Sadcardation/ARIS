# Cursor CLI -> MCP Bridge

Exposes Cursor CLI (`cursor-agent`) headless mode as a standalone read-only MCP reviewer bridge (`cursor` and `cursor-reply`), reusing the stdio framing, progress notifications, cancellation, and session persistence architecture from `grok-exec` / `codex-exec`. Requires Python 3.9+ with no third-party dependencies.

No default model is hardcoded: if `model` / `CURSOR_EXEC_MODEL` is omitted, `--model` is not passed and `cursor-agent` uses its own configured default.

## Registration

Install Cursor CLI and run `cursor-agent login` (or set `CURSOR_API_KEY` in the MCP server environment).

Claude Code:

```bash
claude mcp add cursor -s user -- python3 /absolute/path/to/aris/mcp-servers/cursor-exec/server.py
```

Codex:

```bash
codex mcp add cursor --env CURSOR_AGENT_BIN=/absolute/path/to/cursor-agent -- python3 /absolute/path/to/aris/mcp-servers/cursor-exec/server.py
```

Set `tool_timeout_sec = 3660` under `[mcp_servers.cursor]` in `~/.codex/config.toml` (the bridge itself defaults to 3600s timeout). Explicitly set proxy variables in `env` if required.

## Invocation

First round (`cursor`):

```json
{
  "name": "cursor",
  "arguments": {
    "prompt": "Read the listed files and review them for evidence-backed issues.",
    "cwd": "/absolute/path/to/project",
    "model": "<model ID from cursor-agent --list-models>"
  }
}
```

Continuation (`cursor-reply`):

```json
{
  "name": "cursor-reply",
  "arguments": {
    "threadId": "<UUID returned from first round>",
    "prompt": "I updated these files; please re-check."
  }
}
```

`cursor-reply` resumes via `--resume` and replays the initial `model` and `cwd` from persisted session state. Unknown session IDs fail explicitly.

| Argument | Default | Meaning |
|---|---|---|
| `model` | omitted (CLI default) | Model ID from `cursor-agent --list-models` |
| `cwd` | server startup directory | Passed via `--workspace` |

Success `structuredContent`:

```json
{
  "threadId": "...",
  "content": "Final response",
  "model": "Display Model Name",
  "requestedModel": "<requested-model-id>"
}
```

## Read-Only Protection

`cursor-agent -p` enables write and shell tools by default (`--mode ask` alone does not block writes). Before each call, the bridge writes a strict deny policy to its private directory `<state>/guard/.cursor/cli.json`, launches `cursor-agent` from that guard directory, and points `--workspace` at the target repo:

```json
{"permissions": {"allow": [], "deny": ["Write(**)", "Shell(**)", "Mcp(*:*)"]}}
```

The bridge never writes into the reviewed project and never passes `--force`, `--yolo`, or `--approve-mcps`. Reads are not chrooted to `cwd`; treat `cwd` as a workspace hint, not a confidentiality boundary.

## Execution and Failure Semantics

- Prompts are delivered over stdin (no argv limit or shell interpolation; debug logs omit prompt text).
- Uses `--output-format stream-json`, forwarding non-token events as `cursor/event` and emitting progress heartbeats every 15s while responsive to ping/cancel.
- Succeeds only on `result` with `success`, non-`is_error`, non-empty output, and exit code 0.
- Kills the subprocess group on timeout, cancel, or stdin EOF without auto-retrying.

| Environment Variable | Default |
|---|---|
| `CURSOR_AGENT_BIN` | `cursor-agent` on `PATH` |
| `CURSOR_EXEC_MODEL` | empty (omit `--model`) |
| `CURSOR_EXEC_TIMEOUT_SEC` | `3600` |
| `CURSOR_EXEC_PROGRESS_INTERVAL_SEC` | `15` |
| `CURSOR_EXEC_STATE_DIR` | `~/.codex/state/cursor-exec` |
| `CURSOR_EXEC_DEBUG_LOG` | disabled |

## Verification

Offline protocol regression tests (mocked `cursor-agent`):

```bash
python3 -m unittest discover -s tests -p 'test_cursor_exec_bridge.py' -v
```
