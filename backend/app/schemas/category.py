"""Civic issue category schemas."""

import uuid

from pydantic import BaseModel, ConfigDict

from app.schemas.department import DepartmentBriefOut


class CategoryOut(BaseModel):
    """Category details returned to web/mobile clients for reporting & filter dropdowns."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    description: str | None = None
    default_department: DepartmentBriefOut


class CategoryBriefOut(BaseModel):
    """Compact category summary embedded inside complaint cards and details."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
