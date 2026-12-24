"""Database & PostGIS health verification script.

Run anytime from `backend/`:
    .venv\\Scripts\\python.exe -m scripts.verify_db
"""

from sqlalchemy import func, select, text

from app.db.session import SessionLocal
from app.models.category import Category
from app.models.department import Department
from app.models.sla import SlaRule
from app.models.user import User


def main() -> None:
    with SessionLocal() as db:
        postgis_version = db.scalar(text("SELECT PostGIS_Version()"))
        # Verify real meter-based geodesic distance calculation in PostGIS (~98m at lat 28.6139)
        sample_distance_m = db.scalar(
            text(
                "SELECT ST_Distance("
                "ST_GeogFromText('SRID=4326;POINT(77.2090 28.6139)'), "
                "ST_GeogFromText('SRID=4326;POINT(77.2100 28.6139)')"
                ")"
            )
        )
        tables = db.scalars(
            text(
                "SELECT tablename FROM pg_tables "
                "WHERE schemaname = 'public' AND tablename != 'spatial_ref_sys' "
                "ORDER BY tablename"
            )
        ).all()
        spatial_idx = db.scalar(
            text(
                "SELECT indexdef FROM pg_indexes "
                "WHERE schemaname = 'public' AND indexname = 'idx_complaints_location'"
            )
        )
        dept_count = db.scalar(select(func.count()).select_from(Department))
        cat_count = db.scalar(select(func.count()).select_from(Category))
        user_count = db.scalar(select(func.count()).select_from(User))
        sla_rule_count = db.scalar(select(func.count()).select_from(SlaRule))

        print(f"PostGIS version : {postgis_version}")
        print(f"Distance test   : {sample_distance_m:.2f} meters")
        print(f"App tables ({len(tables)})  : {', '.join(tables)}")
        print(f"Spatial index   : {spatial_idx}")
        print(
            f"Seeded counts   : {dept_count} departments, {cat_count} categories, "
            f"{user_count} users, {sla_rule_count} SLA rules"
        )

        expected_tables = {
            "admin_audit_logs",
            "alembic_version",
            "categories",
            "complaint_assignments",
            "complaint_escalations",
            "complaint_events",
            "complaint_media",
            "complaints",
            "departments",
            "notifications",
            "sla_rules",
            "users",
        }
        assert expected_tables.issubset(set(tables)), f"Missing tables: {expected_tables - set(tables)}"
        assert spatial_idx is not None and "USING gist" in spatial_idx, "Missing GiST spatial index!"
        assert (
            dept_count >= 3 and cat_count >= 3 and user_count >= 9 and sla_rule_count >= 4
        ), "Incomplete seed data!"
        print("\nAll PostgreSQL + PostGIS foundation checks PASSED.")


if __name__ == "__main__":
    main()
