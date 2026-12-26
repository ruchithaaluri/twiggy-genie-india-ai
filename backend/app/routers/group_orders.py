from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models.user import User
from app.schemas.commerce import CartOut
from app.schemas.group_orders import (
    CreateGroupOrderRequest,
    GroupOrderItemAddRequest,
    GroupOrderOut,
)
from app.services.cart_service import CommerceError
from app.services.group_order_service import (
    add_item_via_shared_link,
    create_group_order,
    get_group_order,
    sync_group_to_host_cart,
)

router = APIRouter(prefix="/api/group-orders", tags=["Group Orders"])


@router.post("", response_model=GroupOrderOut, status_code=201)
def create_group(
    req: CreateGroupOrderRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return create_group_order(db, user, restaurant_id=(req.restaurant_id if req else None))
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/{code}", response_model=GroupOrderOut)
def view_group(code: str, db: Session = Depends(get_db)):
    try:
        return get_group_order(db, code)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/{code}/items", response_model=GroupOrderOut)
def add_group_item(
    code: str,
    req: GroupOrderItemAddRequest,
    db: Session = Depends(get_db),
):
    try:
        return add_item_via_shared_link(db, code, req.contributor_name, req.dish_id, req.quantity)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/{code}/sync", response_model=CartOut)
def sync_group_cart(
    code: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return sync_group_to_host_cart(db, code, user)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
