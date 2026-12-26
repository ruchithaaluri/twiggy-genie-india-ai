"use client";

import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown, Globe2, MapPin, Search, Sparkles, X } from "lucide-react";
import { useApp } from "@/context/AppContext";
import type { CityEntry } from "@/types";

interface CitySelectorProps {
  value: string;
  onChange: (city: string) => void;
  allowAllCities?: boolean;
  variant?: "field" | "navbar";
  ariaLabel?: string;
}

export function CitySelector({
  value,
  onChange,
  allowAllCities = false,
  variant = "field",
  ariaLabel = "Select Indian city",
}: CitySelectorProps) {
  const { citiesCatalog } = useApp();
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const activeCities = citiesCatalog?.active_cities || [];
  const allStates = citiesCatalog?.states || [];

  const currentEntry: CityEntry | undefined = useMemo(() => {
    if (!value || value.toLowerCase() === "all") return undefined;
    for (const st of allStates) {
      const hit = st.cities.find((c) => c.city.toLowerCase() === value.toLowerCase());
      if (hit) return hit;
    }
    return undefined;
  }, [value, allStates]);

  const filteredStates = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return allStates;
    return allStates
      .map((st) => {
        const stateMatch = st.state.toLowerCase().includes(q);
        const cities = stateMatch
          ? st.cities
          : st.cities.filter((c) => c.city.toLowerCase().includes(q));
        return { ...st, cities };
      })
      .filter((st) => st.cities.length > 0);
  }, [allStates, search]);

  const handlePick = (city: string) => {
    onChange(city);
    setOpen(false);
    setSearch("");
  };

  const displayLabel =
    value.toLowerCase() === "all"
      ? "All Active Cities"
      : value || "Select city";

  return (
    <>
      <button
        type="button"
        aria-label={ariaLabel}
        onClick={() => setOpen(true)}
        className={
          variant === "navbar"
            ? "inline-flex max-w-[175px] items-center gap-1.5 rounded-full border border-white/80 bg-white/80 px-3 py-1.5 text-xs font-semibold text-stone-800 shadow-xs ring-1 ring-stone-900/[0.05] backdrop-blur-sm transition hover:border-orange-300 hover:bg-white sm:max-w-[230px]"
            : "input-glass flex w-full items-center justify-between gap-2 text-left"
        }
      >
        <span className="flex min-w-0 items-center gap-2">
          <MapPin className="h-3.5 w-3.5 shrink-0 text-[#e35214]" />
          <span className="truncate font-semibold text-stone-900">{displayLabel}</span>
          {currentEntry && variant === "field" && (
            <span
              className={`hidden shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold sm:inline-flex ${
                currentEntry.supported
                  ? "bg-emerald-100/90 text-emerald-800"
                  : "bg-amber-100/90 text-amber-900"
              }`}
            >
              {currentEntry.supported ? `${currentEntry.restaurant_count} open` : "Expansion queued"}
            </span>
          )}
        </span>
        <ChevronDown className="h-3.5 w-3.5 shrink-0 text-stone-500" />
      </button>

      {open &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            className="fixed inset-0 z-[100] flex items-end justify-center bg-stone-950/40 p-0 backdrop-blur-sm sm:items-center sm:p-4"
            onClick={() => setOpen(false)}
            role="dialog"
            aria-modal="true"
            aria-label="Pan-India City Directory"
          >
            <div
              className="glass-elevated flex max-h-[88vh] w-full max-w-2xl flex-col overflow-hidden rounded-b-none rounded-t-3xl sm:rounded-3xl"
              onClick={(e) => e.stopPropagation()}
            >
              {/* Header */}
              <div className="flex items-center justify-between border-b border-stone-200/70 bg-gradient-to-r from-orange-50/80 via-white/70 to-rose-50/70 px-5 py-4">
                <div>
                  <div className="flex items-center gap-2">
                    <Globe2 className="h-4 w-4 text-[#e35214]" />
                    <h2 className="font-display text-lg font-bold text-stone-900">
                      Choose Your City Across India
                    </h2>
                  </div>
                  <p className="mt-0.5 text-xs text-stone-600">
                    {citiesCatalog
                      ? `${citiesCatalog.total_cities} cities across ${citiesCatalog.states.length} states & UTs • ${citiesCatalog.active_city_count} active hubs (${citiesCatalog.total_restaurants} restaurants)`
                      : "Loading live Pan-India city directory..."}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  aria-label="Close city selector"
                  className="rounded-xl border border-stone-200/80 bg-white/80 p-1.5 text-stone-600 transition hover:bg-white hover:text-stone-900"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              {/* Search */}
              <div className="border-b border-stone-200/60 bg-white/50 px-5 py-3">
                <div className="relative">
                  <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-stone-400" />
                  <input
                    type="text"
                    autoFocus
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search city or state (e.g. Vijayawada, Kochi, Maharashtra)..."
                    className="input-glass w-full py-2.5 pl-10 pr-4 text-sm"
                  />
                </div>

                {/* Active Delivery Hubs */}
                <div className="mt-3">
                  <p className="mb-1.5 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-stone-500">
                    <Sparkles className="h-3 w-3 text-[#e35214]" />
                    Active Delivery Hubs (Live Menus)
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {allowAllCities && (
                      <button
                        type="button"
                        onClick={() => handlePick("all")}
                        className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                          value.toLowerCase() === "all"
                            ? "border-[#e35214] bg-[#e35214] text-white"
                            : "border-stone-200 bg-white/85 text-stone-700 hover:border-orange-300"
                        }`}
                      >
                        All Active Hubs
                      </button>
                    )}
                    {activeCities.map((c) => {
                      const selected = value.toLowerCase() === c.city.toLowerCase();
                      return (
                        <button
                          key={c.city}
                          type="button"
                          onClick={() => handlePick(c.city)}
                          className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition ${
                            selected
                              ? "border-emerald-700 bg-emerald-700 text-white"
                              : "border-emerald-200/90 bg-emerald-50/80 text-emerald-900 hover:bg-emerald-100"
                          }`}
                        >
                          <span className={`h-1.5 w-1.5 rounded-full ${selected ? "bg-white" : "bg-emerald-600"}`} />
                          {c.city}
                          <span className="opacity-75">({c.restaurant_count})</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>

              {/* State-grouped Directory */}
              <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
                {filteredStates.length === 0 ? (
                  <div className="rounded-2xl border border-dashed border-stone-300 bg-white/60 p-6 text-center text-sm text-stone-600">
                    No city or state matched &ldquo;{search}&rdquo;. Try another Indian city or pick an active hub above.
                  </div>
                ) : (
                  filteredStates.map((st) => (
                    <div key={st.state}>
                      <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-stone-500">
                        {st.state}
                      </h3>
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                        {st.cities.map((c) => {
                          const selected = value.toLowerCase() === c.city.toLowerCase();
                          return (
                            <button
                              key={`${st.state}-${c.city}`}
                              type="button"
                              onClick={() => handlePick(c.city)}
                              className={`flex items-center justify-between rounded-xl border px-3.5 py-2.5 text-left transition ${
                                selected
                                  ? "border-[#e35214] bg-orange-50/90 ring-1 ring-[#e35214]/30"
                                  : "border-stone-200/75 bg-white/75 hover:border-orange-300 hover:bg-white"
                              }`}
                            >
                              <div className="flex min-w-0 items-center gap-2">
                                {selected ? (
                                  <Check className="h-3.5 w-3.5 shrink-0 text-[#e35214]" />
                                ) : (
                                  <span
                                    className={`h-2 w-2 shrink-0 rounded-full ${
                                      c.supported ? "bg-emerald-500" : "bg-stone-300"
                                    }`}
                                  />
                                )}
                                <span className="truncate text-sm font-semibold text-stone-900">
                                  {c.city}
                                </span>
                              </div>
                              <span
                                className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                                  c.supported
                                    ? "bg-emerald-100/90 text-emerald-800"
                                    : "bg-stone-100 text-stone-500"
                                }`}
                              >
                                {c.supported ? `${c.restaurant_count} places` : "Coming soon"}
                              </span>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>,
          document.body
        )}
    </>
  );
}
