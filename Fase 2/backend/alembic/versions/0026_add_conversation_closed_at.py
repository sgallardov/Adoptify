"""add_conversation_closed_at

HU-AJ: rechazar una postulación cierra el chat. closed_at marca cuándo se cerró (null = abierto). Un chat
cerrado conserva su historial pero no acepta mensajes nuevos; se reabre con el siguiente caso.

Revision ID: 0026
Revises: 0025
"""
from alembic import op
import sqlalchemy as sa

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("conversations", "closed_at")
