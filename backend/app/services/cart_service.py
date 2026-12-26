from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import Dish, Restaurant
from app.models.commerce import Cart, CartItem, OrderConfirmation
from app.models.user import User
from app.schemas.commerce import CartItemOut, CartOut
from app.services.eta_service import (
    calculate_eta_minutes,
    calculate_travel_minutes,
    get_user_coordinates,
    is_restaurant_accepting_orders,
)
from app.services.safety_service import HIGH_VALUE_THRESHOLD_INR, check_dish_safety


class CommerceError(Exception):
    def __init__(self, status_code: int, message: str, code: str = "COMMERCE_ERROR"):
        self.status_code = status_code
        self.message = message
        self.code = code
        super().__init__(message)


def calculate_cart_charges(subtotal: int) -> tuple[int, int, int, int]:
    """
    Transparent server-side charge calculation:
    - delivery_fee: ₹20 (₹0 for orders >= ₹499)
    - platform_fee: ₹5
    - tax: 5% GST rounded to nearest rupee
    """
    if subtotal <= 0:
        return 0, 0, 0, 0
    delivery_fee = 0 if subtotal >= 499 else 20
    platform_fee = 5
    tax = round(subtotal * 0.05)
    total = subtotal + delivery_fee + platform_fee + tax
    return delivery_fee, platform_fee, tax, total


def invalidate_user_confirmations(db: Session, user_id: str) -> None:
    now = datetime.now(timezone.utc)
    db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.user_id == user_id,
            OrderConfirmation.used_at.is_(None),
            OrderConfirmation.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )


def _get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.scalar(
        select(Cart)
        .options(selectinload(Cart.items).selectinload(CartItem.dish))
        .where(Cart.user_id == user.id)
    )
    if cart is None:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.flush()
    return cart


def build_cart_response(db: Session, user: User, cart: Cart | None = None) -> CartOut:
    if cart is None:
        cart = _get_or_create_cart(db, user)

    if not cart.items or cart.restaurant_id is None:
        return CartOut(budget_limit=user.default_budget)

    rest = db.get(Restaurant, cart.restaurant_id)
    if rest is None:
        return CartOut(budget_limit=user.default_budget)

    user_lat, user_lng = get_user_coordinates(
        rest.city,
        user.lat if user.city.lower() == rest.city.lower() else None,
        user.lng if user.city.lower() == rest.city.lower() else None,
    )
    _, travel_min = calculate_travel_minutes(user_lat, user_lng, rest.lat, rest.lng)
    rest_open = is_restaurant_accepting_orders(rest.is_open, rest.open_hours)

    items_out: list[CartItemOut] = []
    subtotal = 0
    item_count = 0
    max_prep = 0
    diet_valid = True
    allergen_valid = True
    validation_errors: list[str] = []

    if not rest_open:
        validation_errors.append(f"Restaurant '{rest.name}' is currently closed and cannot accept orders.")

    for ci in cart.items:
        dish = ci.dish or db.get(Dish, ci.dish_id)
        if dish is None:
            continue
        safety = check_dish_safety(user.diet, user.allergens, dish)
        diet_ok = all("Dietary mismatch" not in r for r in safety.reasons)
        allergen_ok = all("Allergen" not in r for r in safety.reasons)
        if not diet_ok:
            diet_valid = False
        if not allergen_ok:
            allergen_valid = False
        if safety.reasons:
            validation_errors.extend(safety.reasons)
        if not dish.is_available:
            validation_errors.append(f"Dish '{dish.name}' is currently unavailable.")

        unit_price = dish.price
        line_total = unit_price * ci.quantity
        subtotal += line_total
        item_count += ci.quantity
        max_prep = max(max_prep, dish.prep_minutes)

        items_out.append(
            CartItemOut(
                id=ci.id,
                dish_id=dish.id,
                dish_name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                spice_level=dish.spice_level,
                allergens=list(dish.allergens or []),
                quantity=ci.quantity,
                unit_price=unit_price,
                line_total=line_total,
                prep_minutes=dish.prep_minutes,
                diet_compatible=diet_ok,
                allergen_safe=allergen_ok,
            )
        )

    delivery_fee, platform_fee, tax, total = calculate_cart_charges(subtotal)
    budget_exceeded = user.default_budget is not None and total > user.default_budget
    if budget_exceeded:
        validation_errors.append(
            f"Order total ₹{total} exceeds your configured budget of ₹{user.default_budget}."
        )

    return CartOut(
        restaurant_id=rest.id,
        restaurant_name=rest.name,
        restaurant_city=rest.city,
        restaurant_is_open=rest_open,
        items=items_out,
        item_count=item_count,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        platform_fee=platform_fee,
        tax=tax,
        total_amount=total,
        estimated_eta_minutes=calculate_eta_minutes(max_prep, travel_min) if items_out else None,
        diet_valid=diet_valid,
        allergen_valid=allergen_valid,
        budget_limit=user.default_budget,
        budget_exceeded=budget_exceeded,
        requires_high_value_reconfirm=total > HIGH_VALUE_THRESHOLD_INR,
        validation_errors=validation_errors,
    )


def add_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
    replace_cart_if_different_restaurant: bool = False,
) -> CartOut:
    if quantity <= 0 or quantity > 50:
        raise CommerceError(400, "Quantity must be between 1 and 50.", "INVALID_QUANTITY")

    dish = db.get(Dish, dish_id)
    if dish is None:
        raise CommerceError(404, f"Dish '{dish_id}' not found.", "DISH_NOT_FOUND")
    if not dish.is_available:
        raise CommerceError(409, f"Dish '{dish.name}' is currently unavailable.", "DISH_UNAVAILABLE")

    rest = db.get(Restaurant, dish.restaurant_id)
    if rest is None:
        raise CommerceError(404, "Restaurant for dish not found.", "RESTAURANT_NOT_FOUND")

    if not is_restaurant_accepting_orders(rest.is_open, rest.open_hours):
        raise CommerceError(
            409,
            f"Restaurant '{rest.name}' ({rest.id}) is closed and not accepting orders.",
            "RESTAURANT_CLOSED",
        )

    # Mandatory Guardrails 1 & 2 enforced on the backend before mutating the cart
    safety = check_dish_safety(user.diet, user.allergens, dish)
    if not safety.safe:
        raise CommerceError(422, " ".join(safety.reasons), "SAFETY_GUARDRAIL_BLOCKED")

    cart = _get_or_create_cart(db, user)
    if cart.restaurant_id and cart.restaurant_id != rest.id and cart.items:
        if not replace_cart_if_different_restaurant:
            existing_rest = db.get(Restaurant, cart.restaurant_id)
            existing_name = existing_rest.name if existing_rest else cart.restaurant_id
            raise CommerceError(
                409,
                f"Your cart has items from '{existing_name}'. Clear the cart or set replace_cart_if_different_restaurant=true to switch to '{rest.name}'.",
                "RESTAURANT_CONFLICT",
            )
        for existing_item in list(cart.items):
            db.delete(existing_item)
        db.flush()
        cart.items.clear()

    cart.restaurant_id = rest.id
    existing_line = next((item for item in cart.items if item.dish_id == dish.id), None)
    if existing_line is not None:
        new_qty = existing_line.quantity + quantity
        if new_qty > 50:
            raise CommerceError(400, "Total quantity per dish cannot exceed 50.", "INVALID_QUANTITY")
        existing_line.quantity = new_qty
        existing_line.unit_price = dish.price
    else:
        ci = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=quantity,
            unit_price=dish.price,
        )
        db.add(ci)

    invalidate_user_confirmations(db, user.id)
    db.commit()
    db.expire_all()
    return build_cart_response(db, user)


def update_cart_item(db: Session, user: User, dish_id: str, quantity: int) -> CartOut:
    cart = _get_or_create_cart(db, user)
    item = next((ci for ci in cart.items if ci.dish_id == dish_id), None)
    if item is None:
        raise CommerceError(404, f"Dish '{dish_id}' is not in your cart.", "ITEM_NOT_IN_CART")

    if quantity <= 0:
        db.delete(item)
        db.flush()
        remaining = [ci for ci in cart.items if ci.dish_id != dish_id]
        if not remaining:
            cart.restaurant_id = None
    else:
        if quantity > 50:
            raise CommerceError(400, "Quantity cannot exceed 50.", "INVALID_QUANTITY")
        item.quantity = quantity

    invalidate_user_confirmations(db, user.id)
    db.commit()
    db.expire_all()
    return build_cart_response(db, user)


def remove_cart_item(db: Session, user: User, dish_id: str) -> CartOut:
    return update_cart_item(db, user, dish_id, 0)


def clear_cart(db: Session, user: User) -> CartOut:
    cart = _get_or_create_cart(db, user)
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    invalidate_user_confirmations(db, user.id)
    db.commit()
    db.expire_all()
    return build_cart_response(db, user)
