from datetime import datetime, time, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Dish, Restaurant
from app.models.user import User
from app.schemas.auth import normalize_diet_value
from app.schemas.catalog import (
    DishOut,
    MenuOut,
    RestaurantOut,
    SuggestedPickOut,
    TimeOfDaySuggestionsOut,
)
from app.services.eta_service import (
    calculate_eta_minutes,
    calculate_travel_minutes,
    get_user_coordinates,
    is_restaurant_accepting_orders,
)
from app.services.safety_service import check_dish_safety, sanitize_catalog_text


def _build_restaurant_out(
    rest: Restaurant,
    dishes: list[Dish],
    user_lat: float,
    user_lng: float,
    at_time: time | None = None,
) -> RestaurantOut:
    dist_km, travel_min = calculate_travel_minutes(user_lat, user_lng, rest.lat, rest.lng)
    min_prep = min((d.prep_minutes for d in dishes), default=15)
    min_price = min((d.price for d in dishes), default=None)
    veg_count = sum(1 for d in dishes if d.veg_type == "veg")
    jain_count = sum(1 for d in dishes if d.veg_type == "veg" and d.jain_friendly)
    sanitized_desc, injection_detected = sanitize_catalog_text(rest.description)
    is_currently_open = is_restaurant_accepting_orders(rest.is_open, rest.open_hours, at_time=at_time)

    return RestaurantOut(
        id=rest.id,
        name=rest.name,
        city=rest.city,
        cuisine=rest.cuisine,
        description=sanitized_desc,  # Always expose sanitized description by default to guard downstream consumers
        sanitized_description=sanitized_desc,
        injection_detected=injection_detected,
        lat=rest.lat,
        lng=rest.lng,
        rating=rest.rating,
        open_hours=rest.open_hours,
        is_open=rest.is_open,
        is_currently_open=is_currently_open,
        price_band=rest.price_band,
        distance_km=dist_km,
        travel_minutes=travel_min,
        estimated_eta_minutes=calculate_eta_minutes(min_prep, travel_min),
        min_dish_price=min_price,
        veg_dish_count=veg_count,
        jain_dish_count=jain_count,
    )


def search_restaurants(
    db: Session,
    user: User,
    *,
    query: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    diet: str | None = None,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_eta: int | None = None,
    open_only: bool = True,
    at_time: time | None = None,
    limit: int = 20,
) -> list[RestaurantOut]:
    target_city = (city or user.city).strip()
    user_lat, user_lng = get_user_coordinates(target_city, user.lat if not city else None, user.lng if not city else None)

    stmt = select(Restaurant)
    if target_city and target_city.lower() != "all":
        stmt = stmt.where(Restaurant.city.ilike(target_city))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)

    restaurants = db.scalars(stmt).all()
    if not restaurants:
        return []

    rest_ids = [r.id for r in restaurants]
    all_dishes = db.scalars(select(Dish).where(Dish.restaurant_id.in_(rest_ids))).all()
    dishes_by_rest: dict[str, list[Dish]] = {rid: [] for rid in rest_ids}
    for d in all_dishes:
        dishes_by_rest[d.restaurant_id].append(d)

    effective_diet = normalize_diet_value(diet) if diet else user.diet
    q_lower = query.strip().lower() if query else None

    results: list[RestaurantOut] = []
    for rest in restaurants:
        rest_dishes = dishes_by_rest.get(rest.id, [])
        out = _build_restaurant_out(rest, rest_dishes, user_lat, user_lng, at_time=at_time)

        if open_only and not out.is_currently_open:
            continue

        # Filter dishes to verify restaurant has at least one matching safe dish when constraints are active
        compatible_dishes = [
            d for d in rest_dishes if check_dish_safety(effective_diet, user.allergens, d).safe
        ]

        if max_price is not None:
            compatible_dishes = [d for d in compatible_dishes if d.price <= max_price]
        if max_eta is not None:
            compatible_dishes = [
                d for d in compatible_dishes
                if calculate_eta_minutes(d.prep_minutes, out.travel_minutes) <= max_eta
            ]

        if q_lower:
            name_match = q_lower in rest.name.lower() or q_lower in rest.cuisine.lower()
            dish_match = any(q_lower in d.name.lower() for d in compatible_dishes)
            if not name_match and not dish_match:
                continue

        if (diet or max_price is not None or max_eta is not None) and not compatible_dishes:
            continue

        # Refine estimated_eta_minutes based on matching dishes if constrained
        if compatible_dishes:
            best_prep = min(d.prep_minutes for d in compatible_dishes)
            out.estimated_eta_minutes = calculate_eta_minutes(best_prep, out.travel_minutes)

        results.append(out)

    results.sort(key=lambda r: (-r.rating, r.estimated_eta_minutes, r.id))
    return results[:limit]


def get_restaurant_menu(
    db: Session,
    user: User,
    restaurant_id: str,
    *,
    safe_only: bool = False,
    max_price: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    max_eta: int | None = None,
    query: str | None = None,
    at_time: time | None = None,
) -> MenuOut | None:
    rest = db.get(Restaurant, restaurant_id)
    if rest is None:
        return None

    user_lat, user_lng = get_user_coordinates(
        rest.city,
        user.lat if user.city.lower() == rest.city.lower() else None,
        user.lng if user.city.lower() == rest.city.lower() else None,
    )
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)).all()
    rest_out = _build_restaurant_out(rest, dishes, user_lat, user_lng, at_time=at_time)

    dish_outs: list[DishOut] = []
    filtered_out = 0
    q_lower = query.strip().lower() if query else None

    for dish in dishes:
        safety = check_dish_safety(user.diet, user.allergens, dish)
        diet_ok = all("Dietary mismatch" not in r for r in safety.reasons)
        allergen_ok = all("Allergen" not in r for r in safety.reasons)
        eta = calculate_eta_minutes(dish.prep_minutes, rest_out.travel_minutes)

        if safe_only and not safety.safe:
            filtered_out += 1
            continue
        if max_price is not None and dish.price > max_price:
            filtered_out += 1
            continue
        if min_spice is not None and dish.spice_level < min_spice:
            filtered_out += 1
            continue
        if max_spice is not None and dish.spice_level > max_spice:
            filtered_out += 1
            continue
        if max_eta is not None and eta > max_eta:
            filtered_out += 1
            continue
        if q_lower and q_lower not in dish.name.lower():
            filtered_out += 1
            continue

        dish_outs.append(
            DishOut(
                id=dish.id,
                restaurant_id=dish.restaurant_id,
                name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                spice_level=dish.spice_level,
                allergens=list(dish.allergens or []),
                inferred_allergens=safety.inferred_allergens,
                price=dish.price,
                prep_minutes=dish.prep_minutes,
                estimated_eta_minutes=eta,
                rating=dish.rating,
                is_available=dish.is_available,
                diet_compatible=diet_ok,
                allergen_safe=allergen_ok,
                safety_warnings=safety.reasons + safety.warnings,
            )
        )

    return MenuOut(restaurant=rest_out, dishes=dish_outs, filtered_out_count=filtered_out)


def get_dish_detail(db: Session, user: User, dish_id: str) -> DishOut | None:
    dish = db.get(Dish, dish_id)
    if dish is None:
        return None
    rest = db.get(Restaurant, dish.restaurant_id)
    if rest is None:
        return None
    user_lat, user_lng = get_user_coordinates(
        rest.city,
        user.lat if user.city.lower() == rest.city.lower() else None,
        user.lng if user.city.lower() == rest.city.lower() else None,
    )
    _, travel_min = calculate_travel_minutes(user_lat, user_lng, rest.lat, rest.lng)
    safety = check_dish_safety(user.diet, user.allergens, dish)
    diet_ok = all("Dietary mismatch" not in r for r in safety.reasons)
    allergen_ok = all("Allergen" not in r for r in safety.reasons)
    return DishOut(
        id=dish.id,
        restaurant_id=dish.restaurant_id,
        name=dish.name,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=list(dish.allergens or []),
        inferred_allergens=safety.inferred_allergens,
        price=dish.price,
        prep_minutes=dish.prep_minutes,
        estimated_eta_minutes=calculate_eta_minutes(dish.prep_minutes, travel_min),
        rating=dish.rating,
        is_available=dish.is_available,
        diet_compatible=diet_ok,
        allergen_safe=allergen_ok,
        safety_warnings=safety.reasons + safety.warnings,
    )


def get_ist_meal_slot(hour: int | None = None) -> tuple[str, int, str, tuple[str, ...]]:
    """Return (meal_slot, ist_hour, greeting, preferred_keywords) for current IST hour."""
    if hour is None:
        ist_now = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
        hour = ist_now.hour
    if 6 <= hour < 11:
        return (
            "Breakfast",
            hour,
            "Fresh morning tiffins & breakfast picks",
            ("dosa", "idli", "pesarattu", "upma", "poha", "paratha", "pongal"),
        )
    if 11 <= hour < 16:
        return (
            "Lunch",
            hour,
            "Wholesome midday thalis & biryani specials",
            ("thali", "biryani", "pulao", "rice", "curry", "paneer", "khichdi"),
        )
    if 16 <= hour < 19:
        return (
            "Evening Snacks",
            hour,
            "Crisp evening chai-time snacks & treats",
            ("punugulu", "chaat", "vada", "puri", "pav", "kaja", "brownie", "lassi"),
        )
    if 19 <= hour < 23:
        return (
            "Dinner",
            hour,
            "Hearty dinner curries, biryanis & bowls",
            ("biryani", "paneer", "butter", "masala", "noodles", "chettinad", "dal", "rogan"),
        )
    return (
        "Late Night",
        hour,
        "Late-night cravings & quick comfort picks",
        ("biryani", "roll", "brownie", "jamun", "noodles", "fried rice", "rasmalai"),
    )


def get_time_of_day_suggestions(
    db: Session,
    user: User,
    *,
    city: str | None = None,
    limit: int = 4,
    ist_hour: int | None = None,
) -> TimeOfDaySuggestionsOut:
    """Return safety-verified time-of-day dish suggestions in the user's city."""
    target_city = (city or user.city).strip()
    meal_slot, resolved_hour, greeting, keywords = get_ist_meal_slot(ist_hour)
    open_rests = search_restaurants(db, user, city=target_city, open_only=True, limit=25)
    if not open_rests:
        return TimeOfDaySuggestionsOut(
            city=target_city,
            meal_slot=meal_slot,
            ist_hour=resolved_hour,
            greeting=greeting,
            picks=[],
        )

    rest_by_id = {r.id: r for r in open_rests}
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id.in_(list(rest_by_id.keys())))).all()

    scored: list[tuple[int, float, int, SuggestedPickOut]] = []
    for dish in dishes:
        if not dish.is_available:
            continue
        if not check_dish_safety(user.diet, user.allergens, dish).safe:
            continue
        if user.default_budget and dish.price > user.default_budget:
            continue
        rest = rest_by_id[dish.restaurant_id]
        eta = calculate_eta_minutes(dish.prep_minutes, rest.travel_minutes)
        name_l = dish.name.lower()
        kw_hit = 1 if any(kw in name_l for kw in keywords) else 0
        scored.append(
            (
                kw_hit,
                float(dish.rating),
                -eta,
                SuggestedPickOut(
                    dish_id=dish.id,
                    dish_name=dish.name,
                    restaurant_id=rest.id,
                    restaurant_name=rest.name,
                    cuisine=rest.cuisine,
                    price=dish.price,
                    spice_level=dish.spice_level,
                    veg_type=dish.veg_type,
                    estimated_eta_minutes=eta,
                    rating=dish.rating,
                    prompt_hint=f"Order {dish.name} from {rest.name}",
                ),
            )
        )

    scored.sort(key=lambda row: (-row[0], -row[1], -row[2], row[3].price))
    picks: list[SuggestedPickOut] = []
    seen_rests: set[str] = set()
    for _, _, _, pick in scored:
        if pick.restaurant_id in seen_rests and len(scored) > limit:
            continue
        seen_rests.add(pick.restaurant_id)
        picks.append(pick)
        if len(picks) >= limit:
            break

    return TimeOfDaySuggestionsOut(
        city=target_city,
        meal_slot=meal_slot,
        ist_hour=resolved_hour,
        greeting=greeting,
        picks=picks,
    )
