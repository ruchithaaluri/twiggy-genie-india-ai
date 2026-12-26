"""Add group_orders and group_order_items tables for shared-link group ordering.

Revision ID: 0003_add_group_orders
Revises: 0002_add_performance_indexes
Create Date: 2026-12-26
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_add_group_orders"
down_revision: Union[str, None] = "0002_add_performance_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "group_orders",
        sa.Column("code", sa.String(24), primary_key=True),
        sa.Column("host_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("restaurant_id", sa.String(16), sa.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("restaurant_name", sa.String(160), nullable=False),
        sa.Column("city", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="OPEN"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_group_orders_host_user_id", "group_orders", ["host_user_id"])

    op.create_table(
        "group_order_items",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("group_code", sa.String(24), sa.ForeignKey("group_orders.code", ondelete="CASCADE"), nullable=False),
        sa.Column("contributor_name", sa.String(80), nullable=False),
        sa.Column("dish_id", sa.String(16), sa.ForeignKey("dishes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("dish_name", sa.String(160), nullable=False),
        sa.Column("veg_type", sa.String(16), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("unit_price", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_group_order_items_group_code", "group_order_items", ["group_code"])


def downgrade() -> None:
    op.drop_index("ix_group_order_items_group_code", table_name="group_order_items")
    op.drop_table("group_order_items")
    op.drop_index("ix_group_orders_host_user_id", table_name="group_orders")
    op.drop_table("group_orders")
