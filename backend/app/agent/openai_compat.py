"""
Pure-Python OpenAI-compatible ChatModel fallback over `httpx`.

Used automatically if `langchain_openai.ChatOpenAI` cannot load compiled `jiter`
extensions (e.g. under strict Windows Application Control DLL policies), keeping
real HTTP `/chat/completions` + LangGraph tool calling operational without native DLLs.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import httpx
from langchain_core.callbacks import AsyncCallbackManagerForLLMRun, CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import BaseTool
from pydantic import ConfigDict, Field


def _is_local_url(url: str | None) -> bool:
    if not url:
        return False
    host = (urlparse(url).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1")


def _to_openai_tool(tool: BaseTool | dict[str, Any]) -> dict[str, Any]:
    if isinstance(tool, dict):
        if "function" in tool:
            return tool
        return {"type": "function", "function": tool}
    params: dict[str, Any]
    if getattr(tool, "args_schema", None) is not None and hasattr(tool.args_schema, "model_json_schema"):
        params = dict(tool.args_schema.model_json_schema())
    elif isinstance(getattr(tool, "args_schema", None), dict):
        params = dict(tool.args_schema)
    else:
        params = {"type": "object", "properties": {}}
    params.pop("$schema", None)
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description or tool.name,
            "parameters": params,
        },
    }


def _to_openai_messages(messages: list[BaseMessage]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for msg in messages:
        if isinstance(msg, SystemMessage):
            out.append({"role": "system", "content": str(msg.content or "")})
        elif isinstance(msg, HumanMessage):
            out.append({"role": "user", "content": str(msg.content or "")})
        elif isinstance(msg, AIMessage):
            item: dict[str, Any] = {"role": "assistant", "content": msg.content if msg.content else None}
            if msg.tool_calls:
                item["tool_calls"] = [
                    {
                        "id": str(tc.get("id") or f"call_{uuid4().hex[:8]}"),
                        "type": "function",
                        "function": {
                            "name": str(tc["name"]),
                            "arguments": json.dumps(tc.get("args") or {}),
                        },
                    }
                    for tc in msg.tool_calls
                ]
            out.append(item)
        elif isinstance(msg, ToolMessage):
            out.append(
                {
                    "role": "tool",
                    "tool_call_id": str(msg.tool_call_id),
                    "content": str(msg.content or ""),
                }
            )
    return out


class OpenAICompatibleChatModel(BaseChatModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    model_name: str = "gpt-4o-mini"
    api_key: str = Field(..., repr=False)
    base_url: str | None = None
    temperature: float = 0.1
    timeout_seconds: float = 45.0
    bound_tools: list[dict[str, Any]] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "openai-compatible-httpx"

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | BaseTool],
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> "OpenAICompatibleChatModel":
        return self.model_copy(update={"bound_tools": [_to_openai_tool(t) for t in tools]})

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
        endpoint = f"{(self.base_url or 'https://api.openai.com/v1').rstrip('/')}/chat/completions"
        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": _to_openai_messages(messages),
            "temperature": self.temperature,
        }
        if self.bound_tools:
            payload["tools"] = self.bound_tools
        if stop:
            payload["stop"] = stop

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        client_kwargs: dict[str, Any] = {"timeout": self.timeout_seconds}
        if _is_local_url(endpoint):
            client_kwargs["trust_env"] = False

        async with httpx.AsyncClient(**client_kwargs) as client:
            resp = await client.post(endpoint, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        tool_calls = []
        for idx, tc in enumerate(msg.get("tool_calls") or []):
            fn = tc.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except json.JSONDecodeError:
                parsed_args = {}
            tool_calls.append(
                {
                    "id": tc.get("id") or f"call_{idx}_{uuid4().hex[:8]}",
                    "name": fn.get("name", ""),
                    "args": parsed_args,
                    "type": "tool_call",
                }
            )

        usage = data.get("usage") or {}
        usage_meta = None
        if usage:
            usage_meta = {
                "input_tokens": int(usage.get("prompt_tokens") or 0),
                "output_tokens": int(usage.get("completion_tokens") or 0),
                "total_tokens": int(usage.get("total_tokens") or 0),
            }

        ai_msg = AIMessage(
            content=str(msg.get("content") or ""),
            tool_calls=tool_calls,
            usage_metadata=usage_meta,
        )
        return ChatResult(generations=[ChatGeneration(message=ai_msg)])
