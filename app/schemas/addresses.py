from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.schemas.auth import normalize_vietnam_phone


AddressLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
AddressName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
AddressText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class AddressWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    label: AddressLabel
    recipient_name: AddressName = Field(alias="recipientName")
    phone: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
    street: AddressText
    detail: AddressText
    note: Annotated[str, StringConstraints(max_length=500)] = ""

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return normalize_vietnam_phone(value)


class AddressResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: UUID
    label: str
    recipient_name: str = Field(serialization_alias="recipientName")
    phone: str
    street: str
    detail: str
    note: str
    is_default: bool = Field(serialization_alias="isDefault")
