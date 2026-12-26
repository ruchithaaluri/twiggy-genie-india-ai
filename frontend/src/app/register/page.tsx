"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Sparkles } from "lucide-react";
import { api, setStoredToken } from "@/lib/api";
import { useApp } from "@/context/AppContext";
import { CitySelector } from "@/components/CitySelector";

const ALLERGENS = ["peanut", "dairy", "gluten", "soy", "shellfish", "egg", "tree_nut"];

export default function RegisterPage() {
  const router = useRouter();
  const { refreshAuth, selectedCity, setSelectedCity } = useApp();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState(selectedCity || "Bengaluru");
  const [deliveryAddress, setDeliveryAddress] = useState("Indiranagar 100ft Rd, Bengaluru");
  const [diet, setDiet] = useState("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState("500");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleCitySelect = (newCity: string) => {
    setCity(newCity);
    setSelectedCity(newCity);
    if (
      deliveryAddress === "Indiranagar 100ft Rd, Bengaluru" ||
      deliveryAddress.startsWith("City Center, ")
    ) {
      setDeliveryAddress(`City Center, ${newCity}`);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await api.register({
        name,
        email,
        password,
        city,
        delivery_address: deliveryAddress,
        diet,
        allergens,
        default_budget: budget ? Number(budget) : null,
        remember_preferences: true,
      });
      setStoredToken(res.access_token);
      await refreshAuth();
      router.push("/chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-xl py-6 sm:py-8">
      <div className="glass-elevated p-6 sm:p-8">
        <div className="inline-flex items-center gap-1.5 rounded-full border border-orange-200/80 bg-orange-50/90 px-3 py-1 text-xs font-semibold text-[#c2410c]">
          <Sparkles className="h-3.5 w-3.5" />
          Safety Guardrail Onboarding
        </div>
        <h1 className="mt-3 font-display text-2xl font-bold text-stone-900 sm:text-3xl">
          Create your Twiggy profile
        </h1>
        <p className="mt-1 text-sm text-stone-600">
          Set your city, dietary preference, allergies, and default budget. These are enforced on the server.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-sm font-medium text-stone-700">Full Name</label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="input-glass mt-1 w-full"
                placeholder="Ananya Rao"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-stone-700">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="input-glass mt-1 w-full"
                placeholder="ananya@example.com"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-stone-700">Password (min 8 chars)</label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input-glass mt-1 w-full"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-sm font-medium text-stone-700">City (Across India)</label>
              <CitySelector value={city} onChange={handleCitySelect} ariaLabel="Select registration city" />
            </div>
            <div>
              <label className="block text-sm font-medium text-stone-700">Default Budget (₹)</label>
              <input
                type="number"
                min={50}
                max={50000}
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                className="input-glass mt-1 w-full"
                placeholder="500"
              />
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

          <div>
            <label className="block text-sm font-medium text-stone-700">Dietary Preference</label>
            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {[
                { id: "veg", label: "Vegetarian" },
                { id: "jain", label: "Jain" },
                { id: "eggetarian", label: "Eggetarian" },
                { id: "nonveg", label: "Non-Veg" },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setDiet(opt.id)}
                  className={`rounded-xl border px-3 py-2 text-sm font-semibold transition ${
                    diet === opt.id
                      ? "border-[#e35214] bg-orange-50/90 text-[#c2410c] ring-1 ring-orange-300"
                      : "border-stone-200/80 bg-white/75 text-stone-700 hover:bg-white"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-stone-700">Allergies (strictly blocked)</label>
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

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50/90 p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <button type="submit" disabled={submitting} className="btn-primary w-full">
            {submitting ? "Creating Account..." : "Create Account & Start Ordering"}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-stone-600">
          Already registered?{" "}
          <Link href="/login" className="font-semibold text-[#c2410c] hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
