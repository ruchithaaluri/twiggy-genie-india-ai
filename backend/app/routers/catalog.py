from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models.catalog import Dish, Restaurant
from app.models.user import User
from app.schemas.catalog import CitiesCatalogOut, DishOut, MenuOut, RestaurantOut, TimeOfDaySuggestionsOut
from app.services.catalog_service import (
    _build_restaurant_out,
    get_dish_detail,
    get_restaurant_menu,
    get_time_of_day_suggestions,
    search_restaurants,
)
from app.services.cities_service import get_cities_catalog
from app.services.eta_service import get_user_coordinates

router = APIRouter(prefix="/api", tags=["Catalog"])


@router.get("/cities", response_model=CitiesCatalogOut)
def list_cities(
    query: str | None = Query(default=None),
    city: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """
    Publicly accessible Pan-India city directory with live database availability counts
    and nearest active hub suggestions for cities without onboarded restaurants yet.
    """
    return get_cities_catalog(db, query=query, selected_city=city)


@router.get("/restaurants", response_model=list[RestaurantOut])
def list_restaurants(
    query: str | None = Query(default=None),
    city: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    diet: str | None = Query(default=None),
    max_price: int | None = Query(default=None, ge=1),
    min_rating: float | None = Query(default=None, ge=0.0, le=5.0),
    max_eta: int | None = Query(default=None, ge=1),
    open_only: bool = Query(default=True),
    limit: int = Query(default=25, ge=1, le=120),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return search_restaurants(
        db,
        user,
        query=query,
        city=city,
        cuisine=cuisine,
        diet=diet,
        max_price=max_price,
        min_rating=min_rating,
        max_eta=max_eta,
        open_only=open_only,
        limit=limit,
    )


@router.get("/restaurants/{restaurant_id}", response_model=RestaurantOut)
def get_restaurant(
    restaurant_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rest = db.get(Restaurant, restaurant_id)
    if rest is None:
        raise HTTPException(status_code=404, detail=f"Restaurant '{restaurant_id}' not found.")
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id == restaurant_id)).all()
    user_lat, user_lng = get_user_coordinates(
        rest.city,
        user.lat if user.city.lower() == rest.city.lower() else None,
        user.lng if user.city.lower() == rest.city.lower() else None,
    )
    return _build_restaurant_out(rest, list(dishes), user_lat, user_lng)


@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuOut)
def get_menu(
    restaurant_id: str,
    safe_only: bool = Query(default=False),
    max_price: int | None = Query(default=None, ge=1),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    max_eta: int | None = Query(default=None, ge=1),
    query: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    menu = get_restaurant_menu(
        db,
        user,
        restaurant_id,
        safe_only=safe_only,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        max_eta=max_eta,
        query=query,
    )
    if menu is None:
        raise HTTPException(status_code=404, detail=f"Restaurant '{restaurant_id}' not found.")
    return menu


@router.get("/dishes/{dish_id}", response_model=DishOut)
def get_dish(
    dish_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dish = get_dish_detail(db, user, dish_id)
    if dish is None:
        raise HTTPException(status_code=404, detail=f"Dish '{dish_id}' not found.")
    return dish


@router.get("/suggestions", response_model=TimeOfDaySuggestionsOut)
def list_time_of_day_suggestions(
    city: str | None = Query(default=None),
    limit: int = Query(default=4, ge=1, le=10),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Time-of-day (IST) smart dish suggestions filtered by user diet, allergies, and budget."""
    return get_time_of_day_suggestions(db, user, city=city, limit=limit)
