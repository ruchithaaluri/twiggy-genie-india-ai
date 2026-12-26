"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  ClipboardList,
  LogOut,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  User,
  UtensilsCrossed,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { CitySelector } from "@/components/CitySelector";

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, cart, selectedCity, switchUserCity, setCartDrawerOpen, logout } = useApp();

  const handleLogout = async () => {
    await logout();
    router.push("/login");
  };

  const navLink = (href: string, label: string, icon: React.ReactNode) => {
    const active = pathname === href || (href !== "/" && pathname.startsWith(href));
    return (
      <Link
        href={href}
        className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-semibold transition ${
          active
            ? "bg-gradient-to-r from-orange-100/90 to-rose-100/80 text-[#c2410c] ring-1 ring-orange-300/60"
            : "text-stone-700 hover:bg-white/75 hover:text-stone-950"
        }`}
      >
        {icon}
        <span>{label}</span>
      </Link>
    );
  };

  return (
    <header className="sticky top-0 z-40 border-b border-white/70 bg-white/65 shadow-[0_4px_24px_rgba(20,16,14,0.04)] backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-2 px-3 py-3 sm:px-6">
        <div className="flex min-w-0 items-center gap-3 sm:gap-5">
          <Link href="/" className="flex shrink-0 items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#e35214] to-[#d93b36] text-white shadow-md shadow-orange-500/20">
              <Sparkles className="h-5 w-5" />
            </div>
            <div className="leading-tight">
              <span className="font-display text-base font-bold tracking-tight text-spice-950 sm:text-lg">
                Twiggy <span className="text-[#e35214]">+ Genie</span>
              </span>
              <span className="block text-[10px] font-semibold uppercase tracking-wider text-stone-500">
                Pan-India MCP AI
              </span>
            </div>
          </Link>

          <div className={user ? "hidden sm:block" : "hidden sm:block"}>
            <CitySelector
              value={user ? user.city : selectedCity}
              onChange={(city) => void switchUserCity(city)}
              variant="navbar"
              ariaLabel="Switch active Indian city"
            />
          </div>

          {user && (
            <nav className="hidden items-center gap-1 lg:flex">
              {navLink("/chat", "Genie AI", <Sparkles className="h-4 w-4" />)}
              {navLink("/restaurants", "Restaurants", <UtensilsCrossed className="h-4 w-4" />)}
              {navLink("/orders", "Orders", <ClipboardList className="h-4 w-4" />)}
              {navLink("/profile", "Profile", <User className="h-4 w-4" />)}
            </nav>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {user ? (
            <>
              <div className="hidden items-center gap-1.5 rounded-full border border-emerald-200/90 bg-emerald-50/85 px-3 py-1 text-xs font-semibold text-emerald-900 backdrop-blur-sm xl:flex">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" />
                <span className="uppercase">{user.diet}</span>
                <span>• {user.city}</span>
                {user.allergens.length > 0 && <span>• No {user.allergens.join(", ")}</span>}
              </div>

              <button
                type="button"
                onClick={() => setCartDrawerOpen(true)}
                className="relative inline-flex items-center gap-1.5 rounded-xl border border-white/85 bg-white/80 px-3 py-2 text-sm font-semibold text-stone-900 shadow-xs ring-1 ring-stone-900/[0.05] backdrop-blur-sm transition hover:border-orange-300 hover:bg-white"
                aria-label="Open Cart"
              >
                <ShoppingBag className="h-4 w-4 text-[#e35214]" />
                <span>₹{cart?.total_amount ?? 0}</span>
                {(cart?.item_count ?? 0) > 0 && (
                  <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-gradient-to-r from-[#e35214] to-[#d93b36] px-1.5 text-[11px] font-bold text-white">
                    {cart?.item_count}
                  </span>
                )}
              </button>

              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-xl px-2.5 py-2 text-sm font-medium text-stone-600 transition hover:bg-white/80 hover:text-stone-950"
                title="Logout"
              >
                <LogOut className="h-4 w-4" />
                <span className="hidden sm:inline">Logout</span>
              </button>
            </>
          ) : (
            <div className="flex items-center gap-2">
              <Link href="/login" className="btn-secondary px-3 py-2 text-xs sm:px-4 sm:text-sm">
                Sign in
              </Link>
              <Link href="/register" className="btn-primary px-3 py-2 text-xs sm:px-4 sm:text-sm">
                Get Started
              </Link>
            </div>
          )}
        </div>
      </div>

      {user ? (
        <nav className="flex items-center justify-around border-t border-white/60 bg-white/75 px-2 py-1.5 backdrop-blur-md lg:hidden">
          {navLink("/chat", "Genie", <Sparkles className="h-4 w-4" />)}
          {navLink("/restaurants", "Browse", <UtensilsCrossed className="h-4 w-4" />)}
          {navLink("/orders", "Orders", <ClipboardList className="h-4 w-4" />)}
          {navLink("/profile", "Profile", <User className="h-4 w-4" />)}
        </nav>
      ) : (
        <div className="flex items-center justify-between border-t border-white/60 bg-white/60 px-3 py-1.5 backdrop-blur-md sm:hidden">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-stone-500">
            Active City
          </span>
          <CitySelector
            value={selectedCity}
            onChange={(city) => void switchUserCity(city)}
            variant="navbar"
            ariaLabel="Switch active Indian city mobile"
          />
        </div>
      )}
    </header>
  );
}
