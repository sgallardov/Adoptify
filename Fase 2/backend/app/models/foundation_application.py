from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FoundationApplication(Base):
    """
    Postulación de una fundación nueva para registrarse en Adoptify (HU-AR). Queda pendiente hasta que
    un admin la aprueba (crea la fundación y su cuenta) o la rechaza (con motivo). El RUT y el correo de
    contacto no son únicos aquí: se validan contra fundaciones y usuarios ya existentes al postular.
    """
    __tablename__ = "foundation_applications"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    foundation_name: Mapped[str] = mapped_column(String(255), nullable=False)
    rut: Mapped[str] = mapped_column(String(20), nullable=False)
    contact_name: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_email: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(50), nullable=False)
    commune: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[str] = mapped_column(String(10), default="pending", server_default="pending", nullable=False)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    # Fundación creada al aprobar, para encontrarla desde la postulación ya resuelta
    created_foundation_id: Mapped[Optional[int]] = mapped_column(nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    def __repr__(self) -> str:
        return f"<FoundationApplication(id={self.id}, foundation_name='{self.foundation_name}', status='{self.status}')>"
