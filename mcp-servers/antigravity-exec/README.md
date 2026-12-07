# Antigravity CLI -> MCP Bridge

Exposes an existing `agy` login as a standalone MCP reviewer bridge, reusing the same NDJSON framing, progress notifications, cancellation, and session persistence architecture as `codex-exec` and `grok-exec`. Requires Python 3.9+ with no third-party dependencies.

Default model and reasoning effort are resolved from `AGY_EXEC_MODEL` / `AGY_EXEC_EFFORT` -> `~/.aris/models.json` -> `tools/default_models.json`. Provides `antigravity` and `antigravity-reply` without mutating other ARIS reviewer routes.

The existing [`gemini-review`](../gemini-review/README.md) server covers Gemini API, Gemini CLI, and `agy` under `review*` tools. This bridge provides explicit `model` / `effort` selection and CLI-native conversation continuation (`antigravity` / `antigravity-reply`).

## Installation

1. Install Antigravity CLI and authenticate via `agy`; confirm your target model appears in `agy models`.
2. Copy `aris-antigravity-review.md` from this directory into `~/.gemini/config/agents/` (dedicated read-only review agent; does not change your interactive default agent).
3. Register the MCP server with absolute paths:

```bash
codex mcp add antigravity --env AGY_BIN=/absolute/path/to/agy -- python3 /absolute/path/to/aris/mcp-servers/antigravity-exec/server.py
```

In Codex `~/.codex/config.toml` under `[mcp_servers.antigravity]`, set `tool_timeout_sec = 3660`. If your network requires a proxy, explicitly set `http_proxy` / `https_proxy` inside the server `env`.

For Claude Code:

```bash
claude mcp add antigravity -s user -- python3 /absolute/path/to/aris/mcp-servers/antigravity-exec/server.py
```

Restart your host client after registering.

## Invocation

First round (`antigravity`):

```json
{"prompt":"Read the listed files and answer this question.","cwd":"/absolute/path/to/project","model":"<configured-antigravity-model>","effort":"high"}
```

Continuation (`antigravity-reply`):

```json
{"threadId":"<UUID returned from first round>","prompt":"Expand on point 2."}
```

Continuation accepts only `threadId` and `prompt` and reuses the original `model`, `effort`, `cwd`, and review agent across bridge restarts without using `--continue`.

`model` comes from the CLI init event and `selectedModelLabel` from the CLI model-resolution log; `effort` is parsed from the resolved variant label (`effortSource=cli_selected_model_variant`) or returned as `null` when unavailable. Unsupported models or efforts fail explicitly without silent downgrade.

<a id="outbound-text-review"></a>

### Optional Example: Pre-Publish Text Check

Before publishing a release note, redact private paths/accounts and invoke a fresh session with an empty temporary `cwd` (`mktemp -d /tmp/aris-review.XXXXXXXX`):

```json
{
  "cwd": "<absolute path to empty temp directory>",
  "prompt": "Check the text below for ambiguities and suggest a clearer wording."
}
```

## Permissions and Execution

- Uses a dedicated review agent scoped to file reading/search with `--sandbox` enabled and CLI native permission checks intact.
- Passes prompts over a single NDJSON stdin line (no argv length limit or shell interpolation); temporary prompt/log files are cleaned up on completion.
- Treats only `SUCCESS` with non-empty output and exit code 0 as success; `ERROR`, `WAITING`, cancellation, non-zero exit, or missing terminal state return `isError: true`.
- Responds to ping, progress heartbeats, and cancellation while waiting; kills the subprocess group on timeout or disconnect without auto-retrying.

| Environment Variable | Default |
|---|---|
| `AGY_BIN` | `agy` |
| `AGY_EXEC_MODEL` | resolved from `models.json` / `tools/default_models.json` |
| `AGY_EXEC_EFFORT` | `high` |
| `AGY_EXEC_TIMEOUT_SEC` | `3600` |
| `AGY_EXEC_PROGRESS_INTERVAL_SEC` | `15` |
| `AGY_EXEC_STATE_DIR` | `~/.codex/state/antigravity-exec` |
| `AGY_EXEC_DEBUG_LOG` | disabled |

## Verification

Offline protocol regression suite:

```bash
python3 -m unittest discover -s tests -p 'test_antigravity_exec_bridge.py' -v
```

References: [Antigravity Headless CLI](https://www.antigravity.google/docs/cli/headless/), [Custom Agents](https://www.antigravity.google/docs/subagents), [Codex MCP Config](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).
