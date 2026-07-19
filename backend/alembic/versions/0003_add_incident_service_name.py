"""add service_name to incidents

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-19

The Day 4 detector needs to know which service an incident belongs to
(both to display it, and to check "is there already an open incident
for this exact service+metric pair" before opening a new one).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("incidents", sa.Column("service_name", sa.String(100), nullable=True))
    op.create_index("idx_incidents_service_name", "incidents", ["service_name"])


def downgrade() -> None:
    op.drop_index("idx_incidents_service_name", table_name="incidents")
    op.drop_column("incidents", "service_name")
