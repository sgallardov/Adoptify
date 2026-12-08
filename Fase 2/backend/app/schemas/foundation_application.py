from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.rut import normalize_rut

FoundationApplicationStatus = Literal["pending", "approved", "rejected"]
DESCRIPTION_MIN = 20
DESCRIPTION_MAX = 1000


def _clean(value: str, field: str) -> str:
    clean = " ".join(value.split())
    if not clean:
        raise ValueError(f"{field} es obligatorio.")
    return clean


class FoundationApplicationIn(BaseModel):
    """Lo que completa quien postula a nombre de una fundación nueva (HU-AR). Todo es obligatorio salvo el sitio web."""
    foundation_name: str = Field(..., max_length=255)
    rut: str = Field(..., description="Con o sin puntos, por ejemplo 76.123.456-7")
    contact_name: str = Field(..., max_length=255)
    contact_email: EmailStr
    contact_phone: str = Field(..., max_length=50)
    commune: str = Field(..., max_length=100)
    address: str = Field(..., max_length=255)
    website: str | None = Field(None, max_length=255)
    description: str = Field(..., max_length=DESCRIPTION_MAX)

    @field_validator("foundation_name", "contact_name", "commune", "address")
    @classmethod
    def validate_required_text(cls, value: str, info) -> str:
        return _clean(value, info.field_name)

    @field_validator("rut")
    @classmethod
    def validate_rut(cls, value: str) -> str:
        try:
            return normalize_rut(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc

    @field_validator("contact_email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("contact_phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        clean = _clean(value, "El teléfono")
        digits = "".join(ch for ch in clean if ch.isdigit())
        if not 8 <= len(digits) <= 15:
            raise ValueError("Escribe un teléfono válido, por ejemplo +56 9 1234 5678.")
        return clean

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        if value is None:
            return None
        clean = value.strip()
        return clean or None

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        clean = value.strip()
        if len(clean) < DESCRIPTION_MIN:
            raise ValueError(f"La descripción debe tener al menos {DESCRIPTION_MIN} caracteres.")
        return clean


class FoundationApplicationOut(BaseModel):
    """Vista de la postulación, tanto para quien la envía como para el admin."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    foundation_name: str
    rut: str
    contact_name: str
    contact_email: str
    contact_phone: str
    commune: str
    address: str
    website: str | None
    description: str
    status: FoundationApplicationStatus
    rejection_reason: str | None
    decided_at: datetime | None
    created_at: datetime


class FoundationApplicationDecision(BaseModel):
    """Rechazo de una postulación pendiente: el motivo es obligatorio."""
    reason: str = Field(..., max_length=500)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        clean = _clean(value, "El motivo")
        if len(clean) < 5:
            raise ValueError("Escribe un motivo más detallado.")
        return clean
