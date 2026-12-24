"""v0.1 initial PostgreSQL + PostGIS schema

Revision ID: 0001_v01_initial
Revises: None
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import geoalchemy2
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_v01_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


user_role_enum = postgresql.ENUM(
    "CITIZEN",
    "MUNICIPAL_STAFF",
    "DEPARTMENT_SUPERVISOR",
    "MUNICIPAL_ADMIN",
    "HIGHER_OFFICIAL",
    name="user_role_enum",
    create_type=False,
)

complaint_status_enum = postgresql.ENUM(
    "SUBMITTED",
    "UNDER_REVIEW",
    "ASSIGNED",
    "IN_PROGRESS",
    "RESOLVED",
    "REOPENED",
    "REJECTED",
    name="complaint_status_enum",
    create_type=False,
)

media_kind_enum = postgresql.ENUM(
    "REPORT_EVIDENCE",
    "RESOLUTION_EVIDENCE",
    name="media_kind_enum",
    create_type=False,
)

complaint_event_type_enum = postgresql.ENUM(
    "COMPLAINT_SUBMITTED",
    "DEPARTMENT_ROUTED",
    "STATUS_CHANGED",
    "STAFF_ASSIGNED",
    "STAFF_REASSIGNED",
    "RESOLUTION_SUBMITTED",
    "COMPLAINT_REOPENED",
    "COMPLAINT_REJECTED",
    name="complaint_event_type_enum",
    create_type=False,
)


def upgrade() -> None:
    # 1. Enable PostGIS for geospatial POINT storage & radius/hotspot queries
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    # 2. Sequence for collision-free tracking codes (e.g. LOK-2026-00001)
    op.execute("CREATE SEQUENCE IF NOT EXISTS complaint_tracking_seq START WITH 1 INCREMENT BY 1")

    # 3. Create PostgreSQL enum types safely
    bind = op.get_bind()
    user_role_enum.create(bind, checkfirst=True)
    complaint_status_enum.create(bind, checkfirst=True)
    media_kind_enum.create(bind, checkfirst=True)
    complaint_event_type_enum.create(bind, checkfirst=True)

    # 4. departments
    op.create_table(
        "departments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_departments_code", "departments", ["code"], unique=True)

    # 5. categories
    op.create_table(
        "categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("default_department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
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
        sa.ForeignKeyConstraint(
            ["default_department_id"],
            ["departments.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_categories_slug", "categories", ["slug"], unique=True)
    op.create_index(
        "ix_categories_default_department_id",
        "categories",
        ["default_department_id"],
        unique=False,
    )

    # 6. users
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", user_role_enum, nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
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
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"], unique=False)
    op.create_index("ix_users_department_id", "users", ["department_id"], unique=False)

    # 7. complaints (with PostGIS Geography POINT + GiST spatial index)
    op.create_table(
        "complaints",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tracking_code", sa.String(length=32), nullable=False),
        sa.Column("citizen_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_staff_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", complaint_status_enum, nullable=False),
        sa.Column(
            "location",
            geoalchemy2.types.Geography(
                geometry_type="POINT",
                srid=4326,
                spatial_index=False,
            ),
            nullable=False,
        ),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("address_landmark", sa.String(length=300), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["assigned_staff_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["citizen_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_complaints_tracking_code", "complaints", ["tracking_code"], unique=True)
    op.create_index("ix_complaints_citizen_id", "complaints", ["citizen_id"], unique=False)
    op.create_index("ix_complaints_category_id", "complaints", ["category_id"], unique=False)
    op.create_index("ix_complaints_department_id", "complaints", ["department_id"], unique=False)
    op.create_index(
        "ix_complaints_assigned_staff_id",
        "complaints",
        ["assigned_staff_id"],
        unique=False,
    )
    op.create_index("ix_complaints_status", "complaints", ["status"], unique=False)
    op.create_index(
        "idx_complaints_location",
        "complaints",
        ["location"],
        unique=False,
        postgresql_using="gist",
    )

    # 8. complaint_media
    op.create_table(
        "complaint_media",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("uploaded_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("media_kind", media_kind_enum, nullable=False),
        sa.Column("storage_provider", sa.String(length=30), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("file_url", sa.String(length=1000), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_complaint_media_complaint_id",
        "complaint_media",
        ["complaint_id"],
        unique=False,
    )

    # 9. complaint_assignments (append-only assignment history)
    op.create_table(
        "complaint_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_to_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["assigned_by_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["assigned_to_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_complaint_assignments_complaint_id",
        "complaint_assignments",
        ["complaint_id"],
        unique=False,
    )
    op.create_index(
        "ix_complaint_assignments_assigned_to_id",
        "complaint_assignments",
        ["assigned_to_id"],
        unique=False,
    )

    # 10. complaint_events (append-only status & audit timeline)
    op.create_table(
        "complaint_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("complaint_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_type", complaint_event_type_enum, nullable=False),
        sa.Column("from_status", complaint_status_enum, nullable=True),
        sa.Column("to_status", complaint_status_enum, nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_complaint_events_complaint_id",
        "complaint_events",
        ["complaint_id"],
        unique=False,
    )
    op.create_index(
        "ix_complaint_events_created_at",
        "complaint_events",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_complaint_events_created_at", table_name="complaint_events")
    op.drop_index("ix_complaint_events_complaint_id", table_name="complaint_events")
    op.drop_table("complaint_events")

    op.drop_index("ix_complaint_assignments_assigned_to_id", table_name="complaint_assignments")
    op.drop_index("ix_complaint_assignments_complaint_id", table_name="complaint_assignments")
    op.drop_table("complaint_assignments")

    op.drop_index("ix_complaint_media_complaint_id", table_name="complaint_media")
    op.drop_table("complaint_media")

    op.drop_index("idx_complaints_location", table_name="complaints")
    op.drop_index("ix_complaints_status", table_name="complaints")
    op.drop_index("ix_complaints_assigned_staff_id", table_name="complaints")
    op.drop_index("ix_complaints_department_id", table_name="complaints")
    op.drop_index("ix_complaints_category_id", table_name="complaints")
    op.drop_index("ix_complaints_citizen_id", table_name="complaints")
    op.drop_index("ix_complaints_tracking_code", table_name="complaints")
    op.drop_table("complaints")

    op.drop_index("ix_users_department_id", table_name="users")
    op.drop_index("ix_users_role", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    op.drop_index("ix_categories_default_department_id", table_name="categories")
    op.drop_index("ix_categories_slug", table_name="categories")
    op.drop_table("categories")

    op.drop_index("ix_departments_code", table_name="departments")
    op.drop_table("departments")

    bind = op.get_bind()
    complaint_event_type_enum.drop(bind, checkfirst=True)
    media_kind_enum.drop(bind, checkfirst=True)
    complaint_status_enum.drop(bind, checkfirst=True)
    user_role_enum.drop(bind, checkfirst=True)

    op.execute("DROP SEQUENCE IF EXISTS complaint_tracking_seq")
