import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.models.catalog import Dish, Restaurant
from app.models.commerce import Cart, Order, OrderConfirmation, OrderEvent, OrderItem
from app.models.user import User
from app.schemas.commerce import PreviewOrderResponse
from app.services.cart_service import (
    CommerceError,
    build_cart_response,
    invalidate_user_confirmations,
)
from app.services.eta_service import is_restaurant_accepting_orders
from app.services.safety_service import HIGH_VALUE_THRESHOLD_INR, check_dish_safety

ORDER_LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CANCELLABLE_STATES = {"PLACED", "ACCEPTED"}


def _compute_cart_hash(
    user_id: str,
    restaurant_id: str,
    items: list[dict],
    total_amount: int,
    delivery_address: str,
) -> str:
    canonical = json.dumps(
        {
            "user_id": user_id,
            "restaurant_id": restaurant_id,
            "items": sorted(items, key=lambda x: x["dish_id"]),
            "total_amount": total_amount,
            "delivery_address": delivery_address.strip(),
        },
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def preview_order(
    db: Session,
    user: User,
    delivery_address: str | None = None,
) -> PreviewOrderResponse:
    cart_view = build_cart_response(db, user)
    if not cart_view.items or not cart_view.restaurant_id:
        raise CommerceError(400, "Your cart is empty. Add at least one dish before previewing.", "EMPTY_CART")

    rest = db.get(Restaurant, cart_view.restaurant_id)
    if rest is None or not is_restaurant_accepting_orders(rest.is_open, rest.open_hours):
        raise CommerceError(409, "The restaurant is closed and cannot accept orders.", "RESTAURANT_CLOSED")

    if not cart_view.diet_valid or not cart_view.allergen_valid:
        raise CommerceError(422, " ".join(cart_view.validation_errors), "SAFETY_GUARDRAIL_BLOCKED")

    effective_address = (delivery_address or user.delivery_address or "").strip()
    if len(effective_address) < 3:
        raise CommerceError(400, "A valid delivery address is required.", "INVALID_ADDRESS")

    snapshot = [
        {
            "dish_id": item.dish_id,
            "dish_name": item.dish_name,
            "veg_type": item.veg_type,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "line_total": item.line_total,
        }
        for item in cart_view.items
    ]
    cart_hash = _compute_cart_hash(
        user.id,
        cart_view.restaurant_id,
        snapshot,
        cart_view.total_amount,
        effective_address,
    )

    invalidate_user_confirmations(db, user.id)

    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=settings.confirmation_ttl_seconds)
    confirmation_id = f"CONF-{secrets.token_hex(12)}"

    conf = OrderConfirmation(
        id=confirmation_id,
        user_id=user.id,
        restaurant_id=cart_view.restaurant_id,
        cart_snapshot=snapshot,
        cart_hash=cart_hash,
        subtotal=cart_view.subtotal,
        delivery_fee=cart_view.delivery_fee,
        platform_fee=cart_view.platform_fee,
        tax=cart_view.tax,
        total_amount=cart_view.total_amount,
        estimated_eta_minutes=cart_view.estimated_eta_minutes or 25,
        delivery_address=effective_address,
        requires_high_value_reconfirm=cart_view.total_amount > HIGH_VALUE_THRESHOLD_INR,
        expires_at=expires_at,
    )
    db.add(conf)
    db.commit()

    return PreviewOrderResponse(
        confirmation_id=confirmation_id,
        user_id=user.id,
        restaurant_id=cart_view.restaurant_id,
        restaurant_name=cart_view.restaurant_name or rest.name,
        delivery_address=effective_address,
        items=cart_view.items,
        subtotal=cart_view.subtotal,
        delivery_fee=cart_view.delivery_fee,
        platform_fee=cart_view.platform_fee,
        tax=cart_view.tax,
        total_amount=cart_view.total_amount,
        estimated_eta_minutes=conf.estimated_eta_minutes,
        budget_limit=user.default_budget,
        budget_exceeded=cart_view.budget_exceeded,
        requires_high_value_reconfirm=conf.requires_high_value_reconfirm,
        high_value_threshold=HIGH_VALUE_THRESHOLD_INR,
        expires_at=expires_at,
        eta_model_note="ETA = max(dish prep_minutes) + 5 min dispatch + ceil(distance_km * 3 min/km).",
    )


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    *,
    high_value_confirmed: bool = False,
    budget_override_confirmed: bool = False,
    idempotency_key: str | None = None,
) -> Order:
    if idempotency_key:
        existing_order = db.scalar(
            select(Order)
            .options(selectinload(Order.items), selectinload(Order.events))
            .where(Order.idempotency_key == idempotency_key, Order.user_id == user.id)
        )
        if existing_order is not None:
            return existing_order

    if not confirmation_id or not confirmation_id.startswith("CONF-"):
        raise CommerceError(400, "Invalid confirmation_id. Call preview_order first.", "INVALID_CONFIRMATION")

    stmt = select(OrderConfirmation).where(OrderConfirmation.id == confirmation_id)
    if db.bind and db.bind.dialect.name != "sqlite":
        stmt = stmt.with_for_update()
    conf = db.scalar(stmt)
    if conf is None or conf.user_id != user.id:
        raise CommerceError(403, "Confirmation ID is invalid or does not belong to the authenticated user.", "INVALID_CONFIRMATION")
    if conf.used_at is not None:
        raise CommerceError(409, "Confirmation ID has already been used.", "CONFIRMATION_ALREADY_USED")
    if conf.invalidated_at is not None:
        raise CommerceError(409, "Confirmation ID was invalidated because your cart changed. Please preview again.", "CONFIRMATION_INVALIDATED")

    now = datetime.now(timezone.utc)
    if _ensure_utc(conf.expires_at) <= now:
        raise CommerceError(410, "Confirmation ID has expired. Please run preview_order again.", "CONFIRMATION_EXPIRED")

    # Verify live cart still matches the confirmation snapshot & hash
    cart_view = build_cart_response(db, user)
    if not cart_view.items or not cart_view.restaurant_id:
        raise CommerceError(400, "Cart is empty.", "EMPTY_CART")

    current_snapshot = [
        {
            "dish_id": item.dish_id,
            "dish_name": item.dish_name,
            "veg_type": item.veg_type,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "line_total": item.line_total,
        }
        for item in cart_view.items
    ]
    current_hash = _compute_cart_hash(
        user.id,
        cart_view.restaurant_id,
        current_snapshot,
        cart_view.total_amount,
        conf.delivery_address,
    )
    if current_hash != conf.cart_hash:
        conf.invalidated_at = now
        db.commit()
        raise CommerceError(409, "Cart contents or total changed after preview. Please run preview_order again.", "CART_MISMATCH")

    # Re-verify restaurant open and dish safety at placement time
    rest = db.get(Restaurant, conf.restaurant_id)
    if rest is None or not is_restaurant_accepting_orders(rest.is_open, rest.open_hours):
        raise CommerceError(409, "Restaurant is closed.", "RESTAURANT_CLOSED")

    for snap_item in conf.cart_snapshot:
        dish = db.get(Dish, snap_item["dish_id"])
        if dish is None or not dish.is_available:
            raise CommerceError(409, f"Dish '{snap_item['dish_name']}' is no longer available.", "DISH_UNAVAILABLE")
        safety = check_dish_safety(user.diet, user.allergens, dish)
        if not safety.safe:
            raise CommerceError(422, " ".join(safety.reasons), "SAFETY_GUARDRAIL_BLOCKED")

    # Guardrail 3: High-value > ₹2000 & budget safety
    if conf.requires_high_value_reconfirm and not high_value_confirmed:
        raise CommerceError(
            400,
            f"Order total ₹{conf.total_amount} exceeds ₹{HIGH_VALUE_THRESHOLD_INR}. Explicit second confirmation (high_value_confirmed=true) is required.",
            "HIGH_VALUE_CONFIRMATION_REQUIRED",
        )
    if user.default_budget is not None and conf.total_amount > user.default_budget and not budget_override_confirmed:
        raise CommerceError(
            422,
            f"Order total ₹{conf.total_amount} exceeds your budget of ₹{user.default_budget}. Explicit budget_override_confirmed=true is required.",
            "BUDGET_EXCEEDED",
        )

    # Atomic state transition: mark confirmation used, create order + items + initial event, clear cart
    conf.used_at = now
    order_id = f"ORD-{secrets.token_hex(6).upper()}"
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=rest.id,
        restaurant_name=rest.name,
        confirmation_id=conf.id,
        idempotency_key=idempotency_key,
        status="PLACED",
        delivery_address=conf.delivery_address,
        subtotal=conf.subtotal,
        delivery_fee=conf.delivery_fee,
        platform_fee=conf.platform_fee,
        tax=conf.tax,
        total_amount=conf.total_amount,
        estimated_eta_minutes=conf.estimated_eta_minutes,
    )

    try:
        db.add(order)
        db.flush()

        for snap_item in conf.cart_snapshot:
            db.add(
                OrderItem(
                    order_id=order.id,
                    dish_id=snap_item["dish_id"],
                    dish_name=snap_item["dish_name"],
                    veg_type=snap_item["veg_type"],
                    quantity=snap_item["quantity"],
                    unit_price=snap_item["unit_price"],
                    line_total=snap_item["line_total"],
                )
            )

        db.add(
            OrderEvent(
                order_id=order.id,
                status="PLACED",
                note=f"Order placed with {rest.name} (confirmation {conf.id}).",
            )
        )

        cart = db.scalar(select(Cart).options(selectinload(Cart.items)).where(Cart.user_id == user.id))
        if cart is not None:
            for ci in list(cart.items):
                db.delete(ci)
            cart.restaurant_id = None

        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if idempotency_key:
            existing_order = db.scalar(
                select(Order)
                .options(selectinload(Order.items), selectinload(Order.events))
                .where(Order.idempotency_key == idempotency_key, Order.user_id == user.id)
            )
            if existing_order is not None:
                return existing_order
        raise CommerceError(409, "Confirmation ID was already consumed by a concurrent request.", "CONFIRMATION_ALREADY_USED") from exc

    return get_order_for_user(db, user, order.id)


def get_order_for_user(db: Session, user: User, order_id: str) -> Order:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.events))
        .where(Order.id == order_id)
    )
    if order is None:
        raise CommerceError(404, f"Order '{order_id}' not found.", "ORDER_NOT_FOUND")
    if order.user_id != user.id:
        raise CommerceError(403, "You are not authorized to access this order.", "FORBIDDEN")
    return order


def list_orders_for_user(db: Session, user: User, limit: int = 50) -> list[Order]:
    return list(
        db.scalars(
            select(Order)
            .options(selectinload(Order.items), selectinload(Order.events))
            .where(Order.user_id == user.id)
            .order_by(Order.created_at.desc())
            .limit(limit)
        ).all()
    )


def cancel_order_for_user(db: Session, user: User, order_id: str, reason: str = "Cancelled by user") -> Order:
    order = get_order_for_user(db, user, order_id)
    if order.status == "CANCELLED":
        raise CommerceError(409, "Order is already cancelled.", "ALREADY_CANCELLED")
    if order.status not in CANCELLABLE_STATES:
        raise CommerceError(
            409,
            f"Order cannot be cancelled once it is in '{order.status}' state. Cancellation is only allowed in PLACED or ACCEPTED states.",
            "CANCELLATION_NOT_ALLOWED",
        )

    now = datetime.now(timezone.utc)
    order.status = "CANCELLED"
    order.cancellation_reason = reason.strip()
    order.cancelled_at = now
    db.add(
        OrderEvent(
            order_id=order.id,
            status="CANCELLED",
            note=f"Order cancelled: {order.cancellation_reason}",
        )
    )
    db.commit()
    return get_order_for_user(db, user, order.id)


def advance_order_status(db: Session, order: Order) -> Order | None:
    """Advance an active order by one step in ORDER_LIFECYCLE."""
    if order.status in ("DELIVERED", "CANCELLED"):
        return None
    try:
        idx = ORDER_LIFECYCLE.index(order.status)
    except ValueError:
        return None
    if idx + 1 >= len(ORDER_LIFECYCLE):
        return None

    next_status = ORDER_LIFECYCLE[idx + 1]
    notes = {
        "ACCEPTED": f"{order.restaurant_name} accepted your order.",
        "PREPARING": "Kitchen is preparing your dishes fresh.",
        "OUT_FOR_DELIVERY": "Delivery partner picked up your order and is on the way.",
        "DELIVERED": "Order delivered. Enjoy your meal!",
    }
    order.status = next_status
    db.add(
        OrderEvent(
            order_id=order.id,
            status=next_status,
            note=notes.get(next_status, f"Status updated to {next_status}."),
        )
    )
    db.commit()
    db.refresh(order)
    return order


def advance_all_active_orders(db: Session, min_age_seconds: int = 12) -> list[str]:
    """Called periodically by the background order simulator."""
    now = datetime.now(timezone.utc)
    active = db.scalars(
        select(Order).where(Order.status.in_(["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY"]))
    ).all()
    advanced_ids: list[str] = []
    for order in active:
        updated_at = _ensure_utc(order.updated_at)
        if (now - updated_at).total_seconds() >= min_age_seconds:
            if advance_order_status(db, order) is not None:
                advanced_ids.append(order.id)
    return advanced_ids
