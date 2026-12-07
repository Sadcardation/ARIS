# MiniMax + GLM Configuration Guide (Alt C)

## Overview

This configuration uses a MiniMax model as the **Executor** (via Claude Code's Anthropic-compatible endpoint) and a GLM model as the **Reviewer** (via the generic `llm-chat` MCP server).

## Setup Steps

### 1. Install Claude Code and `llm-chat` Dependencies

```bash
npm install -g @anthropic-ai/claude-code
pip3 install -r mcp-servers/llm-chat/requirements.txt
```

### 2. Configure `~/.claude/settings.json`

Set your chosen model slugs via `ANTHROPIC_DEFAULT_*_MODEL`, `LLM_MODEL`, or `~/.aris/models.json` (`backend_defaults.llm-chat.model`):

```json
{
  "env": {
    "ANTHROPIC_AUTH_TOKEN": "your_minimax_api_key",
    "ANTHROPIC_BASE_URL": "https://api.minimax.io/anthropic",
    "API_TIMEOUT_MS": "3000000",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "<configured-minimax-model>",
    "ANTHROPIC_DEFAULT_SONNET_MODEL": "<configured-minimax-model>",
    "ANTHROPIC_DEFAULT_OPUS_MODEL": "<configured-minimax-model>"
  },
  "mcpServers": {
    "llm-chat": {
      "command": "python3",
      "args": ["/path/to/ARIS/mcp-servers/llm-chat/server.py"],
      "env": {
        "LLM_API_KEY": "your_glm_api_key",
        "LLM_BASE_URL": "https://open.bigmodel.cn/api/paas/v4/",
        "LLM_MODEL": "<configured-glm-model>",
        "LLM_SERVER_NAME": "glm"
      }
    }
  }
}
```

### 3. Verify

```bash
claude
```

Verify that the executor responds normally and that `mcp__glm__chat` can review a sample file.

## Related Guides

- [MODEL_COMBINATIONS.md](MODEL_COMBINATIONS.md)
- [LLM_API_MIX_MATCH_GUIDE.md](LLM_API_MIX_MATCH_GUIDE.md)
