import math
from datetime import datetime, time
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.services.cities_service import CITY_METADATA, get_city_coordinates

IST = ZoneInfo("Asia/Kolkata")

# Default active hub coordinates (derived from the Pan-India directory for backwards compatibility)
CITY_CENTERS: dict[str, tuple[float, float]] = {
    k: (float(v["lat"]), float(v["lng"]))
    for k, v in CITY_METADATA.items()
}

BASE_DISPATCH_MINUTES = 5
MINUTES_PER_KM = 3.0  # ~20 km/h urban traffic


def get_user_coordinates(city: str, lat: float | None = None, lng: float | None = None) -> tuple[float, float]:
    if lat is not None and lng is not None:
        return float(lat), float(lng)
    coords = get_city_coordinates(city)
    if coords is not None:
        return coords
    return (12.9716, 77.5946)


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def calculate_travel_minutes(
    user_lat: float,
    user_lng: float,
    rest_lat: float,
    rest_lng: float,
) -> tuple[float, int]:
    dist_km = haversine_km(user_lat, user_lng, rest_lat, rest_lng)
    travel = BASE_DISPATCH_MINUTES + math.ceil(dist_km * MINUTES_PER_KM)
    return dist_km, int(travel)


def calculate_eta_minutes(prep_minutes: int, travel_minutes: int) -> int:
    return int(prep_minutes) + int(travel_minutes)


def _parse_hhmm(value: str) -> time:
    hh, mm = value.strip().split(":")
    return time(int(hh), int(mm))


def is_within_open_hours(open_hours: str, at_time: time | None = None) -> bool:
    """
    Evaluate open_hours strings like '10:00-23:00' or overnight '18:00-02:00'.
    """
    if not open_hours or "-" not in open_hours:
        return True
    try:
        start_str, end_str = open_hours.split("-", 1)
        start_t = _parse_hhmm(start_str)
        end_t = _parse_hhmm(end_str)
    except Exception:
        return True

    now_t = at_time or datetime.now(IST).time()
    if start_t <= end_t:
        return start_t <= now_t <= end_t
    # Overnight window (e.g., 18:00-02:00)
    return now_t >= start_t or now_t <= end_t


def is_restaurant_accepting_orders(
    is_open_flag: bool,
    open_hours: str,
    at_time: time | None = None,
    enforce_hours_override: bool | None = None,
) -> bool:
    if not is_open_flag:
        return False
    enforce = get_settings().enforce_operating_hours if enforce_hours_override is None else enforce_hours_override
    if enforce or at_time is not None:
        return is_within_open_hours(open_hours, at_time=at_time)
    return True
