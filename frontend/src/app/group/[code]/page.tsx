"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  Check,
  Copy,
  Plus,
  RefreshCw,
  ShieldCheck,
  ShoppingBag,
  Users,
} from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import type { GroupOrder } from "@/types";

export default function GroupOrderPage() {
  const params = useParams<{ code: string }>();
  const router = useRouter();
  const { user, setCartDirect } = useApp();
  const code = params.code;

  const [group, setGroup] = useState<GroupOrder | null>(null);
  const [loading, setLoading] = useState(true);
  const [friendName, setFriendName] = useState("Friend");
  const [busyDishId, setBusyDishId] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadGroup = useCallback(async () => {
    try {
      const data = await api.getGroupOrder(code);
      setGroup(data);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load group order link");
    } finally {
      setLoading(false);
    }
  }, [code]);

  useEffect(() => {
    void loadGroup();
    const timer = setInterval(() => void loadGroup(), 5000);
    return () => clearInterval(timer);
  }, [loadGroup]);

  const handleCopy = async () => {
    if (typeof window === "undefined") return;
    await navigator.clipboard.writeText(window.location.href);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleFriendAdd = async (dishId: string) => {
    setBusyDishId(dishId);
    setError(null);
    try {
      const updated = await api.addGroupOrderItem(code, friendName.trim() || "Friend", dishId, 1);
      setGroup(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not add item");
    } finally {
      setBusyDishId(null);
    }
  };

  const handleHostSync = async () => {
    setSyncing(true);
    setError(null);
    try {
      const updatedCart = await api.syncGroupOrderToCart(code);
      setCartDirect(updatedCart);
      router.push("/chat");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Only the group host can sync to checkout cart");
    } finally {
      setSyncing(false);
    }
  };

  if (loading) return <div className="py-12 text-center text-stone-500">Loading group order...</div>;
  if (!group) {
    return (
      <div className="card-surface mx-auto max-w-lg p-8 text-center">
        <h1 className="font-display text-xl font-bold text-stone-900">Group Link Unavailable</h1>
        <p className="mt-2 text-sm text-stone-600">{error || "Group link not found."}</p>
        <Link href="/restaurants" className="btn-primary mt-5">
          Browse Restaurants
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="glass-elevated flex flex-wrap items-start justify-between gap-4 rounded-3xl p-6">
        <div>
          <span className="glass-pill mb-2 text-[#c2410c]">
            <Users className="h-3.5 w-3.5" />
            Shared Group Order • {group.code}
          </span>
          <h1 className="font-display text-2xl font-bold text-stone-950">
            {group.restaurant_name} ({group.city})
          </h1>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-stone-600">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            <span>
              Hosted by <strong>{group.host_name}</strong> • Guardrails active:{" "}
              <strong className="uppercase">{group.host_diet}</strong>
              {group.host_allergens.length > 0 ? ` • Strictly blocking ${group.host_allergens.join(", ")}` : ""}
            </span>
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => void handleCopy()} className="btn-secondary text-xs">
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? "Link Copied" : "Copy Share Link"}
          </button>
          <button type="button" onClick={() => void loadGroup()} className="btn-secondary text-xs">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50/90 p-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <section className="space-y-4 lg:col-span-7">
          <div className="card-surface p-4">
            <label className="block text-xs font-semibold uppercase tracking-wide text-stone-500">
              Your Name (Friend / Participant)
            </label>
            <input
              type="text"
              value={friendName}
              onChange={(e) => setFriendName(e.target.value)}
              placeholder="Enter your name..."
              className="input-glass mt-1.5 w-full sm:max-w-xs"
            />
          </div>

          <h2 className="font-display text-lg font-bold text-stone-900">
            Safety-Verified Menu ({group.safe_menu_dishes.length} compatible dishes)
          </h2>
          <div className="space-y-3">
            {group.safe_menu_dishes.map((dish) => (
              <div
                key={dish.id}
                className="card-surface flex items-center justify-between gap-3 p-4"
              >
                <div>
                  <p className="font-semibold text-stone-900">{dish.name}</p>
                  <p className="text-xs text-stone-500">
                    ₹{dish.price} • Spice {dish.spice_level}/5 • ★ {dish.rating}
                  </p>
                </div>
                <button
                  type="button"
                  disabled={busyDishId === dish.id || group.status !== "OPEN"}
                  onClick={() => void handleFriendAdd(dish.id)}
                  className="btn-primary py-2 text-xs"
                >
                  <Plus className="h-3.5 w-3.5" />
                  {busyDishId === dish.id ? "Adding..." : "Add for Me"}
                </button>
              </div>
            ))}
          </div>
        </section>

        <aside className="lg:col-span-5">
          <div className="glass-elevated space-y-4 rounded-3xl p-5">
            <div className="flex items-center justify-between border-b border-stone-200/70 pb-3">
              <h2 className="font-display text-lg font-bold text-stone-900">Group Basket</h2>
              <span className="rounded-full bg-orange-100 px-2.5 py-0.5 text-xs font-bold text-[#c2410c]">
                {group.item_count} items • ₹{group.subtotal}
              </span>
            </div>

            {group.items.length === 0 ? (
              <p className="py-6 text-center text-sm text-stone-500">
                No items added yet. Friends can pick dishes on the left!
              </p>
            ) : (
              <ul className="space-y-2.5">
                {group.items.map((it) => (
                  <li
                    key={it.id}
                    className="flex items-center justify-between rounded-2xl border border-white/80 bg-white/75 px-3.5 py-2.5 text-sm"
                  >
                    <div>
                      <p className="font-semibold text-stone-900">
                        {it.quantity}x {it.dish_name}
                      </p>
                      <p className="text-xs text-stone-500">Added by {it.contributor_name}</p>
                    </div>
                    <span className="font-bold text-stone-900">₹{it.line_total}</span>
                  </li>
                ))}
              </ul>
            )}

            {user ? (
              <button
                type="button"
                disabled={syncing || group.items.length === 0}
                onClick={() => void handleHostSync()}
                className="btn-primary w-full"
              >
                <ShoppingBag className="h-4 w-4" />
                {syncing ? "Syncing to Host Cart..." : "Host: Load Group Into Cart & Preview"}
              </button>
            ) : (
              <Link href="/login" className="btn-secondary w-full text-center">
                Host Sign In to Checkout Group Order
              </Link>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
