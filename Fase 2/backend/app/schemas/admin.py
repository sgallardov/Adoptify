from datetime import datetime

from pydantic import BaseModel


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
