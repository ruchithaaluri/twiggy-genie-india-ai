"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Minus,
  Plus,
  ShieldCheck,
  ShoppingBag,
  Trash2,
  Users,
} from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import type { PreviewOrderResponse } from "@/types";

export function LiveCartPanel({ compact = false }: { compact?: boolean }) {
  const router = useRouter();
  const { user, cart, setCartDirect, refreshCart, setCartDrawerOpen } = useApp();
  const [busyId, setBusyId] = useState<string | null>(null);
  const [preview, setPreview] = useState<PreviewOrderResponse | null>(null);
  const [highValueChecked, setHighValueChecked] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [placing, setPlacing] = useState(false);
  const [groupBusy, setGroupBusy] = useState(false);

  const handleStartGroup = async () => {
    setGroupBusy(true);
    setError(null);
    try {
      const grp = await api.createGroupOrder(cart?.restaurant_id || undefined);
      setCartDrawerOpen(false);
      router.push(grp.share_path);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not create group order link");
    } finally {
      setGroupBusy(false);
    }
  };

  const handleQty = async (dishId: string, qty: number) => {
    setBusyId(dishId);
    setError(null);
    setPreview(null);
    try {
      const updated = await api.updateCartItem(dishId, qty);
      setCartDirect(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update cart");
    } finally {
      setBusyId(null);
    }
  };

  const handleClear = async () => {
    setBusyId("clear");
    setError(null);
    setPreview(null);
    try {
      const updated = await api.clearCart();
      setCartDirect(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to clear cart");
    } finally {
      setBusyId(null);
    }
  };

  const handlePreview = async () => {
    setBusyId("preview");
    setError(null);
    setHighValueChecked(false);
    try {
      const p = await api.previewOrder(user?.delivery_address);
      setPreview(p);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to preview order");
    } finally {
      setBusyId(null);
    }
  };

  const handlePlaceOrder = async () => {
    if (!preview) return;
    setPlacing(true);
    setError(null);
    try {
      const order = await api.placeOrder(
        preview.confirmation_id,
        Boolean(preview.requires_high_value_reconfirm && highValueChecked),
        Boolean(preview.budget_exceeded && highValueChecked)
      );
      setPreview(null);
      await refreshCart();
      setCartDrawerOpen(false);
      router.push(`/orders/${order.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to place order");
    } finally {
      setPlacing(false);
    }
  };

  if (!cart || cart.items.length === 0) {
    return (
      <div className={`card-surface p-7 text-center ${compact ? "" : ""}`}>
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-orange-100 to-rose-100 text-[#e35214] shadow-inner">
          <ShoppingBag className="h-6 w-6" />
        </div>
        <h3 className="font-display text-base font-bold text-stone-900">Your cart is empty</h3>
        <p className="mt-1 text-sm text-stone-600">
          Ask Genie or browse active Indian hubs to add safety-verified dishes.
        </p>
      </div>
    );
  }

  const needsDoubleConfirm = Boolean(preview?.requires_high_value_reconfirm || preview?.budget_exceeded);

  return (
    <div className="glass-elevated flex flex-col overflow-hidden rounded-2xl">
      <div className="flex items-center justify-between border-b border-stone-200/70 bg-gradient-to-r from-orange-50/75 via-white/70 to-rose-50/70 px-4 py-3.5">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#e35214]">Live Cart</p>
          <h3 className="font-display text-base font-bold text-stone-900">{cart.restaurant_name}</h3>
        </div>
        <button
          type="button"
          onClick={handleClear}
          disabled={busyId !== null}
          className="inline-flex items-center gap-1 rounded-xl border border-stone-200/70 bg-white/75 px-2.5 py-1 text-xs font-semibold text-stone-600 transition hover:border-red-200 hover:bg-red-50 hover:text-red-700"
        >
          <Trash2 className="h-3.5 w-3.5" />
          Clear
        </button>
      </div>

      <div className="divide-y divide-stone-200/60 px-4">
        {cart.items.map((item) => (
          <div key={item.id} className="flex items-center justify-between gap-3 py-3.5">
            <div className="flex items-start gap-2.5">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-orange-100 to-amber-50 text-xs font-bold text-[#c2410c] ring-1 ring-orange-200/70">
                {item.dish_name.slice(0, 2).toUpperCase()}
              </div>
              <div>
                <div className="flex items-center gap-1.5">
                  <span
                    className={`inline-block h-2.5 w-2.5 rounded-sm border ${
                      item.veg_type === "veg"
                        ? "border-emerald-600 bg-emerald-500"
                        : "border-red-600 bg-red-500"
                    }`}
                  />
                  <p className="text-sm font-semibold text-stone-900">{item.dish_name}</p>
                </div>
                <p className="text-xs text-stone-500">
                  ₹{item.unit_price} each • {item.prep_minutes}m prep
                  {item.jain_friendly ? " • Jain" : ""}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <div className="flex items-center rounded-xl border border-stone-200/80 bg-white/80 shadow-xs">
                <button
                  type="button"
                  disabled={busyId === item.dish_id}
                  onClick={() => handleQty(item.dish_id, item.quantity - 1)}
                  className="p-1.5 text-stone-600 transition hover:text-stone-950"
                  aria-label="Decrease quantity"
                >
                  <Minus className="h-3.5 w-3.5" />
                </button>
                <span className="min-w-6 text-center text-xs font-bold">{item.quantity}</span>
                <button
                  type="button"
                  disabled={busyId === item.dish_id}
                  onClick={() => handleQty(item.dish_id, item.quantity + 1)}
                  className="p-1.5 text-stone-600 transition hover:text-stone-950"
                  aria-label="Increase quantity"
                >
                  <Plus className="h-3.5 w-3.5" />
                </button>
              </div>
              <span className="min-w-12 text-right text-sm font-bold text-stone-900">
                ₹{item.line_total}
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Safety & ETA Badges */}
      <div className="space-y-2.5 border-t border-stone-200/70 bg-white/50 px-4 py-3.5 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-semibold ${
              cart.diet_valid && cart.allergen_valid
                ? "bg-emerald-100/90 text-emerald-800"
                : "bg-red-100/90 text-red-800"
            }`}
          >
            <ShieldCheck className="h-3.5 w-3.5" />
            {cart.diet_valid && cart.allergen_valid ? "Diet & Allergen Verified" : "Safety Conflict"}
          </span>
          {cart.estimated_eta_minutes !== null && (
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-100/90 px-2.5 py-0.5 font-semibold text-amber-900">
              <Clock className="h-3.5 w-3.5" />
              ETA ~{cart.estimated_eta_minutes} mins
            </span>
          )}
        </div>

        {cart.validation_errors.length > 0 && (
          <div className="rounded-xl border border-amber-200 bg-amber-50/90 p-2.5 text-amber-900">
            {cart.validation_errors.map((err, i) => (
              <p key={i} className="flex items-start gap-1.5">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>{err}</span>
              </p>
            ))}
          </div>
        )}

        <div className="space-y-1 pt-1 text-stone-600">
          <div className="flex justify-between">
            <span>Subtotal</span>
            <span>₹{cart.subtotal}</span>
          </div>
          <div className="flex justify-between">
            <span>Delivery fee {cart.subtotal >= 499 ? "(Free ≥ ₹499)" : ""}</span>
            <span>₹{cart.delivery_fee}</span>
          </div>
          <div className="flex justify-between">
            <span>Platform fee</span>
            <span>₹{cart.platform_fee}</span>
          </div>
          <div className="flex justify-between">
            <span>GST (5%)</span>
            <span>₹{cart.tax}</span>
          </div>
          <div className="flex justify-between border-t border-stone-200/80 pt-2 text-sm font-bold text-stone-950">
            <span>Total</span>
            <span>₹{cart.total_amount}</span>
          </div>
        </div>
      </div>

      {error && (
        <div className="mx-4 mb-3 rounded-xl border border-red-200 bg-red-50/90 p-2.5 text-xs text-red-700">
          {error}
        </div>
      )}

      {/* Preview & Confirmation Flow */}
      <div className="space-y-2 border-t border-stone-200/70 bg-white/40 p-4">
        {!preview ? (
          <>
            <button
              type="button"
              onClick={handlePreview}
              disabled={busyId !== null}
              className="btn-primary w-full"
            >
              {busyId === "preview" ? "Validating..." : "Preview Order & Get Confirmation"}
            </button>
            <button
              type="button"
              onClick={handleStartGroup}
              disabled={groupBusy}
              className="btn-secondary w-full text-xs"
            >
              <Users className="h-3.5 w-3.5" />
              {groupBusy ? "Creating shared link..." : "Invite Friends (Group Order Link)"}
            </button>
          </>
        ) : (
          <div className="space-y-3 rounded-2xl border border-orange-200/90 bg-gradient-to-br from-orange-50/90 to-rose-50/70 p-3.5 shadow-inner">
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-[#c2410c]">
                  Order Preview Ready
                </p>
                <p className="mt-0.5 text-xs text-stone-600">
                  Delivering to: <span className="font-semibold text-stone-900">{preview.delivery_address}</span>
                </p>
                <p className="mt-0.5 font-mono text-[11px] text-stone-500">
                  {preview.confirmation_id}
                </p>
              </div>
              <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" />
            </div>

            {needsDoubleConfirm && (
              <label className="flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50/90 p-2.5 text-xs text-amber-950">
                <input
                  type="checkbox"
                  checked={highValueChecked}
                  onChange={(e) => setHighValueChecked(e.target.checked)}
                  className="mt-0.5"
                />
                <span>
                  I explicitly confirm this order of ₹{preview.total_amount}
                  {preview.requires_high_value_reconfirm ? " (exceeds ₹2,000 threshold)" : ""}
                  {preview.budget_exceeded ? ` (exceeds ₹${preview.budget_limit} budget)` : ""}.
                </span>
              </label>
            )}

            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setPreview(null)}
                className="btn-secondary flex-1 py-2 text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={placing || (needsDoubleConfirm && !highValueChecked)}
                onClick={handlePlaceOrder}
                className="btn-primary flex-1 py-2 text-xs"
              >
                {placing ? "Placing..." : `Confirm & Place (₹${preview.total_amount})`}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
