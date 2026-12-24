"""v0.2 SLA rules, escalation history, notifications & admin audit logs

Revision ID: 0002_v02_sla_notif_admin
Revises: 0001_v01_initial
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0002_v02_sla_notif_admin"
down_revision: str | None = "0001_v01_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


existing_user_role_enum = postgresql.ENUM(
    "CITIZEN",
    "MUNICIPAL_STAFF",
    "DEPARTMENT_SUPERVISOR",
    "MUNICIPAL_ADMIN",
    "HIGHER_OFFICIAL",
    name="user_role_enum",
    create_type=False,
)

notification_kind_enum = postgresql.ENUM(
    "COMPLAINT_SUBMITTED",
    "STATUS_UPDATED",
    "COMPLAINT_RESOLVED",
    "COMPLAINT_REJECTED",
    "STAFF_ASSIGNED",
    "SLA_APPROACHING",
    "SLA_BREACHED",
    name="notification_kind_enum",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()

    # 1. Extend existing complaint_event_type_enum with SLA_ESCALATED
    op.execute("ALTER TYPE complaint_event_type_enum ADD VALUE IF NOT EXISTS 'SLA_ESCALATED'")

    # 2. Create new notification_kind_enum
    notification_kind_enum.create(bind, checkfirst=True)

    # 3. sla_rules
    op.create_table(
        "sla_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("response_target_hours", sa.Integer(), nullable=False),
        sa.Column("resolution_target_hours", sa.Integer(), nullable=False),
        sa.Column(
            "approaching_threshold_pct",
            sa.Integer(),
            server_default="75",
            nullable=False,
        ),
        sa.Column(
            "escalate_to_supervisor",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("escalate_to_official_after_hours", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_sla_rules_category_id", "sla_rules", ["category_id"], unique=False)
    op.create_index("ix_sla_rules_department_id", "sla_rules", ["department_id"], unique=False)

    # 4. complaint_escalations
    op.create_table(
        "complaint_escalations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sla_rule_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("from_level", sa.Integer(), nullable=False),
        sa.Column("to_level", sa.Integer(), nullable=False),
        sa.Column("escalated_to_role", existing_user_role_enum, nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sla_rule_id"], ["sla_rules.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_complaint_escalations_complaint_id",
        "complaint_escalations",
        ["complaint_id"],
        unique=False,
    )
    op.create_index(
        "ix_complaint_escalations_created_at",
        "complaint_escalations",
        ["created_at"],
        unique=False,
    )

    # 5. notifications
    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recipient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("kind", notification_kind_enum, nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_read", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("email_sent", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recipient_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notifications_recipient_id", "notifications", ["recipient_id"], unique=False)
    op.create_index("ix_notifications_complaint_id", "notifications", ["complaint_id"], unique=False)
    op.create_index("ix_notifications_is_read", "notifications", ["is_read"], unique=False)
    op.create_index("ix_notifications_created_at", "notifications", ["created_at"], unique=False)

    # 6. admin_audit_logs
    op.create_table(
        "admin_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("target_type", sa.String(length=60), nullable=False),
        sa.Column("target_id", sa.String(length=64), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_admin_audit_logs_actor_id", "admin_audit_logs", ["actor_id"], unique=False)
    op.create_index("ix_admin_audit_logs_action", "admin_audit_logs", ["action"], unique=False)
    op.create_index(
        "ix_admin_audit_logs_created_at",
        "admin_audit_logs",
        ["created_at"],
        unique=False,
    )

    # 7. Add SLA columns & indexes to complaints
    op.add_column("complaints", sa.Column("sla_rule_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("complaints", sa.Column("response_due_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("complaints", sa.Column("resolution_due_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("complaints", sa.Column("first_responded_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "complaints",
        sa.Column("sla_approaching_notified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("complaints", sa.Column("sla_breached_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "complaints",
        sa.Column("escalation_level", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.create_foreign_key(
        "fk_complaints_sla_rule_id",
        "complaints",
        "sla_rules",
        ["sla_rule_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_complaints_sla_rule_id", "complaints", ["sla_rule_id"], unique=False)
    op.create_index(
        "ix_complaints_resolution_due_at",
        "complaints",
        ["resolution_due_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_complaints_resolution_due_at", table_name="complaints")
    op.drop_index("ix_complaints_sla_rule_id", table_name="complaints")
    op.drop_constraint("fk_complaints_sla_rule_id", "complaints", type_="foreignkey")
    op.drop_column("complaints", "escalation_level")
    op.drop_column("complaints", "sla_breached_at")
    op.drop_column("complaints", "sla_approaching_notified_at")
    op.drop_column("complaints", "first_responded_at")
    op.drop_column("complaints", "resolution_due_at")
    op.drop_column("complaints", "response_due_at")
    op.drop_column("complaints", "sla_rule_id")

    op.drop_index("ix_admin_audit_logs_created_at", table_name="admin_audit_logs")
    op.drop_index("ix_admin_audit_logs_action", table_name="admin_audit_logs")
    op.drop_index("ix_admin_audit_logs_actor_id", table_name="admin_audit_logs")
    op.drop_table("admin_audit_logs")

    op.drop_index("ix_notifications_created_at", table_name="notifications")
    op.drop_index("ix_notifications_is_read", table_name="notifications")
    op.drop_index("ix_notifications_complaint_id", table_name="notifications")
    op.drop_index("ix_notifications_recipient_id", table_name="notifications")
    op.drop_table("notifications")

    op.drop_index("ix_complaint_escalations_created_at", table_name="complaint_escalations")
    op.drop_index("ix_complaint_escalations_complaint_id", table_name="complaint_escalations")
    op.drop_table("complaint_escalations")

    op.drop_index("ix_sla_rules_department_id", table_name="sla_rules")
    op.drop_index("ix_sla_rules_category_id", table_name="sla_rules")
    op.drop_table("sla_rules")

    notification_kind_enum.drop(op.get_bind(), checkfirst=True)
