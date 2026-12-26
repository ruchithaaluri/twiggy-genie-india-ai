"use client";

import { X } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { LiveCartPanel } from "@/components/LiveCartPanel";

export function CartDrawer() {
  const { cartDrawerOpen, setCartDrawerOpen } = useApp();
  if (!cartDrawerOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-stone-950/35 backdrop-blur-sm"
      onClick={() => setCartDrawerOpen(false)}
    >
      <div
        className="relative h-full w-full max-w-md overflow-y-auto border-l border-white/70 bg-[#fdf7f1]/95 p-4 shadow-2xl backdrop-blur-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-display text-lg font-bold text-stone-900">Your Order Cart</h2>
          <button
            type="button"
            onClick={() => setCartDrawerOpen(false)}
            className="rounded-xl border border-white/80 bg-white/80 p-1.5 text-stone-600 transition hover:bg-white hover:text-stone-900"
            aria-label="Close Cart"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <LiveCartPanel />
      </div>
    </div>
  );
}
