"""telemetry tables: logs, metrics

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-13

Backs the Day 3 simulated telemetry generator. Deliberately plain
Postgres tables rather than standing up Prometheus/Loki containers —
same fidelity for the Day 4 detector and Day 5 agent tools, far less
infra to fight with this early (see cut list in docs/14-day-plan.md).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "logs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            primary_key=True,
        ),
        sa.Column("service_name", sa.String(100), nullable=False),
        sa.Column("level", sa.String(20), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("idx_logs_service_name", "logs", ["service_name"])
    op.create_index(
        "idx_logs_service_time", "logs", ["service_name", sa.text("created_at DESC")]
    )
    op.create_index("idx_logs_created_at", "logs", [sa.text("created_at DESC")])

    op.create_table(
        "metrics",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            primary_key=True,
        ),
        sa.Column("service_name", sa.String(100), nullable=False),
        sa.Column("metric_name", sa.String(100), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("idx_metrics_service_name", "metrics", ["service_name"])
    op.create_index("idx_metrics_metric_name", "metrics", ["metric_name"])
    op.create_index(
        "idx_metrics_service_metric_time",
        "metrics",
        ["service_name", "metric_name", sa.text("created_at DESC")],
    )


def downgrade() -> None:
    op.drop_table("metrics")
    op.drop_table("logs")
