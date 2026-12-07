# ModelScope API Integration Guide

This guide explains how to run ARIS using [ModelScope](https://www.modelscope.cn/) API inference endpoints (which support both Anthropic-compatible and OpenAI-compatible protocols with a single SDK token).

## Two-Layer Setup

| Role | Protocol | Base URL |
|---|---|---|
| Executor (Claude Code) | Anthropic-compatible | `https://api-inference.modelscope.cn` |
| Reviewer (`llm-chat` MCP) | OpenAI-compatible | `https://api-inference.modelscope.cn/v1` |

## Installation

### 1. Install `llm-chat` Dependencies

```bash
pip3 install -r mcp-servers/llm-chat/requirements.txt
```

### 2. Configure `~/.claude/settings.json`

Replace `<home>` with your absolute home path and pick your preferred ModelScope model IDs (format `org/model-name`):

```json
{
  "env": {
    "ANTHROPIC_API_KEY": "ms-your-modelscope-token",
    "ANTHROPIC_BASE_URL": "https://api-inference.modelscope.cn",
    "ANTHROPIC_MODEL": "deepseek-ai/DeepSeek-V4-Pro",
    "ANTHROPIC_SMALL_FAST_MODEL": "Qwen/Qwen3-Coder-30B-A3B-Instruct",
    "API_TIMEOUT_MS": "3000000"
  },
  "mcpServers": {
    "llm-chat": {
      "command": "/usr/bin/python3",
      "args": ["<home>/ARIS/mcp-servers/llm-chat/server.py"],
      "env": {
        "LLM_API_KEY": "ms-your-modelscope-token",
        "LLM_BASE_URL": "https://api-inference.modelscope.cn/v1",
        "LLM_MODEL": "deepseek-ai/DeepSeek-R1"
      }
    }
  }
}
```

### 3. Convert Codex-Based Skills (Optional)

If you want all ARIS skills to route through `llm-chat` instead of Codex MCP:

```bash
python3 tools/convert_skills_to_llm_chat.py
```

Or run `/auto-review-loop-llm` directly.

## Verification

```bash
echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' | \
  LLM_API_KEY="ms-your-modelscope-token" \
  LLM_BASE_URL="https://api-inference.modelscope.cn/v1" \
  LLM_MODEL="deepseek-ai/DeepSeek-R1" \
  python3 mcp-servers/llm-chat/server.py
```

Expected response contains `"protocolVersion":"2024-11-05"`.

## Related Guides

- [LLM_API_MIX_MATCH_GUIDE.md](LLM_API_MIX_MATCH_GUIDE.md)
- [MODEL_COMBINATIONS.md](MODEL_COMBINATIONS.md)
