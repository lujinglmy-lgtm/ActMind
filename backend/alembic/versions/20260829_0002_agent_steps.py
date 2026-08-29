"""Add AgentLoop step trace table."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "20260829_0002"
down_revision: str | None = "20260823_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agent_steps",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("trace_id", sa.String(64), nullable=False),
        sa.Column(
            "session_id", sa.String(64), sa.ForeignKey("sessions.id"), nullable=False
        ),
        sa.Column("agent_name", sa.String(64), nullable=False),
        sa.Column("sequence_no", sa.Integer(), nullable=False),
        sa.Column("loop_step", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(32), nullable=False),
        sa.Column("tool_name", sa.String(100)),
        sa.Column("tool_arguments", sa.JSON()),
        sa.Column("tool_result", sa.JSON()),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("error_code", sa.String(64)),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("prompt_tokens", sa.Integer()),
        sa.Column("completion_tokens", sa.Integer()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("trace_id", "sequence_no", name="uq_agent_steps_trace_sequence"),
    )
    op.create_index("ix_agent_steps_trace_id", "agent_steps", ["trace_id"])
    op.create_index("ix_agent_steps_session_id", "agent_steps", ["session_id"])
    op.create_index("ix_agent_steps_tool_name", "agent_steps", ["tool_name"])


def downgrade() -> None:
    op.drop_table("agent_steps")
