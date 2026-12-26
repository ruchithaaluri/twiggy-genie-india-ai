"""
Data-driven Pan-India city directory and live database availability service.

Never fabricates restaurant availability: restaurant counts and active hub flags are
computed dynamically from the `restaurants` table, while unsupported cities return
accurate nearest active hubs computed via Haversine distance.
"""

from __future__ import annotations

import math
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.catalog import Restaurant

# Authoritative state-grouped directory of Indian cities with real geographic coordinates (lat, lng).
INDIAN_CITIES_BY_STATE: list[tuple[str, list[tuple[str, float, float]]]] = [
    (
        "Andhra Pradesh",
        [
            ("Visakhapatnam", 17.6868, 83.2185),
            ("Vijayawada", 16.5062, 80.6480),
            ("Guntur", 16.3067, 80.4365),
            ("Tirupati", 13.6288, 79.4192),
            ("Nellore", 14.4426, 79.9865),
            ("Kakinada", 16.9891, 82.2475),
        ],
    ),
    (
        "Telangana",
        [
            ("Hyderabad", 17.3850, 78.4867),
            ("Warangal", 17.9689, 79.5941),
            ("Karimnagar", 18.4386, 79.1288),
        ],
    ),
    (
        "Karnataka",
        [
            ("Bengaluru", 12.9716, 77.5946),
            ("Mysuru", 12.2958, 76.6394),
            ("Mangaluru", 12.9141, 74.8560),
            ("Hubballi", 15.3647, 75.1240),
        ],
    ),
    (
        "Tamil Nadu",
        [
            ("Chennai", 13.0827, 80.2707),
            ("Coimbatore", 11.0168, 76.9558),
            ("Madurai", 9.9252, 78.1198),
            ("Tiruchirappalli", 10.7905, 78.7047),
        ],
    ),
    (
        "Kerala",
        [
            ("Kochi", 9.9312, 76.2673),
            ("Thiruvananthapuram", 8.5241, 76.9366),
            ("Kozhikode", 11.2588, 75.7804),
            ("Thrissur", 10.5276, 76.2144),
        ],
    ),
    (
        "Maharashtra",
        [
            ("Mumbai", 19.0760, 72.8777),
            ("Pune", 18.5204, 73.8567),
            ("Nagpur", 21.1458, 79.0882),
            ("Nashik", 19.9975, 73.7898),
            ("Thane", 19.2183, 72.9781),
        ],
    ),
    (
        "Delhi NCR",
        [
            ("Delhi", 28.6139, 77.2090),
            ("New Delhi", 28.6139, 77.2090),
            ("Gurugram", 28.4595, 77.0266),
            ("Noida", 28.5355, 77.3910),
            ("Faridabad", 28.4089, 77.3178),
            ("Ghaziabad", 28.6692, 77.4538),
        ],
    ),
    (
        "West Bengal",
        [
            ("Kolkata", 22.5726, 88.3639),
            ("Siliguri", 26.7271, 88.3953),
        ],
    ),
    (
        "Gujarat",
        [
            ("Ahmedabad", 23.0225, 72.5714),
            ("Surat", 21.1702, 72.8311),
            ("Vadodara", 22.3072, 73.1812),
            ("Rajkot", 22.3039, 70.8022),
        ],
    ),
    (
        "Rajasthan",
        [
            ("Jaipur", 26.9124, 75.7873),
            ("Jodhpur", 26.2389, 73.0243),
            ("Udaipur", 24.5854, 73.7125),
            ("Kota", 25.2138, 75.8648),
        ],
    ),
    (
        "Uttar Pradesh",
        [
            ("Lucknow", 26.8467, 80.9462),
            ("Kanpur", 26.4499, 80.3319),
            ("Varanasi", 25.3176, 82.9739),
            ("Agra", 27.1767, 78.0081),
            ("Prayagraj", 25.4358, 81.8463),
        ],
    ),
    (
        "Madhya Pradesh",
        [
            ("Indore", 22.7196, 75.8577),
            ("Bhopal", 23.2599, 77.4126),
            ("Jabalpur", 23.1815, 79.9864),
        ],
    ),
    (
        "Punjab",
        [
            ("Amritsar", 31.6340, 74.8723),
            ("Ludhiana", 30.9010, 75.8573),
            ("Chandigarh", 30.7333, 76.7794),
        ],
    ),
    (
        "Odisha",
        [
            ("Bhubaneswar", 20.2961, 85.8245),
            ("Cuttack", 20.4625, 85.8830),
        ],
    ),
    (
        "Bihar",
        [
            ("Patna", 25.5941, 85.1376),
            ("Gaya", 24.7914, 85.0002),
        ],
    ),
    (
        "Assam",
        [
            ("Guwahati", 26.1445, 91.7362),
        ],
    ),
    (
        "Goa",
        [
            ("Panaji", 15.4909, 73.8278),
            ("Margao", 15.2832, 73.9862),
        ],
    ),
    (
        "Himachal Pradesh",
        [
            ("Shimla", 31.1048, 77.1734),
            ("Manali", 32.2432, 77.1892),
        ],
    ),
    (
        "Jammu and Kashmir",
        [
            ("Srinagar", 34.0837, 74.7973),
            ("Jammu", 32.7266, 74.8570),
        ],
    ),
    (
        "Uttarakhand",
        [
            ("Dehradun", 30.3165, 78.0322),
        ],
    ),
    (
        "Jharkhand",
        [
            ("Ranchi", 23.3441, 85.3096),
        ],
    ),
    (
        "Chhattisgarh",
        [
            ("Raipur", 21.2514, 81.6296),
        ],
    ),
    (
        "Puducherry (UT)",
        [
            ("Puducherry", 11.9416, 79.8083),
        ],
    ),
]

CITY_METADATA: dict[str, dict[str, Any]] = {}
for _state, _cities in INDIAN_CITIES_BY_STATE:
    for _name, _lat, _lng in _cities:
        CITY_METADATA[_name.lower()] = {
            "city": _name,
            "state": _state,
            "lat": _lat,
            "lng": _lng,
        }


def get_city_coordinates(city: str) -> tuple[float, float] | None:
    meta = CITY_METADATA.get((city or "").strip().lower())
    if meta:
        return float(meta["lat"]), float(meta["lng"])
    return None


def _distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 1)


def _db_city_stats(db: Session) -> dict[str, dict[str, Any]]:
    rows = db.execute(
        select(
            Restaurant.city,
            func.count(Restaurant.id).label("total"),
            func.avg(Restaurant.lat).label("avg_lat"),
            func.avg(Restaurant.lng).label("avg_lng"),
        ).group_by(Restaurant.city)
    ).all()

    open_rows = db.execute(
        select(Restaurant.city, func.count(Restaurant.id))
        .where(Restaurant.is_open.is_(True))
        .group_by(Restaurant.city)
    ).all()
    open_map = {r[0].strip().lower(): int(r[1]) for r in open_rows}

    stats: dict[str, dict[str, Any]] = {}
    for city_name, total, avg_lat, avg_lng in rows:
        key = city_name.strip().lower()
        stats[key] = {
            "city": city_name,
            "restaurant_count": int(total),
            "open_restaurant_count": open_map.get(key, 0),
            "lat": float(avg_lat) if avg_lat is not None else None,
            "lng": float(avg_lng) if avg_lng is not None else None,
        }
    return stats


def suggest_nearest_active_cities(db: Session, target_city: str, limit: int = 3) -> list[dict[str, Any]]:
    db_stats = _db_city_stats(db)
    active_list = [v for v in db_stats.values() if v["restaurant_count"] > 0]
    if not active_list:
        return []

    coords = get_city_coordinates(target_city)
    if coords is None:
        # Unknown city string: sort active hubs by restaurant count & name
        return sorted(
            [
                {
                    "city": item["city"],
                    "state": CITY_METADATA.get(item["city"].lower(), {}).get("state", "India"),
                    "restaurant_count": item["restaurant_count"],
                    "distance_km": None,
                }
                for item in active_list
            ],
            key=lambda x: (-x["restaurant_count"], x["city"]),
        )[:limit]

    u_lat, u_lng = coords
    scored: list[dict[str, Any]] = []
    for item in active_list:
        meta = CITY_METADATA.get(item["city"].lower())
        c_lat = meta["lat"] if meta else item["lat"]
        c_lng = meta["lng"] if meta else item["lng"]
        dist = _distance_km(u_lat, u_lng, c_lat, c_lng) if (c_lat is not None and c_lng is not None) else None
        scored.append(
            {
                "city": item["city"],
                "state": meta["state"] if meta else "India",
                "restaurant_count": item["restaurant_count"],
                "distance_km": dist,
            }
        )
    scored.sort(key=lambda x: (x["distance_km"] if x["distance_km"] is not None else 99999.0, x["city"]))
    return scored[:limit]


def get_cities_catalog(db: Session, query: str | None = None, selected_city: str | None = None) -> dict[str, Any]:
    db_stats = _db_city_stats(db)
    q = (query or "").strip().lower()

    states_out: list[dict[str, Any]] = []
    all_cities: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    for state_name, city_tuples in INDIAN_CITIES_BY_STATE:
        state_matches_q = q and q in state_name.lower()
        city_entries: list[dict[str, Any]] = []
        for city_name, lat, lng in city_tuples:
            key = city_name.lower()
            seen_keys.add(key)
            stat = db_stats.get(key)
            rest_count = stat["restaurant_count"] if stat else 0
            open_count = stat["open_restaurant_count"] if stat else 0
            entry = {
                "city": city_name,
                "state": state_name,
                "lat": lat,
                "lng": lng,
                "supported": rest_count > 0,
                "restaurant_count": rest_count,
                "open_restaurant_count": open_count,
            }
            all_cities.append(entry)
            if not q or q in key or state_matches_q:
                city_entries.append(entry)
        if city_entries:
            states_out.append({"state": state_name, "cities": city_entries})

    # Include any extra database cities not present in the static Indian directory
    extra_entries: list[dict[str, Any]] = []
    for key, stat in db_stats.items():
        if key not in seen_keys:
            entry = {
                "city": stat["city"],
                "state": "Other Regions",
                "lat": stat["lat"] or 20.5937,
                "lng": stat["lng"] or 78.9629,
                "supported": stat["restaurant_count"] > 0,
                "restaurant_count": stat["restaurant_count"],
                "open_restaurant_count": stat["open_restaurant_count"],
            }
            all_cities.append(entry)
            if not q or q in key:
                extra_entries.append(entry)
    if extra_entries:
        states_out.append({"state": "Other Regions", "cities": extra_entries})

    active_cities = sorted(
        [c for c in all_cities if c["supported"]],
        key=lambda c: (-c["restaurant_count"], c["city"]),
    )

    selected_info: dict[str, Any] | None = None
    if selected_city and selected_city.strip().lower() != "all":
        sel_key = selected_city.strip().lower()
        sel_stat = db_stats.get(sel_key)
        sel_meta = CITY_METADATA.get(sel_key)
        rest_count = sel_stat["restaurant_count"] if sel_stat else 0
        supported = rest_count > 0
        selected_info = {
            "city": sel_stat["city"] if sel_stat else (sel_meta["city"] if sel_meta else selected_city.strip()),
            "state": sel_meta["state"] if sel_meta else "India",
            "supported": supported,
            "restaurant_count": rest_count,
            "message": (
                f"{rest_count} active partner restaurants available."
                if supported
                else f"We don't have partner restaurants onboarded in {selected_city.strip()} yet. Select a nearby active city below or browse all active hubs."
            ),
            "nearest_active_cities": [] if supported else suggest_nearest_active_cities(db, selected_city, limit=3),
        }

    return {
        "total_cities": len(all_cities),
        "active_city_count": len(active_cities),
        "total_restaurants": sum(c["restaurant_count"] for c in active_cities),
        "active_cities": active_cities,
        "states": states_out,
        "selected_city_info": selected_info,
    }
