"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Cpu,
  Mic,
  MicOff,
  Send,
  ShieldCheck,
  Sparkles,
  User as UserIcon,
  Users,
  Volume2,
  VolumeX,
  Wrench,
} from "lucide-react";
import { API_BASE, api, getStoredToken } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { LiveCartPanel } from "@/components/LiveCartPanel";
import type { Cart, ChatMessage, ChatSession, Order, TimeOfDaySuggestions, TraceEvent } from "@/types";

function FormattedMessage({ text }: { text: string }) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return (
    <>
      {parts.map((part, idx) => {
        if (part.startsWith("**") && part.endsWith("**")) {
          return (
            <strong key={idx} className="font-semibold text-stone-950">
              {part.slice(2, -2)}
            </strong>
          );
        }
        if (part.startsWith("`") && part.endsWith("`")) {
          return (
            <code
              key={idx}
              className="rounded-md bg-orange-100/80 px-1.5 py-0.5 font-mono text-xs text-[#9a3412]"
            >
              {part.slice(1, -1)}
            </code>
          );
        }
        return <span key={idx}>{part}</span>;
      })}
    </>
  );
}

function TracePanel({ trace, live }: { trace: TraceEvent[]; live?: boolean }) {
  const [open, setOpen] = useState(Boolean(live));
  if (!trace || trace.length === 0) return null;

  return (
    <div className="mb-2.5 overflow-hidden rounded-2xl border border-orange-200/70 bg-white/75 text-xs backdrop-blur-md">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between px-3 py-2 font-semibold text-stone-700 transition hover:bg-orange-50/50"
      >
        <span className="inline-flex items-center gap-1.5">
          <Cpu className="h-3.5 w-3.5 text-[#e35214]" />
          MCP Tool Activity ({trace.filter((t) => t.type === "tool_call").length} calls)
        </span>
        {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
      </button>

      {open && (
        <div className="space-y-1.5 border-t border-orange-100/80 px-3 py-2">
          {trace.map((ev, idx) => {
            if (ev.type === "reasoning_summary") {
              return (
                <div key={idx} className="flex items-start gap-2 text-stone-600">
                  <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#e35214]" />
                  <span>{ev.summary}</span>
                </div>
              );
            }
            if (ev.type === "tool_call") {
              return (
                <div
                  key={idx}
                  className="flex items-start gap-2 overflow-x-auto rounded-xl border border-indigo-100 bg-indigo-50/50 px-2.5 py-1.5 font-mono text-[11px] text-indigo-950"
                >
                  <Wrench className="mt-0.5 h-3 w-3 shrink-0 text-indigo-600" />
                  <span>
                    <strong className="font-bold">{ev.tool}</strong>({JSON.stringify(ev.args || {})})
                  </span>
                </div>
              );
            }
            if (ev.type === "tool_result") {
              return (
                <div
                  key={idx}
                  className={`flex items-start gap-2 rounded-xl px-2.5 py-1 text-[11px] ${
                    ev.status === "error"
                      ? "bg-red-50/90 text-red-800"
                      : "bg-emerald-50/90 text-emerald-800"
                  }`}
                >
                  <CheckCircle2 className="mt-0.5 h-3 w-3 shrink-0" />
                  <span>{ev.summary}</span>
                </div>
              );
            }
            if (ev.type === "cart_update") {
              return (
                <div key={idx} className="text-[11px] font-semibold text-[#c2410c]">
                  • Live cart synchronized
                </div>
              );
            }
            return null;
          })}
        </div>
      )}
    </div>
  );
}

function ChatPageInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user, loading, cart, setCartDirect, refreshCart } = useApp();

  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [pendingConfirmationId, setPendingConfirmationId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [liveTrace, setLiveTrace] = useState<TraceEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<TimeOfDaySuggestions | null>(null);
  const [listening, setListening] = useState(false);
  const [voiceReplyEnabled, setVoiceReplyEnabled] = useState(false);
  const [trackedOrderId, setTrackedOrderId] = useState<string | null>(null);

  const bottomRef = useRef<HTMLDivElement | null>(null);
  const initialPromptHandled = useRef(false);
  const seenOrderStatusesRef = useRef<Set<string>>(new Set());
  const voiceReplyRef = useRef(false);
  voiceReplyRef.current = voiceReplyEnabled;

  useEffect(() => {
    if (!loading && !user) router.push("/login");
  }, [user, loading, router]);

  const loadSessions = useCallback(async () => {
    if (!user) return;
    try {
      const list = await api.listChatSessions();
      setSessions(list);
      if (list.length > 0 && !activeSessionId) {
        setActiveSessionId(list[0].id);
        setMessages(list[0].messages);
        setPendingConfirmationId(list[0].pending_confirmation_id);
      }
    } catch {
      // ignore initial load error
    }
  }, [user, activeSessionId]);

  useEffect(() => {
    if (user) {
      void loadSessions();
      api
        .getSuggestions(user.city, 3)
        .then(setSuggestions)
        .catch(() => setSuggestions(null));
    }
  }, [user, loadSessions]);

  // G3: Live order tracking pushed directly into the chat thread via SSE
  useEffect(() => {
    const orderMatches = [...messages]
      .reverse()
      .map((m) => (m.role === "assistant" ? m.content.match(/ORD-[A-Z0-9]+/)?.[0] : null))
      .find(Boolean);
    if (orderMatches && orderMatches !== trackedOrderId) {
      setTrackedOrderId(orderMatches);
    }
  }, [messages, trackedOrderId]);

  useEffect(() => {
    if (!trackedOrderId) return;
    const token = getStoredToken();
    if (!token || typeof EventSource === "undefined") return;

    const es = new EventSource(
      `${API_BASE}/api/orders/${trackedOrderId}/stream?token=${encodeURIComponent(token)}`
    );
    const onOrderStatus = (ev: MessageEvent) => {
      try {
        const o = JSON.parse(ev.data) as Order;
        const statusKey = `${o.id}:${o.status}`;
        if (seenOrderStatusesRef.current.has(statusKey)) return;
        seenOrderStatusesRef.current.add(statusKey);

        const latestNote = o.events[o.events.length - 1]?.note || `Status changed to ${o.status}`;
        setMessages((prev) => [
          ...prev,
          {
            id: `sse-${statusKey}-${Date.now()}`,
            role: "system",
            content: `Live Order Update (${o.id} • ${o.restaurant_name}): **${o.status}** — ${latestNote} (ETA ${o.estimated_eta_minutes} mins)`,
            trace: [],
            created_at: new Date().toISOString(),
          },
        ]);
        if (o.status === "DELIVERED" || o.status === "CANCELLED") {
          es.close();
        }
      } catch {
        // ignore malformed SSE event
      }
    };
    es.addEventListener("order_status", onOrderStatus);
    es.onerror = () => es.close();
    return () => {
      es.removeEventListener("order_status", onOrderStatus);
      es.close();
    };
  }, [trackedOrderId]);

  const speakText = (text: string) => {
    if (!voiceReplyRef.current || typeof window === "undefined" || !("speechSynthesis" in window)) return;
    try {
      window.speechSynthesis.cancel();
      const plain = text.replace(/[*`#]/g, "").slice(0, 320);
      const utter = new SpeechSynthesisUtterance(plain);
      utter.lang = "en-IN";
      window.speechSynthesis.speak(utter);
    } catch {
      // Speech synthesis optional
    }
  };

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, liveTrace]);

  const sendMessage = useCallback(
    async (textToSend: string) => {
      const trimmed = textToSend.trim();
      if (!trimmed || streaming) return;
      const token = getStoredToken();
      if (!token) return;

      setError(null);
      setStreaming(true);
      setLiveTrace([]);

      const tempUserMsg: ChatMessage = {
        id: `tmp-u-${Date.now()}`,
        role: "user",
        content: trimmed,
        trace: [],
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, tempUserMsg]);
      setInput("");

      const collectedTrace: TraceEvent[] = [];

      try {
        const res = await fetch(`${API_BASE}/api/chat/stream`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({
            message: trimmed,
            session_id: activeSessionId,
          }),
        });

        if (!res.ok || !res.body) {
          throw new Error(`Chat request failed (${res.status})`);
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          const blocks = buffer.split("\n\n");
          buffer = blocks.pop() || "";

          for (const block of blocks) {
            const lines = block.split("\n");
            let evType = "message";
            let dataStr = "";
            for (const line of lines) {
              if (line.startsWith("event: ")) evType = line.slice(7).trim();
              if (line.startsWith("data: ")) dataStr += line.slice(6);
            }
            if (!dataStr) continue;
            const payload = JSON.parse(dataStr);

            if (evType === "cart_update" && payload.cart) {
              setCartDirect(payload.cart as Cart);
              collectedTrace.push(payload);
              setLiveTrace([...collectedTrace]);
            } else if (evType === "message") {
              setActiveSessionId(payload.session_id || activeSessionId);
              setPendingConfirmationId(payload.pending_confirmation_id || null);
              const assistantMsg: ChatMessage = {
                id: `tmp-a-${Date.now()}`,
                role: "assistant",
                content: payload.content,
                trace: [...collectedTrace],
                created_at: new Date().toISOString(),
              };
              setMessages((prev) => [...prev, assistantMsg]);
              setLiveTrace([]);
              speakText(payload.content);
              await refreshCart();
            } else if (evType === "error") {
              setError(payload.message || "Agent error occurred");
            } else {
              collectedTrace.push(payload);
              setLiveTrace([...collectedTrace]);
            }
          }
        }
        const updatedSessions = await api.listChatSessions();
        setSessions(updatedSessions);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Streaming chat failed");
      } finally {
        setStreaming(false);
      }
    },
    [streaming, activeSessionId, setCartDirect, refreshCart]
  );

  useEffect(() => {
    const promptParam = searchParams.get("prompt");
    if (user && promptParam && !initialPromptHandled.current) {
      initialPromptHandled.current = true;
      setActiveSessionId(null);
      setMessages([]);
      void sendMessage(promptParam);
    }
  }, [user, searchParams, sendMessage]);

  const startNewChat = () => {
    setActiveSessionId(null);
    setMessages([]);
    setPendingConfirmationId(null);
    setLiveTrace([]);
    setError(null);
  };

  const selectSession = (s: ChatSession) => {
    setActiveSessionId(s.id);
    setMessages(s.messages);
    setPendingConfirmationId(s.pending_confirmation_id);
    setLiveTrace([]);
    setTrackedOrderId(null);
    setError(null);
  };

  const handleVoiceInput = () => {
    if (typeof window === "undefined") return;
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown })
        .SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;

    if (!SpeechRec) {
      setError("Voice speech-in is not supported in this browser; please type or use Chrome desktop.");
      return;
    }

    type RecInstance = {
      lang: string;
      interimResults: boolean;
      maxAlternatives: number;
      onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
      onerror: ((e: { error?: string }) => void) | null;
      onend: (() => void) | null;
      start: () => void;
    };
    const recognition = new SpeechRec() as RecInstance;
    recognition.lang = "en-IN";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    setListening(true);
    setError(null);

    recognition.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript?.trim();
      if (transcript) {
        setInput(transcript);
        void sendMessage(transcript);
      }
    };
    recognition.onerror = (ev) => {
      setError(`Voice input error (${ev.error || "mic blocked"}). Type your message instead.`);
      setListening(false);
    };
    recognition.onend = () => setListening(false);
    recognition.start();
  };

  const handleStartGroupFromChat = async () => {
    try {
      const grp = await api.createGroupOrder(cart?.restaurant_id || undefined);
      router.push(grp.share_path);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start group order link");
    }
  };

  if (loading || !user) return <div className="py-12 text-center text-stone-500">Loading Genie...</div>;

  return (
    <div className="grid gap-5 lg:grid-cols-12">
      {/* Sessions Sidebar */}
      <aside className="hidden space-y-3 lg:col-span-2 lg:block">
        <button type="button" onClick={startNewChat} className="btn-primary w-full text-xs">
          + New Order Chat
        </button>
        <div className="card-surface max-h-[600px] overflow-y-auto p-2.5">
          <p className="px-2 py-1 text-[11px] font-bold uppercase tracking-wider text-stone-500">
            Conversations
          </p>
          {sessions.length === 0 ? (
            <p className="px-2 py-3 text-xs text-stone-400">No history yet</p>
          ) : (
            <div className="space-y-1">
              {sessions.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => selectSession(s)}
                  className={`w-full truncate rounded-xl px-2.5 py-2 text-left text-xs font-medium transition ${
                    activeSessionId === s.id
                      ? "bg-orange-100/90 font-semibold text-[#9a3412]"
                      : "text-stone-700 hover:bg-white/80"
                  }`}
                >
                  {s.title}
                </button>
              ))}
            </div>
          )}
        </div>
      </aside>

      {/* Main Genie AI Frosted Workspace */}
      <section className="glass-elevated flex h-[78vh] flex-col overflow-hidden rounded-3xl lg:col-span-6">
        {/* Distinctive Genie Identity Header */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/20 bg-gradient-to-r from-[#211613]/95 via-[#321e19]/95 to-[#702914]/90 px-4 py-3.5 text-white">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-orange-400 to-rose-500 text-white shadow-lg shadow-orange-500/30 ring-1 ring-white/30">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-display text-base font-bold text-white">Genie AI Assistant</h1>
                <span className="rounded-full bg-emerald-400/20 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-emerald-200">
                  MCP Live
                </span>
              </div>
              <p className="flex items-center gap-1.5 text-[11px] text-orange-100/85">
                <ShieldCheck className="h-3 w-3 text-emerald-300" />
                <span>
                  {user.city} • {user.diet.toUpperCase()}
                  {user.allergens.length > 0 ? ` • No ${user.allergens.join(", ")}` : ""}
                  {user.default_budget ? ` • ≤ ₹${user.default_budget}` : ""}
                </span>
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setVoiceReplyEnabled((v) => !v)}
              title="Toggle voice speech-out replies"
              aria-label="Toggle spoken replies"
              className={`rounded-xl border px-2.5 py-1.5 text-xs font-semibold backdrop-blur-sm transition ${
                voiceReplyEnabled
                  ? "border-emerald-300/60 bg-emerald-400/20 text-emerald-100"
                  : "border-white/25 bg-white/10 text-white hover:bg-white/20"
              }`}
            >
              {voiceReplyEnabled ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
            </button>
            <button
              type="button"
              onClick={() => void handleStartGroupFromChat()}
              className="inline-flex items-center gap-1 rounded-xl border border-white/25 bg-white/10 px-2.5 py-1.5 text-xs font-semibold text-white backdrop-blur-sm hover:bg-white/20"
            >
              <Users className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Group Link</span>
            </button>
            <button
              type="button"
              onClick={startNewChat}
              className="rounded-xl border border-white/25 bg-white/10 px-3 py-1.5 text-xs font-semibold text-white backdrop-blur-sm hover:bg-white/20 lg:hidden"
            >
              New Chat
            </button>
          </div>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto bg-white/35 p-4">
          {messages.length === 0 && !streaming && (
            <div className="rounded-2xl border border-orange-200/70 bg-gradient-to-br from-white/85 to-orange-50/60 p-5 text-sm text-stone-700 backdrop-blur-md">
              <p className="font-display text-lg font-bold text-stone-900">
                Namaste {user.name}! What are you craving in {user.city}?
              </p>
              <p className="mt-1 text-xs text-stone-600">
                Every request routes through verified MCP tools with your safety profile locked on the server.
              </p>
              <div className="mt-3.5 flex flex-wrap gap-2">
                {[
                  "Order something spicy under 300 in 30 mins",
                  "Kuch spicy veg dikhao 300 ke andar",
                  "Get me a light Jain lunch",
                  "Chicken biryani for two",
                ].map((chip) => (
                  <button
                    key={chip}
                    type="button"
                    onClick={() => void sendMessage(chip)}
                    className="rounded-full border border-stone-200/90 bg-white/85 px-3 py-1.5 text-xs font-semibold text-stone-800 shadow-xs transition hover:border-orange-300 hover:bg-orange-50"
                  >
                    {chip}
                  </button>
                ))}
              </div>
              {suggestions && suggestions.picks.length > 0 && (
                <div className="mt-4 rounded-2xl border border-amber-200/70 bg-amber-50/60 p-3">
                  <p className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wide text-amber-900">
                    <Clock className="h-3.5 w-3.5 text-[#e35214]" />
                    {suggestions.meal_slot} Picks in {suggestions.city} • {suggestions.greeting}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {suggestions.picks.map((pick) => (
                      <button
                        key={pick.dish_id}
                        type="button"
                        onClick={() => void sendMessage(pick.prompt_hint)}
                        className="rounded-xl border border-white bg-white/90 px-2.5 py-1 text-left text-[11px] font-semibold text-stone-800 shadow-xs transition hover:border-orange-300"
                      >
                        {pick.dish_name} • ₹{pick.price} (~{pick.estimated_eta_minutes}m)
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {messages.map((m) =>
            m.role === "system" ? (
              <div
                key={m.id}
                className="mx-auto flex max-w-[92%] items-center gap-2 rounded-2xl border border-emerald-200/90 bg-emerald-50/90 px-3.5 py-2 text-xs font-medium text-emerald-950 shadow-xs"
              >
                <Clock className="h-3.5 w-3.5 shrink-0 text-emerald-700" />
                <span>
                  <FormattedMessage text={m.content} />
                </span>
              </div>
            ) : (
              <div
                key={m.id}
                className={`flex gap-3 ${m.role === "user" ? "justify-end" : "justify-start"}`}
              >
                {m.role !== "user" && (
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-orange-100 to-rose-100 text-[#c2410c] ring-1 ring-orange-200">
                    <Bot className="h-4 w-4" />
                  </div>
                )}

                <div className={`max-w-[85%] ${m.role === "user" ? "order-1" : ""}`}>
                  {m.role === "assistant" && <TracePanel trace={m.trace} />}
                  <div
                    className={`whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                      m.role === "user"
                        ? "bg-gradient-to-br from-[#231815] to-[#3a2620] text-white shadow-md"
                        : "border border-white/90 bg-white/85 text-stone-800 shadow-xs backdrop-blur-md"
                    }`}
                  >
                    {m.role === "user" ? m.content : <FormattedMessage text={m.content} />}
                    {m.role === "assistant" && /ORD-[A-Z0-9]+/.test(m.content) && (
                      <div className="mt-3 border-t border-stone-200/60 pt-2.5">
                        <Link
                          href={`/orders/${m.content.match(/ORD-[A-Z0-9]+/)?.[0]}`}
                          className="btn-primary py-1.5 text-xs"
                        >
                          Track Live Order ({m.content.match(/ORD-[A-Z0-9]+/)?.[0]}) →
                        </Link>
                      </div>
                    )}
                  </div>
                </div>

                {m.role === "user" && (
                  <div className="order-2 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-white/80 bg-white/80 text-stone-700 shadow-xs">
                    <UserIcon className="h-4 w-4" />
                  </div>
                )}
              </div>
            )
          )}

          {streaming && (
            <div className="flex gap-3">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-orange-100 to-rose-100 text-[#c2410c]">
                <Bot className="h-4 w-4 animate-pulse" />
              </div>
              <div className="w-full max-w-[85%]">
                <TracePanel trace={liveTrace} live />
                <div className="rounded-2xl border border-white/85 bg-white/80 px-4 py-2.5 text-xs font-medium text-stone-600 backdrop-blur-md">
                  Executing MCP tools &amp; verifying safety guardrails...
                </div>
              </div>
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50/90 p-3 text-xs text-red-700">
              {error}
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Multi-turn & Explicit Confirmation Quick Bar */}
        {pendingConfirmationId && !streaming && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-orange-200/80 bg-gradient-to-r from-orange-50/90 to-rose-50/80 px-4 py-2.5 text-xs backdrop-blur-md">
            <span className="font-semibold text-[#9a3412]">
              Awaiting your explicit approval ({pendingConfirmationId})
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => void sendMessage("make it two")}
                className="btn-secondary py-1 text-xs"
              >
                Make it two
              </button>
              <button
                type="button"
                onClick={() =>
                  void sendMessage(
                    cart?.requires_high_value_reconfirm || cart?.budget_exceeded
                      ? "yes, confirm high value order"
                      : "yes, confirm"
                  )
                }
                className="btn-primary py-1 text-xs"
              >
                Confirm &amp; Place Order
              </button>
            </div>
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void sendMessage(input);
          }}
          className="flex items-center gap-2 border-t border-white/70 bg-white/75 p-3 backdrop-blur-md"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={streaming}
            placeholder="Ask Genie (English or Hinglish: 'Kuch spicy veg dikhao 300 ke andar', 'do kar do', 'haan confirm')..."
            className="input-glass flex-1"
          />
          <button
            type="button"
            disabled={streaming}
            onClick={handleVoiceInput}
            title="Voice Ordering (Speech In)"
            aria-label="Voice input"
            className={`rounded-xl border px-3 py-2.5 transition ${
              listening
                ? "border-red-400 bg-red-50 text-red-600 animate-pulse"
                : "border-stone-200/90 bg-white/80 text-stone-700 hover:bg-orange-50"
            }`}
          >
            {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
          </button>
          <button
            type="submit"
            disabled={streaming || !input.trim()}
            aria-label="Send message to Genie"
            className="btn-primary px-4 py-2.5"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </section>

      {/* Live Cart Panel */}
      <aside className="lg:col-span-4">
        <LiveCartPanel />
      </aside>
    </div>
  );
}

export default function ChatPage() {
  return (
    <Suspense fallback={<div className="py-12 text-center text-stone-500">Loading Genie...</div>}>
      <ChatPageInner />
    </Suspense>
  );
}
