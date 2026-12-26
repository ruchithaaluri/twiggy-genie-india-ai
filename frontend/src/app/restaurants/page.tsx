"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Clock, Compass, Globe2, MapPin, Search, ShieldAlert, Sparkles, Star } from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { CitySelector } from "@/components/CitySelector";
import type { Restaurant, SelectedCityInfo } from "@/types";

const CUISINES = ["", "South Indian", "North Indian", "Biryani", "Chinese", "Desserts", "Healthy", "Seafood", "Street Food"];

export default function RestaurantsPage() {
  const router = useRouter();
  const { user, loading, citiesCatalog, switchUserCity } = useApp();
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [fetching, setFetching] = useState(true);
  const [query, setQuery] = useState("");
  const [city, setCity] = useState("");
  const [cuisine, setCuisine] = useState("");
  const [maxEta, setMaxEta] = useState("");
  const [minRating, setMinRating] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [openOnly, setOpenOnly] = useState(true);
  const [cityInfo, setCityInfo] = useState<SelectedCityInfo | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) {
      router.push("/login");
    } else if (user) {
      setCity((prev) => (prev === "all" ? "all" : user.city));
    }
  }, [user, loading, router]);

  const loadRestaurants = useCallback(async () => {
    if (!user || !city) return;
    setFetching(true);
    setError(null);
    try {
      const [list, cityMeta] = await Promise.all([
        api.listRestaurants({
          query: query || undefined,
          city: city || "all",
          cuisine: cuisine || undefined,
          max_eta: maxEta ? Number(maxEta) : undefined,
          min_rating: minRating ? Number(minRating) : undefined,
          max_price: maxPrice ? Number(maxPrice) : undefined,
          open_only: openOnly,
          limit: 60,
        }),
        city.toLowerCase() !== "all" ? api.getCities({ city }) : Promise.resolve(null),
      ]);
      setRestaurants(list);
      setCityInfo(cityMeta?.selected_city_info ?? null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load restaurants");
    } finally {
      setFetching(false);
    }
  }, [user, query, city, cuisine, maxEta, minRating, maxPrice, openOnly]);

  useEffect(() => {
    if (user && city) {
      void loadRestaurants();
    }
  }, [user, city, loadRestaurants]);

  const handleCityChange = async (nextCity: string) => {
    setCity(nextCity);
    if (nextCity.toLowerCase() !== "all") {
      await switchUserCity(nextCity);
    }
  };

  if (loading || !user) return <div className="py-12 text-center text-stone-500">Loading...</div>;

  const isUnsupportedCity = cityInfo !== null && !cityInfo.supported;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="glass-pill mb-2 text-[#c2410c]">
            <Globe2 className="h-3.5 w-3.5" />
            Pan-India Discovery
          </span>
          <h1 className="font-display text-3xl font-bold text-stone-900">Discover Restaurants</h1>
          <p className="mt-1 text-sm text-stone-600">
            Filtered safely for your <span className="font-semibold uppercase">{user.diet}</span> profile
            {user.allergens.length > 0 ? ` (excluding ${user.allergens.join(", ")})` : ""}.
          </p>
        </div>
        <Link href="/chat" className="btn-primary">
          <Sparkles className="h-4 w-4" />
          Ask Genie Instead
        </Link>
      </div>

      {/* Frosted Filters */}
      <div className="glass-elevated grid gap-3 rounded-2xl p-4 sm:grid-cols-2 lg:grid-cols-7">
        <div className="relative lg:col-span-2">
          <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-stone-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search dishes or restaurants..."
            className="input-glass w-full py-2 pl-10 pr-3"
          />
        </div>
        <div>
          <CitySelector
            value={city || user.city}
            onChange={(c) => void handleCityChange(c)}
            allowAllCities
            ariaLabel="Filter restaurants by Indian city"
          />
        </div>
        <select
          value={cuisine}
          onChange={(e) => setCuisine(e.target.value)}
          aria-label="Cuisine filter"
          className="input-glass py-2"
        >
          <option value="">All Cuisines</option>
          {CUISINES.filter(Boolean).map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <select
          value={maxEta}
          onChange={(e) => setMaxEta(e.target.value)}
          aria-label="Maximum delivery ETA"
          className="input-glass py-2"
        >
          <option value="">Any ETA</option>
          <option value="25">Under 25 mins</option>
          <option value="30">Under 30 mins</option>
          <option value="40">Under 40 mins</option>
        </select>
        <select
          value={minRating}
          onChange={(e) => setMinRating(e.target.value)}
          aria-label="Minimum Rating"
          className="input-glass py-2"
        >
          <option value="">Any Rating</option>
          <option value="4.0">4.0+ Stars</option>
          <option value="4.5">4.5+ Stars</option>
        </select>
        <div className="flex items-center gap-2">
          <input
            type="number"
            min={50}
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            placeholder="Max ₹"
            aria-label="Max dish price"
            className="input-glass w-24 px-2.5 py-2"
          />
          <label className="flex flex-1 items-center justify-between rounded-xl border border-stone-200/80 bg-white/75 px-2.5 py-2 text-xs font-semibold text-stone-700">
            <span>Open</span>
            <input
              type="checkbox"
              checked={openOnly}
              onChange={(e) => setOpenOnly(e.target.checked)}
            />
          </label>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50/90 p-3 text-sm text-red-700">{error}</div>
      )}

      {fetching ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="card-surface h-44 animate-pulse bg-white/50" />
          ))}
        </div>
      ) : isUnsupportedCity ? (
        <div className="glass-elevated p-6 sm:p-8">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-amber-100 text-amber-800">
              <Compass className="h-6 w-6" />
            </div>
            <div className="space-y-3">
              <div>
                <h2 className="font-display text-xl font-bold text-stone-900">
                  No partner restaurants onboarded in {cityInfo.city} yet
                </h2>
                <p className="mt-1 text-sm text-stone-600">{cityInfo.message}</p>
              </div>

              {cityInfo.nearest_active_cities.length > 0 && (
                <div>
                  <p className="mb-2 text-xs font-bold uppercase tracking-wider text-stone-500">
                    Nearest Active Delivery Hubs
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {cityInfo.nearest_active_cities.map((hub) => (
                      <button
                        key={hub.city}
                        type="button"
                        onClick={() => void handleCityChange(hub.city)}
                        className="btn-secondary py-2 text-xs"
                      >
                        <MapPin className="h-3.5 w-3.5 text-emerald-700" />
                        <span>
                          Switch to {hub.city}
                          {hub.distance_km !== null ? ` (~${hub.distance_km} km)` : ""} •{" "}
                          {hub.restaurant_count} places
                        </span>
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => void handleCityChange("all")}
                      className="btn-primary py-2 text-xs"
                    >
                      Browse All {citiesCatalog?.total_restaurants ?? ""} Active Restaurants
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      ) : restaurants.length === 0 ? (
        <div className="card-surface p-10 text-center text-stone-600">
          No restaurants matched your current filters. Try relaxing ETA, price, or switching city.
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {restaurants.map((r) => (
            <Link
              key={r.id}
              href={`/restaurants/${r.id}`}
              className="card-surface group flex flex-col justify-between p-5 hover:-translate-y-0.5 hover:border-orange-300 hover:bg-white/90 hover:shadow-lg"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-xs font-bold uppercase tracking-wider text-[#c2410c]">
                      {r.cuisine} • {"₹".repeat(r.price_band)}
                    </span>
                    <h2 className="font-display text-lg font-bold text-stone-900 transition group-hover:text-[#e35214]">
                      {r.name}
                    </h2>
                  </div>
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-xl bg-emerald-700 px-2.5 py-0.5 text-xs font-bold text-white shadow-xs">
                    <Star className="h-3 w-3 fill-current" />
                    {r.rating.toFixed(1)}
                  </span>
                </div>

                <p className="mt-2 line-clamp-2 text-sm text-stone-600">{r.sanitized_description}</p>

                {r.injection_detected && (
                  <span className="mt-2.5 inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-100/85 px-2.5 py-0.5 text-[11px] font-semibold text-amber-900">
                    <ShieldAlert className="h-3 w-3" />
                    Prompt injection sanitized
                  </span>
                )}
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-stone-200/60 pt-3 text-xs text-stone-600">
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-3.5 w-3.5" />
                  {r.city} ({r.distance_km} km)
                </span>
                <span className="inline-flex items-center gap-1 font-semibold text-stone-800">
                  <Clock className="h-3.5 w-3.5 text-[#e35214]" />
                  ~{r.estimated_eta_minutes} mins
                </span>
                <span
                  className={`rounded-full px-2 py-0.5 font-semibold ${
                    r.is_currently_open
                      ? "bg-emerald-100/80 text-emerald-800"
                      : "bg-red-100/80 text-red-700"
                  }`}
                >
                  {r.is_currently_open ? `Open (${r.open_hours})` : "Closed"}
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
