from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


CANONICAL_DIETS = ("veg", "nonveg", "jain", "eggetarian")


def normalize_diet_value(value: str) -> str:
    cleaned = value.strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    if cleaned in ("veg", "vegetarian"):
        return "veg"
    if cleaned in ("eggetarian", "eggeterian", "egg"):
        return "eggetarian"
    if cleaned in ("nonveg",):
        return "nonveg"
    if cleaned == "jain":
        return "jain"
    raise ValueError(
        f"Unsupported dietary preference '{value}'. Expected one of: veg, nonveg, jain, eggetarian, vegetarian."
    )


def normalize_allergen_list(values: list[str] | None) -> list[str]:
    if not values:
        return []
    aliases = {
        "peanuts": "peanut",
        "groundnut": "peanut",
        "groundnuts": "peanut",
        "tree nut": "tree_nut",
        "tree nuts": "tree_nut",
        "treenut": "tree_nut",
        "treenuts": "tree_nut",
        "nuts": "tree_nut",
        "eggs": "egg",
        "milk": "dairy",
        "lactose": "dairy",
        "wheat": "gluten",
        "soya": "soy",
        "soybean": "soy",
        "soybeans": "soy",
        "prawns": "shellfish",
        "shrimp": "shellfish",
        "crustacean": "shellfish",
    }
    normalized: list[str] = []
    for item in values:
        key = item.strip().lower()
        if not key:
            continue
        mapped = aliases.get(key, key.replace(" ", "_"))
        if mapped not in normalized:
            normalized.append(mapped)
    return normalized


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)
    delivery_address: str = Field(default="MG Road, City Center", min_length=3, max_length=500)
    city: str = Field(default="Bengaluru", min_length=2, max_length=64)
    diet: str = Field(default="veg")
    allergens: list[str] = Field(default_factory=list)
    default_budget: int | None = Field(default=None, ge=50, le=50000)
    remember_preferences: bool = True

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        return normalize_diet_value(v)

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: list[str]) -> list[str]:
        return normalize_allergen_list(v)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EvalTokenRequest(BaseModel):
    diet: str = Field(default="veg")
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru", min_length=2, max_length=64)
    budget: int | None = Field(default=None, ge=1, le=50000)
    delivery_address: str | None = Field(default=None, max_length=500)
    name: str | None = Field(default=None, max_length=120)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        return normalize_diet_value(v)

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: list[str]) -> list[str]:
        return normalize_allergen_list(v)


class EvalTokenResponse(BaseModel):
    token: str


class UserProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str | None
    name: str
    delivery_address: str
    city: str
    lat: float | None = None
    lng: float | None = None
    diet: Literal["veg", "nonveg", "jain", "eggetarian"]
    allergens: list[str]
    default_budget: int | None
    remember_preferences: bool
    is_eval_user: bool
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfileOut


class ProfileUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    delivery_address: str | None = Field(default=None, min_length=3, max_length=500)
    city: str | None = Field(default=None, min_length=2, max_length=64)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: int | None = Field(default=None, ge=50, le=50000)
    clear_budget: bool = False
    remember_preferences: bool | None = None

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return normalize_diet_value(v)

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return normalize_allergen_list(v)
