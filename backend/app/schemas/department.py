"""Department summary schemas."""

import uuid

from pydantic import BaseModel, ConfigDict


class DepartmentBriefOut(BaseModel):
    """Compact department representation embedded inside user and complaint responses."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
