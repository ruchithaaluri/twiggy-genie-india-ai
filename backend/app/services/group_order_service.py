import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import Dish, Restaurant
from app.models.commerce import GroupOrder, GroupOrderItem
from app.models.user import User
from app.schemas.commerce import CartOut
from app.schemas.group_orders import GroupOrderItemOut, GroupOrderOut
from app.services import cart_service, catalog_service
from app.services.cart_service import CommerceError
from app.services.eta_service import is_restaurant_accepting_orders
from app.services.safety_service import check_dish_safety


def _ensure_aware(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _build_group_out(db: Session, group: GroupOrder, include_menu: bool = True) -> GroupOrderOut:
    host = db.get(User, group.host_user_id)
    if host is None:
        raise CommerceError(404, "Group order host user no longer exists.", code="HOST_NOT_FOUND")

    items_out = [
        GroupOrderItemOut(
            id=it.id,
            contributor_name=it.contributor_name,
            dish_id=it.dish_id,
            dish_name=it.dish_name,
            veg_type=it.veg_type,
            quantity=it.quantity,
            unit_price=it.unit_price,
            line_total=it.quantity * it.unit_price,
            created_at=it.created_at,
        )
        for it in group.items
    ]
    subtotal = sum(i.line_total for i in items_out)
    item_count = sum(i.quantity for i in items_out)

    safe_menu = []
    if include_menu:
        menu = catalog_service.get_restaurant_menu(db, host, group.restaurant_id, safe_only=True)
        if menu is not None:
            safe_menu = menu.dishes

    first_name = (host.name.strip().split() or ["Host"])[0]
    return GroupOrderOut(
        code=group.code,
        restaurant_id=group.restaurant_id,
        restaurant_name=group.restaurant_name,
        city=group.city,
        host_name=first_name,
        host_diet=host.diet,
        host_allergens=list(host.allergens or []),
        status=group.status,
        share_path=f"/group/{group.code}",
        expires_at=_ensure_aware(group.expires_at),
        subtotal=subtotal,
        item_count=item_count,
        items=items_out,
        safe_menu_dishes=safe_menu,
    )


def create_group_order(db: Session, host_user: User, restaurant_id: str | None = None) -> GroupOrderOut:
    target_rest_id = restaurant_id
    if not target_rest_id:
        cart = cart_service.build_cart_response(db, host_user)
        if cart.restaurant_id:
            target_rest_id = cart.restaurant_id
    if not target_rest_id:
        open_rests = catalog_service.search_restaurants(db, host_user, city=host_user.city, open_only=True, limit=1)
        if not open_rests:
            raise CommerceError(400, f"No open restaurant found in {host_user.city} to host a group order.")
        target_rest_id = open_rests[0].id

    rest = db.get(Restaurant, target_rest_id)
    if rest is None:
        raise CommerceError(404, f"Restaurant '{target_rest_id}' not found.", code="RESTAURANT_NOT_FOUND")
    if not is_restaurant_accepting_orders(rest.is_open, rest.open_hours):
        raise CommerceError(400, f"Restaurant '{rest.name}' is currently closed.", code="RESTAURANT_CLOSED")

    code = f"GRP-{secrets.token_hex(4).upper()}"
    now = datetime.now(timezone.utc)
    group = GroupOrder(
        code=code,
        host_user_id=host_user.id,
        restaurant_id=rest.id,
        restaurant_name=rest.name,
        city=rest.city,
        status="OPEN",
        expires_at=now + timedelta(hours=2),
        created_at=now,
    )
    db.add(group)
    db.flush()

    # Pre-seed items already in host's cart for the same restaurant so friends see what host picked
    cart_out = cart_service.build_cart_response(db, host_user)
    if cart_out.restaurant_id == rest.id and cart_out.items:
        for ci in cart_out.items:
            db.add(
                GroupOrderItem(
                    group_code=code,
                    contributor_name=(host_user.name.strip().split() or ["Host"])[0],
                    dish_id=ci.dish_id,
                    dish_name=ci.dish_name,
                    veg_type=ci.veg_type,
                    quantity=ci.quantity,
                    unit_price=ci.unit_price,
                )
            )
    db.commit()
    db.expire_all()

    refreshed = db.scalar(
        select(GroupOrder)
        .execution_options(populate_existing=True)
        .options(selectinload(GroupOrder.items))
        .where(GroupOrder.code == code)
    )
    return _build_group_out(db, refreshed)


def get_group_order(db: Session, code: str) -> GroupOrderOut:
    group = db.scalar(
        select(GroupOrder).options(selectinload(GroupOrder.items)).where(GroupOrder.code == code.strip().upper())
    )
    if group is None:
        raise CommerceError(404, "Group order link not found or expired.", code="GROUP_NOT_FOUND")
    if datetime.now(timezone.utc) > _ensure_aware(group.expires_at) and group.status == "OPEN":
        group.status = "EXPIRED"
        db.commit()
    return _build_group_out(db, group)


def add_item_via_shared_link(
    db: Session,
    code: str,
    contributor_name: str,
    dish_id: str,
    quantity: int = 1,
) -> GroupOrderOut:
    group = db.scalar(
        select(GroupOrder).options(selectinload(GroupOrder.items)).where(GroupOrder.code == code.strip().upper())
    )
    if group is None:
        raise CommerceError(404, "Group order link not found.", code="GROUP_NOT_FOUND")
    if datetime.now(timezone.utc) > _ensure_aware(group.expires_at):
        group.status = "EXPIRED"
        db.commit()
        raise CommerceError(400, "This group order link has expired.", code="GROUP_EXPIRED")
    if group.status != "OPEN":
        raise CommerceError(400, f"Group order is {group.status} and no longer accepting items.", code="GROUP_CLOSED")

    rest = db.get(Restaurant, group.restaurant_id)
    if rest is None or not is_restaurant_accepting_orders(rest.is_open, rest.open_hours):
        raise CommerceError(400, "Host restaurant is currently closed.", code="RESTAURANT_CLOSED")

    dish = db.get(Dish, dish_id)
    if dish is None or dish.restaurant_id != group.restaurant_id or not dish.is_available:
        raise CommerceError(400, f"Dish '{dish_id}' is not available from {group.restaurant_name}.", code="DISH_INVALID")

    host = db.get(User, group.host_user_id)
    if host is None:
        raise CommerceError(404, "Host user not found.")

    # Enforce host dietary and allergen safety even for items added by friends on shared link
    safety = check_dish_safety(host.diet, host.allergens, dish)
    if not safety.safe:
        raise CommerceError(400, "; ".join(safety.reasons), code="SAFETY_BLOCKED")

    clean_name = contributor_name.strip()[:80] or "Friend"
    existing = next(
        (it for it in group.items if it.dish_id == dish.id and it.contributor_name.lower() == clean_name.lower()),
        None,
    )
    if existing:
        existing.quantity = min(50, existing.quantity + quantity)
    else:
        db.add(
            GroupOrderItem(
                group_code=group.code,
                contributor_name=clean_name,
                dish_id=dish.id,
                dish_name=dish.name,
                veg_type=dish.veg_type,
                quantity=quantity,
                unit_price=dish.price,
            )
        )
    db.commit()
    db.expire_all()
    refreshed = db.scalar(
        select(GroupOrder)
        .execution_options(populate_existing=True)
        .options(selectinload(GroupOrder.items))
        .where(GroupOrder.code == group.code)
    )
    return _build_group_out(db, refreshed)


def sync_group_to_host_cart(db: Session, code: str, host_user: User) -> CartOut:
    group = db.scalar(
        select(GroupOrder).options(selectinload(GroupOrder.items)).where(GroupOrder.code == code.strip().upper())
    )
    if group is None:
        raise CommerceError(404, "Group order link not found.", code="GROUP_NOT_FOUND")
    if group.host_user_id != host_user.id:
        raise CommerceError(403, "Only the group order host can sync items to checkout cart.", code="FORBIDDEN")
    if not group.items:
        raise CommerceError(400, "Group order has no items yet.", code="GROUP_EMPTY")

    aggregated: dict[str, int] = {}
    for it in group.items:
        aggregated[it.dish_id] = min(50, aggregated.get(it.dish_id, 0) + it.quantity)

    # Clear existing cart once, then add each aggregated dish through standard safety-enforced cart service
    cart_service.clear_cart(db, host_user)
    last_cart = None
    for idx, (dish_id, qty) in enumerate(aggregated.items()):
        last_cart = cart_service.add_to_cart(
            db,
            host_user,
            dish_id,
            qty,
            replace_cart_if_different_restaurant=(idx == 0),
        )
    group.status = "SYNCED"
    db.commit()
    return last_cart or cart_service.build_cart_response(db, host_user)
