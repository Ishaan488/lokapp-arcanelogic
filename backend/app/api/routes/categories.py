"""Public reference endpoint for civic issue categories (`/api/v1/categories`)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.session import get_db
from app.models.category import Category
from app.schemas.category import CategoryOut

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get(
    "",
    response_model=list[CategoryOut],
    summary="List active civic issue categories and their default departments (FR-02.8)",
)
def list_active_categories(
    db: Annotated[Session, Depends(get_db)],
) -> list[CategoryOut]:
    categories = db.scalars(
        select(Category)
        .options(joinedload(Category.default_department))
        .where(Category.is_active.is_(True))
        .order_by(Category.name.asc())
    ).all()
    return [CategoryOut.model_validate(cat) for cat in categories]
