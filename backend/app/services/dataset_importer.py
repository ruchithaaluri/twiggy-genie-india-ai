import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import DEFAULT_DATASET_DIR
from app.models.catalog import Dish, Restaurant
from app.services.regional_extension_seed import import_andhra_pradesh_extension


def import_dataset(db: Session, dataset_dir: Path | str | None = None) -> dict[str, int]:
    """
    Idempotently import all restaurants and dishes from the competition dataset,
    preserving exact IDs (R001..R120, D0001..D3000) and fields without discarding records.
    Preloads existing rows in bulk so remote PostgreSQL deploys complete in <1s.
    """
    base = Path(dataset_dir) if dataset_dir else DEFAULT_DATASET_DIR
    restaurants_path = base / "restaurants.json"
    dishes_path = base / "dishes.json"

    if not restaurants_path.exists() or not dishes_path.exists():
        raise FileNotFoundError(
            f"Dataset files not found in {base}. Expected restaurants.json and dishes.json."
        )

    restaurants_data = json.loads(restaurants_path.read_text(encoding="utf-8"))
    dishes_data = json.loads(dishes_path.read_text(encoding="utf-8"))

    existing_rests = {r.id: r for r in db.scalars(select(Restaurant)).all()}
    existing_dishes = {d.id: d for d in db.scalars(select(Dish)).all()}

    rest_inserted = 0
    rest_updated = 0
    for row in restaurants_data:
        existing = existing_rests.get(row["id"])
        desc = row.get("description", "")
        lat = float(row["lat"])
        lng = float(row["lng"])
        rating = float(row["rating"])
        is_open = bool(row["is_open"])
        price_band = int(row["price_band"])
        if existing is None:
            r_obj = Restaurant(
                id=row["id"],
                name=row["name"],
                city=row["city"],
                cuisine=row["cuisine"],
                description=desc,
                lat=lat,
                lng=lng,
                rating=rating,
                open_hours=row["open_hours"],
                is_open=is_open,
                price_band=price_band,
            )
            db.add(r_obj)
            existing_rests[r_obj.id] = r_obj
            rest_inserted += 1
        elif (
            existing.name != row["name"]
            or existing.city != row["city"]
            or existing.cuisine != row["cuisine"]
            or existing.description != desc
            or existing.lat != lat
            or existing.lng != lng
            or existing.rating != rating
            or existing.open_hours != row["open_hours"]
            or existing.is_open != is_open
            or existing.price_band != price_band
        ):
            existing.name = row["name"]
            existing.city = row["city"]
            existing.cuisine = row["cuisine"]
            existing.description = desc
            existing.lat = lat
            existing.lng = lng
            existing.rating = rating
            existing.open_hours = row["open_hours"]
            existing.is_open = is_open
            existing.price_band = price_band
            rest_updated += 1

    if rest_inserted or rest_updated:
        db.flush()

    dish_inserted = 0
    dish_updated = 0
    for row in dishes_data:
        allergens = list(row.get("allergens") or [])
        existing = existing_dishes.get(row["id"])
        jain = bool(row["jain_friendly"])
        spice = int(row["spice_level"])
        price = int(row["price"])
        prep = int(row["prep_minutes"])
        rating = float(row["rating"])
        if existing is None:
            d_obj = Dish(
                id=row["id"],
                restaurant_id=row["restaurant_id"],
                name=row["name"],
                veg_type=row["veg_type"],
                jain_friendly=jain,
                spice_level=spice,
                allergens=allergens,
                price=price,
                prep_minutes=prep,
                rating=rating,
                is_available=True,
            )
            db.add(d_obj)
            existing_dishes[d_obj.id] = d_obj
            dish_inserted += 1
        elif (
            existing.restaurant_id != row["restaurant_id"]
            or existing.name != row["name"]
            or existing.veg_type != row["veg_type"]
            or existing.jain_friendly != jain
            or existing.spice_level != spice
            or list(existing.allergens or []) != allergens
            or existing.price != price
            or existing.prep_minutes != prep
            or existing.rating != rating
        ):
            existing.restaurant_id = row["restaurant_id"]
            existing.name = row["name"]
            existing.veg_type = row["veg_type"]
            existing.jain_friendly = jain
            existing.spice_level = spice
            existing.allergens = allergens
            existing.price = price
            existing.prep_minutes = prep
            existing.rating = rating
            dish_updated += 1

    if rest_inserted or rest_updated or dish_inserted or dish_updated:
        db.commit()
    ap_stats = import_andhra_pradesh_extension(db)
    return {
        "restaurants_total": len(restaurants_data) + ap_stats["ap_restaurants_total"],
        "restaurants_inserted": rest_inserted + ap_stats["ap_restaurants_inserted"],
        "restaurants_updated": rest_updated + ap_stats["ap_restaurants_updated"],
        "dishes_total": len(dishes_data) + ap_stats["ap_dishes_total"],
        "dishes_inserted": dish_inserted + ap_stats["ap_dishes_inserted"],
        "dishes_updated": dish_updated + ap_stats["ap_dishes_updated"],
    }
