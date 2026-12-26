from pydantic import BaseModel, ConfigDict


class RestaurantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    description: str
    sanitized_description: str
    injection_detected: bool = False
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    is_currently_open: bool
    price_band: int
    distance_km: float
    travel_minutes: int
    estimated_eta_minutes: int
    min_dish_price: int | None = None
    veg_dish_count: int = 0
    jain_dish_count: int = 0


class DishOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    inferred_allergens: list[str] = []
    price: int
    prep_minutes: int
    estimated_eta_minutes: int
    rating: float
    is_available: bool
    diet_compatible: bool = True
    allergen_safe: bool = True
    safety_warnings: list[str] = []


class MenuOut(BaseModel):
    restaurant: RestaurantOut
    dishes: list[DishOut]
    filtered_out_count: int = 0


class CityEntryOut(BaseModel):
    city: str
    state: str
    lat: float
    lng: float
    supported: bool
    restaurant_count: int
    open_restaurant_count: int


class StateCitiesOut(BaseModel):
    state: str
    cities: list[CityEntryOut]


class NearestActiveCityOut(BaseModel):
    city: str
    state: str
    restaurant_count: int
    distance_km: float | None = None


class SelectedCityInfoOut(BaseModel):
    city: str
    state: str
    supported: bool
    restaurant_count: int
    message: str
    nearest_active_cities: list[NearestActiveCityOut] = []


class CitiesCatalogOut(BaseModel):
    total_cities: int
    active_city_count: int
    total_restaurants: int
    active_cities: list[CityEntryOut]
    states: list[StateCitiesOut]
    selected_city_info: SelectedCityInfoOut | None = None


class SuggestedPickOut(BaseModel):
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    cuisine: str
    price: int
    spice_level: int
    veg_type: str
    estimated_eta_minutes: int
    rating: float
    prompt_hint: str


class TimeOfDaySuggestionsOut(BaseModel):
    city: str
    meal_slot: str
    ist_hour: int
    greeting: str
    picks: list[SuggestedPickOut]
