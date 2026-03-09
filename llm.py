"""Provider-agnostic LLM abstraction — routes to Anthropic, OpenAI, Ollama, etc. via LiteLLM."""

from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import dataclass

import litellm

# Suppress LiteLLM's verbose logging
litellm.suppress_debug_info = True

DEFAULT_MODEL = "anthropic/claude-sonnet-4-6"


# ---------------------------------------------------------------------------
# Response dataclasses (mimic Anthropic SDK shape for minimal caller changes)
# ---------------------------------------------------------------------------


@dataclass
class TextBlock:
    text: str
    type: str = "text"


@dataclass
class ToolUseBlock:
    id: str
    name: str
    input: dict
    type: str = "tool_use"


@dataclass
class LLMResponse:
    content: list  # list[TextBlock | ToolUseBlock]
    stop_reason: str  # "end_turn" | "tool_use"


# ---------------------------------------------------------------------------
# Model resolution
# ---------------------------------------------------------------------------


def resolve_model(program: dict | None = None, role: str = "default") -> str:
    """Resolve which model to use for a given role.

    Priority: program.models[role] > program.models.default > $AUTODEV_MODEL > DEFAULT_MODEL.
    """
    if program and "models" in program:
        models = program["models"]
        if role in models:
            return _normalize_model(models[role])
        if "default" in models:
            return _normalize_model(models["default"])

    env_model = os.getenv("AUTODEV_MODEL")
    if env_model:
        return _normalize_model(env_model)

    return DEFAULT_MODEL


def _normalize_model(model: str) -> str:
    """Add provider prefix if missing for LiteLLM."""
    if "/" in model:
        return model
    if model.startswith("claude"):
        return f"anthropic/{model}"
    if model.startswith(("gpt-", "o1", "o3", "o4")):
        return f"openai/{model}"
    # Unknown — pass through (LiteLLM may still handle it)
    return model


# ---------------------------------------------------------------------------
# Capability detection
# ---------------------------------------------------------------------------

_TOOL_CAPABLE_PREFIXES = (
    "anthropic/", "openai/", "gpt-", "claude",
    "ollama/qwen", "ollama/llama3.1", "ollama/llama3.2", "ollama/llama3.3",
    "ollama/mistral-large", "ollama/command-r", "ollama/firefunction",
    "together_ai/", "groq/", "azure/", "gemini/", "google/",
    "deepseek/", "ollama/deepseek",
)

_VISION_CAPABLE_PATTERNS = (
    "claude-3", "claude-sonnet", "claude-opus", "claude-haiku",
    "gpt-4o", "gpt-4-turbo", "gpt-4-vision",
    "gemini",
    "ollama/llava", "ollama/llama3.2-vision", "ollama/moondream",
    "deepseek-vl",
)


def supports_tools(model: str) -> bool:
    """Check if a model is known to support native tool/function calling."""
    m = model.lower()
    return any(m.startswith(p) for p in _TOOL_CAPABLE_PREFIXES)


def supports_vision(model: str) -> bool:
    """Check if a model is known to support image inputs."""
    m = model.lower()
    return any(p in m for p in _VISION_CAPABLE_PATTERNS)


# ---------------------------------------------------------------------------
# Format translators: Anthropic → OpenAI (for LiteLLM)
# ---------------------------------------------------------------------------


def _tools_to_openai(tools: list[dict]) -> list[dict]:
    """Convert Anthropic-format tool definitions to OpenAI function-calling format."""
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": t.get("input_schema", {"type": "object", "properties": {}}),
            },
        }
        for t in tools
    ]


def _messages_to_openai(messages: list[dict], system: str | None = None) -> list[dict]:
    """Convert Anthropic-style messages to OpenAI chat format.

    Handles: plain text, multimodal (image+text), tool_result blocks,
    and assistant content blocks (TextBlock / ToolUseBlock dataclasses).
    """
    out: list[dict] = []

    if system:
        out.append({"role": "system", "content": system})

    for msg in messages:
        role = msg["role"]
        content = msg["content"]

        if role == "user":
            if isinstance(content, str):
                out.append({"role": "user", "content": content})
            elif isinstance(content, list):
                tool_results = [
                    c for c in content
                    if isinstance(c, dict) and c.get("type") == "tool_result"
                ]
                if tool_results:
                    for tr in tool_results:
                        out.append({
                            "role": "tool",
                            "tool_call_id": tr["tool_use_id"],
                            "content": str(tr.get("content", "")),
                        })
                else:
                    converted = []
                    for part in content:
                        if not isinstance(part, dict):
                            continue
                        if part.get("type") == "text":
                            converted.append({"type": "text", "text": part["text"]})
                        elif part.get("type") == "image":
                            src = part.get("source", {})
                            media = src.get("media_type", "image/png")
                            data = src.get("data", "")
                            converted.append({
                                "type": "image_url",
                                "image_url": {"url": f"data:{media};base64,{data}"},
                            })
                    out.append({"role": "user", "content": converted})

        elif role == "assistant":
            if isinstance(content, str):
                out.append({"role": "assistant", "content": content})
            elif isinstance(content, list):
                text_parts: list[str] = []
                tool_calls: list[dict] = []
                for block in content:
                    btype = getattr(block, "type", None) or (
                        block.get("type") if isinstance(block, dict) else None
                    )
                    if btype == "text":
                        t = getattr(block, "text", "") or (
                            block.get("text", "") if isinstance(block, dict) else ""
                        )
                        text_parts.append(t)
                    elif btype == "tool_use":
                        bid = getattr(block, "id", "") or (
                            block.get("id", "") if isinstance(block, dict) else ""
                        )
                        bname = getattr(block, "name", "") or (
                            block.get("name", "") if isinstance(block, dict) else ""
                        )
                        binput = getattr(block, "input", {}) or (
                            block.get("input", {}) if isinstance(block, dict) else {}
                        )
                        tool_calls.append({
                            "id": bid,
                            "type": "function",
                            "function": {
                                "name": bname,
                                "arguments": json.dumps(binput),
                            },
                        })

                assistant_msg: dict = {"role": "assistant"}
                assistant_msg["content"] = "\n".join(text_parts) if text_parts else None
                if tool_calls:
                    assistant_msg["tool_calls"] = tool_calls
                out.append(assistant_msg)

    return out


# ---------------------------------------------------------------------------
# Format translator: OpenAI response → Anthropic-shaped dataclasses
# ---------------------------------------------------------------------------


def _response_to_blocks(response) -> LLMResponse:
    """Convert a LiteLLM/OpenAI response into our Anthropic-shaped LLMResponse."""
    choice = response.choices[0]
    message = choice.message
    blocks: list = []

    if message.content:
        blocks.append(TextBlock(text=message.content))

    if getattr(message, "tool_calls", None):
        for tc in message.tool_calls:
            try:
                args = json.loads(tc.function.arguments)
            except (json.JSONDecodeError, AttributeError):
                args = {}
            blocks.append(ToolUseBlock(
                id=tc.id or f"call_{uuid.uuid4().hex[:8]}",
                name=tc.function.name,
                input=args,
            ))

    stop = "tool_use" if choice.finish_reason in ("tool_calls", "function_call") else "end_turn"
    return LLMResponse(content=blocks, stop_reason=stop)


# ---------------------------------------------------------------------------
# Prompt-based tool calling fallback (for models without native support)
# ---------------------------------------------------------------------------


def _tools_to_prompt(tools: list[dict]) -> str:
    """Render tool definitions as text for system-prompt injection."""
    lines = [
        "# Tool Use",
        "You have access to tools. To call a tool, respond with this exact JSON format:",
        "",
        '```json',
        '{"tool_call": {"name": "tool_name", "arguments": {"param": "value"}}}',
        '```',
        "",
        "Call ONE tool at a time. After the tool result, you may call another.",
        "When finished, respond with normal text (no JSON).",
        "",
        "## Available Tools",
    ]
    for t in tools:
        schema = t.get("input_schema", {})
        params = schema.get("properties", {})
        required = schema.get("required", [])
        lines.append(f"\n### {t['name']}")
        lines.append(t.get("description", ""))
        if params:
            lines.append("Parameters:")
            for pname, pdef in params.items():
                req = " **(required)**" if pname in required else ""
                lines.append(f"  - `{pname}`: {pdef.get('description', pdef.get('type', 'any'))}{req}")
    return "\n".join(lines)


def _parse_tool_calls_from_text(text: str) -> list[ToolUseBlock]:
    """Extract tool calls from model text when using prompt-based fallback."""
    calls: list[ToolUseBlock] = []

    # Try {"tool_call": {"name": ..., "arguments": ...}} format
    for match in re.finditer(r'\{\s*"tool_call"\s*:', text):
        start = match.start()
        # Find matching closing brace
        depth = 0
        for i in range(start, len(text)):
            if text[i] == '{':
                depth += 1
            elif text[i] == '}':
                depth -= 1
                if depth == 0:
                    try:
                        data = json.loads(text[start:i + 1])
                        tc = data.get("tool_call", {})
                        if tc.get("name"):
                            calls.append(ToolUseBlock(
                                id=f"call_{uuid.uuid4().hex[:8]}",
                                name=tc["name"],
                                input=tc.get("arguments", {}),
                            ))
                    except json.JSONDecodeError:
                        pass
                    break

    return calls


# ---------------------------------------------------------------------------
# Main completion function
# ---------------------------------------------------------------------------


def chat_completion(
    model: str,
    messages: list[dict],
    system: str | None = None,
    tools: list[dict] | None = None,
    max_tokens: int = 4096,
) -> LLMResponse:
    """Universal LLM completion.

    Accepts Anthropic-style messages/tools, translates to OpenAI format for
    LiteLLM, returns Anthropic-shaped response objects. Falls back to
    prompt-based tool calling for models without native support.
    """
    openai_msgs = _messages_to_openai(messages, system)

    kwargs: dict = {
        "model": model,
        "messages": openai_msgs,
        "max_tokens": max_tokens,
    }

    use_prompt_tools = False

    if tools:
        if supports_tools(model):
            kwargs["tools"] = _tools_to_openai(tools)
        else:
            use_prompt_tools = True
            _inject_tool_prompt(openai_msgs, tools)

    try:
        response = litellm.completion(**kwargs)
    except Exception as e:
        # If native tool calling failed, retry with prompt-based approach
        err_str = str(e).lower()
        if tools and not use_prompt_tools and ("tool" in err_str or "function" in err_str):
            kwargs.pop("tools", None)
            use_prompt_tools = True
            _inject_tool_prompt(openai_msgs, tools)
            response = litellm.completion(**kwargs)
        else:
            raise

    result = _response_to_blocks(response)

    # For prompt-based tool calling, parse tool invocations from the text
    if use_prompt_tools and result.content:
        text_block = next((b for b in result.content if b.type == "text"), None)
        if text_block:
            parsed = _parse_tool_calls_from_text(text_block.text)
            if parsed:
                # Strip the JSON from the visible text
                clean = re.sub(
                    r'```(?:json)?\s*\{.*?"tool_call".*?\}\s*```',
                    "", text_block.text, flags=re.DOTALL,
                ).strip()
                result.content = []
                if clean:
                    result.content.append(TextBlock(text=clean))
                result.content.extend(parsed)
                result.stop_reason = "tool_use"

    return result


def _inject_tool_prompt(openai_msgs: list[dict], tools: list[dict]):
    """Append tool instructions to the system message (in-place)."""
    tool_text = _tools_to_prompt(tools)
    if openai_msgs and openai_msgs[0]["role"] == "system":
        openai_msgs[0]["content"] += "\n\n" + tool_text
    else:
        openai_msgs.insert(0, {"role": "system", "content": tool_text})
