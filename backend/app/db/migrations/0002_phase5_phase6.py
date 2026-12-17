"""Phase 5 & 6 schema extensions.

Revision ID: 0002_phase5_phase6
Revises: 0001_initial_schema
Create Date: 2024-01-15
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = "0002_phase5_phase6"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    # --- Commitments table (extended from Phase 3 commitment tracking) ---
    op.create_table(
        "commitments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("contact_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=30), server_default="active"),
        sa.Column("deadline", sa.DateTime()),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("priority", sa.Integer(), server_default="3"),
        sa.Column("category", sa.String(length=100)),
        sa.Column("source_reference", sa.String(length=500)),
        sa.Column("confidence", sa.Float(), server_default="0.5"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
    )

    # --- Meeting processing jobs ---
    op.create_table(
        "meeting_processing_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("job_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="uploaded"),
        sa.Column("error_message", sa.Text()),
        sa.Column("retry_count", sa.Integer(), server_default="0"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime()),
    )

    # --- Decisions ---
    op.create_table(
        "decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source_reference", sa.String(length=500)),
        sa.Column("confidence", sa.Float(), server_default="0.5"),
        sa.Column("review_status", sa.String(length=30), server_default="pending"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )

    # --- Action items ---
    op.create_table(
        "action_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("contact_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("commitment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("commitments.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("contacts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("deadline", sa.DateTime()),
        sa.Column("priority", sa.Integer(), server_default="3"),
        sa.Column("status", sa.String(length=30), server_default="pending"),
        sa.Column("source_reference", sa.String(length=500)),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # --- Commitment events (change history) ---
    op.create_table(
        "commitment_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("commitment_id", postgresql.String(length=36), nullable=False, index=True),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("previous_value", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("new_value", postgresql.JSONB(astext_type=sa.Text())),
        sa.Column("source_meeting_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_reference", sa.String(length=500)),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )

    # --- Follow-up drafts ---
    op.create_table(
        "followup_drafts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("contact_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("contacts.id", ondelete="CASCADE"), nullable=True, index=True),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("meetings.id", ondelete="CASCADE"), nullable=True, index=True),
        sa.Column("subject", sa.String(length=500)),
        sa.Column("body", sa.Text()),
        sa.Column("status", sa.String(length=30), server_default="draft"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # --- User meeting preferences ---
    op.create_table(
        "user_meeting_preferences",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("preference_key", sa.String(length=100), nullable=False),
        sa.Column("preference_value", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source", sa.String(length=50), server_default="manual"),
        sa.Column("confidence", sa.Float(), server_default="1.0"),
        sa.Column("user_verified", sa.Boolean(), server_default="false"),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "preference_key", name="uq_user_preference_key"),
    )

    # --- Meeting agendas ---
    op.create_table(
        "meeting_agendas",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("agenda_content", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb")),
        sa.Column("status", sa.String(length=30), server_default="draft"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    # --- Meeting agenda items ---
    op.create_table(
        "meeting_agenda_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("agenda_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("meeting_agendas.id", ondelete="CASCADE"), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.Column("source_reference", sa.String(length=500)),
        sa.Column("status", sa.String(length=30), server_default="pending"),
        sa.Column("order_index", sa.Integer(), server_default="0"),
    )

    # --- Weekly reports ---
    op.create_table(
        "weekly_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("period_start", sa.DateTime(), nullable=False),
        sa.Column("period_end", sa.DateTime(), nullable=False),
        sa.Column("report_content", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=30), server_default="generated"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )

    # --- Contact insights ---
    op.create_table(
        "contact_insights",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("contact_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("insight_type", sa.String(length=50), nullable=False),
        sa.Column("insight_content", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_reference", sa.String(length=500)),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "contact_id", "insight_type", name="uq_user_contact_insight_type"),
    )

    # Add indexes for performance
    op.create_index("ix_decisions_meeting_id", "decisions", ["meeting_id"])
    op.create_index("ix_action_items_meeting_id", "action_items", ["meeting_id"])
    op.create_index("ix_action_items_status", "action_items", ["status"])
    op.create_index("ix_action_items_deadline", "action_items", ["deadline"])
    op.create_index("ix_commitment_events_commitment_id", "commitment_events", ["commitment_id"])
    op.create_index("ix_followup_drafts_status", "followup_drafts", ["status"])
    op.create_index("ix_meeting_agendas_meeting_id", "meeting_agendas", ["meeting_id"])
    op.create_index("ix_meeting_agenda_items_agenda_id", "meeting_agenda_items", ["agenda_id"])
    op.create_index("ix_weekly_reports_user_id", "weekly_reports", ["user_id"])
    op.create_index("ix_contact_insights_contact_id", "contact_insights", ["contact_id"])


def downgrade():
    op.drop_index("ix_contact_insights_contact_id")
    op.drop_index("ix_weekly_reports_user_id")
    op.drop_index("ix_meeting_agenda_items_agenda_id")
    op.drop_index("ix_meeting_agendas_meeting_id")
    op.drop_index("ix_followup_drafts_status")
    op.drop_index("ix_commitment_events_commitment_id")
    op.drop_index("ix_action_items_deadline")
    op.drop_index("ix_action_items_status")
    op.drop_index("ix_action_items_meeting_id")
    op.drop_index("ix_decisions_meeting_id")
    op.drop_table("contact_insights")
    op.drop_table("weekly_reports")
    op.drop_table("meeting_agenda_items")
    op.drop_table("meeting_agendas")
    op.drop_table("user_meeting_preferences")
    op.drop_table("followup_drafts")
    op.drop_table("commitment_events")
    op.drop_table("action_items")
    op.drop_table("decisions")
    op.drop_table("meeting_processing_jobs")
    op.drop_table("commitments")