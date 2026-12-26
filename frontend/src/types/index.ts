export type DietType = "veg" | "nonveg" | "jain" | "eggetarian";

export interface UserProfile {
  id: string;
  email: string | null;
  name: string;
  delivery_address: string;
  city: string;
  lat: number | null;
  lng: number | null;
  diet: DietType;
  allergens: string[];
  default_budget: number | null;
  remember_preferences: boolean;
  is_eval_user: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  sanitized_description: string;
  injection_detected: boolean;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  is_currently_open: boolean;
  price_band: number;
  distance_km: number;
  travel_minutes: number;
  estimated_eta_minutes: number;
  min_dish_price: number | null;
  veg_dish_count: number;
  jain_dish_count: number;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  inferred_allergens: string[];
  price: number;
  prep_minutes: number;
  estimated_eta_minutes: number;
  rating: number;
  is_available: boolean;
  diet_compatible: boolean;
  allergen_safe: boolean;
  safety_warnings: string[];
}

export interface MenuResponse {
  restaurant: Restaurant;
  dishes: Dish[];
  filtered_out_count: number;
}

export interface CartItem {
  id: string;
  dish_id: string;
  dish_name: string;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  quantity: number;
  unit_price: number;
  line_total: number;
  prep_minutes: number;
  diet_compatible: boolean;
  allergen_safe: boolean;
}

export interface Cart {
  restaurant_id: string | null;
  restaurant_name: string | null;
  restaurant_city: string | null;
  restaurant_is_open: boolean | null;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  platform_fee: number;
  tax: number;
  total_amount: number;
  estimated_eta_minutes: number | null;
  diet_valid: boolean;
  allergen_valid: boolean;
  budget_limit: number | null;
  budget_exceeded: boolean;
  requires_high_value_reconfirm: boolean;
  validation_errors: string[];
}

export interface PreviewOrderResponse {
  confirmation_id: string;
  user_id: string;
  restaurant_id: string;
  restaurant_name: string;
  delivery_address: string;
  items: CartItem[];
  subtotal: number;
  delivery_fee: number;
  platform_fee: number;
  tax: number;
  total_amount: number;
  estimated_eta_minutes: number;
  budget_limit: number | null;
  budget_exceeded: boolean;
  requires_high_value_reconfirm: boolean;
  high_value_threshold: number;
  expires_at: string;
  eta_model_note: string;
}

export type OrderStatus =
  | "PLACED"
  | "ACCEPTED"
  | "PREPARING"
  | "OUT_FOR_DELIVERY"
  | "DELIVERED"
  | "CANCELLED";

export interface OrderItem {
  dish_id: string;
  dish_name: string;
  veg_type: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface OrderEvent {
  status: string;
  note: string;
  created_at: string;
}

export interface Order {
  id: string;
  user_id: string;
  restaurant_id: string;
  restaurant_name: string;
  confirmation_id: string;
  status: OrderStatus;
  delivery_address: string;
  subtotal: number;
  delivery_fee: number;
  platform_fee: number;
  tax: number;
  total_amount: number;
  estimated_eta_minutes: number;
  cancellation_reason: string | null;
  cancelled_at: string | null;
  created_at: string;
  updated_at: string;
  items: OrderItem[];
  events: OrderEvent[];
}

export interface TraceEvent {
  type: "reasoning_summary" | "tool_call" | "tool_result" | "cart_update" | "error" | "message";
  tool?: string;
  args?: Record<string, unknown>;
  status?: "running" | "success" | "blocked" | "error";
  summary?: string;
  result?: unknown;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  trace: TraceEvent[];
  created_at: string;
}

export interface ChatSession {
  id: string;
  title: string;
  pending_confirmation_id: string | null;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export interface CityEntry {
  city: string;
  state: string;
  lat: number;
  lng: number;
  supported: boolean;
  restaurant_count: number;
  open_restaurant_count: number;
}

export interface StateCities {
  state: string;
  cities: CityEntry[];
}

export interface NearestActiveCity {
  city: string;
  state: string;
  restaurant_count: number;
  distance_km: number | null;
}

export interface SelectedCityInfo {
  city: string;
  state: string;
  supported: boolean;
  restaurant_count: number;
  message: string;
  nearest_active_cities: NearestActiveCity[];
}

export interface CitiesCatalog {
  total_cities: number;
  active_city_count: number;
  total_restaurants: number;
  active_cities: CityEntry[];
  states: StateCities[];
  selected_city_info: SelectedCityInfo | null;
}

export interface SuggestedPick {
  dish_id: string;
  dish_name: string;
  restaurant_id: string;
  restaurant_name: string;
  cuisine: string;
  price: number;
  spice_level: number;
  veg_type: string;
  estimated_eta_minutes: number;
  rating: number;
  prompt_hint: string;
}

export interface TimeOfDaySuggestions {
  city: string;
  meal_slot: string;
  ist_hour: number;
  greeting: string;
  picks: SuggestedPick[];
}

export interface GroupOrderItem {
  id: string;
  contributor_name: string;
  dish_id: string;
  dish_name: string;
  veg_type: string;
  quantity: number;
  unit_price: number;
  line_total: number;
  created_at: string;
}

export interface GroupOrder {
  code: string;
  restaurant_id: string;
  restaurant_name: string;
  city: string;
  host_name: string;
  host_diet: string;
  host_allergens: string[];
  status: string;
  share_path: string;
  expires_at: string;
  subtotal: number;
  item_count: number;
  items: GroupOrderItem[];
  safe_menu_dishes: Dish[];
}
