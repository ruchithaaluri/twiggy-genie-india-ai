"""Add composite performance indexes.

Revision ID: 0002_add_performance_indexes
Revises: 0001_initial_schema
Create Date: 2026-12-23
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0002_add_performance_indexes"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_restaurants_city_open_rating", "restaurants", ["city", "is_open", "rating"])
    op.create_index("ix_dishes_rest_diet_price", "dishes", ["restaurant_id", "veg_type", "jain_friendly", "price"])
    op.create_index("ix_confirmations_user_active", "order_confirmations", ["user_id", "used_at", "invalidated_at"])
    op.create_index("ix_orders_user_created", "orders", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_orders_user_created", table_name="orders")
    op.drop_index("ix_confirmations_user_active", table_name="order_confirmations")
    op.drop_index("ix_dishes_rest_diet_price", table_name="dishes")
    op.drop_index("ix_restaurants_city_open_rating", table_name="restaurants")
