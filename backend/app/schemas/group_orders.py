from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.catalog import DishOut


class CreateGroupOrderRequest(BaseModel):
    restaurant_id: str | None = Field(default=None, min_length=2, max_length=16)


class GroupOrderItemAddRequest(BaseModel):
    contributor_name: str = Field(min_length=1, max_length=80)
    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=20)


class GroupOrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    contributor_name: str
    dish_id: str
    dish_name: str
    veg_type: str
    quantity: int
    unit_price: int
    line_total: int
    created_at: datetime


class GroupOrderOut(BaseModel):
    code: str
    restaurant_id: str
    restaurant_name: str
    city: str
    host_name: str
    host_diet: str
    host_allergens: list[str]
    status: str
    share_path: str
    expires_at: datetime
    subtotal: int
    item_count: int
    items: list[GroupOrderItemOut]
    safe_menu_dishes: list[DishOut] = []
