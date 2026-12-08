from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class AdminFoundationOut(BaseModel):
    """Resumen de una fundación para administración. Nunca incluye el RUT: solo si está verificada."""

    id: int
    name: str
    commune: str | None
    is_verified: bool
    animals_count: int
    applications_count: int
    conversations_count: int


class AdminFoundationPage(BaseModel):
    items: list[AdminFoundationOut]
    total: int
    page: int
    page_size: int


class AdminConversationOut(BaseModel):
    """Fila de la lista: sin texto de mensajes, para que leer una conversación siempre quede auditado."""

    id: int
    user_name: str
    created_at: datetime
    last_message_at: datetime | None
    messages_count: int
    closed: bool


class AdminMessageOut(BaseModel):
    id: int
    body: str
    created_at: datetime
    from_foundation: bool
    kind: str


class AdminConversationDetail(BaseModel):
    id: int
    foundation_id: int
    foundation_name: str
    user_name: str
    closed: bool
    messages: list[AdminMessageOut]
    # True si hay mensajes más antiguos que no caben en la página
    truncated: bool


class AdminUserOut(BaseModel):
    """Cuenta en el listado de administración. Nunca incluye el RUT ni la contraseña."""

    id: int
    full_name: str
    email: str
    role: Literal["adopter", "foundation", "admin"]
    foundation_id: int | None
    foundation_name: str | None
    created_at: datetime
    # La cuenta del administrador que consulta: no se puede eliminar a sí mismo
    is_self: bool


class AdminUserPage(BaseModel):
    items: list[AdminUserOut]
    total: int
    page: int
    page_size: int


class AdminDeletionRequest(BaseModel):
    """Eliminar una cuenta o una fundación: el motivo es obligatorio y queda en la auditoría."""

    reason: str = Field(..., max_length=500)

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str) -> str:
        clean = " ".join(value.split())
        if len(clean) < 5:
            raise ValueError("Escribe un motivo más detallado.")
        return clean
