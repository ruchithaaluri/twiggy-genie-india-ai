import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app import database
from app.database import get_db
from app.deps import get_current_user
from app.models.user import User
from app.schemas.commerce import (
    AddToCartRequest,
    CancelOrderRequest,
    CartOut,
    OrderOut,
    PlaceOrderRequest,
    PreviewOrderRequest,
    PreviewOrderResponse,
    UpdateCartItemRequest,
)
from app.services.cart_service import (
    CommerceError,
    add_to_cart,
    build_cart_response,
    clear_cart,
    remove_cart_item,
    update_cart_item,
)
from app.services.order_service import (
    advance_order_status,
    cancel_order_for_user,
    get_order_for_user,
    list_orders_for_user,
    place_order,
    preview_order,
)

cart_router = APIRouter(prefix="/api/cart", tags=["Cart"])
orders_router = APIRouter(prefix="/api/orders", tags=["Orders"])


@cart_router.get("", response_model=CartOut)
def view_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_cart_response(db, user)


@cart_router.post("/items", response_model=CartOut)
def add_item(
    req: AddToCartRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return add_to_cart(
            db,
            user,
            req.dish_id,
            req.quantity,
            replace_cart_if_different_restaurant=req.replace_cart_if_different_restaurant,
        )
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@cart_router.patch("/items/{dish_id}", response_model=CartOut)
def update_item(
    dish_id: str,
    req: UpdateCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return update_cart_item(db, user, dish_id, req.quantity)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@cart_router.delete("/items/{dish_id}", response_model=CartOut)
def remove_item(
    dish_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return remove_cart_item(db, user, dish_id)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@cart_router.delete("", response_model=CartOut)
def empty_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return clear_cart(db, user)


@orders_router.post("/preview", response_model=PreviewOrderResponse)
def preview(
    req: PreviewOrderRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        addr = req.delivery_address if req else None
        return preview_order(db, user, delivery_address=addr)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@orders_router.post("", response_model=OrderOut, status_code=201)
def create_order(
    req: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        order = place_order(
            db,
            user,
            req.confirmation_id,
            high_value_confirmed=req.high_value_confirmed,
            budget_override_confirmed=req.budget_override_confirmed,
            idempotency_key=req.idempotency_key,
        )
        return OrderOut.model_validate(order)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@orders_router.get("", response_model=list[OrderOut])
def get_orders(
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = list_orders_for_user(db, user, limit=limit)
    return [OrderOut.model_validate(o) for o in orders]


@orders_router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        order = get_order_for_user(db, user, order_id)
        return OrderOut.model_validate(order)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@orders_router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: str,
    req: CancelOrderRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        reason = req.reason if req else "Cancelled by user"
        order = cancel_order_for_user(db, user, order_id, reason=reason)
        return OrderOut.model_validate(order)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@orders_router.post("/{order_id}/advance", response_model=OrderOut)
def advance_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        order = get_order_for_user(db, user, order_id)
        updated = advance_order_status(db, order)
        return OrderOut.model_validate(updated or order)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@orders_router.get("/{order_id}/stream")
async def stream_order_status(
    order_id: str,
    user: User = Depends(get_current_user),
):
    """G3: Live order tracking SSE endpoint."""
    # Verify initial ownership synchronously
    db = database.SessionLocal()
    try:
        get_order_for_user(db, user, order_id)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    finally:
        db.close()

    async def event_generator():
        last_key = None
        for _ in range(180):  # up to ~6 minutes per connection
            session = database.SessionLocal()
            try:
                order = get_order_for_user(session, user, order_id)
                payload = OrderOut.model_validate(order).model_dump(mode="json")
                key = (order.status, len(order.events))
                if key != last_key:
                    last_key = key
                    yield f"event: order_status\ndata: {json.dumps(payload)}\n\n"
                if order.status in ("DELIVERED", "CANCELLED"):
                    break
            finally:
                session.close()
            await asyncio.sleep(2)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
