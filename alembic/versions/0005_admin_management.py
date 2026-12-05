"""Add admin-managed restaurant and driver profiles.

Revision ID: 0005_admin_management
Revises: 0004_customer_addresses
Create Date: 2026-12-05
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0005_admin_management"
down_revision: Union[str, None] = "0004_customer_addresses"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

restaurant_status = postgresql.ENUM(
    "PENDING", "APPROVED", "REJECTED", "SUSPENDED", name="restaurantstatus", create_type=False
)
driver_approval_status = postgresql.ENUM(
    "PENDING", "APPROVED", "REJECTED", name="driverapprovalstatus", create_type=False
)


def upgrade() -> None:
    bind = op.get_bind()
    restaurant_status.create(bind, checkfirst=True)
    driver_approval_status.create(bind, checkfirst=True)

    op.create_table(
        "restaurants",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("latitude", sa.Numeric(10, 8), nullable=False),
        sa.Column("longitude", sa.Numeric(11, 8), nullable=False),
        sa.Column("image_url", sa.Text(), nullable=True),
        sa.Column("status", restaurant_status, server_default="PENDING", nullable=False),
        sa.Column("is_open", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_restaurants_owner_id", "restaurants", ["owner_id"], unique=False)
    op.create_index("ix_restaurants_status", "restaurants", ["status"], unique=False)

    op.create_table(
        "driver_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("license_number", sa.String(length=50), nullable=False),
        sa.Column("vehicle_type", sa.String(length=50), nullable=False),
        sa.Column("license_plate", sa.String(length=20), nullable=False),
        sa.Column(
            "approval_status",
            driver_approval_status,
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("is_online", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index(
        "ix_driver_profiles_approval_status",
        "driver_profiles",
        ["approval_status"],
        unique=False,
    )

    op.create_table(
        "admin_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("admin_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["admin_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_admin_logs_admin_id", "admin_logs", ["admin_id"], unique=False)
    op.create_index("ix_admin_logs_created_at", "admin_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_admin_logs_created_at", table_name="admin_logs")
    op.drop_index("ix_admin_logs_admin_id", table_name="admin_logs")
    op.drop_table("admin_logs")
    op.drop_index("ix_driver_profiles_approval_status", table_name="driver_profiles")
    op.drop_table("driver_profiles")
    op.drop_index("ix_restaurants_status", table_name="restaurants")
    op.drop_index("ix_restaurants_owner_id", table_name="restaurants")
    op.drop_table("restaurants")
    driver_approval_status.drop(op.get_bind(), checkfirst=True)
    restaurant_status.drop(op.get_bind(), checkfirst=True)
