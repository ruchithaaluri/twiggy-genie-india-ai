import type {
  AuthResponse,
  Cart,
  ChatSession,
  CitiesCatalog,
  Dish,
  GroupOrder,
  MenuResponse,
  Order,
  PreviewOrderResponse,
  Restaurant,
  TimeOfDaySuggestions,
  UserProfile,
} from "@/types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

const TOKEN_KEY = "twiggy_token";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      msg = errBody.detail || errBody.message || msg;
    } catch {
      // ignore non-json error
    }
    throw new ApiError(res.status, msg);
  }

  return res.json() as Promise<T>;
}

export const api = {
  register: (payload: {
    email: string;
    password: string;
    name: string;
    delivery_address: string;
    city: string;
    diet: string;
    allergens: string[];
    default_budget: number | null;
    remember_preferences?: boolean;
  }) =>
    apiFetch<AuthResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (email: string, password: string) =>
    apiFetch<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  logout: () => apiFetch<{ status: string }>("/api/auth/logout", { method: "POST" }),

  getProfile: () => apiFetch<UserProfile>("/api/profile"),

  updateProfile: (payload: Partial<{
    name: string;
    delivery_address: string;
    city: string;
    diet: string;
    allergens: string[];
    default_budget: number | null;
    clear_budget: boolean;
    remember_preferences: boolean;
  }>) =>
    apiFetch<UserProfile>("/api/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  listRestaurants: (params: Record<string, string | number | boolean | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const q = qs.toString();
    return apiFetch<Restaurant[]>(`/api/restaurants${q ? `?${q}` : ""}`);
  },

  getRestaurant: (id: string) => apiFetch<Restaurant>(`/api/restaurants/${id}`),

  getMenu: (id: string, params: Record<string, string | number | boolean | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") qs.set(k, String(v));
    });
    const q = qs.toString();
    return apiFetch<MenuResponse>(`/api/restaurants/${id}/menu${q ? `?${q}` : ""}`);
  },

  getDish: (id: string) => apiFetch<Dish>(`/api/dishes/${id}`),

  getCart: () => apiFetch<Cart>("/api/cart"),

  addToCart: (dish_id: string, quantity = 1, replace_cart_if_different_restaurant = false) =>
    apiFetch<Cart>("/api/cart/items", {
      method: "POST",
      body: JSON.stringify({ dish_id, quantity, replace_cart_if_different_restaurant }),
    }),

  updateCartItem: (dish_id: string, quantity: number) =>
    apiFetch<Cart>(`/api/cart/items/${dish_id}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    }),

  removeCartItem: (dish_id: string) =>
    apiFetch<Cart>(`/api/cart/items/${dish_id}`, { method: "DELETE" }),

  clearCart: () => apiFetch<Cart>("/api/cart", { method: "DELETE" }),

  previewOrder: (delivery_address?: string) =>
    apiFetch<PreviewOrderResponse>("/api/orders/preview", {
      method: "POST",
      body: JSON.stringify(delivery_address ? { delivery_address } : {}),
    }),

  placeOrder: (confirmation_id: string, high_value_confirmed = false, budget_override_confirmed = false) =>
    apiFetch<Order>("/api/orders", {
      method: "POST",
      body: JSON.stringify({ confirmation_id, high_value_confirmed, budget_override_confirmed }),
    }),

  listOrders: () => apiFetch<Order[]>("/api/orders"),

  getOrder: (id: string) => apiFetch<Order>(`/api/orders/${id}`),

  cancelOrder: (id: string, reason = "Cancelled by user") =>
    apiFetch<Order>(`/api/orders/${id}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),

  advanceOrder: (id: string) =>
    apiFetch<Order>(`/api/orders/${id}/advance`, { method: "POST" }),

  listChatSessions: () => apiFetch<ChatSession[]>("/api/chat/sessions"),

  getChatSession: (id: string) => apiFetch<ChatSession>(`/api/chat/sessions/${id}`),

  getCities: (params: { query?: string; city?: string } = {}) => {
    const qs = new URLSearchParams();
    if (params.query) qs.set("query", params.query);
    if (params.city) qs.set("city", params.city);
    const q = qs.toString();
    return apiFetch<CitiesCatalog>(`/api/cities${q ? `?${q}` : ""}`);
  },

  getSuggestions: (city?: string, limit = 4) => {
    const qs = new URLSearchParams({ limit: String(limit) });
    if (city) qs.set("city", city);
    return apiFetch<TimeOfDaySuggestions>(`/api/suggestions?${qs.toString()}`);
  },

  createGroupOrder: (restaurant_id?: string) =>
    apiFetch<GroupOrder>("/api/group-orders", {
      method: "POST",
      body: JSON.stringify(restaurant_id ? { restaurant_id } : {}),
    }),

  getGroupOrder: (code: string) => apiFetch<GroupOrder>(`/api/group-orders/${encodeURIComponent(code)}`),

  addGroupOrderItem: (code: string, contributor_name: string, dish_id: string, quantity = 1) =>
    apiFetch<GroupOrder>(`/api/group-orders/${encodeURIComponent(code)}/items`, {
      method: "POST",
      body: JSON.stringify({ contributor_name, dish_id, quantity }),
    }),

  syncGroupOrderToCart: (code: string) =>
    apiFetch<Cart>(`/api/group-orders/${encodeURIComponent(code)}/sync`, {
      method: "POST",
    }),
};
