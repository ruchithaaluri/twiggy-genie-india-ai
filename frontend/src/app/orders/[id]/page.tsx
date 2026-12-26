"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { CheckCircle2, Clock, FastForward, MapPin, XCircle } from "lucide-react";
import { API_BASE, api, getStoredToken } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import type { Order } from "@/types";

const STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];

export default function OrderTrackingPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user, loading } = useApp();
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!loading && !user) router.push("/login");
  }, [user, loading, router]);

  useEffect(() => {
    if (!user || !id) return;
    api
      .getOrder(id)
      .then(setOrder)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load order"));

    const token = getStoredToken();
    if (!token) return;

    const es = new EventSource(`${API_BASE}/api/orders/${id}/stream?token=${encodeURIComponent(token)}`);
    es.addEventListener("order_status", (event) => {
      try {
        setOrder(JSON.parse((event as MessageEvent).data));
      } catch {
        // ignore parse errors
      }
    });
    return () => {
      es.close();
    };
  }, [user, id]);

  const handleAdvance = async () => {
    if (!order) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await api.advanceOrder(order.id);
      setOrder(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not advance status");
    } finally {
      setBusy(false);
    }
  };

  const handleCancel = async () => {
    if (!order) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await api.cancelOrder(order.id, "Cancelled from order tracking page");
      setOrder(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not cancel order");
    } finally {
      setBusy(false);
    }
  };

  if (loading || !user) return <div className="py-12 text-center text-stone-500">Loading...</div>;
  if (!order && error) return <div className="py-12 text-center text-red-600">{error}</div>;
  if (!order) return <div className="py-12 text-center text-stone-500">Loading order tracking...</div>;

  const activeStep = STEPS.indexOf(order.status);
  const canCancel = order.status === "PLACED" || order.status === "ACCEPTED";
  const isTerminal = order.status === "DELIVERED" || order.status === "CANCELLED";

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link href="/orders" className="text-xs font-semibold text-[#c2410c] hover:underline">
            ← Back to Order History
          </Link>
          <h1 className="mt-1 font-display text-2xl font-bold text-stone-900 sm:text-3xl">
            Order {order.id}
          </h1>
          <p className="text-sm text-stone-600">
            {order.restaurant_name} • Confirmation <code className="text-xs">{order.confirmation_id}</code>
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {!isTerminal && (
            <button type="button" disabled={busy} onClick={handleAdvance} className="btn-secondary text-xs">
              <FastForward className="h-3.5 w-3.5" />
              Simulate Next Status
            </button>
          )}
          {canCancel && (
            <button
              type="button"
              disabled={busy}
              onClick={handleCancel}
              className="inline-flex items-center gap-1.5 rounded-xl border border-red-300 bg-red-50/90 px-3.5 py-2 text-xs font-semibold text-red-700 backdrop-blur-sm transition hover:bg-red-100"
            >
              <XCircle className="h-3.5 w-3.5" />
              Cancel Order
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50/90 p-3 text-sm text-red-700">{error}</div>
      )}

      {/* Glass Lifecycle Stepper */}
      <div className="glass-elevated p-5 sm:p-6">
        {order.status === "CANCELLED" ? (
          <div className="flex items-center gap-3 rounded-2xl border border-red-200 bg-red-50/90 p-4 text-red-800">
            <XCircle className="h-6 w-6 shrink-0" />
            <div>
              <p className="font-bold">Order Cancelled</p>
              <p className="text-sm">{order.cancellation_reason || "Cancelled by user"}</p>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-5 gap-1.5 sm:gap-2">
            {STEPS.map((step, i) => {
              const reached = i <= activeStep;
              return (
                <div key={step} className="text-center">
                  <div
                    className={`mx-auto mb-2 flex h-8 w-8 items-center justify-center rounded-full border-2 text-xs font-bold transition sm:h-9 sm:w-9 ${
                      reached
                        ? "border-emerald-600 bg-emerald-600 text-white shadow-sm shadow-emerald-600/25"
                        : "border-stone-300 bg-white/80 text-stone-400"
                    }`}
                  >
                    {reached ? <CheckCircle2 className="h-4 w-4 sm:h-5 sm:w-5" /> : i + 1}
                  </div>
                  <p className={`text-[9px] font-semibold leading-tight sm:text-[11px] ${reached ? "text-stone-900" : "text-stone-400"}`}>
                    {step.replaceAll("_", " ")}
                  </p>
                </div>
              );
            })}
          </div>
        )}

        <div className="mt-5 flex flex-wrap gap-4 border-t border-stone-200/60 pt-4 text-xs text-stone-600">
          <span className="inline-flex items-center gap-1">
            <MapPin className="h-3.5 w-3.5" />
            {order.delivery_address}
          </span>
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3.5 w-3.5 text-[#e35214]" />
            Estimated Delivery: {order.estimated_eta_minutes} mins
          </span>
        </div>
      </div>

      {/* Items & Breakdown */}
      <div className="card-surface p-6">
        <h2 className="font-display text-lg font-bold text-stone-900">Order Summary</h2>
        <div className="mt-3 divide-y divide-stone-200/60">
          {order.items.map((item) => (
            <div key={item.dish_id} className="flex justify-between py-2.5 text-sm">
              <span>
                {item.quantity}x <strong>{item.dish_name}</strong>
              </span>
              <span>₹{item.line_total}</span>
            </div>
          ))}
        </div>
        <div className="mt-3 space-y-1 border-t border-stone-200/70 pt-3 text-sm text-stone-600">
          <div className="flex justify-between">
            <span>Subtotal</span>
            <span>₹{order.subtotal}</span>
          </div>
          <div className="flex justify-between">
            <span>Delivery + Platform Fee + GST</span>
            <span>₹{order.delivery_fee + order.platform_fee + order.tax}</span>
          </div>
          <div className="flex justify-between pt-1 text-base font-bold text-stone-950">
            <span>Total Paid</span>
            <span>₹{order.total_amount}</span>
          </div>
        </div>
      </div>

      {/* Timeline Events */}
      <div className="card-surface p-6">
        <h2 className="font-display text-lg font-bold text-stone-900">Live Event Log</h2>
        <div className="mt-3 space-y-3">
          {order.events.map((ev, idx) => (
            <div key={idx} className="flex items-start justify-between gap-4 border-l-2 border-[#e35214] pl-3 text-sm">
              <div>
                <p className="font-semibold text-stone-900">{ev.status.replaceAll("_", " ")}</p>
                <p className="text-xs text-stone-600">{ev.note}</p>
              </div>
              <span className="shrink-0 text-xs text-stone-400">
                {new Date(ev.created_at).toLocaleTimeString()}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
