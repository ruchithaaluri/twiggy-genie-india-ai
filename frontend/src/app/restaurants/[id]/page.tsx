"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { AlertTriangle, Clock, Flame, MapPin, Plus, ShieldCheck, Star } from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { LiveCartPanel } from "@/components/LiveCartPanel";
import type { Dish, MenuResponse } from "@/types";

export default function RestaurantDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, loading, setCartDirect } = useApp();
  const [menu, setMenu] = useState<MenuResponse | null>(null);
  const [safeOnly, setSafeOnly] = useState(false);
  const [query, setQuery] = useState("");
  const [fetching, setFetching] = useState(true);
  const [addingId, setAddingId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  useEffect(() => {
    if (!loading && !user) router.push("/login");
  }, [user, loading, router]);

  const loadMenu = useCallback(async () => {
    if (!user || !id) return;
    setFetching(true);
    try {
      const m = await api.getMenu(id, { safe_only: safeOnly, query: query || undefined });
      setMenu(m);
    } catch (e) {
      setFeedback({ type: "err", text: e instanceof Error ? e.message : "Failed to load menu" });
    } finally {
      setFetching(false);
    }
  }, [user, id, safeOnly, query]);

  useEffect(() => {
    if (user) void loadMenu();
  }, [user, loadMenu]);

  const handleAdd = async (dish: Dish, replace = false) => {
    setAddingId(dish.id);
    setFeedback(null);
    try {
      const updated = await api.addToCart(dish.id, 1, replace);
      setCartDirect(updated);
      setFeedback({ type: "ok", text: `Added ${dish.name} to cart.` });
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Failed to add dish";
      if (msg.includes("replace_cart_if_different_restaurant")) {
        if (window.confirm(`${msg}\n\nReplace your existing cart with ${menu?.restaurant.name}?`)) {
          await handleAdd(dish, true);
          return;
        }
      }
      setFeedback({ type: "err", text: msg });
    } finally {
      setAddingId(null);
    }
  };

  if (loading || !user || fetching) {
    return <div className="py-12 text-center text-stone-500">Loading restaurant menu...</div>;
  }
  if (!menu) return <div className="py-12 text-center text-red-600">Restaurant not found.</div>;

  const { restaurant, dishes } = menu;

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="space-y-6 lg:col-span-2">
        <div className="glass-elevated p-6">
          <Link href="/restaurants" className="text-xs font-semibold text-[#c2410c] hover:underline">
            ← Back to Discovery
          </Link>
          <div className="mt-2 flex flex-wrap items-start justify-between gap-4">
            <div>
              <span className="text-xs font-bold uppercase tracking-wider text-[#c2410c]">
                {restaurant.cuisine} • {restaurant.id}
              </span>
              <h1 className="font-display text-3xl font-bold text-stone-900">{restaurant.name}</h1>
              <p className="mt-1 text-sm text-stone-600">{restaurant.sanitized_description}</p>
            </div>
            <div className="flex flex-col items-end gap-1.5">
              <span className="inline-flex items-center gap-1 rounded-xl bg-emerald-700 px-3 py-1 text-sm font-bold text-white shadow-xs">
                <Star className="h-4 w-4 fill-current" />
                {restaurant.rating.toFixed(1)}
              </span>
              <span
                className={`rounded-full px-3 py-0.5 text-xs font-semibold ${
                  restaurant.is_currently_open
                    ? "bg-emerald-100/90 text-emerald-900"
                    : "bg-red-100/90 text-red-800"
                }`}
              >
                {restaurant.is_currently_open ? `Open • ${restaurant.open_hours}` : "Closed — Not Accepting Orders"}
              </span>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-4 border-t border-stone-200/60 pt-4 text-xs text-stone-600">
            <span className="inline-flex items-center gap-1">
              <MapPin className="h-3.5 w-3.5" />
              {restaurant.city} • {restaurant.distance_km} km away
            </span>
            <span className="inline-flex items-center gap-1">
              <Clock className="h-3.5 w-3.5 text-[#e35214]" />
              Travel {restaurant.travel_minutes} mins + prep time
            </span>
            <span>{restaurant.veg_dish_count} Veg • {restaurant.jain_dish_count} Jain dishes</span>
          </div>
        </div>

        {/* Menu Controls */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter dishes by name..."
            className="input-glass w-full max-w-xs py-2"
          />
          <label className="glass-pill cursor-pointer px-3.5 py-2 text-sm font-medium text-stone-800">
            <input
              type="checkbox"
              checked={safeOnly}
              onChange={(e) => setSafeOnly(e.target.checked)}
            />
            <span>Show only safe dishes for my profile</span>
          </label>
        </div>

        {feedback && (
          <div
            className={`rounded-xl border p-3 text-sm backdrop-blur-sm ${
              feedback.type === "ok"
                ? "border-emerald-200 bg-emerald-50/90 text-emerald-800"
                : "border-red-200 bg-red-50/90 text-red-700"
            }`}
          >
            {feedback.text}
          </div>
        )}

        {/* Dish List */}
        <div className="space-y-3">
          {dishes.map((d) => {
            const safe = d.diet_compatible && d.allergen_safe && restaurant.is_currently_open;
            return (
              <div
                key={d.id}
                className="card-surface flex flex-col justify-between gap-4 p-4 hover:border-orange-200 hover:bg-white/90 sm:flex-row sm:items-center"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`inline-block h-3 w-3 rounded-sm border ${
                        d.veg_type === "veg"
                          ? "border-emerald-600 bg-emerald-500"
                          : d.veg_type === "egg"
                          ? "border-amber-600 bg-amber-500"
                          : "border-red-600 bg-red-500"
                      }`}
                    />
                    <h3 className="font-display text-base font-bold text-stone-900">{d.name}</h3>
                    {d.jain_friendly && (
                      <span className="rounded-full bg-emerald-100/90 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                        Jain
                      </span>
                    )}
                    <span className="inline-flex items-center gap-0.5 text-xs text-stone-500">
                      <Flame className="h-3.5 w-3.5 text-[#e35214]" />
                      Spice {d.spice_level}/5
                    </span>
                  </div>

                  <p className="text-sm font-semibold text-stone-900">
                    ₹{d.price}{" "}
                    <span className="font-normal text-stone-500">
                      • {d.prep_minutes}m prep (~{d.estimated_eta_minutes}m total ETA) • ★ {d.rating}
                    </span>
                  </p>

                  <div className="flex flex-wrap items-center gap-2 pt-0.5 text-xs">
                    {d.allergens.length > 0 ? (
                      <span className="rounded-lg bg-stone-100/90 px-2 py-0.5 text-stone-700">
                        Allergens: {d.allergens.join(", ")}
                      </span>
                    ) : (
                      <span className="rounded-lg bg-stone-100/90 px-2 py-0.5 text-stone-500">
                        No listed allergens (verify if severely allergic)
                      </span>
                    )}
                    {safe ? (
                      <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
                        <ShieldCheck className="h-3.5 w-3.5" /> Safe for your profile
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 font-medium text-red-700">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        {d.safety_warnings[0] || "Restaurant closed"}
                      </span>
                    )}
                  </div>
                </div>

                <button
                  type="button"
                  disabled={!restaurant.is_currently_open || addingId === d.id}
                  onClick={() => handleAdd(d)}
                  className={`shrink-0 ${safe ? "btn-primary" : "btn-secondary"}`}
                >
                  <Plus className="h-4 w-4" />
                  {addingId === d.id ? "Adding..." : "Add"}
                </button>
              </div>
            );
          })}
        </div>
      </div>

      <div className="lg:sticky lg:top-24 lg:self-start">
        <LiveCartPanel />
      </div>
    </div>
  );
}
