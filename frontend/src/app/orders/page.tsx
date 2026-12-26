"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, ClipboardList, Clock, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import type { Order } from "@/types";

const STATUS_BADGE: Record<string, string> = {
  PLACED: "bg-amber-100/90 text-amber-900 border-amber-200",
  ACCEPTED: "bg-blue-100/90 text-blue-900 border-blue-200",
  PREPARING: "bg-indigo-100/90 text-indigo-900 border-indigo-200",
  OUT_FOR_DELIVERY: "bg-orange-100/90 text-orange-900 border-orange-200",
  DELIVERED: "bg-emerald-100/90 text-emerald-900 border-emerald-200",
  CANCELLED: "bg-red-100/90 text-red-900 border-red-200",
};

export default function OrdersPage() {
  const router = useRouter();
  const { user, loading } = useApp();
  const [orders, setOrders] = useState<Order[]>([]);
  const [fetching, setFetching] = useState(true);

  useEffect(() => {
    if (!loading && !user) router.push("/login");
  }, [user, loading, router]);

  useEffect(() => {
    if (!user) return;
    api
      .listOrders()
      .then(setOrders)
      .finally(() => setFetching(false));
  }, [user]);

  if (loading || !user || fetching) {
    return <div className="py-12 text-center text-stone-500">Loading order history...</div>;
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-bold text-stone-900">Order History</h1>
          <p className="mt-1 text-sm text-stone-600">Track active deliveries or review past orders.</p>
        </div>
        <Link href="/chat" className="btn-primary">
          <Sparkles className="h-4 w-4" />
          New Order with Genie
        </Link>
      </div>

      {orders.length === 0 ? (
        <div className="glass-elevated p-10 text-center">
          <ClipboardList className="mx-auto mb-3 h-9 w-9 text-[#e35214]" />
          <p className="font-display text-lg font-bold text-stone-800">No orders placed yet</p>
          <p className="mt-1 text-sm text-stone-600">
            Browse active cities or chat with Genie to place your first verified order.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((o) => (
            <Link
              key={o.id}
              href={`/orders/${o.id}`}
              className="card-surface block p-5 hover:-translate-y-0.5 hover:border-orange-300 hover:bg-white/90 hover:shadow-md"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-stone-500">{o.id}</span>
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-xs font-bold ${
                        STATUS_BADGE[o.status] || "border-stone-200 bg-stone-100 text-stone-800"
                      }`}
                    >
                      {o.status.replaceAll("_", " ")}
                    </span>
                  </div>
                  <h2 className="mt-1.5 font-display text-lg font-bold text-stone-900">
                    {o.restaurant_name}
                  </h2>
                  <p className="text-xs text-stone-600">
                    {o.items.map((i) => `${i.quantity}x ${i.dish_name}`).join(", ")}
                  </p>
                </div>

                <div className="text-right">
                  <p className="text-lg font-bold text-stone-950">₹{o.total_amount}</p>
                  <p className="inline-flex items-center gap-1 text-xs text-stone-500">
                    <Clock className="h-3.5 w-3.5" />
                    ETA {o.estimated_eta_minutes} mins
                  </p>
                  <p className="mt-1 inline-flex items-center gap-1 text-xs font-semibold text-[#c2410c]">
                    Track order <ArrowRight className="h-3.5 w-3.5" />
                  </p>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
