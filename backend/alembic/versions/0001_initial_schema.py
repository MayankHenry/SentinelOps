"""initial schema: users, incidents, agent_steps, actions_taken, deploys

Revision ID: 0001
Revises:
Create Date: 2026-07-13

This migration reproduces exactly what Day 1's schema.sql created by
hand. From this point forward, Alembic — not schema.sql — owns the
schema. schema.sql stays in the repo as a Day-1 historical reference
only; it's no longer executed against the database (see docker-compose.yml).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')

    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            primary_key=True,
        ),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(50), nullable=False, server_default="viewer"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("email"),
    )

    op.create_table(
        "incidents",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            primary_key=True,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("severity", sa.String(20), nullable=False, server_default="medium"),
        sa.Column("status", sa.String(30), nullable=False, server_default="open"),
        sa.Column("detected_metric", sa.String(100)),
        sa.Column("detected_value", sa.Float()),
        sa.Column("baseline_value", sa.Float()),
        sa.Column("root_cause_hypothesis", sa.Text()),
        sa.Column("confidence_score", sa.Float()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
    )
    op.create_index("idx_incidents_status", "incidents", ["status"])
    op.create_index(
        "idx_incidents_created_at", "incidents", [sa.text("created_at DESC")]
    )

    op.create_table(
        "agent_steps",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            primary_key=True,
        ),
        sa.Column(
            "incident_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("incidents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("step_number", sa.Integer(), nullable=False),
        sa.Column("tool_name", sa.String(100), nullable=False),
        sa.Column("tool_input", postgresql.JSONB()),
        sa.Column("tool_output", postgresql.JSONB()),
        sa.Column("reasoning", sa.Text()),
        sa.Column("status", sa.String(20), nullable=False, server_default="success"),
        sa.Column("error_message", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "idx_agent_steps_incident_id", "agent_steps", ["incident_id", "step_number"]
    )

    op.create_table(
        "actions_taken",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            primary_key=True,
        ),
        sa.Column(
            "incident_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("incidents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("action_type", sa.String(50), nullable=False),
        sa.Column("action_params", postgresql.JSONB()),
        sa.Column("proposed_by", sa.String(50), nullable=False, server_default="agent"),
        sa.Column(
            "status", sa.String(30), nullable=False, server_default="pending_approval"
        ),
        sa.Column(
            "approved_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id")
        ),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("result", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("idx_actions_taken_incident_id", "actions_taken", ["incident_id"])
    op.create_index("idx_actions_taken_status", "actions_taken", ["status"])

    op.create_table(
        "deploys",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("uuid_generate_v4()"),
            primary_key=True,
        ),
        sa.Column("service_name", sa.String(100), nullable=False),
        sa.Column("version", sa.String(50), nullable=False),
        sa.Column("deployed_by", sa.String(100)),
        sa.Column(
            "deployed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("commit_sha", sa.String(40)),
    )
    op.create_index(
        "idx_deploys_service_time", "deploys", ["service_name", sa.text("deployed_at DESC")]
    )

    # Seed data — same as Day 1's schema.sql, for continuity in local dev
    op.execute(
        """
        INSERT INTO incidents (title, description, severity, status, detected_metric, detected_value, baseline_value)
        VALUES (
            'Seed incident — checkout-service error spike',
            'Placeholder incident inserted by the initial migration for smoke testing.',
            'high', 'open', 'error_rate', 0.18, 0.02
        )
        """
    )


def downgrade() -> None:
    op.drop_table("deploys")
    op.drop_table("actions_taken")
    op.drop_table("agent_steps")
    op.drop_index("idx_incidents_created_at", table_name="incidents")
    op.drop_index("idx_incidents_status", table_name="incidents")
    op.drop_table("incidents")
    op.drop_table("users")
