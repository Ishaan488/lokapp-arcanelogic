"""Municipal Administrator endpoints (`/api/v1/admin`, v0.2 — FR-12).

Every route in this router is strictly guarded by `MUNICIPAL_ADMIN`.
Every mutation automatically records an entry in `admin_audit_logs`.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.admin import (
    AdminAuditLogOut,
    AdminCategoryCreate,
    AdminCategoryOut,
    AdminCategoryUpdate,
    AdminDepartmentCreate,
    AdminDepartmentOut,
    AdminDepartmentUpdate,
    AdminSlaRuleCreate,
    AdminSlaRuleOut,
    AdminSlaRuleUpdate,
    AdminUserCreate,
    AdminUserOut,
    AdminUserUpdate,
)
from app.services.admin import (
    create_category,
    create_department,
    create_managed_user,
    create_sla_rule,
    list_admin_audit_logs,
    list_all_categories,
    list_all_departments,
    list_sla_rules,
    list_users,
    update_category,
    update_department,
    update_managed_user,
    update_sla_rule,
)

router = APIRouter(prefix="/admin", tags=["Municipal Administration"])
AdminUser = Annotated[User, Depends(require_roles(UserRole.MUNICIPAL_ADMIN))]


# --- Departments ---
@router.get("/departments", response_model=list[AdminDepartmentOut])
def admin_list_departments(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> list[AdminDepartmentOut]:
    return [AdminDepartmentOut.model_validate(d) for d in list_all_departments(db)]


@router.post(
    "/departments",
    response_model=AdminDepartmentOut,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_department(
    payload: AdminDepartmentCreate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> AdminDepartmentOut:
    return AdminDepartmentOut.model_validate(create_department(db, admin, payload))


@router.patch("/departments/{department_id}", response_model=AdminDepartmentOut)
def admin_update_department(
    department_id: uuid.UUID,
    payload: AdminDepartmentUpdate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> AdminDepartmentOut:
    return AdminDepartmentOut.model_validate(
        update_department(db, admin, department_id, payload)
    )


# --- Categories & Mappings ---
@router.get("/categories", response_model=list[AdminCategoryOut])
def admin_list_categories(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> list[AdminCategoryOut]:
    return [AdminCategoryOut.model_validate(c) for c in list_all_categories(db)]


@router.post(
    "/categories",
    response_model=AdminCategoryOut,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_category(
    payload: AdminCategoryCreate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> AdminCategoryOut:
    return AdminCategoryOut.model_validate(create_category(db, admin, payload))


@router.patch("/categories/{category_id}", response_model=AdminCategoryOut)
def admin_update_category(
    category_id: uuid.UUID,
    payload: AdminCategoryUpdate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> AdminCategoryOut:
    return AdminCategoryOut.model_validate(
        update_category(db, admin, category_id, payload)
    )


# --- Users & Staff ---
@router.get("/users", response_model=list[AdminUserOut])
def admin_list_users(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    role: Annotated[UserRole | None, Query()] = None,
    department_id: Annotated[uuid.UUID | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
) -> list[AdminUserOut]:
    return [
        AdminUserOut.model_validate(u)
        for u in list_users(db, role=role, department_id=department_id, is_active=is_active)
    ]


@router.post(
    "/users",
    response_model=AdminUserOut,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_user(
    payload: AdminUserCreate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> AdminUserOut:
    return AdminUserOut.model_validate(create_managed_user(db, admin, payload))


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def admin_update_user(
    user_id: uuid.UUID,
    payload: AdminUserUpdate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> AdminUserOut:
    return AdminUserOut.model_validate(update_managed_user(db, admin, user_id, payload))


# --- SLA Rules ---
@router.get("/sla-rules", response_model=list[AdminSlaRuleOut])
def admin_list_sla_rules(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> list[AdminSlaRuleOut]:
    return [AdminSlaRuleOut.model_validate(r) for r in list_sla_rules(db)]


@router.post(
    "/sla-rules",
    response_model=AdminSlaRuleOut,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_sla_rule(
    payload: AdminSlaRuleCreate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> AdminSlaRuleOut:
    return AdminSlaRuleOut.model_validate(create_sla_rule(db, admin, payload))


@router.patch("/sla-rules/{rule_id}", response_model=AdminSlaRuleOut)
def admin_update_sla_rule(
    rule_id: uuid.UUID,
    payload: AdminSlaRuleUpdate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
) -> AdminSlaRuleOut:
    return AdminSlaRuleOut.model_validate(update_sla_rule(db, admin, rule_id, payload))


# --- Audit Logs ---
@router.get("/audit-logs", response_model=list[AdminAuditLogOut])
def admin_list_audit_logs(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    action: Annotated[str | None, Query()] = None,
    target_type: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[AdminAuditLogOut]:
    return [
        AdminAuditLogOut.model_validate(log)
        for log in list_admin_audit_logs(
            db, action=action, target_type=target_type, limit=limit
        )
    ]
