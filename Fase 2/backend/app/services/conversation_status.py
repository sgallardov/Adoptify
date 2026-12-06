"""Chat cerrado (HU-AJ): rechazar una postulación cierra el chat de esa persona con la fundación.

Un chat cerrado conserva su historial pero no acepta mensajes nuevos ni respuestas al cuestionario.
Como hay un solo chat por persona y fundación, se vuelve a abrir con el siguiente caso: una
postulación nueva, "Invitar a conversar", aprobar o aceptar una postulación, o "Conversar".
"""
from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation

CLOSED_DETAIL = "Esta conversación está cerrada: la postulación fue rechazada."


async def set_closed(db: AsyncSession, foundation_id: int, user_id: int, closed: bool) -> None:
    """Cierra o reabre el chat de esa persona con la fundación, si existe. No hace commit.

    Cerrar uno ya cerrado no cambia su fecha de cierre.
    """
    statement = update(Conversation).where(
        Conversation.foundation_id == foundation_id, Conversation.user_id == user_id
    )
    if closed:
        statement = statement.where(Conversation.closed_at.is_(None)).values(closed_at=func.now())
    else:
        statement = statement.where(Conversation.closed_at.is_not(None)).values(closed_at=None)
    await db.execute(statement.execution_options(synchronize_session=False))
