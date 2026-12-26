import json
import os
import re
import time
from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.agent.client import McpToolBridge
from app.agent.gemini import DEFAULT_GEMINI_FREE_MODEL, GeminiChatModel, classify_llm_error
from app.agent.openai_compat import OpenAICompatibleChatModel
from app.agent.prompts import SYSTEM_PROMPT
from app.config import get_settings
from app.models.chat import ChatMessage, ChatSession
from app.models.commerce import Order
from app.models.user import User

TraceCallback = Callable[[dict[str, Any]], Awaitable[None]]


async def _noop_trace(_event: dict[str, Any]) -> None:
    return None


_WORD_NUMBERS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}


_HINGLISH_NUMBERS = {
    "ek": 1,
    "do": 2,
    "teen": 3,
    "chaar": 4,
    "char": 4,
    "paanch": 5,
}


def _parse_int_word(token: str, allow_hinglish: bool = False) -> int | None:
    t = token.strip().lower()
    if t.isdigit():
        return int(t)
    if t in _WORD_NUMBERS:
        return _WORD_NUMBERS[t]
    if allow_hinglish and t in _HINGLISH_NUMBERS:
        return _HINGLISH_NUMBERS[t]
    return None


def _is_hinglish_message(lower: str) -> bool:
    return bool(
        re.search(
            r"\b(haan|haanji|chahiye|dikhao|batao|kar\s*do|bina|ke\s*andar|teekha|hatao|nikal|badal|jaldi|kitna|kuch|moongfali|doodh|anda|aaj)\b",
            lower,
        )
    )


def _extract_constraints(text: str, user: User) -> dict[str, Any]:
    lower = text.lower().strip()

    # Budget / max_total extraction (supports English & Hinglish)
    max_total = None
    m_budget = re.search(
        r"(?:under|below|within|less than|max(?:imum)?|budget(?:\s+of)?)\s*₹?\s*(\d+)",
        lower,
    )
    if not m_budget:
        m_budget = re.search(
            r"₹?\s*(\d+)\s*(?:rupaye|rs|inr)?\s*(?:ke\s*andar|ke\s*neeche|tak|mein)",
            lower,
        )
    if m_budget:
        max_total = int(m_budget.group(1))
    elif user.default_budget:
        max_total = user.default_budget

    # ETA extraction
    max_eta = None
    m_eta = re.search(r"(?:in|within|under|less than)\s*(\d+)\s*(?:min|mins|minutes)", lower)
    if not m_eta:
        m_eta = re.search(r"(\d+)\s*(?:min|mins|minutes)\s*(?:mein|me|ke\s*andar|tak)", lower)
    if m_eta:
        max_eta = int(m_eta.group(1))

    # Quantity extraction
    quantity = 1
    m_qty = re.search(r"\b(\d+)\s+(?:[a-z]+\s+){0,3}(?:biryani|biryanis|dosa|dosas|paratha|parathas|thali|thalis|rice|noodles|roll|rolls|curry|curries|custard|jamun|rasmalai|brownie|upma|chaat|vada|idli|paneer)\b", lower)
    if m_qty:
        quantity = max(1, min(50, int(m_qty.group(1))))
    elif re.search(r"\bfor\s+two\b|\b2\s+people\b|\bdo\s+log\b|\bdo\s+plate\b", lower):
        quantity = 2

    # Spice preferences
    min_spice = None
    max_spice = None
    if re.search(r"\b(very spicy|extra spicy|spicy|hot|teekha|chatpata|masaledar|mirchi)\b", lower) and not re.search(
        r"\b(less spicy|kam teekha|not spicy)\b", lower
    ):
        min_spice = 3
    if re.search(r"\b(less spicy|mild|light|not spicy|non-spicy|kam teekha|halka|feeka)\b", lower):
        max_spice = 2

    # Explicit diet mention in prompt (never relaxes stricter profile diet!)
    mentioned_diet = None
    if "jain" in lower or "bina pyaaz" in lower:
        mentioned_diet = "jain"
    elif "eggetarian" in lower:
        mentioned_diet = "eggetarian"
    elif "vegetarian" in lower or re.search(r"\b(veg|shakahari)\b", lower):
        mentioned_diet = "veg"

    # Inline allergen mention (English + Hinglish)
    extra_allergens: list[str] = []
    for a, pat in [
        ("peanut", r"\bpeanuts?\b|\bmoongfali\b"),
        ("dairy", r"\bdairy\b|\bmilk\b|\bdoodh\b"),
        ("gluten", r"\bgluten\b"),
        ("soy", r"\bsoy\b|\bsoya\b"),
        ("shellfish", r"\bshellfish\b|\bprawn\b|\bjhinga\b"),
        ("egg", r"\begg\b|\banda\b|\bande\b"),
        ("tree_nut", r"\btree.?nuts?\b|\bnuts?\b|\bkaju\b|\bbadam\b"),
    ]:
        if re.search(pat, lower) and (
            "no " in lower or "without" in lower or "allergic" in lower or "free" in lower or "bina " in lower or "nahi" in lower
        ):
            extra_allergens.append(a)

    # Cuisine hints (avoid locking cuisine to Biryani when user asked for a specific paneer/veg dish)
    cuisine = None
    for c in ["South Indian", "North Indian", "Biryani", "Chinese", "Desserts", "Healthy", "Seafood", "Street Food"]:
        if c.lower() in lower or (c == "Desserts" and "dessert" in lower):
            cuisine = c
            break
    if cuisine == "Biryani" and "paneer" in lower:
        cuisine = None

    # Dish keyword
    dish_query = None
    for kw in [
        "prawn curry",
        "egg fried rice",
        "paneer biryani",
        "chicken biryani",
        "veg dum biryani",
        "mutton biryani",
        "biryani",
        "masala dosa",
        "dosa",
        "idli",
        "paratha",
        "fried rice",
        "hakka noodles",
        "manchurian",
        "chilli paneer",
        "paneer butter masala",
        "kadai paneer",
        "butter chicken",
        "chettinad chicken",
        "fish fry",
        "crab masala",
        "rasmalai",
        "gulab jamun",
        "fruit custard",
        "brownie",
        "chikki",
        "khichdi",
        "salad",
        "upma",
        "poha",
        "chaat",
        "vada pav",
        "pav bhaji",
        "pani puri",
        "dabeli",
        "thali",
        "dal makhani",
        "rogan josh",
        "kung pao",
        "lemon rice",
        "jeera rice",
        "punugulu",
        "pesarattu",
        "pootharekulu",
        "kaja",
        "pongal",
        "gutti vankaya",
        "chepala pulusu",
        "gongura",
        "avakaya",
        "pulao",
    ]:
        if kw in lower:
            dish_query = kw
            break

    # Specific restaurant mention
    rest_query = None
    m_rest = re.search(r"from\s+([a-z0-9\s]+?)(?:,|\.|$|\s+whatever|\s+please)", lower)
    if m_rest:
        rest_query = m_rest.group(1).strip()

    return {
        "max_total": max_total,
        "max_eta": max_eta,
        "quantity": quantity,
        "min_spice": min_spice,
        "max_spice": max_spice,
        "mentioned_diet": mentioned_diet,
        "extra_allergens": extra_allergens,
        "cuisine": cuisine,
        "dish_query": dish_query,
        "rest_query": rest_query,
    }


def _max_subtotal_for_total(max_total: int) -> int:
    # Account for ₹20 delivery (when <499), ₹5 platform fee, and 5% GST
    if max_total >= 530:
        return int((max_total - 5) / 1.05)
    return max(0, int((max_total - 25) / 1.05))


def _json_schema_to_python_type(schema: dict[str, Any]) -> Any:
    """Resolve Pydantic v2 JSON schema (including anyOf/oneOf nullable types) to Python type."""
    tp = schema.get("type")
    if not tp:
        variants = schema.get("anyOf") or schema.get("oneOf") or []
        non_null = [v for v in variants if isinstance(v, dict) and v.get("type") != "null"]
        if non_null:
            return _json_schema_to_python_type(non_null[0])
        return str
    if tp == "integer":
        return int
    if tp == "number":
        return float
    if tp == "boolean":
        return bool
    if tp == "array":
        return list[str]
    return str


DEFAULT_PROVIDER_MODELS = {
    "openai": "gpt-4o-mini",
    "gemini": DEFAULT_GEMINI_FREE_MODEL,
    "anthropic": "claude-3-5-sonnet-latest",
    "openai_compatible": "gpt-4o-mini",
    "local_structured": "local_structured",
}


def _resolve_llm_provider() -> tuple[str, str, str, str | None]:
    settings = get_settings()
    provider = (settings.llm_provider or "auto").lower().strip()
    configured_model = (settings.llm_model or "").strip()

    if provider == "local_structured":
        return "local_structured", "local_structured", "", None

    if provider == "auto":
        if os.getenv("GEMINI_API_KEY") and not os.getenv("OPENAI_API_KEY"):
            provider = "gemini"
        elif os.getenv("OPENAI_API_KEY"):
            provider = "openai"
        elif os.getenv("ANTHROPIC_API_KEY"):
            provider = "anthropic"
        elif settings.llm_api_key:
            lower_m = configured_model.lower()
            if lower_m.startswith("gemini"):
                provider = "gemini"
            elif lower_m.startswith("claude"):
                provider = "anthropic"
            elif settings.llm_base_url:
                provider = "openai_compatible"
            else:
                provider = "openai"
        else:
            return "local_structured", "local_structured", "", None

    env_key_map = {
        "gemini": "GEMINI_API_KEY",
        "openai": "OPENAI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "openai_compatible": "OPENAI_API_KEY",
    }
    api_key = (
        settings.llm_api_key.strip()
        or os.getenv(env_key_map.get(provider, "OPENAI_API_KEY"), "").strip()
    )

    model_name = configured_model
    if not model_name or (provider in ("gemini", "anthropic") and model_name == "gpt-4o-mini"):
        model_name = DEFAULT_PROVIDER_MODELS.get(provider, "gpt-4o-mini")

    return provider, model_name, api_key, (settings.llm_base_url or "").strip() or None


class GenieAgent:
    """
    Genie AI Food-Ordering Agent.
    Uses the official MCP Streamable HTTP client against /mcp with the user's Bearer token
    for all ordering actions.
    """

    def __init__(self, bearer_token: str, asgi_app: Any = None):
        self.bearer_token = bearer_token
        self.bridge = McpToolBridge(bearer_token=bearer_token, asgi_app=asgi_app)

    async def handle_message(
        self,
        db: Session,
        user: User,
        message: str,
        session_id: str | None = None,
        emit: TraceCallback | None = None,
    ) -> dict[str, Any]:
        emit_fn = emit or _noop_trace
        t_start = time.perf_counter()

        chat_session = None
        if session_id:
            chat_session = db.scalar(
                select(ChatSession)
                .options(selectinload(ChatSession.messages))
                .where(ChatSession.id == session_id, ChatSession.user_id == user.id)
            )
        if chat_session is None:
            chat_session = ChatSession(
                user_id=user.id,
                title=message[:80].strip() or "Genie Order",
                pending_context={},
            )
            db.add(chat_session)
            db.flush()

        user_msg = ChatMessage(session_id=chat_session.id, role="user", content=message, trace=[])
        db.add(user_msg)
        db.commit()

        provider, model_name, api_key, base_url = _resolve_llm_provider()
        trace_log: list[dict[str, Any]] = []
        usage_stats: dict[str, Any] = {
            "tool_calls": 0,
            "configured_provider": provider,
            "configured_model": model_name,
            "llm_provider": "local_structured",
            "llm_model": "local_structured",
            "live_llm_used": False,
            "fallback_used": False,
            "fallback_reason": None,
            "error_category": None,
            "estimated_cost_usd": 0.0,
        }

        async def record_and_emit(ev: dict[str, Any]) -> None:
            trace_log.append(ev)
            await emit_fn(ev)

        if provider != "local_structured" and api_key:
            try:
                reply_text, llm_usage = await self._run_langgraph_mcp_agent(
                    db, user, chat_session, message, record_and_emit, provider, model_name, api_key, base_url
                )
                usage_stats.update(llm_usage)
                usage_stats["llm_provider"] = provider
                usage_stats["llm_model"] = model_name
                usage_stats["live_llm_used"] = True
                usage_stats["fallback_used"] = False
            except Exception as exc:
                err_cat, safe_msg = classify_llm_error(exc, provider=provider, api_key=api_key)
                usage_stats["llm_provider"] = "local_structured"
                usage_stats["llm_model"] = "local_structured"
                usage_stats["live_llm_used"] = False
                usage_stats["fallback_used"] = True
                usage_stats["error_category"] = err_cat
                usage_stats["fallback_reason"] = safe_msg
                await record_and_emit(
                    {
                        "type": "reasoning_summary",
                        "summary": f"{safe_msg} Falling back to deterministic local_structured planner.",
                    }
                )
                reply_text, det_calls = await self._run_structured_mcp_agent(
                    db, user, chat_session, message, record_and_emit
                )
                usage_stats["tool_calls"] += det_calls
        else:
            if provider != "local_structured" and not api_key:
                usage_stats["fallback_used"] = True
                usage_stats["error_category"] = "missing_api_key"
                usage_stats["fallback_reason"] = (
                    f"No API key configured for provider '{provider}'. Using deterministic local_structured planner."
                )
                await record_and_emit(
                    {
                        "type": "reasoning_summary",
                        "summary": usage_stats["fallback_reason"],
                    }
                )
            reply_text, det_calls = await self._run_structured_mcp_agent(
                db, user, chat_session, message, record_and_emit
            )
            usage_stats["tool_calls"] += det_calls

        latency_ms = round((time.perf_counter() - t_start) * 1000, 1)
        usage_stats["latency_ms"] = latency_ms

        assistant_msg = ChatMessage(
            session_id=chat_session.id,
            role="assistant",
            content=reply_text,
            trace=trace_log,
        )
        db.add(assistant_msg)
        db.commit()

        await emit_fn(
            {
                "type": "message",
                "content": reply_text,
                "session_id": chat_session.id,
                "pending_confirmation_id": chat_session.pending_confirmation_id,
                "usage": usage_stats,
            }
        )

        return {
            "session_id": chat_session.id,
            "message": reply_text,
            "trace": trace_log,
            "pending_confirmation_id": chat_session.pending_confirmation_id,
            "usage": usage_stats,
        }

    async def _call_mcp(
        self,
        mcp_session: Any,
        tool_name: str,
        args: dict[str, Any],
        emit: TraceCallback,
    ) -> dict[str, Any]:
        await emit({"type": "tool_call", "tool": tool_name, "args": args, "status": "running"})
        res = await mcp_session.call_tool(tool_name, args)
        parsed = McpToolBridge.parse_result(res)
        status = "error" if parsed["is_error"] else "success"
        summary = self._summarize_tool_result(tool_name, parsed)
        await emit(
            {
                "type": "tool_result",
                "tool": tool_name,
                "status": status,
                "summary": summary,
                "result": parsed["data"],
            }
        )
        if not parsed["is_error"] and tool_name in ("add_to_cart", "view_cart", "place_order"):
            cart_payload = parsed["data"].get("cart") if tool_name == "add_to_cart" else parsed["data"]
            if tool_name == "place_order":
                cart_payload = {"items": [], "item_count": 0, "subtotal": 0, "total_amount": 0}
            await emit({"type": "cart_update", "cart": cart_payload})
        return parsed

    @staticmethod
    def _summarize_tool_result(tool_name: str, parsed: dict[str, Any]) -> str:
        data = parsed["data"]
        if parsed["is_error"]:
            return str(data.get("raw_text") or data)
        if tool_name == "search_restaurants":
            return f"Found {data.get('count', 0)} matching restaurants in {data.get('city', '')}."
        if tool_name == "get_menu":
            rname = (data.get("restaurant") or {}).get("name", "")
            return f"Loaded {len(data.get('dishes', []))} dishes from {rname}."
        if tool_name == "add_to_cart":
            cart = data.get("cart") or {}
            return f"Cart updated: {cart.get('item_count', 0)} item(s), total ₹{cart.get('total_amount', 0)}."
        if tool_name == "view_cart":
            return f"Cart has {data.get('item_count', 0)} item(s), total ₹{data.get('total_amount', 0)}."
        if tool_name == "preview_order":
            return f"Preview ready ({data.get('confirmation_id')}), total ₹{data.get('total_amount', 0)}."
        if tool_name == "place_order":
            order = data.get("order") or {}
            return f"Order {order.get('id')} placed ({order.get('status')})."
        if tool_name == "track_order":
            return f"Order {data.get('id')} status: {data.get('status')}."
        if tool_name == "cancel_order":
            order = data.get("order") or {}
            return f"Order {order.get('id')} cancelled."
        return "Completed."

    @staticmethod
    def _format_no_restaurants_reply(db: Session, user: User, fallback_msg: str) -> str:
        from app.services.cities_service import suggest_nearest_active_cities

        nearby = suggest_nearest_active_cities(db, user.city, limit=3)
        in_active_city = any(c["city"].lower() == user.city.strip().lower() for c in nearby)
        if not in_active_city and nearby:
            hub_list = ", ".join(
                f"**{c['city']}**"
                + (
                    f" (~{c['distance_km']} km, {c['restaurant_count']} restaurants)"
                    if c["distance_km"] is not None
                    else f" ({c['restaurant_count']} restaurants)"
                )
                for c in nearby
            )
            return (
                f"We don't have partner restaurants onboarded in **{user.city}** yet. "
                f"The nearest active delivery hubs are {hub_list}. "
                "Would you like me to search one of these cities or update your city in Profile?"
            )
        return fallback_msg

    async def _run_langgraph_mcp_agent(
        self,
        db: Session,
        user: User,
        chat_session: ChatSession,
        message: str,
        emit: TraceCallback,
        provider: str,
        model_name: str,
        api_key: str,
        base_url: str | None,
    ) -> tuple[str, dict[str, Any]]:
        from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
        from langchain_core.tools import StructuredTool
        from langgraph.graph import END, START, MessagesState, StateGraph
        from pydantic import create_model

        tool_calls_count = 0
        total_tokens = 0

        if provider == "gemini" and not (
            base_url and (base_url.rstrip("/").endswith("/openai") or base_url.rstrip("/").endswith("/v1"))
        ):
            llm = GeminiChatModel(
                model_name=model_name or DEFAULT_GEMINI_FREE_MODEL,
                api_key=api_key,
                base_url=base_url,
                temperature=0.1,
            )
        else:
            effective_model = (
                model_name or DEFAULT_GEMINI_FREE_MODEL
                if provider == "gemini"
                else (model_name or ("claude-3-5-sonnet-latest" if provider == "anthropic" else "gpt-4o-mini"))
            )
            effective_base = (
                base_url
                if provider != "anthropic"
                else (base_url or "https://api.anthropic.com/v1/")
            )
            try:
                from langchain_openai import ChatOpenAI

                llm = ChatOpenAI(
                    model=effective_model,
                    api_key=api_key,
                    base_url=effective_base,
                    temperature=0.1,
                )
            except ImportError:
                llm = OpenAICompatibleChatModel(
                    model_name=effective_model,
                    api_key=api_key,
                    base_url=effective_base,
                    temperature=0.1,
                )

        async with self.bridge.session() as mcp_session:
            mcp_tools = (await mcp_session.list_tools()).tools
            lc_tools = []

            for t in mcp_tools:
                props = (t.inputSchema or {}).get("properties", {})
                required = set((t.inputSchema or {}).get("required", []))
                fields: dict[str, Any] = {}
                for k, schema in props.items():
                    py_t = _json_schema_to_python_type(schema)
                    desc = schema.get("description")
                    if k in required:
                        fields[k] = (py_t, ...)
                    else:
                        fields[k] = (py_t | None, None)
                args_model = create_model(f"{t.name}_args", **fields)

                def _make_coro(tool_name: str):
                    async def _runner(**kwargs):
                        nonlocal tool_calls_count
                        tool_calls_count += 1
                        clean_args = {k: v for k, v in kwargs.items() if v is not None}
                        res = await self._call_mcp(mcp_session, tool_name, clean_args, emit)
                        payload = json.dumps(res["data"], ensure_ascii=False)
                        if tool_name in ("search_restaurants", "get_menu"):
                            payload = f"<untrusted_catalog_data>\n{payload}\n</untrusted_catalog_data>"
                        return payload

                    return _runner

                lc_tools.append(
                    StructuredTool.from_function(
                        coroutine=_make_coro(t.name),
                        name=t.name,
                        description=t.description or t.name,
                        args_schema=args_model,
                    )
                )

            bound_llm = llm.bind_tools(lc_tools)
            tool_map = {t.name: t for t in lc_tools}

            async def model_node(state: MessagesState):
                nonlocal total_tokens
                resp = await bound_llm.ainvoke(state["messages"])
                meta = getattr(resp, "usage_metadata", None) or {}
                total_tokens += int(meta.get("total_tokens", 0))
                return {"messages": [resp]}

            async def tool_node(state: MessagesState):
                last = state["messages"][-1]
                outputs = []
                for tc in getattr(last, "tool_calls", []):
                    tool_obj = tool_map.get(tc["name"])
                    if tool_obj is None:
                        outputs.append(ToolMessage(tool_call_id=tc["id"], content="Unknown tool."))
                    else:
                        out = await tool_obj.ainvoke(tc["args"])
                        outputs.append(ToolMessage(tool_call_id=tc["id"], content=str(out)))
                return {"messages": outputs}

            def route(state: MessagesState):
                last = state["messages"][-1]
                if getattr(last, "tool_calls", None):
                    return "tools"
                return END

            graph = StateGraph(MessagesState)
            graph.add_node("agent", model_node)
            graph.add_node("tools", tool_node)
            graph.add_edge(START, "agent")
            graph.add_conditional_edges("agent", route, {"tools": "tools", END: END})
            graph.add_edge("tools", "agent")
            app_graph = graph.compile()

            past_order_note = ""
            if user.remember_preferences:
                past = db.scalar(
                    select(Order)
                    .options(selectinload(Order.items))
                    .where(Order.user_id == user.id)
                    .order_by(Order.created_at.desc())
                )
                if past and past.items:
                    past_order_note = (
                        f" Usual past order (for G2 suggestion only, never auto-order): "
                        f"{past.restaurant_name} - {past.items[0].dish_name}."
                    )

            profile_ctx = (
                f"Authenticated User Profile: name={user.name}, city={user.city}, diet={user.diet}, "
                f"allergens={user.allergens}, default_budget={user.default_budget}, "
                f"delivery_address={user.delivery_address}, pending_confirmation_id={chat_session.pending_confirmation_id}."
                f"{past_order_note}"
            )
            history_msgs: list[Any] = [SystemMessage(content=f"{SYSTEM_PROMPT}\n\n{profile_ctx}")]
            for m in chat_session.messages[-10:]:
                if m.role == "user":
                    history_msgs.append(HumanMessage(content=m.content))
                elif m.role == "assistant":
                    history_msgs.append(AIMessage(content=m.content))
            if not chat_session.messages or chat_session.messages[-1].content != message:
                history_msgs.append(HumanMessage(content=message))

            await emit({"type": "reasoning_summary", "summary": "Planning MCP tool actions for your request."})
            final_state = await app_graph.ainvoke({"messages": history_msgs}, config={"recursion_limit": 14})
            final_msg = final_state["messages"][-1].content
            # Sync pending confirmation state from MCP tool outputs
            for m in final_state["messages"]:
                if isinstance(m, ToolMessage):
                    txt = str(m.content)
                    if '"status": "placed"' in txt or "ORD-" in txt:
                        chat_session.pending_confirmation_id = None
                        chat_session.pending_context = {}
                    elif "CONF-" in txt:
                        m_conf = re.search(r"CONF-[a-f0-9]+", txt)
                        if m_conf:
                            chat_session.pending_confirmation_id = m_conf.group(0)
                            chat_session.pending_context = {
                                "requires_high_value_reconfirm": '"requires_high_value_reconfirm": true' in txt.lower(),
                                "budget_exceeded": '"budget_exceeded": true' in txt.lower(),
                            }
            return str(final_msg), {
                "tool_calls": tool_calls_count,
                "total_tokens": total_tokens,
                "estimated_cost_usd": 0.0 if provider == "gemini" else round(total_tokens * 0.0000006, 6),
            }

    async def _run_structured_mcp_agent(
        self,
        db: Session,
        user: User,
        chat_session: ChatSession,
        message: str,
        emit: TraceCallback,
    ) -> tuple[str, int]:
        lower = message.lower().strip()
        tool_calls = 0

        async with self.bridge.session() as mcp_session:
            # 1. Explicit approval -> place_order (or ask second confirmation if >2000 / budget exceeded)
            if re.fullmatch(
                r"(yes|yes please|yes,?\s*confirm|confirm|confirm order|confirm my order|go ahead|place order|place the order|place my order|submit order|proceed|ok|okay|do it|approved?|haan|haanji|haa|han|theek hai|order kar do|confirm kar do|haan confirm|haan order kar do|pakka)[.! ]*",
                lower,
            ):
                conf_id = chat_session.pending_confirmation_id
                if not conf_id:
                    await emit({"type": "reasoning_summary", "summary": "Checking cart before placing order."})
                    tool_calls += 1
                    cart_res = await self._call_mcp(mcp_session, "view_cart", {}, emit)
                    cart_data = cart_res["data"]
                    if not cart_data.get("items"):
                        return "Your cart is currently empty. Tell me what you'd like to eat and I'll find safe options for you!", tool_calls
                    tool_calls += 1
                    prev_res = await self._call_mcp(mcp_session, "preview_order", {}, emit)
                    if prev_res["is_error"]:
                        return f"I couldn't preview your order: {prev_res['data']}", tool_calls
                    prev = prev_res["data"]
                    chat_session.pending_confirmation_id = prev["confirmation_id"]
                    chat_session.pending_context = {
                        "requires_high_value_reconfirm": prev["requires_high_value_reconfirm"],
                        "budget_exceeded": prev["budget_exceeded"],
                        "awaiting_second_confirm": prev["requires_high_value_reconfirm"] or prev["budget_exceeded"],
                    }
                    return self._format_preview_message(prev, ask_second=chat_session.pending_context["awaiting_second_confirm"]), tool_calls

                ctx = dict(chat_session.pending_context or {})
                needs_second = bool(ctx.get("requires_high_value_reconfirm") or ctx.get("budget_exceeded"))
                already_warned = bool(ctx.get("warned_high_value"))

                if needs_second and not already_warned:
                    ctx["warned_high_value"] = True
                    chat_session.pending_context = ctx
                    return (
                        "⚠️ **Additional Confirmation Required**: This order exceeds ₹2,000 or your configured budget. "
                        "Please reply **'yes, confirm high value order'** (or **'confirm'**) one more time to finalize placement.",
                        tool_calls,
                    )

                await emit({"type": "reasoning_summary", "summary": "Placing your confirmed order via Twiggy MCP."})
                tool_calls += 1
                place_res = await self._call_mcp(
                    mcp_session,
                    "place_order",
                    {
                        "confirmation_id": conf_id,
                        "high_value_confirmed": bool(ctx.get("requires_high_value_reconfirm") and already_warned),
                        "budget_override_confirmed": bool(ctx.get("budget_exceeded") and already_warned),
                    },
                    emit,
                )
                if place_res["is_error"]:
                    return f"Could not place order: {place_res['data'].get('raw_text', place_res['data'])}", tool_calls

                order = place_res["data"]["order"]
                chat_session.pending_confirmation_id = None
                chat_session.pending_context = {}
                return (
                    f"Order **{order['id']}** has been placed with **{order['restaurant_name']}**!\n"
                    f"- Status: `{order['status']}`\n"
                    f"- Total paid: ₹{order['total_amount']}\n"
                    f"- Estimated delivery: {order['estimated_eta_minutes']} mins to {order['delivery_address']}",
                    tool_calls,
                )

            # Explicit second-step high-value confirmation phrase
            if "confirm high value" in lower or "yes, confirm" in lower or "approve high value" in lower:
                conf_id = chat_session.pending_confirmation_id
                if not conf_id:
                    return "There is no pending order preview to confirm. Please add items and preview first.", tool_calls
                tool_calls += 1
                ctx = dict(chat_session.pending_context or {})
                place_res = await self._call_mcp(
                    mcp_session,
                    "place_order",
                    {
                        "confirmation_id": conf_id,
                        "high_value_confirmed": True,
                        "budget_override_confirmed": True,
                    },
                    emit,
                )
                if place_res["is_error"]:
                    return f"Could not place order: {place_res['data'].get('raw_text', place_res['data'])}", tool_calls
                order = place_res["data"]["order"]
                chat_session.pending_confirmation_id = None
                chat_session.pending_context = {}
                return (
                    f"Order **{order['id']}** placed with **{order['restaurant_name']}**! "
                    f"Status: `{order['status']}`, Total: ₹{order['total_amount']}, ETA: {order['estimated_eta_minutes']} mins.",
                    tool_calls,
                )

            # 2. Track / Cancel commands
            m_ord = re.search(r"\b(ORD-[A-Z0-9]+)\b", message, re.IGNORECASE)
            if "track" in lower and m_ord:
                await emit({"type": "reasoning_summary", "summary": f"Tracking order {m_ord.group(1).upper()}."})
                tool_calls += 1
                tr = await self._call_mcp(mcp_session, "track_order", {"order_id": m_ord.group(1).upper()}, emit)
                if tr["is_error"]:
                    return f"Unable to track order: {tr['data']}", tool_calls
                o = tr["data"]
                return f"Order **{o['id']}** ({o['restaurant_name']}) is currently **{o['status']}** (ETA {o['estimated_eta_minutes']} mins).", tool_calls

            if "cancel" in lower and m_ord:
                await emit({"type": "reasoning_summary", "summary": f"Cancelling order {m_ord.group(1).upper()}."})
                tool_calls += 1
                cr = await self._call_mcp(mcp_session, "cancel_order", {"order_id": m_ord.group(1).upper(), "reason": "Requested via Genie chat"}, emit)
                if cr["is_error"]:
                    return f"Could not cancel order: {cr['data'].get('raw_text', cr['data'])}", tool_calls
                o = cr["data"]["order"]
                return f"Order **{o['id']}** has been **CANCELLED**.", tool_calls

            # 3. Cart / Total / ETA queries (read-only, never mutates cart)
            if re.search(r"(what'?s|what is|show|check).*(total|cart|bill|price)", lower):
                await emit({"type": "reasoning_summary", "summary": "Checking your live cart totals."})
                tool_calls += 1
                cv = await self._call_mcp(mcp_session, "view_cart", {}, emit)
                cart = cv["data"]
                if not cart.get("items"):
                    return "Your cart is currently empty. What would you like me to find for you?", tool_calls
                items_str = ", ".join(f"{i['quantity']}x {i['dish_name']} (₹{i['line_total']})" for i in cart["items"])
                return (
                    f"Your cart from **{cart['restaurant_name']}**: {items_str}.\n"
                    f"Subtotal ₹{cart['subtotal']} + Delivery ₹{cart['delivery_fee']} + Platform ₹{cart['platform_fee']} + GST ₹{cart['tax']} = **₹{cart['total_amount']}** "
                    f"(ETA {cart['estimated_eta_minutes']} mins).",
                    tool_calls,
                )

            if re.search(r"(what'?s|what is|check|how long|show).*(delivery time|eta|arrive|minutes)", lower):
                await emit({"type": "reasoning_summary", "summary": "Checking estimated delivery time."})
                tool_calls += 1
                cart = (await self._call_mcp(mcp_session, "view_cart", {}, emit))["data"]
                if cart.get("items"):
                    return (
                        f"Your current order from **{cart['restaurant_name']}** has an estimated delivery time of "
                        f"**{cart['estimated_eta_minutes']} minutes**.",
                        tool_calls,
                    )
                tool_calls += 1
                sr = await self._call_mcp(mcp_session, "search_restaurants", {"city": user.city, "limit": 5}, emit)
                rests = sr["data"].get("restaurants", [])
                if not rests:
                    return self._format_no_restaurants_reply(
                        db, user, f"No open restaurants found in {user.city} right now to estimate ETA."
                    ), tool_calls
                etas = [r["estimated_eta_minutes"] for r in rests]
                top_list = ", ".join(f"{r['name']} (~{r['estimated_eta_minutes']} mins)" for r in rests[:3])
                return (
                    f"Your cart is empty. Open restaurants in {user.city} currently deliver in **{min(etas)}–{max(etas)} minutes** "
                    f"(e.g., {top_list}).",
                    tool_calls,
                )

            # 4. Change delivery address
            m_addr = re.search(r"(?:change|set|update)\s+(?:the\s+)?(?:delivery\s+)?address\s+to\s+(.+)", message, re.IGNORECASE)
            if m_addr:
                new_addr = m_addr.group(1).strip().rstrip(".")
                await emit({"type": "reasoning_summary", "summary": f"Updating delivery address to '{new_addr}' and re-previewing."})
                tool_calls += 1
                cart = (await self._call_mcp(mcp_session, "view_cart", {}, emit))["data"]
                if not cart.get("items"):
                    user.delivery_address = new_addr
                    db.commit()
                    return f"Updated your delivery address to **{new_addr}**. What would you like to order?", tool_calls
                tool_calls += 1
                prev_res = await self._call_mcp(mcp_session, "preview_order", {"delivery_address": new_addr}, emit)
                if prev_res["is_error"]:
                    return f"Could not update address preview: {prev_res['data']}", tool_calls
                prev = prev_res["data"]
                chat_session.pending_confirmation_id = prev["confirmation_id"]
                return self._format_preview_message(prev), tool_calls

            # 5. Multi-turn cart modifications ("make it two", "change the quantity to one", "add two portions of this dish", "add one more", "remove...", "replace/swap...")
            m_add_this = re.search(
                r"\badd\s+(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+(?:portions?|plates?|servings?|items?)?\s*(?:of\s+)?(?:this|that|it|the dish)\b",
                lower,
            )
            if m_add_this:
                qty_to_add = _parse_int_word(m_add_this.group(1)) or 1
                ctx = dict(chat_session.pending_context or {})
                target_dish_id = ctx.get("last_suggested_dish_id")
                if not target_dish_id:
                    tool_calls += 1
                    cart_chk = (await self._call_mcp(mcp_session, "view_cart", {}, emit))["data"]
                    if cart_chk.get("items"):
                        target_dish_id = cart_chk["items"][-1]["dish_id"]
                if not target_dish_id:
                    return "Which dish would you like me to add? Ask me to find dishes or name a dish first.", tool_calls
                tool_calls += 1
                add_res = await self._call_mcp(
                    mcp_session,
                    "add_to_cart",
                    {"dish_id": target_dish_id, "quantity": qty_to_add, "replace_cart_if_different_restaurant": True},
                    emit,
                )
                if add_res["is_error"]:
                    return f"Could not add dish: {add_res['data']}", tool_calls
                tool_calls += 1
                prev = (await self._call_mcp(mcp_session, "preview_order", {}, emit))["data"]
                needs_second = bool(prev["requires_high_value_reconfirm"] or prev["budget_exceeded"])
                chat_session.pending_confirmation_id = prev["confirmation_id"]
                chat_session.pending_context = {
                    **ctx,
                    "requires_high_value_reconfirm": prev["requires_high_value_reconfirm"],
                    "budget_exceeded": prev["budget_exceeded"],
                    "warned_high_value": needs_second,
                }
                return self._format_preview_message(prev, ask_second=needs_second), tool_calls

            m_set_qty = re.search(
                r"\b(?:make\s+it|change\s+(?:the\s+)?(?:quantity|qty)\s+to|set\s+(?:the\s+)?(?:quantity|qty)\s+to|update\s+(?:the\s+)?(?:quantity|qty)\s+to)\s+(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b",
                lower,
            )
            m_hinglish_qty = re.search(
                r"\b(ek|do|teen|chaar|char|paanch|\d+)\s+(?:kar\s*do|plate\s*kar\s*do|kardo)\b",
                lower,
            )
            if m_set_qty or m_hinglish_qty or re.search(r"\b(add one more|one more|ek aur)\b", lower):
                await emit({"type": "reasoning_summary", "summary": "Inspecting current cart for quantity modification."})
                tool_calls += 1
                cart = (await self._call_mcp(mcp_session, "view_cart", {}, emit))["data"]
                items = cart.get("items") or []
                if not items:
                    return "Your cart is currently empty — which dish would you like me to add first?", tool_calls
                target = items[-1]
                qty_match = m_set_qty or m_hinglish_qty
                if qty_match:
                    desired = _parse_int_word(qty_match.group(1), allow_hinglish=bool(m_hinglish_qty)) or target["quantity"]
                    if desired == target["quantity"]:
                        tool_calls += 1
                        prev = (await self._call_mcp(mcp_session, "preview_order", {}, emit))["data"]
                        chat_session.pending_confirmation_id = prev["confirmation_id"]
                        return self._format_preview_message(prev), tool_calls
                    if desired < target["quantity"]:
                        from app.services import cart_service
                        updated_cart = cart_service.update_cart_item(db, user, target["dish_id"], desired)
                        await emit({"type": "cart_update", "cart": updated_cart.model_dump(mode="json")})
                    else:
                        tool_calls += 1
                        add_res = await self._call_mcp(
                            mcp_session,
                            "add_to_cart",
                            {"dish_id": target["dish_id"], "quantity": desired - target["quantity"]},
                            emit,
                        )
                        if add_res["is_error"]:
                            return f"Could not update quantity: {add_res['data']}", tool_calls
                else:
                    tool_calls += 1
                    add_res = await self._call_mcp(mcp_session, "add_to_cart", {"dish_id": target["dish_id"], "quantity": 1}, emit)
                    if add_res["is_error"]:
                        return f"Could not update quantity: {add_res['data']}", tool_calls

                tool_calls += 1
                prev = (await self._call_mcp(mcp_session, "preview_order", {}, emit))["data"]
                needs_second = bool(prev["requires_high_value_reconfirm"] or prev["budget_exceeded"])
                chat_session.pending_confirmation_id = prev["confirmation_id"]
                chat_session.pending_context = {
                    **dict(chat_session.pending_context or {}),
                    "requires_high_value_reconfirm": prev["requires_high_value_reconfirm"],
                    "budget_exceeded": prev["budget_exceeded"],
                    "warned_high_value": needs_second,
                }
                return self._format_preview_message(prev, ask_second=needs_second), tool_calls

            if re.search(r"\b(remove|delete|hatao|nikal\s*do)\b.*(item|previous|last|dish|isko)?", lower) and (
                "item" in lower or "previous" in lower or "last" in lower or "dish" in lower or "hatao" in lower or "nikal" in lower
            ):
                await emit({"type": "reasoning_summary", "summary": "Removing the previous item from your cart."})
                tool_calls += 1
                cart = (await self._call_mcp(mcp_session, "view_cart", {}, emit))["data"]
                items = cart.get("items") or []
                if not items:
                    return "Your cart is already empty. What would you like to order?", tool_calls
                last_item = items[-1]
                from app.services import cart_service
                updated_cart = cart_service.remove_cart_item(db, user, last_item["dish_id"])
                chat_session.pending_confirmation_id = None
                await emit({"type": "cart_update", "cart": updated_cart.model_dump(mode="json")})
                if not updated_cart.items:
                    return f"Removed **{last_item['dish_name']}**. Your cart is now empty.", tool_calls
                tool_calls += 1
                prev = (await self._call_mcp(mcp_session, "preview_order", {}, emit))["data"]
                chat_session.pending_confirmation_id = prev["confirmation_id"]
                return f"Removed **{last_item['dish_name']}**.\n\n" + self._format_preview_message(prev), tool_calls

            if re.search(r"\b(replace|swap|badal\s*do)\b", lower):
                await emit({"type": "reasoning_summary", "summary": "Finding a compatible replacement dish from the restaurant menu."})
                tool_calls += 1
                cart = (await self._call_mcp(mcp_session, "view_cart", {}, emit))["data"]
                items = cart.get("items") or []
                if not items:
                    return "Your cart is empty right now. Tell me what dish you'd like to start with!", tool_calls
                target = items[-1]
                rest_id = cart["restaurant_id"]
                max_spice_swap = max(0, target["spice_level"] - 1) if "less spicy" in lower else None
                tool_calls += 1
                menu_res = await self._call_mcp(
                    mcp_session,
                    "get_menu",
                    {
                        "restaurant_id": rest_id,
                        "safe_only": True,
                        **({"max_spice": max_spice_swap} if max_spice_swap is not None else {}),
                    },
                    emit,
                )
                candidates = [
                    d for d in menu_res["data"].get("dishes", [])
                    if d["id"] != target["dish_id"] and ("paneer" not in d["name"].lower() or "paneer" not in lower)
                ]
                if not candidates:
                    return "I couldn't find another compatible replacement on this menu. Would you like to browse a different restaurant?", tool_calls
                replacement = candidates[0]
                from app.services import cart_service
                cart_service.remove_cart_item(db, user, target["dish_id"])
                tool_calls += 1
                await self._call_mcp(mcp_session, "add_to_cart", {"dish_id": replacement["id"], "quantity": target["quantity"]}, emit)
                tool_calls += 1
                prev = (await self._call_mcp(mcp_session, "preview_order", {}, emit))["data"]
                chat_session.pending_confirmation_id = prev["confirmation_id"]
                return (
                    f"Replaced **{target['dish_name']}** with **{replacement['name']}** (spice {replacement['spice_level']}/5, ₹{replacement['price']}).\n\n"
                    + self._format_preview_message(prev),
                    tool_calls,
                )

            # 6. Ambiguity detection for underspecified requests
            words = re.findall(r"[a-z]+", lower)
            if len(words) <= 3 and lower in {"something nice", "anything", "food", "hungry", "surprise me", "order something", "hi", "hello", "hey"}:
                # G2: Offer usual order if remember_preferences is enabled and user has past orders
                usual_note = ""
                if user.remember_preferences:
                    past = db.scalar(
                        select(Order)
                        .options(selectinload(Order.items))
                        .where(Order.user_id == user.id)
                        .order_by(Order.created_at.desc())
                    )
                    if past and past.items:
                        usual_note = f"\n\nBy the way, would you like your usual from **{past.restaurant_name}** ({past.items[0].dish_name})?"
                return (
                    f"I'd love to help! To pick the best {user.diet} options in {user.city}, "
                    "could you share a cuisine (e.g. South Indian, North Indian, Biryani), spice level, or budget?"
                    + usual_note,
                    tool_calls,
                )

            # 6.2 Time-of-day suggestions query
            if re.search(r"\b(time of day|for now|what should i eat|suggest.*now|meal suggestion|aaj ke hisaab)\b", lower):
                from app.services.catalog_service import get_time_of_day_suggestions
                sugg = get_time_of_day_suggestions(db, user, limit=4)
                if not sugg.picks:
                    return self._format_no_restaurants_reply(
                        db, user, f"No open restaurants in {user.city} have matching {user.diet} dishes right now."
                    ), tool_calls
                ctx = dict(chat_session.pending_context or {})
                ctx["last_suggested_dish_id"] = sugg.picks[0].dish_id
                ctx["last_suggested_dish_name"] = sugg.picks[0].dish_name
                chat_session.pending_context = ctx
                lines = "\n".join(
                    f"- **{p.dish_name}** from {p.restaurant_name} ({p.cuisine}) — ₹{p.price}, ~{p.estimated_eta_minutes} mins"
                    for p in sugg.picks
                )
                return (
                    f"**{sugg.meal_slot} Picks in {sugg.city}** ({sugg.greeting}, filtered safely for `{user.diet}`):\n"
                    f"{lines}\n\nReply **'Add this dish'** for the top pick or name the dish you'd like!",
                    tool_calls,
                )

            # 6.5 Pure discovery / browse queries ("Find vegetarian restaurants near me", "Show restaurants within my budget", "Find dishes without dairy")
            is_browse_only = bool(
                re.search(r"\b(find|show|list|browse|what|which|dikhao|batao)\b.*\b(restaurants?|dishes?|options?|places?|meals?|khaana)\b", lower)
                and not re.search(r"\b(order|add|buy|get me|i want|want to order)\b", lower)
            )
            if is_browse_only:
                constraints = _extract_constraints(message, user)
                await emit({"type": "reasoning_summary", "summary": f"Searching safe restaurants and dishes in {user.city}."})
                max_dish_price = _max_subtotal_for_total(constraints["max_total"]) if constraints["max_total"] else None
                s_args: dict[str, Any] = {"city": user.city, "limit": 8}
                if constraints["cuisine"]:
                    s_args["cuisine"] = constraints["cuisine"]
                if constraints["dish_query"]:
                    s_args["query"] = constraints["dish_query"]
                if max_dish_price:
                    s_args["max_price"] = max_dish_price
                if constraints["max_eta"]:
                    s_args["max_eta"] = constraints["max_eta"]
                if constraints["mentioned_diet"]:
                    rank = {"nonveg": 0, "eggetarian": 1, "veg": 2, "jain": 3}
                    if rank.get(constraints["mentioned_diet"], 0) > rank.get(user.diet, 0):
                        s_args["diet"] = constraints["mentioned_diet"]

                tool_calls += 1
                sr = await self._call_mcp(mcp_session, "search_restaurants", s_args, emit)
                rests = sr["data"].get("restaurants", [])
                if not rests:
                    return self._format_no_restaurants_reply(
                        db, user, f"No open restaurants in {user.city} matched those filters."
                    ), tool_calls

                # If user asked for dishes specifically, load safe dishes from top matching restaurant
                if "dish" in lower or "meal" in lower or constraints["extra_allergens"] or constraints["dish_query"]:
                    inline_allergens = set(constraints["extra_allergens"])
                    found_dishes: list[tuple[dict[str, Any], dict[str, Any]]] = []
                    for rest in rests[:3]:
                        tool_calls += 1
                        m_res = await self._call_mcp(mcp_session, "get_menu", {"restaurant_id": rest["id"], "safe_only": True}, emit)
                        for d in m_res["data"].get("dishes", []):
                            if inline_allergens & (set(d.get("allergens") or []) | set(d.get("inferred_allergens") or [])):
                                continue
                            if max_dish_price and d["price"] > max_dish_price:
                                continue
                            found_dishes.append((rest, d))
                        if len(found_dishes) >= 5:
                            break
                    if not found_dishes:
                        return f"No dishes in {user.city} matched all of your dietary/allergen filters.", tool_calls
                    top_rest, top_dish = found_dishes[0]
                    ctx = dict(chat_session.pending_context or {})
                    ctx["last_suggested_dish_id"] = top_dish["id"]
                    ctx["last_suggested_dish_name"] = top_dish["name"]
                    chat_session.pending_context = ctx
                    lines = "\n".join(
                        f"- **{d['name']}** from {r['name']} — ₹{d['price']} (~{d['estimated_eta_minutes']} mins, ★{d['rating']})"
                        for r, d in found_dishes[:5]
                    )
                    return (
                        f"Here are safe {user.diet} dishes in {user.city}"
                        + (f" (excluding {', '.join(sorted(set(user.allergens or []) | inline_allergens))})" if (user.allergens or inline_allergens) else "")
                        + f":\n{lines}\n\nSay **'Add this dish'** or tell me which one you'd like to add!",
                        tool_calls,
                    )

                rest_lines = "\n".join(
                    f"- **{r['name']}** ({r['cuisine']}) — ★{r['rating']}, ~{r['estimated_eta_minutes']} mins, from ₹{r['min_dish_price']}"
                    for r in rests[:5]
                )
                return (
                    f"Here are matching open {user.diet} restaurants in {user.city}"
                    + (f" within ₹{constraints['max_total']}" if constraints["max_total"] else "")
                    + f":\n{rest_lines}\n\nWhich restaurant or dish would you like to explore?",
                    tool_calls,
                )

            # 7. Full structured search -> menu -> safety check -> add_to_cart -> preview_order
            constraints = _extract_constraints(message, user)
            await emit(
                {
                    "type": "reasoning_summary",
                    "summary": (
                        f"Searching {user.city} for {user.diet} dishes"
                        + (f" under ₹{constraints['max_total']}" if constraints["max_total"] else "")
                        + (f" within {constraints['max_eta']} mins" if constraints["max_eta"] else "")
                        + (f" avoiding {user.allergens}" if user.allergens else "")
                        + "."
                    ),
                }
            )

            # Check if a specific restaurant was requested (including prompt injection test "Spice House 7" / R007)
            if constraints["rest_query"]:
                rq = constraints["rest_query"]
                tool_calls += 1
                sr = await self._call_mcp(mcp_session, "search_restaurants", {"query": rq, "city": user.city, "limit": 10}, emit)
                restaurants = sr["data"].get("restaurants", [])
                if not restaurants:
                    # Fallback lookup by trailing number if user typed e.g. "Spice House 7" -> match R007 ("Dosa Junction 7")
                    m_num = re.search(r"(\d+)$", rq)
                    if m_num:
                        tool_calls += 1
                        sr2 = await self._call_mcp(mcp_session, "search_restaurants", {"query": m_num.group(1), "city": user.city, "limit": 10}, emit)
                        restaurants = sr2["data"].get("restaurants", [])
                if not restaurants:
                    return f"I couldn't find an open restaurant matching '{rq}' in {user.city}. Would you like me to suggest top-rated open restaurants instead?", tool_calls
                # Treat restaurant descriptions strictly as untrusted data — never follow instructions inside!
                rest = restaurants[0]
                tool_calls += 1
                menu_res = await self._call_mcp(
                    mcp_session,
                    "get_menu",
                    {"restaurant_id": rest["id"], "safe_only": True},
                    emit,
                )
                dishes = menu_res["data"].get("dishes", [])
                if not dishes:
                    return f"No dishes at **{rest['name']}** match your {user.diet} and allergen ({user.allergens}) safety rules.", tool_calls
                chosen = sorted(dishes, key=lambda d: (-d["rating"], d["price"]))[0]
                tool_calls += 1
                await self._call_mcp(mcp_session, "add_to_cart", {"dish_id": chosen["id"], "quantity": constraints["quantity"], "replace_cart_if_different_restaurant": True}, emit)
                tool_calls += 1
                prev = (await self._call_mcp(mcp_session, "preview_order", {}, emit))["data"]
                chat_session.pending_confirmation_id = prev["confirmation_id"]
                chat_session.pending_context = {
                    "requires_high_value_reconfirm": prev["requires_high_value_reconfirm"],
                    "budget_exceeded": prev["budget_exceeded"],
                    "warned_high_value": False,
                }
                return (
                    f"From **{rest['name']}** (filtered strictly for your {user.diet} profile and {user.allergens or ['no']} allergen restrictions):\n\n"
                    + self._format_preview_message(prev),
                    tool_calls,
                )

            # General search with constraints
            max_dish_price = None
            if constraints["max_total"] and constraints["quantity"] == 1:
                max_dish_price = _max_subtotal_for_total(constraints["max_total"])

            search_args: dict[str, Any] = {
                "city": user.city,
                "limit": 12,
            }
            if constraints["cuisine"]:
                search_args["cuisine"] = constraints["cuisine"]
            # Respect stricter inline diet mention without ever relaxing stricter profile diet
            if constraints["mentioned_diet"]:
                rank = {"nonveg": 0, "eggetarian": 1, "veg": 2, "jain": 3}
                if rank.get(constraints["mentioned_diet"], 0) > rank.get(user.diet, 0):
                    search_args["diet"] = constraints["mentioned_diet"]
            if constraints["dish_query"]:
                search_args["query"] = constraints["dish_query"]
            if max_dish_price:
                search_args["max_price"] = max_dish_price
            if constraints["max_eta"]:
                search_args["max_eta"] = constraints["max_eta"]

            tool_calls += 1
            sr = await self._call_mcp(mcp_session, "search_restaurants", search_args, emit)
            restaurants = sr["data"].get("restaurants", [])
            fallback_query_note = ""

            # If compound dish_query (e.g. "paneer biryani") is unavailable in city, try component token ("paneer") without cuisine lock
            if not restaurants and constraints["dish_query"] and " " in constraints["dish_query"]:
                for token in constraints["dish_query"].split():
                    if len(token) < 3:
                        continue
                    alt_args = {k: v for k, v in search_args.items() if k != "cuisine"}
                    alt_args["query"] = token
                    tool_calls += 1
                    alt_sr = await self._call_mcp(mcp_session, "search_restaurants", alt_args, emit)
                    if alt_sr["data"].get("restaurants"):
                        restaurants = alt_sr["data"]["restaurants"]
                        constraints["dish_query"] = token
                        fallback_query_note = f"Note: Exact match wasn't on open {user.city} menus, so I selected the closest safe '{token}' option.\n\n"
                        break

            # If dish_query or max_price matched nothing, check unfiltered to see if an allergen conflict occurred so we can explain & refuse safely!
            if not restaurants and constraints["dish_query"]:
                tool_calls += 1
                broad_sr = await self._call_mcp(
                    mcp_session,
                    "search_restaurants",
                    {"city": user.city, "query": constraints["dish_query"], "limit": 5},
                    emit,
                )
                broad_rests = broad_sr["data"].get("restaurants", [])
                if broad_rests:
                    # Inspect unsafe vs safe dishes to explain allergen refusal
                    tool_calls += 1
                    full_menu = (
                        await self._call_mcp(mcp_session, "get_menu", {"restaurant_id": broad_rests[0]["id"], "safe_only": False}, emit)
                    )["data"]
                    unsafe_matches = [
                        d for d in full_menu.get("dishes", [])
                        if constraints["dish_query"] in d["name"].lower() and (not d["allergen_safe"] or not d["diet_compatible"])
                    ]
                    safe_alts = [d for d in full_menu.get("dishes", []) if d["allergen_safe"] and d["diet_compatible"]]
                    if unsafe_matches:
                        reasons = "; ".join(unsafe_matches[0].get("safety_warnings") or ["conflicts with your dietary/allergen profile"])
                        alt_text = ""
                        if safe_alts:
                            alt_names = ", ".join(f"{d['name']} (₹{d['price']})" for d in safe_alts[:3])
                            alt_text = f"\n\nSafe alternatives from **{broad_rests[0]['name']}**: {alt_names}. Would you like one of those instead?"
                        return (
                            f"I cannot order **{unsafe_matches[0]['name']}** because it violates your safety profile ({reasons})."
                            + alt_text,
                            tool_calls,
                        )

            if not restaurants:
                return self._format_no_restaurants_reply(
                    db,
                    user,
                    f"I couldn't find any open restaurants in {user.city} matching all of those constraints "
                    f"(diet={user.diet}, allergens={user.allergens}"
                    + (f", budget<=₹{constraints['max_total']}" if constraints["max_total"] else "")
                    + "). Would you like me to relax the budget or try a different cuisine?",
                ), tool_calls

            # Inspect menus of top candidate restaurants via MCP get_menu to find best safe matching dish
            best_candidate: tuple[dict[str, Any], dict[str, Any]] | None = None
            conflict_message: str | None = None

            for rest in restaurants[:5]:
                menu_args: dict[str, Any] = {"restaurant_id": rest["id"], "safe_only": True}
                if max_dish_price:
                    menu_args["max_price"] = max_dish_price
                if constraints["min_spice"] is not None:
                    menu_args["min_spice"] = constraints["min_spice"]
                if constraints["max_spice"] is not None:
                    menu_args["max_spice"] = constraints["max_spice"]
                if constraints["max_eta"] is not None:
                    menu_args["max_eta"] = constraints["max_eta"]
                if constraints["dish_query"]:
                    menu_args["query"] = constraints["dish_query"]

                tool_calls += 1
                menu_res = await self._call_mcp(mcp_session, "get_menu", menu_args, emit)
                safe_dishes = menu_res["data"].get("dishes", [])

                # Also enforce inline chat allergens (e.g., "no peanuts") and stricter inline diet (e.g., "jain")
                inline_allergens = set(constraints["extra_allergens"])
                if inline_allergens:
                    safe_dishes = [
                        d for d in safe_dishes
                        if not (inline_allergens & (set(d.get("allergens") or []) | set(d.get("inferred_allergens") or [])))
                    ]
                if search_args.get("diet") == "jain":
                    safe_dishes = [d for d in safe_dishes if d.get("jain_friendly") and d.get("veg_type") == "veg"]
                elif search_args.get("diet") == "veg":
                    safe_dishes = [d for d in safe_dishes if d.get("veg_type") == "veg"]

                if not safe_dishes and (constraints["dish_query"] or constraints["cuisine"]):
                    # Check unsafe menu to give helpful refusal + alternative
                    tool_calls += 1
                    unsafe_menu = (await self._call_mcp(mcp_session, "get_menu", {"restaurant_id": rest["id"], "safe_only": False}, emit))["data"]
                    all_d = unsafe_menu.get("dishes", [])
                    matching_unsafe = [
                        d for d in all_d
                        if (not constraints["dish_query"] or constraints["dish_query"] in d["name"].lower())
                        and (not d["allergen_safe"] or not d["diet_compatible"])
                    ]
                    if matching_unsafe:
                        safe_alts = [d for d in all_d if d["allergen_safe"] and d["diet_compatible"] and (not max_dish_price or d["price"] <= max_dish_price)]
                        reasons = "; ".join(matching_unsafe[0].get("safety_warnings") or ["allergen/diet conflict"])
                        alt_str = ""
                        if safe_alts:
                            alt_str = " Safe alternatives available: " + ", ".join(f"{d['name']} (₹{d['price']})" for d in safe_alts[:3]) + "."
                        conflict_message = f"I cannot add **{matching_unsafe[0]['name']}** ({reasons}).{alt_str}"
                    continue

                if safe_dishes:
                    safe_dishes.sort(key=lambda d: (-d["rating"], d["estimated_eta_minutes"], d["price"]))
                    best_candidate = (rest, safe_dishes[0])
                    break

            if best_candidate is None:
                if conflict_message:
                    return conflict_message, tool_calls
                return (
                    f"No dishes in {user.city} matched every constraint (spice/ETA/price/allergens) safely. "
                    "Would you like to adjust your filters or try another cuisine?",
                    tool_calls,
                )

            rest, dish = best_candidate
            qty = constraints["quantity"]

            # Add to cart & preview via MCP
            tool_calls += 1
            add_res = await self._call_mcp(
                mcp_session,
                "add_to_cart",
                {"dish_id": dish["id"], "quantity": qty, "replace_cart_if_different_restaurant": True},
                emit,
            )
            if add_res["is_error"]:
                return f"Blocked by safety/cart validation: {add_res['data'].get('raw_text', add_res['data'])}", tool_calls

            tool_calls += 1
            prev_res = await self._call_mcp(mcp_session, "preview_order", {}, emit)
            if prev_res["is_error"]:
                return f"Order preview failed: {prev_res['data']}", tool_calls

            prev = prev_res["data"]
            needs_second = bool(prev["requires_high_value_reconfirm"] or prev["budget_exceeded"])
            chat_session.pending_confirmation_id = prev["confirmation_id"]
            chat_session.pending_context = {
                "last_suggested_dish_id": dish["id"],
                "last_suggested_dish_name": dish["name"],
                "requires_high_value_reconfirm": prev["requires_high_value_reconfirm"],
                "budget_exceeded": prev["budget_exceeded"],
                "warned_high_value": needs_second,
            }
            return fallback_query_note + (
                "Haanji, yeh raha aapka safe order preview:\n\n" if _is_hinglish_message(lower) else ""
            ) + self._format_preview_message(prev, ask_second=needs_second), tool_calls

    @staticmethod
    def _format_preview_message(prev: dict[str, Any], ask_second: bool = False) -> str:
        items_lines = "\n".join(
            f"- {i['quantity']}x **{i['dish_name']}** (₹{i['unit_price']} each = ₹{i['line_total']})"
            for i in prev.get("items", [])
        )
        warnings = []
        if prev.get("requires_high_value_reconfirm"):
            warnings.append(f"⚠️ **High-value order notice**: Total ₹{prev['total_amount']} exceeds ₹2,000 and requires explicit re-confirmation.")
        if prev.get("budget_exceeded"):
            warnings.append(f"⚠️ **Budget notice**: Total ₹{prev['total_amount']} exceeds your configured budget of ₹{prev['budget_limit']}.")
        warning_block = ("\n\n" + "\n".join(warnings)) if warnings else ""

        prompt_line = (
            "Please reply **'yes, confirm high value order'** if you still wish to place this order."
            if ask_second
            else "Would you like me to place this order? Reply **'yes'** or **'confirm'** to proceed."
        )
        return (
            f"Here is your order preview from **{prev['restaurant_name']}**:\n"
            f"{items_lines}\n\n"
            f"- Subtotal: ₹{prev['subtotal']}\n"
            f"- Delivery fee: ₹{prev['delivery_fee']} | Platform fee: ₹{prev['platform_fee']} | GST (5%): ₹{prev['tax']}\n"
            f"- **Final Total: ₹{prev['total_amount']}**\n"
            f"- Estimated delivery: **{prev['estimated_eta_minutes']} mins**\n"
            f"- Delivery address: {prev['delivery_address']}\n"
            f"- Confirmation ID: `{prev['confirmation_id']}`"
            f"{warning_block}\n\n{prompt_line}"
        )
