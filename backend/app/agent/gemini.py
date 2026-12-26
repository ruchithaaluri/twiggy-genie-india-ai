"""
Zero-cost Google Gemini integration using the official `google-genai` SDK.

Wraps `google.genai.Client` in a lightweight LangChain `BaseChatModel` so Gemini
runs through the exact same LangGraph + MCP `StructuredTool` loop as OpenAI
and OpenAI-compatible providers, while natively preserving Gemini multi-turn
`thought_signature` parts and handling free-tier rate/quota errors safely.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import BaseTool
from pydantic import ConfigDict, Field

DEFAULT_GEMINI_FREE_MODEL = "gemini-3.5-flash-lite"


def _scrub_secret(text: str, secret: str) -> str:
    if not secret:
        return text
    return text.replace(secret, "[REDACTED]")


def _unwrap_exception(exc: BaseException) -> BaseException:
    """Unwrap anyio/asyncio ExceptionGroup (and single-hop cause) raised inside MCP async context."""
    current: BaseException = exc
    for _ in range(5):
        sub_excs = getattr(current, "exceptions", None)
        if isinstance(sub_excs, tuple) and sub_excs:
            current = sub_excs[0]
            continue
        break
    return current


def classify_llm_error(exc: Exception, provider: str = "llm", api_key: str = "") -> tuple[str, str]:
    """
    Classify provider failures into safe categories without leaking secrets or API keys.
    Returns (error_category, safe_human_message).
    """
    root_exc = _unwrap_exception(exc)
    status_code = getattr(root_exc, "code", None) or getattr(root_exc, "status_code", None)
    raw = _scrub_secret(str(root_exc), api_key)
    lower = raw.lower()

    if isinstance(root_exc, (httpx.TimeoutException, httpx.ConnectError, TimeoutError, ConnectionError)) or "not allowed by policy" in lower:
        return "network_error", f"Network/policy error reaching {provider} API."

    if status_code in (401, 403) or any(
        tok in lower for tok in ("api_key_invalid", "invalid api key", "invalid_api_key", "permission_denied", "unauthorized", "authentication")
    ):
        return "invalid_api_key", f"Configured {provider} API key was rejected (401/403)."

    if status_code == 429 or "resource_exhausted" in lower or "rate limit" in lower or "too many requests" in lower:
        if any(tok in lower for tok in ("quota", "daily", "rpd", "limit: 0", "billing")):
            return "quota_exceeded", f"{provider} free-tier quota exceeded (429)."
        return "rate_limit", f"{provider} rate limit exceeded (429)."

    if status_code in (502, 503, 504) or "unavailable" in lower or "timed out" in lower or "connection" in lower or "all connection attempts failed" in lower:
        return "network_error", f"{provider} service temporarily unavailable ({status_code or 'network'})."

    if isinstance(root_exc, genai_errors.APIError):
        return "api_error", f"{provider} API error (HTTP {root_exc.code})."

    return "api_error", f"{provider} call failed ({type(root_exc).__name__})."


def _normalize_tool_schema(tool: BaseTool | dict[str, Any]) -> types.FunctionDeclaration:
    if isinstance(tool, dict):
        name = tool.get("name") or tool.get("function", {}).get("name", "tool")
        desc = tool.get("description") or tool.get("function", {}).get("description", name)
        params = tool.get("parameters") or tool.get("function", {}).get("parameters") or {"type": "object", "properties": {}}
    else:
        name = tool.name
        desc = tool.description or tool.name
        if getattr(tool, "args_schema", None) is not None and hasattr(tool.args_schema, "model_json_schema"):
            params = dict(tool.args_schema.model_json_schema())
        elif isinstance(getattr(tool, "args_schema", None), dict):
            params = dict(tool.args_schema)
        else:
            params = {"type": "object", "properties": {}}

    params.pop("$schema", None)
    params.pop("title", None)
    return types.FunctionDeclaration(
        name=name,
        description=desc,
        parameters_json_schema=params,
    )


def _parse_tool_response_payload(content: Any) -> dict[str, Any]:
    if isinstance(content, dict):
        return content
    text = str(content or "")
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
        return {"result": parsed}
    except json.JSONDecodeError:
        return {"result": text}


def _extract_text_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        chunks = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                chunks.append(str(item.get("text", "")))
            elif isinstance(item, str):
                chunks.append(item)
        return "\n".join(chunks)
    return str(content or "")


def _is_local_url(url: str | None) -> bool:
    if not url:
        return False
    host = (urlparse(url).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1")


def _convert_messages_to_gemini(
    messages: list[BaseMessage],
) -> tuple[str | None, list[types.Content]]:
    system_parts: list[str] = []
    contents: list[types.Content] = []
    tool_id_to_name: dict[str, str] = {}
    pending_tool_parts: list[types.Part] = []

    def flush_tool_parts() -> None:
        if pending_tool_parts:
            contents.append(types.Content(role="user", parts=list(pending_tool_parts)))
            pending_tool_parts.clear()

    for msg in messages:
        if isinstance(msg, SystemMessage):
            txt = _extract_text_content(msg.content).strip()
            if txt:
                system_parts.append(txt)
            continue

        if isinstance(msg, ToolMessage):
            tool_name = msg.name or tool_id_to_name.get(msg.tool_call_id, "unknown_tool")
            pending_tool_parts.append(
                types.Part.from_function_response(
                    name=tool_name,
                    response=_parse_tool_response_payload(msg.content),
                )
            )
            continue

        flush_tool_parts()

        if isinstance(msg, HumanMessage):
            txt = _extract_text_content(msg.content)
            contents.append(types.Content(role="user", parts=[types.Part.from_text(text=txt)]))
        elif isinstance(msg, AIMessage):
            for tc in msg.tool_calls or []:
                if tc.get("id") and tc.get("name"):
                    tool_id_to_name[str(tc["id"])] = str(tc["name"])

            raw_parts = (msg.additional_kwargs or {}).get("gemini_parts")
            if isinstance(raw_parts, list) and raw_parts:
                parts = [types.Part.model_validate(p) for p in raw_parts]
            else:
                parts = []
                txt = _extract_text_content(msg.content)
                if txt:
                    parts.append(types.Part.from_text(text=txt))
                for tc in msg.tool_calls or []:
                    parts.append(
                        types.Part.from_function_call(
                            name=str(tc["name"]),
                            args=dict(tc.get("args") or {}),
                        )
                    )
                if not parts:
                    parts.append(types.Part.from_text(text=""))
            contents.append(types.Content(role="model", parts=parts))

    flush_tool_parts()
    system_instruction = "\n\n".join(system_parts) if system_parts else None
    return system_instruction, contents


class GeminiChatModel(BaseChatModel):
    """LangChain BaseChatModel backed by Google's official `google-genai` SDK."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    model_name: str = DEFAULT_GEMINI_FREE_MODEL
    api_key: str = Field(..., repr=False)
    base_url: str | None = None
    temperature: float = 0.1
    timeout_ms: int = 45000
    bound_declarations: list[Any] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "google-genai"

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | BaseTool],
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> "GeminiChatModel":
        declarations = [_normalize_tool_schema(t) for t in tools]
        return self.model_copy(update={"bound_declarations": declarations})

    def _build_client(self, is_async: bool = True) -> tuple[genai.Client, httpx.AsyncClient | None]:
        http_kwargs: dict[str, Any] = {
            "timeout": self.timeout_ms,
            "retry_options": types.HttpRetryOptions(attempts=1),
        }
        owned_async_client: httpx.AsyncClient | None = None
        if self.base_url:
            http_kwargs["base_url"] = self.base_url.rstrip("/")
            if _is_local_url(self.base_url) and is_async:
                owned_async_client = httpx.AsyncClient(trust_env=False)
                http_kwargs["httpx_async_client"] = owned_async_client

        client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(**http_kwargs),
        )
        return client, owned_async_client

    def _build_config(self, system_instruction: str | None) -> types.GenerateContentConfig:
        cfg_kwargs: dict[str, Any] = {"temperature": self.temperature}
        if system_instruction:
            cfg_kwargs["system_instruction"] = system_instruction
        if self.bound_declarations:
            cfg_kwargs["tools"] = [types.Tool(function_declarations=self.bound_declarations)]
        return types.GenerateContentConfig(**cfg_kwargs)

    @staticmethod
    def _to_chat_result(response: types.GenerateContentResponse) -> ChatResult:
        candidates = response.candidates or []
        content_obj = candidates[0].content if candidates else None
        parts = list(content_obj.parts or []) if content_obj else []

        text_chunks: list[str] = []
        tool_calls: list[dict[str, Any]] = []
        serialized_parts: list[dict[str, Any]] = []

        for idx, part in enumerate(parts):
            serialized_parts.append(part.model_dump(exclude_none=True, mode="json"))
            if part.text:
                text_chunks.append(part.text)
            if part.function_call is not None:
                fc = part.function_call
                tool_calls.append(
                    {
                        "name": fc.name or "",
                        "args": dict(fc.args or {}),
                        "id": getattr(fc, "id", None) or f"gemini_tc_{idx}_{uuid4().hex[:8]}",
                        "type": "tool_call",
                    }
                )

        usage = response.usage_metadata
        usage_meta = None
        if usage is not None:
            usage_meta = {
                "input_tokens": int(usage.prompt_token_count or 0),
                "output_tokens": int(usage.candidates_token_count or 0),
                "total_tokens": int(usage.total_token_count or 0),
            }

        ai_msg = AIMessage(
            content="\n".join(text_chunks).strip(),
            tool_calls=tool_calls,
            additional_kwargs={"gemini_parts": serialized_parts} if serialized_parts else {},
            usage_metadata=usage_meta,
        )
        return ChatResult(generations=[ChatGeneration(message=ai_msg)])

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        return asyncio.run(self._agenerate(messages, stop=stop, **kwargs))

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        system_instruction, contents = _convert_messages_to_gemini(messages)
        config = self._build_config(system_instruction)
        client, owned_async_client = self._build_client(is_async=True)
        try:
            response = await client.aio.models.generate_content(
                model=self.model_name,
                contents=contents,
                config=config,
            )
            return self._to_chat_result(response)
        finally:
            try:
                await client.aio.aclose()
            except Exception:
                pass
            if owned_async_client is not None:
                await owned_async_client.aclose()
