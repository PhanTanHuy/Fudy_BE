import re
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator


def normalize_vietnam_phone(value: str) -> str:
    phone = re.sub(r"[\s().-]", "", value)
    if phone.startswith("00"):
        phone = f"+{phone[2:]}"
    if phone.startswith("+84"):
        national_number = phone[3:]
    elif phone.startswith("84") and len(phone) == 11:
        national_number = phone[2:]
    elif phone.startswith("0"):
        national_number = phone[1:]
    else:
        raise ValueError("Số điện thoại phải thuộc mã quốc gia Việt Nam (+84).")

    if not re.fullmatch(r"[35789]\d{8}", national_number):
        raise ValueError("Số điện thoại di động Việt Nam không hợp lệ.")
    return f"+84{national_number}"


class RegisterOtpRequest(BaseModel):
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
    phone: str
    password: Annotated[str, StringConstraints(min_length=12, max_length=128)]

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return normalize_vietnam_phone(value)


class LoginOtpRequest(BaseModel):
    phone: str
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return normalize_vietnam_phone(value)


class VerifyOtpRequest(BaseModel):
    challenge_id: UUID
    otp: Annotated[str, StringConstraints(pattern=r"^\d{4}$")]


class OtpChallengeResponse(BaseModel):
    challenge_id: UUID
    expires_in: int
    message: str


class AuthenticatedUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    phone: str
    avatar_url: str | None = None
    roles: list[str]


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: AuthenticatedUser
