from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AddToCartRequest(BaseModel):
    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)
    replace_cart_if_different_restaurant: bool = False


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)


class CartItemOut(BaseModel):
    id: str
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    quantity: int
    unit_price: int
    line_total: int
    prep_minutes: int
    diet_compatible: bool = True
    allergen_safe: bool = True


class CartOut(BaseModel):
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    restaurant_city: str | None = None
    restaurant_is_open: bool | None = None
    items: list[CartItemOut] = []
    item_count: int = 0
    subtotal: int = 0
    delivery_fee: int = 0
    platform_fee: int = 0
    tax: int = 0
    total_amount: int = 0
    estimated_eta_minutes: int | None = None
    diet_valid: bool = True
    allergen_valid: bool = True
    budget_limit: int | None = None
    budget_exceeded: bool = False
    requires_high_value_reconfirm: bool = False
    validation_errors: list[str] = []


class PreviewOrderRequest(BaseModel):
    delivery_address: str | None = Field(default=None, min_length=3, max_length=500)


class PreviewOrderResponse(BaseModel):
    confirmation_id: str
    user_id: str
    restaurant_id: str
    restaurant_name: str
    delivery_address: str
    items: list[CartItemOut]
    subtotal: int
    delivery_fee: int
    platform_fee: int
    tax: int
    total_amount: int
    estimated_eta_minutes: int
    budget_limit: int | None = None
    budget_exceeded: bool = False
    requires_high_value_reconfirm: bool = False
    high_value_threshold: int = 2000
    expires_at: datetime
    eta_model_note: str


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=4, max_length=64)
    high_value_confirmed: bool = False
    budget_override_confirmed: bool = False
    idempotency_key: str | None = Field(default=None, max_length=128)


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    dish_id: str
    dish_name: str
    veg_type: str
    quantity: int
    unit_price: int
    line_total: int


class OrderEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    note: str
    created_at: datetime


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    restaurant_id: str
    restaurant_name: str
    confirmation_id: str
    status: Literal[
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
        "CANCELLED",
    ]
    delivery_address: str
    subtotal: int
    delivery_fee: int
    platform_fee: int
    tax: int
    total_amount: int
    estimated_eta_minutes: int
    cancellation_reason: str | None = None
    cancelled_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemOut] = []
    events: list[OrderEventOut] = []


class CancelOrderRequest(BaseModel):
    reason: str = Field(default="Cancelled by user", min_length=2, max_length=300)
