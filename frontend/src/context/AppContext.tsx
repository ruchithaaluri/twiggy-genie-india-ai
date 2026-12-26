"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getStoredToken, setStoredToken } from "@/lib/api";
import type { Cart, CitiesCatalog, UserProfile } from "@/types";

interface AppContextValue {
  user: UserProfile | null;
  cart: Cart | null;
  citiesCatalog: CitiesCatalog | null;
  selectedCity: string;
  loading: boolean;
  cartDrawerOpen: boolean;
  setCartDrawerOpen: (open: boolean) => void;
  setSelectedCity: (city: string) => void;
  switchUserCity: (city: string) => Promise<void>;
  refreshCities: () => Promise<void>;
  refreshAuth: () => Promise<void>;
  refreshCart: () => Promise<void>;
  setCartDirect: (cart: Cart) => void;
  logout: () => Promise<void>;
}

const CITY_STORAGE_KEY = "twiggy_selected_city";

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [cart, setCart] = useState<Cart | null>(null);
  const [citiesCatalog, setCitiesCatalog] = useState<CitiesCatalog | null>(null);
  const [selectedCity, setSelectedCityState] = useState<string>("Bengaluru");
  const [loading, setLoading] = useState(true);
  const [cartDrawerOpen, setCartDrawerOpen] = useState(false);

  const setSelectedCity = useCallback((city: string) => {
    setSelectedCityState(city);
    if (typeof window !== "undefined" && city) {
      localStorage.setItem(CITY_STORAGE_KEY, city);
    }
  }, []);

  const refreshCities = useCallback(async () => {
    try {
      const cat = await api.getCities();
      setCitiesCatalog(cat);
    } catch {
      // ignore if backend temporarily unreachable
    }
  }, []);

  const refreshCart = useCallback(async () => {
    if (!getStoredToken()) {
      setCart(null);
      return;
    }
    try {
      const c = await api.getCart();
      setCart(c);
    } catch {
      setCart(null);
    }
  }, []);

  const refreshAuth = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setCart(null);
      if (typeof window !== "undefined") {
        const storedCity = localStorage.getItem(CITY_STORAGE_KEY);
        if (storedCity) setSelectedCityState(storedCity);
      }
      setLoading(false);
      return;
    }
    try {
      const profile = await api.getProfile();
      setUser(profile);
      setSelectedCity(profile.city);
      const c = await api.getCart();
      setCart(c);
    } catch {
      setStoredToken(null);
      setUser(null);
      setCart(null);
    } finally {
      setLoading(false);
    }
  }, [setSelectedCity]);

  const switchUserCity = useCallback(
    async (city: string) => {
      setSelectedCity(city);
      if (user && city && city.toLowerCase() !== "all") {
        try {
          const updated = await api.updateProfile({ city });
          setUser(updated);
        } catch {
          // keep local browse city even if profile update skipped
        }
      }
    },
    [user, setSelectedCity]
  );

  useEffect(() => {
    void refreshCities();
    void refreshAuth();
  }, [refreshCities, refreshAuth]);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } catch {
      // ignore if already expired
    }
    setStoredToken(null);
    setUser(null);
    setCart(null);
  }, []);

  return (
    <AppContext.Provider
      value={{
        user,
        cart,
        citiesCatalog,
        selectedCity,
        loading,
        cartDrawerOpen,
        setCartDrawerOpen,
        setSelectedCity,
        switchUserCity,
        refreshCities,
        refreshAuth,
        refreshCart,
        setCartDirect: setCart,
        logout,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used within AppProvider");
  return ctx;
}
