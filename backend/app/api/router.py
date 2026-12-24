"""Top-level v1 API router combining all feature routers."""

from fastapi import APIRouter

from app.api.routes import (
    admin,
    auth,
    categories,
    complaints,
    notifications,
    public,
    sla,
    staff_complaints,
    users,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(categories.router)
api_router.include_router(complaints.router)
api_router.include_router(staff_complaints.router)
api_router.include_router(public.router)
api_router.include_router(notifications.router)
api_router.include_router(sla.router)
api_router.include_router(admin.router)
