"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Lock } from "lucide-react";
import { api, setStoredToken } from "@/lib/api";
import { useApp } from "@/context/AppContext";

export default function LoginPage() {
  const router = useRouter();
  const { refreshAuth } = useApp();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await api.login(email, password);
      setStoredToken(res.access_token);
      await refreshAuth();
      router.push("/chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md py-8 sm:py-12">
      <div className="glass-elevated p-6 sm:p-8">
        <div className="inline-flex items-center gap-1.5 rounded-full border border-orange-200/80 bg-orange-50/90 px-3 py-1 text-xs font-semibold text-[#c2410c]">
          <Lock className="h-3.5 w-3.5" />
          Authenticated Session
        </div>
        <h1 className="mt-3 font-display text-2xl font-bold text-stone-900">Sign in to Twiggy + Genie</h1>
        <p className="mt-1 text-sm text-stone-600">
          Your dietary rules, Pan-India city, and allergens load automatically.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-sm font-medium text-stone-700">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="input-glass mt-1 w-full"
              placeholder="you@example.com"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-stone-700">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input-glass mt-1 w-full"
              placeholder="••••••••"
            />
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50/90 p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <button type="submit" disabled={submitting} className="btn-primary w-full">
            {submitting ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-stone-600">
          New here?{" "}
          <Link href="/register" className="font-semibold text-[#c2410c] hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
