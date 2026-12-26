"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ShieldCheck } from "lucide-react";
import { api } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { CitySelector } from "@/components/CitySelector";

const ALLERGENS = ["peanut", "dairy", "gluten", "soy", "shellfish", "egg", "tree_nut"];

export default function ProfilePage() {
  const router = useRouter();
  const { user, loading, refreshAuth, setSelectedCity } = useApp();
  const [name, setName] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [deliveryAddress, setDeliveryAddress] = useState("");
  const [diet, setDiet] = useState("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState("");
  const [rememberPrefs, setRememberPrefs] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) {
      router.push("/login");
    }
    if (user) {
      setName(user.name);
      setCity(user.city);
      setDeliveryAddress(user.delivery_address);
      setDiet(user.diet);
      setAllergens(user.allergens);
      setBudget(user.default_budget ? String(user.default_budget) : "");
      setRememberPrefs(user.remember_preferences);
    }
  }, [user, loading, router]);

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedMsg(null);
    setError(null);
    try {
      await api.updateProfile({
        name,
        city,
        delivery_address: deliveryAddress,
        diet,
        allergens,
        default_budget: budget ? Number(budget) : null,
        clear_budget: !budget,
        remember_preferences: rememberPrefs,
      });
      setSelectedCity(city);
      await refreshAuth();
      setSavedMsg("Profile updated and enforced immediately across Genie & MCP tools.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save profile");
    } finally {
      setSaving(false);
    }
  };

  if (loading || !user) return <div className="py-12 text-center text-stone-500">Loading profile...</div>;

  return (
    <div className="mx-auto max-w-2xl py-4">
      <div className="glass-elevated p-6 sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="font-display text-2xl font-bold text-stone-900 sm:text-3xl">
              Your Dietary &amp; Delivery Profile
            </h1>
            <p className="mt-1 text-sm text-stone-600">{user.email || "Evaluation session user"}</p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-100/85 px-3 py-1 text-xs font-semibold text-emerald-900">
            <ShieldCheck className="h-4 w-4" />
            Backend Enforced
          </span>
        </div>

        <form onSubmit={handleSave} className="mt-6 space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-stone-700">Name</label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="input-glass mt-1 w-full"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-stone-700">City (Across India)</label>
              <CitySelector value={city} onChange={setCity} ariaLabel="Select profile city" />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-stone-700">Delivery Address</label>
            <input
              type="text"
              required
              value={deliveryAddress}
              onChange={(e) => setDeliveryAddress(e.target.value)}
              className="input-glass mt-1 w-full"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-stone-700">Dietary Preference</label>
              <select
                value={diet}
                onChange={(e) => setDiet(e.target.value)}
                className="input-glass mt-1 w-full"
              >
                <option value="veg">Veg (Vegetarian)</option>
                <option value="jain">Jain</option>
                <option value="eggetarian">Eggetarian</option>
                <option value="nonveg">Non-Veg</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-stone-700">Default Budget (₹)</label>
              <input
                type="number"
                min={50}
                max={50000}
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                placeholder="No limit"
                className="input-glass mt-1 w-full"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-stone-700">Allergies</label>
            <div className="mt-2 flex flex-wrap gap-2">
              {ALLERGENS.map((a) => {
                const active = allergens.includes(a);
                return (
                  <button
                    key={a}
                    type="button"
                    onClick={() => toggleAllergen(a)}
                    className={`rounded-full border px-3.5 py-1 text-xs font-semibold transition ${
                      active
                        ? "border-red-500 bg-red-50 text-red-800 ring-1 ring-red-200"
                        : "border-stone-200/80 bg-white/80 text-stone-600 hover:bg-white"
                    }`}
                  >
                    {a.replace("_", " ")}
                  </button>
                );
              })}
            </div>
          </div>

          <label className="flex items-start gap-3 rounded-2xl border border-stone-200/80 bg-white/65 p-3.5 text-sm backdrop-blur-sm">
            <input
              type="checkbox"
              checked={rememberPrefs}
              onChange={(e) => setRememberPrefs(e.target.checked)}
              className="mt-1"
            />
            <div>
              <span className="font-semibold text-stone-900">Remember my order preferences</span>
              <p className="text-xs text-stone-600">
                Allow Genie to suggest your usual order from past meals when starting a new chat.
              </p>
            </div>
          </label>

          {savedMsg && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/90 p-3 text-sm text-emerald-800">
              {savedMsg}
            </div>
          )}
          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50/90 p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <button type="submit" disabled={saving} className="btn-primary">
            {saving ? "Saving..." : "Save Profile"}
          </button>
        </form>
      </div>
    </div>
  );
}
