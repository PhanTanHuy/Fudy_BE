"""Seed the built-in account roles.

Revision ID: 0002_seed_default_roles
Revises: 0001_phone_auth
Create Date: 2026-12-05
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0002_seed_default_roles"
down_revision: Union[str, None] = "0001_phone_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "INSERT INTO roles (name) VALUES "
        "('CUSTOMER'), ('MERCHANT'), ('DRIVER'), ('ADMIN') "
        "ON CONFLICT (name) DO NOTHING"
    )


def downgrade() -> None:
    # Keep built-in roles that may already be referenced by user_roles.
    pass
