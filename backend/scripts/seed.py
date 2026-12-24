"""Idempotent database seed script for LOK App v0.1.

In plain words:
- Creates the 3 initial municipal departments (`SANITATION`, `ROADS`, `ELECTRICAL`).
- Creates the 3 initial civic issue categories (`garbage`, `potholes`, `streetlights`)
  and maps each one to its responsible department (FR-02.8, FR-03.5).
- Creates ready-to-use test accounts for all 5 user roles so you can immediately
  log in and test every workflow.
- Safe to run multiple times: if a record already exists, it skips creating duplicates.

Usage (from inside `backend/`):
    .venv\\Scripts\\python.exe -m scripts.seed
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.category import Category
from app.models.department import Department
from app.models.enums import UserRole
from app.models.sla import SlaRule
from app.models.user import User

DEFAULT_TEST_PASSWORD = "Password@123"

INITIAL_DEPARTMENTS = [
    {
        "code": "SANITATION",
        "name": "Sanitation & Solid Waste Department",
        "description": "Handles uncollected garbage, overflowing bins, and public waste cleanup.",
    },
    {
        "code": "ROADS",
        "name": "Roads & Public Works Department",
        "description": "Handles potholes, damaged road surfaces, and pavement repairs.",
    },
    {
        "code": "ELECTRICAL",
        "name": "Streetlighting & Electrical Department",
        "description": "Handles non-functional streetlights, broken poles, and public lighting faults.",
    },
]

INITIAL_CATEGORIES = [
    {
        "slug": "garbage",
        "name": "Garbage & Waste",
        "description": "Uncollected garbage, overflowing community bins, or illegal open dumping.",
        "department_code": "SANITATION",
    },
    {
        "slug": "potholes",
        "name": "Potholes & Damaged Roads",
        "description": "Potholes, broken asphalt, sunken manholes, or unsafe road stretches.",
        "department_code": "ROADS",
    },
    {
        "slug": "streetlights",
        "name": "Streetlights",
        "description": "Dark/broken streetlights, flickering lamps, or damaged light poles.",
        "department_code": "ELECTRICAL",
    },
]

INITIAL_TEST_USERS = [
    {
        "full_name": "Aarav Sharma (Citizen)",
        "email": "citizen@lokapp.in",
        "phone": "9000000001",
        "role": UserRole.CITIZEN,
        "department_code": None,
    },
    {
        "full_name": "Meera Verma (Sanitation Supervisor)",
        "email": "sanitation.supervisor@lokapp.in",
        "phone": "9000000002",
        "role": UserRole.DEPARTMENT_SUPERVISOR,
        "department_code": "SANITATION",
    },
    {
        "full_name": "Rohan Das (Sanitation Staff)",
        "email": "sanitation.staff@lokapp.in",
        "phone": "9000000003",
        "role": UserRole.MUNICIPAL_STAFF,
        "department_code": "SANITATION",
    },
    {
        "full_name": "Vikram Singh (Roads Supervisor)",
        "email": "roads.supervisor@lokapp.in",
        "phone": "9000000004",
        "role": UserRole.DEPARTMENT_SUPERVISOR,
        "department_code": "ROADS",
    },
    {
        "full_name": "Kiran Patel (Roads Staff)",
        "email": "roads.staff@lokapp.in",
        "phone": "9000000005",
        "role": UserRole.MUNICIPAL_STAFF,
        "department_code": "ROADS",
    },
    {
        "full_name": "Neha Gupta (Electrical Supervisor)",
        "email": "electrical.supervisor@lokapp.in",
        "phone": "9000000006",
        "role": UserRole.DEPARTMENT_SUPERVISOR,
        "department_code": "ELECTRICAL",
    },
    {
        "full_name": "Suresh Yadav (Electrical Staff)",
        "email": "electrical.staff@lokapp.in",
        "phone": "9000000007",
        "role": UserRole.MUNICIPAL_STAFF,
        "department_code": "ELECTRICAL",
    },
    {
        "full_name": "Priya Nair (Municipal Admin)",
        "email": "admin@lokapp.in",
        "phone": "9000000008",
        "role": UserRole.MUNICIPAL_ADMIN,
        "department_code": None,
    },
    {
        "full_name": "Rajesh Khanna (Higher Official)",
        "email": "official@lokapp.in",
        "phone": "9000000009",
        "role": UserRole.HIGHER_OFFICIAL,
        "department_code": None,
    },
]


def seed_database(db: Session) -> None:
    departments_by_code: dict[str, Department] = {}

    # 1. Seed Departments
    for dept_data in INITIAL_DEPARTMENTS:
        dept = db.scalar(select(Department).where(Department.code == dept_data["code"]))
        if dept is None:
            dept = Department(**dept_data)
            db.add(dept)
            db.flush()
            print(f"[CREATED] Department: {dept.code} ({dept.name})")
        else:
            print(f"[EXISTS]  Department: {dept.code}")
        departments_by_code[dept.code] = dept

    # 2. Seed Categories mapped to their default Departments
    for cat_data in INITIAL_CATEGORIES:
        cat = db.scalar(select(Category).where(Category.slug == cat_data["slug"]))
        target_dept = departments_by_code[cat_data["department_code"]]
        if cat is None:
            cat = Category(
                slug=cat_data["slug"],
                name=cat_data["name"],
                description=cat_data["description"],
                default_department_id=target_dept.id,
            )
            db.add(cat)
            db.flush()
            print(f"[CREATED] Category:   {cat.slug} -> {target_dept.code}")
        else:
            print(f"[EXISTS]  Category:   {cat.slug}")

    # 3. Seed Test Accounts across all 5 RBAC roles
    password_hash = hash_password(DEFAULT_TEST_PASSWORD)
    for user_data in INITIAL_TEST_USERS:
        legacy_email = user_data["email"].replace("@lokapp.in", "@lokapp.local")
        legacy_user = db.scalar(select(User).where(User.email == legacy_email))
        if legacy_user is not None:
            legacy_user.email = user_data["email"]
            db.flush()
            print(f"[MIGRATED] User email: {legacy_email} -> {legacy_user.email}")

        existing_user = db.scalar(select(User).where(User.email == user_data["email"]))
        dept_id = (
            departments_by_code[user_data["department_code"]].id
            if user_data["department_code"]
            else None
        )
        if existing_user is None:
            user = User(
                full_name=user_data["full_name"],
                email=user_data["email"],
                phone=user_data["phone"],
                password_hash=password_hash,
                role=user_data["role"],
                department_id=dept_id,
            )
            db.add(user)
            db.flush()
            print(f"[CREATED] User:       {user.email} ({user.role})")
        else:
            print(f"[EXISTS]  User:       {existing_user.email} ({existing_user.role})")

    # 4. Seed Default Configurable SLA Rules (v0.2 — FR-07)
    categories_by_slug = {
        cat.slug: cat for cat in db.scalars(select(Category)).all()
    }
    initial_sla_rules = [
        {
            "name": "Garbage & Waste Default SLA",
            "category_slug": "garbage",
            "response_target_hours": 4,
            "resolution_target_hours": 24,
            "approaching_threshold_pct": 75,
            "escalate_to_supervisor": True,
            "escalate_to_official_after_hours": 24,
        },
        {
            "name": "Streetlights Default SLA",
            "category_slug": "streetlights",
            "response_target_hours": 6,
            "resolution_target_hours": 36,
            "approaching_threshold_pct": 75,
            "escalate_to_supervisor": True,
            "escalate_to_official_after_hours": 24,
        },
        {
            "name": "Potholes & Roads Default SLA",
            "category_slug": "potholes",
            "response_target_hours": 12,
            "resolution_target_hours": 72,
            "approaching_threshold_pct": 75,
            "escalate_to_supervisor": True,
            "escalate_to_official_after_hours": 48,
        },
        {
            "name": "General Municipal Fallback SLA",
            "category_slug": None,
            "response_target_hours": 12,
            "resolution_target_hours": 48,
            "approaching_threshold_pct": 75,
            "escalate_to_supervisor": True,
            "escalate_to_official_after_hours": 24,
        },
    ]

    for rule_data in initial_sla_rules:
        existing_rule = db.scalar(select(SlaRule).where(SlaRule.name == rule_data["name"]))
        if existing_rule is None:
            cat_slug = rule_data["category_slug"]
            category = categories_by_slug.get(cat_slug) if cat_slug else None
            rule = SlaRule(
                name=rule_data["name"],
                category_id=category.id if category else None,
                department_id=None,
                response_target_hours=rule_data["response_target_hours"],
                resolution_target_hours=rule_data["resolution_target_hours"],
                approaching_threshold_pct=rule_data["approaching_threshold_pct"],
                escalate_to_supervisor=rule_data["escalate_to_supervisor"],
                escalate_to_official_after_hours=rule_data["escalate_to_official_after_hours"],
                is_active=True,
            )
            db.add(rule)
            db.flush()
            print(
                f"[CREATED] SLA Rule:   {rule.name} "
                f"({rule.response_target_hours}h / {rule.resolution_target_hours}h)"
            )
        else:
            print(f"[EXISTS]  SLA Rule:   {existing_rule.name}")

    db.commit()
    print("\nSeed completed successfully.")


def main() -> None:
    with SessionLocal() as db:
        seed_database(db)


if __name__ == "__main__":
    main()
