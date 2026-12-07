# LLM API Mix-and-Match Guide

This guide explains how to pair any Anthropic-compatible Executor in Claude Code with any OpenAI-compatible Reviewer via the generic `llm-chat` MCP server.

## Two-Layer Architecture

```text
+-----------------------------------------------------+
|                    Claude Code                      |
|                                                     |
|  +-----------------+       +---------------------+  |
|  |    Executor     | ----> |      Reviewer       |  |
|  |  ANTHROPIC_*    |       |  llm-chat MCP       |  |
|  |  env variables  |       |  LLM_* / models.json|  |
|  +-----------------+       +---------------------+  |
+-----------------------------------------------------+
```

---

## Executor Configuration

Configure the executor using `ANTHROPIC_*` environment variables in `~/.claude/settings.json`:

```json
{
  "ANTHROPIC_AUTH_TOKEN": "your-key",
  "ANTHROPIC_BASE_URL": "https://your-anthropic-compatible-endpoint",
  "ANTHROPIC_DEFAULT_OPUS_MODEL": "<executor-model>"
}
```

Supported providers include native Anthropic (`https://api.anthropic.com`), Z.ai (`https://api.z.ai/api/anthropic`), Moonshot/Kimi (`https://api.moonshot.cn/anthropic`), and any custom Anthropic-compatible gateway.

---

## Reviewer Configuration

The `llm-chat` MCP server calls standard OpenAI **Chat Completions** (`/v1/chat/completions`), working with any OpenAI-compatible provider (OpenAI, DeepSeek, MiniMax, OpenRouter, vLLM, etc.).

Model defaults are resolved in order: `LLM_MODEL` env var -> `~/.aris/models.json` (`backend_defaults.llm-chat.model`) -> `tools/default_models.json`.

Add the server to `~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "llm-chat": {
      "command": "/usr/bin/python3",
      "args": ["/path/to/ARIS/mcp-servers/llm-chat/server.py"],
      "env": {
        "LLM_API_KEY": "your-api-key",
        "LLM_BASE_URL": "https://api.example.com/v1",
        "LLM_MODEL": "<configured-reviewer-model>"
      }
    }
  }
}
```

### Example Reviewer Providers

| Provider | `LLM_BASE_URL` | Example `LLM_MODEL` |
|---|---|---|
| OpenAI | `https://api.openai.com/v1` | `<configured-openai-model>` |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-chat` |
| MiniMax | `https://api.minimax.io/v1` | `<configured-minimax-model>` |
| OpenRouter | `https://openrouter.ai/api/v1` | `<provider/model-id>` |

---

## Usage

```text
/auto-review-loop-llm
```

To convert Codex-based skills into `llm-chat` variants automatically, run:

```bash
python3 tools/convert_skills_to_llm_chat.py
```

---

## FAQ

**Why use `llm-chat` instead of Codex MCP for third-party APIs?**  
Codex CLI relies on OpenAI's Responses API (`/v1/responses`), whereas most third-party providers expose Chat Completions (`/v1/chat/completions`). `llm-chat` speaks standard Chat Completions.
