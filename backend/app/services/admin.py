"""Administrative CRUD & immutable audit logging service (v0.2 — FR-12, NFR-07)."""

import uuid
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.security import hash_password
from app.models.admin_audit import AdminAuditLog
from app.models.category import Category
from app.models.department import Department
from app.models.enums import UserRole
from app.models.sla import SlaRule
from app.models.user import User
from app.schemas.admin import (
    AdminCategoryCreate,
    AdminCategoryUpdate,
    AdminDepartmentCreate,
    AdminDepartmentUpdate,
    AdminSlaRuleCreate,
    AdminSlaRuleUpdate,
    AdminUserCreate,
    AdminUserUpdate,
)

DEPARTMENTAL_ROLES = {UserRole.MUNICIPAL_STAFF, UserRole.DEPARTMENT_SUPERVISOR}


def record_admin_audit(
    db: Session,
    *,
    actor: User,
    action: str,
    target_type: str,
    target_id: str | uuid.UUID,
    summary: str,
    metadata_json: dict[str, Any] | None = None,
) -> AdminAuditLog:
    """Append an immutable admin audit record inside the current DB transaction."""
    entry = AdminAuditLog(
        actor_id=actor.id,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        summary=summary,
        metadata_json=metadata_json,
    )
    db.add(entry)
    return entry


# ----------------------------------------------------------------------------
# Departments (FR-12.1)
# ----------------------------------------------------------------------------


def list_all_departments(db: Session) -> list[Department]:
    return list(db.scalars(select(Department).order_by(Department.name.asc())).all())


def create_department(
    db: Session,
    actor: User,
    payload: AdminDepartmentCreate,
) -> Department:
    conflict = db.scalar(
        select(Department).where(
            or_(Department.code == payload.code, Department.name == payload.name)
        )
    )
    if conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this code or name already exists.",
        )

    dept = Department(
        code=payload.code,
        name=payload.name,
        description=payload.description,
        is_active=True,
    )
    db.add(dept)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="DEPARTMENT_CREATED",
        target_type="department",
        target_id=dept.id,
        summary=f"Created department {dept.code} ({dept.name}).",
        metadata_json={"code": dept.code, "name": dept.name},
    )
    db.commit()
    db.refresh(dept)
    return dept


def update_department(
    db: Session,
    actor: User,
    department_id: uuid.UUID,
    payload: AdminDepartmentUpdate,
) -> Department:
    dept = db.scalar(select(Department).where(Department.id == department_id))
    if dept is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is not None and updates["name"] != dept.name:
        dup = db.scalar(
            select(Department).where(
                Department.name == updates["name"],
                Department.id != dept.id,
            )
        )
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another department with this name already exists.",
            )
        dept.name = updates["name"]
    if "description" in updates:
        dept.description = updates["description"]
    if "is_active" in updates and updates["is_active"] is not None:
        dept.is_active = updates["is_active"]

    db.add(dept)
    record_admin_audit(
        db,
        actor=actor,
        action="DEPARTMENT_UPDATED",
        target_type="department",
        target_id=dept.id,
        summary=f"Updated department {dept.code}.",
        metadata_json=updates,
    )
    db.commit()
    db.refresh(dept)
    return dept


# ----------------------------------------------------------------------------
# Categories & Department Mappings (FR-12.4, FR-12.5)
# ----------------------------------------------------------------------------


def _load_category(db: Session, category_id: uuid.UUID) -> Category:
    cat = db.scalar(
        select(Category)
        .options(joinedload(Category.default_department))
        .execution_options(populate_existing=True)
        .where(Category.id == category_id)
    )
    if cat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
    return cat


def list_all_categories(db: Session) -> list[Category]:
    return list(
        db.scalars(
            select(Category)
            .options(joinedload(Category.default_department))
            .order_by(Category.name.asc())
        ).all()
    )


def create_category(
    db: Session,
    actor: User,
    payload: AdminCategoryCreate,
) -> Category:
    dept = db.scalar(select(Department).where(Department.id == payload.default_department_id))
    if dept is None or not dept.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Default department must exist and be active.",
        )

    conflict = db.scalar(
        select(Category).where(
            or_(Category.slug == payload.slug, Category.name == payload.name)
        )
    )
    if conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A category with this slug or name already exists.",
        )

    cat = Category(
        slug=payload.slug,
        name=payload.name,
        description=payload.description,
        default_department_id=dept.id,
        is_active=True,
    )
    db.add(cat)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="CATEGORY_CREATED",
        target_type="category",
        target_id=cat.id,
        summary=f"Created category '{cat.name}' mapped to {dept.code}.",
        metadata_json={"slug": cat.slug, "default_department_code": dept.code},
    )
    db.commit()
    return _load_category(db, cat.id)


def update_category(
    db: Session,
    actor: User,
    category_id: uuid.UUID,
    payload: AdminCategoryUpdate,
) -> Category:
    cat = db.scalar(select(Category).where(Category.id == category_id))
    if cat is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")

    updates = payload.model_dump(exclude_unset=True)
    mapping_changed = False

    if "name" in updates and updates["name"] is not None and updates["name"] != cat.name:
        dup = db.scalar(
            select(Category).where(Category.name == updates["name"], Category.id != cat.id)
        )
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another category with this name already exists.",
            )
        cat.name = updates["name"]

    if "description" in updates:
        cat.description = updates["description"]

    if (
        "default_department_id" in updates
        and updates["default_department_id"] is not None
        and updates["default_department_id"] != cat.default_department_id
    ):
        dept = db.scalar(
            select(Department).where(Department.id == updates["default_department_id"])
        )
        if dept is None or not dept.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Target default department must exist and be active.",
            )
        cat.default_department_id = dept.id
        mapping_changed = True

    if "is_active" in updates and updates["is_active"] is not None:
        cat.is_active = updates["is_active"]

    db.add(cat)
    safe_meta = {
        k: (str(v) if isinstance(v, uuid.UUID) else v) for k, v in updates.items()
    }
    record_admin_audit(
        db,
        actor=actor,
        action="CATEGORY_MAPPING_UPDATED" if mapping_changed else "CATEGORY_UPDATED",
        target_type="category",
        target_id=cat.id,
        summary=(
            f"Remapped category '{cat.name}' to a new default department."
            if mapping_changed
            else f"Updated category '{cat.name}'."
        ),
        metadata_json=safe_meta,
    )
    db.commit()
    return _load_category(db, cat.id)


# ----------------------------------------------------------------------------
# Users, Staff Accounts & Roles (FR-12.2, FR-12.3)
# ----------------------------------------------------------------------------


def _load_user(db: Session, user_id: uuid.UUID) -> User:
    user = db.scalar(
        select(User)
        .options(joinedload(User.department))
        .execution_options(populate_existing=True)
        .where(User.id == user_id)
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return user


def _validate_role_department(
    db: Session,
    role: UserRole,
    department_id: uuid.UUID | None,
) -> uuid.UUID | None:
    if role in DEPARTMENTAL_ROLES:
        if department_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Role {role.value} requires an active department_id.",
            )
        dept = db.scalar(select(Department).where(Department.id == department_id))
        if dept is None or not dept.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected department must exist and be active.",
            )
        return dept.id
    return None


def list_users(
    db: Session,
    *,
    role: UserRole | None = None,
    department_id: uuid.UUID | None = None,
    is_active: bool | None = None,
) -> list[User]:
    stmt = select(User).options(joinedload(User.department))
    if role is not None:
        stmt = stmt.where(User.role == role)
    if department_id is not None:
        stmt = stmt.where(User.department_id == department_id)
    if is_active is not None:
        stmt = stmt.where(User.is_active.is_(is_active))
    stmt = stmt.order_by(User.created_at.desc())
    return list(db.scalars(stmt).all())


def create_managed_user(
    db: Session,
    actor: User,
    payload: AdminUserCreate,
) -> User:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    final_dept_id = _validate_role_department(db, payload.role, payload.department_id)
    user = User(
        full_name=payload.full_name,
        email=payload.email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role=payload.role,
        department_id=final_dept_id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="USER_ACCOUNT_CREATED",
        target_type="user",
        target_id=user.id,
        summary=f"Created user account {user.email} with role {user.role.value}.",
        metadata_json={
            "email": user.email,
            "role": user.role.value,
            "department_id": str(final_dept_id) if final_dept_id else None,
        },
    )
    db.commit()
    return _load_user(db, user.id)


def update_managed_user(
    db: Session,
    actor: User,
    user_id: uuid.UUID,
    payload: AdminUserUpdate,
) -> User:
    target = db.scalar(select(User).where(User.id == user_id))
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    updates = payload.model_dump(exclude_unset=True)

    # Prevent admin from locking themselves out
    if target.id == actor.id:
        if updates.get("is_active") is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot deactivate your own administrator account.",
            )
        if "role" in updates and updates["role"] is not None and updates["role"] != UserRole.MUNICIPAL_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot remove your own MUNICIPAL_ADMIN role.",
            )

    new_role = updates.get("role") if updates.get("role") is not None else target.role
    candidate_dept_id = (
        updates["department_id"] if "department_id" in updates else target.department_id
    )
    final_dept_id = _validate_role_department(db, new_role, candidate_dept_id)

    if "full_name" in updates and updates["full_name"] is not None:
        target.full_name = updates["full_name"]
    if "phone" in updates:
        target.phone = updates["phone"]
    target.role = new_role
    target.department_id = final_dept_id
    if "is_active" in updates and updates["is_active"] is not None:
        target.is_active = updates["is_active"]
    if updates.get("new_password"):
        target.password_hash = hash_password(updates["new_password"])

    db.add(target)
    safe_meta = {
        k: (str(v) if isinstance(v, uuid.UUID) else v)
        for k, v in updates.items()
        if k != "new_password"
    }
    if updates.get("new_password"):
        safe_meta["password_reset"] = True

    record_admin_audit(
        db,
        actor=actor,
        action="USER_ACCOUNT_UPDATED",
        target_type="user",
        target_id=target.id,
        summary=f"Updated user account {target.email} (role={target.role.value}, active={target.is_active}).",
        metadata_json=safe_meta,
    )
    db.commit()
    return _load_user(db, target.id)


# ----------------------------------------------------------------------------
# SLA & Escalation Rules (FR-12.6)
# ----------------------------------------------------------------------------


def _load_sla_rule(db: Session, rule_id: uuid.UUID) -> SlaRule:
    rule = db.scalar(
        select(SlaRule)
        .options(joinedload(SlaRule.category), joinedload(SlaRule.department))
        .execution_options(populate_existing=True)
        .where(SlaRule.id == rule_id)
    )
    if rule is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SLA rule not found.")
    return rule


def list_sla_rules(db: Session) -> list[SlaRule]:
    return list(
        db.scalars(
            select(SlaRule)
            .options(joinedload(SlaRule.category), joinedload(SlaRule.department))
            .order_by(SlaRule.name.asc())
        ).all()
    )


def create_sla_rule(
    db: Session,
    actor: User,
    payload: AdminSlaRuleCreate,
) -> SlaRule:
    if payload.resolution_target_hours < payload.response_target_hours:
        raise HTTPException(
            status_code=422,
            detail="resolution_target_hours must be greater than or equal to response_target_hours.",
        )
    if payload.category_id is not None and payload.department_id is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Specify either category_id OR department_id (or neither for global fallback), not both.",
        )

    if payload.category_id is not None:
        if db.scalar(select(Category).where(Category.id == payload.category_id)) is None:
            raise HTTPException(status_code=400, detail="Referenced category does not exist.")
    if payload.department_id is not None:
        if db.scalar(select(Department).where(Department.id == payload.department_id)) is None:
            raise HTTPException(status_code=400, detail="Referenced department does not exist.")

    dup_name = db.scalar(select(SlaRule).where(SlaRule.name == payload.name))
    if dup_name is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An SLA rule with this name already exists.",
        )

    if payload.is_active:
        dup_scope = db.scalar(
            select(SlaRule).where(
                SlaRule.category_id == payload.category_id,
                SlaRule.department_id == payload.department_id,
                SlaRule.is_active.is_(True),
            )
        )
        if dup_scope is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An active SLA rule already exists for this scope. Edit or deactivate it first.",
            )

    rule = SlaRule(
        name=payload.name,
        category_id=payload.category_id,
        department_id=payload.department_id,
        response_target_hours=payload.response_target_hours,
        resolution_target_hours=payload.resolution_target_hours,
        approaching_threshold_pct=payload.approaching_threshold_pct,
        escalate_to_supervisor=payload.escalate_to_supervisor,
        escalate_to_official_after_hours=payload.escalate_to_official_after_hours,
        is_active=payload.is_active,
    )
    db.add(rule)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="SLA_RULE_CREATED",
        target_type="sla_rule",
        target_id=rule.id,
        summary=(
            f"Created SLA rule '{rule.name}' "
            f"({rule.response_target_hours}h response / {rule.resolution_target_hours}h resolution)."
        ),
        metadata_json={
            "name": rule.name,
            "response_target_hours": rule.response_target_hours,
            "resolution_target_hours": rule.resolution_target_hours,
            "category_id": str(rule.category_id) if rule.category_id else None,
            "department_id": str(rule.department_id) if rule.department_id else None,
        },
    )
    db.commit()
    return _load_sla_rule(db, rule.id)


def update_sla_rule(
    db: Session,
    actor: User,
    rule_id: uuid.UUID,
    payload: AdminSlaRuleUpdate,
) -> SlaRule:
    rule = db.scalar(select(SlaRule).where(SlaRule.id == rule_id))
    if rule is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SLA rule not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is not None and updates["name"] != rule.name:
        dup = db.scalar(
            select(SlaRule).where(SlaRule.name == updates["name"], SlaRule.id != rule.id)
        )
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another SLA rule with this name already exists.",
            )
        rule.name = updates["name"]

    new_resp = (
        updates["response_target_hours"]
        if "response_target_hours" in updates and updates["response_target_hours"] is not None
        else rule.response_target_hours
    )
    new_res = (
        updates["resolution_target_hours"]
        if "resolution_target_hours" in updates and updates["resolution_target_hours"] is not None
        else rule.resolution_target_hours
    )
    if new_res < new_resp:
        raise HTTPException(
            status_code=422,
            detail="resolution_target_hours must be greater than or equal to response_target_hours.",
        )
    rule.response_target_hours = new_resp
    rule.resolution_target_hours = new_res

    if "approaching_threshold_pct" in updates and updates["approaching_threshold_pct"] is not None:
        rule.approaching_threshold_pct = updates["approaching_threshold_pct"]
    if "escalate_to_supervisor" in updates and updates["escalate_to_supervisor"] is not None:
        rule.escalate_to_supervisor = updates["escalate_to_supervisor"]
    if "escalate_to_official_after_hours" in updates:
        rule.escalate_to_official_after_hours = updates["escalate_to_official_after_hours"]
    if "is_active" in updates and updates["is_active"] is not None:
        rule.is_active = updates["is_active"]

    db.add(rule)
    record_admin_audit(
        db,
        actor=actor,
        action="SLA_RULE_UPDATED",
        target_type="sla_rule",
        target_id=rule.id,
        summary=(
            f"Updated SLA rule '{rule.name}' "
            f"({rule.response_target_hours}h response / {rule.resolution_target_hours}h resolution)."
        ),
        metadata_json=updates,
    )
    db.commit()
    return _load_sla_rule(db, rule.id)


# ----------------------------------------------------------------------------
# Audit Logs (FR-12.7)
# ----------------------------------------------------------------------------


def list_admin_audit_logs(
    db: Session,
    *,
    action: str | None = None,
    target_type: str | None = None,
    limit: int = 50,
) -> list[AdminAuditLog]:
    stmt = select(AdminAuditLog).options(joinedload(AdminAuditLog.actor))
    if action is not None and action.strip():
        stmt = stmt.where(AdminAuditLog.action == action.strip().upper())
    if target_type is not None and target_type.strip():
        stmt = stmt.where(AdminAuditLog.target_type == target_type.strip().lower())
    stmt = stmt.order_by(AdminAuditLog.created_at.desc()).limit(limit)
    return list(db.scalars(stmt).all())
