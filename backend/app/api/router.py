"""Top-level v1 API router combining all feature routers."""

from fastapi import APIRouter

from app.api.routes import auth, categories, complaints, public, staff_complaints, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(categories.router)
api_router.include_router(complaints.router)
api_router.include_router(staff_complaints.router)
api_router.include_router(public.router)
