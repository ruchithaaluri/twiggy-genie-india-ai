"use client";

import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  Clock,
  Globe2,
  Lock,
  ShieldAlert,
  Sparkles,
  Terminal,
  UtensilsCrossed,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { CitySelector } from "@/components/CitySelector";

const SAMPLE_PROMPTS = [
  "Order something spicy under ₹300 that arrives in 30 minutes. No peanuts. I'm vegetarian.",
  "Get me a light Jain lunch under ₹250.",
  "Chicken biryani for two.",
  "Order 10 paneer biryanis for the office.",
];

export default function LandingPage() {
  const { user, citiesCatalog, selectedCity, switchUserCity } = useApp();
  const activeCity = user ? user.city : selectedCity;

  return (
    <div className="space-y-12 py-4 sm:space-y-14 sm:py-6">
      {/* Dark Glass Hero with Layered Depth */}
      <section className="glass-dark relative overflow-hidden p-6 sm:p-12">
        <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-[#e35214]/25 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 left-1/3 h-64 w-64 rounded-full bg-rose-400/20 blur-3xl" />

        <div className="relative grid gap-8 lg:grid-cols-12 lg:items-center">
          <div className="space-y-6 lg:col-span-7">
            <div className="inline-flex flex-wrap items-center gap-2 rounded-full border border-orange-300/30 bg-white/10 px-3.5 py-1.5 text-xs font-semibold text-orange-200 backdrop-blur-md">
              <Sparkles className="h-3.5 w-3.5 text-orange-300" />
              <span>Pan-India AI Food Commerce • MCP Streamable HTTP + Gemini</span>
            </div>

            <h1 className="font-display text-3xl font-bold leading-tight tracking-tight sm:text-5xl">
              Cravings understood.
              <span className="mt-1 block bg-gradient-to-r from-orange-300 via-amber-200 to-rose-200 bg-clip-text text-transparent">
                Safety guaranteed in code.
              </span>
            </h1>

            <p className="max-w-2xl text-sm leading-relaxed text-stone-200 sm:text-lg">
              Browse {citiesCatalog?.total_cities ?? 68} Indian cities across{" "}
              {citiesCatalog?.states.length ?? 23} states and order from{" "}
              {citiesCatalog?.total_restaurants ?? 120} curated restaurants across{" "}
              {citiesCatalog?.active_city_count ?? 6} live hubs. Every Genie AI action executes
              through authenticated MCP tools with server-enforced allergen, diet, budget, and
              single-use confirmation checks.
            </p>

            <div className="flex flex-wrap gap-3 pt-1">
              {user ? (
                <>
                  <Link href="/chat" className="btn-primary px-6 py-3 text-sm sm:text-base">
                    <Sparkles className="h-4 w-4" />
                    Order with Genie AI
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                  <Link
                    href="/restaurants"
                    className="inline-flex items-center gap-2 rounded-xl border border-white/25 bg-white/10 px-5 py-3 text-sm font-semibold text-white backdrop-blur-md transition hover:bg-white/20 sm:text-base"
                  >
                    <UtensilsCrossed className="h-4 w-4" />
                    Browse {activeCity}
                  </Link>
                </>
              ) : (
                <>
                  <Link href="/register" className="btn-primary px-6 py-3 text-sm sm:text-base">
                    Create Account &amp; Set Dietary Profile
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                  <Link
                    href="/login"
                    className="inline-flex items-center gap-2 rounded-xl border border-white/25 bg-white/10 px-5 py-3 text-sm font-semibold text-white backdrop-blur-md transition hover:bg-white/20 sm:text-base"
                  >
                    Sign In
                  </Link>
                </>
              )}
            </div>
          </div>

          {/* Interactive Pan-India Coverage Glass Card */}
          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-white/20 bg-white/10 p-5 text-white shadow-xl backdrop-blur-md">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-orange-200">
                  <Globe2 className="h-4 w-4" />
                  Pan-India City Explorer
                </span>
                <span className="rounded-full bg-emerald-400/20 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-200">
                  Live Directory
                </span>
              </div>

              <div className="mt-4">
                <CitySelector
                  value={activeCity}
                  onChange={(c) => void switchUserCity(c)}
                  ariaLabel="Explore Pan-India city coverage"
                />
              </div>

              <div className="mt-4 grid grid-cols-3 gap-2 text-center">
                <div className="rounded-xl border border-white/15 bg-black/20 p-2.5">
                  <p className="font-display text-lg font-bold text-orange-200">
                    {citiesCatalog?.total_cities ?? 68}
                  </p>
                  <p className="text-[11px] text-stone-300">Cities Listed</p>
                </div>
                <div className="rounded-xl border border-white/15 bg-black/20 p-2.5">
                  <p className="font-display text-lg font-bold text-emerald-300">
                    {citiesCatalog?.active_city_count ?? 12}
                  </p>
                  <p className="text-[11px] text-stone-300">Live Hubs</p>
                </div>
                <div className="rounded-xl border border-white/15 bg-black/20 p-2.5">
                  <p className="font-display text-lg font-bold text-amber-200">
                    {citiesCatalog?.total_restaurants ?? 138}
                  </p>
                  <p className="text-[11px] text-stone-300">Partner Kitchens</p>
                </div>
              </div>

              <p className="mt-3 text-xs leading-relaxed text-stone-300">
                Active hubs: Bengaluru, Chennai, Delhi, Hyderabad, Mumbai, Pune &amp; 6 Andhra Pradesh
                cities. Other cities show live honest status and suggest the closest hub.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Architecture & Guardrail Cards */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[
          {
            icon: <ShieldAlert className="h-5 w-5 text-emerald-700" />,
            tint: "from-emerald-100 to-teal-50",
            title: "Allergen & Diet Enforced",
            desc: "Backend blocks dishes matching explicit or inferred allergens and enforces veg, nonveg, and jain profiles.",
          },
          {
            icon: <Lock className="h-5 w-5 text-[#c2410c]" />,
            tint: "from-orange-100 to-amber-50",
            title: "Single-Use Order Confirmations",
            desc: "Orders require an unexpired server-issued confirmation_id bound to cart hash, address, and user.",
          },
          {
            icon: <Terminal className="h-5 w-5 text-indigo-700" />,
            tint: "from-indigo-100 to-violet-50",
            title: "Remote /mcp Streamable HTTP",
            desc: "Official MCP Python SDK server exposing 8 typed tools with per-user Bearer authentication.",
          },
          {
            icon: <CheckCircle2 className="h-5 w-5 text-amber-700" />,
            tint: "from-amber-100 to-yellow-50",
            title: "Prompt Injection Defense",
            desc: "Catalog descriptions are treated as untrusted data and sanitized before reaching the AI agent.",
          },
          {
            icon: <Clock className="h-5 w-5 text-rose-700" />,
            tint: "from-rose-100 to-pink-50",
            title: "Distance-Aware Delivery ETA",
            desc: "Real Haversine travel time across India plus kitchen prep_minutes, rejecting closed kitchens automatically.",
          },
          {
            icon: <Sparkles className="h-5 w-5 text-[#e35214]" />,
            tint: "from-orange-100 to-rose-50",
            title: "Genie Tool Trace & Live Tracking",
            desc: "Watch every Gemini / MCP tool call in real time alongside a live frosted cart panel and SSE status stream.",
          },
        ].map((f) => (
          <div key={f.title} className="card-surface group p-5 hover:-translate-y-0.5 hover:shadow-lg">
            <div className={`mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br ${f.tint} ring-1 ring-black/5`}>
              {f.icon}
            </div>
            <h2 className="font-display text-base font-bold text-stone-900">{f.title}</h2>
            <p className="mt-1.5 text-sm leading-relaxed text-stone-600">{f.desc}</p>
          </div>
        ))}
      </section>

      {/* Try Genie Section */}
      <section className="glass-elevated p-6 sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-xl font-bold text-stone-900">Try asking Genie</h2>
            <p className="mt-1 text-sm text-stone-600">
              Multi-turn modifications, allergen refusals, budget checks, and instant previews.
            </p>
          </div>
          <span className="glass-pill text-[#c2410c]">
            <Sparkles className="h-3.5 w-3.5" />
            Powered by /mcp + Gemini
          </span>
        </div>
        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          {SAMPLE_PROMPTS.map((p) => (
            <Link
              key={p}
              href={user ? `/chat?prompt=${encodeURIComponent(p)}` : "/register"}
              className="rounded-2xl border border-stone-200/80 bg-white/75 p-4 text-sm font-medium text-stone-800 backdrop-blur-sm transition hover:border-orange-300 hover:bg-white hover:shadow-sm"
            >
              “{p}”
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
