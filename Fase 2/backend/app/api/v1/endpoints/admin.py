"""Vista de administración (HU-AD): solo lectura y solo para el rol admin.

Todos los endpoints dependen de `require_admin`, así que un adoptante o una fundación recibe 403
antes de validar nada más. Leer los mensajes de una conversación deja un registro de auditoría.
"""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.endpoints.auth import get_current_user
from app.db.database import get_db
from app.models.admin_audit import AdminAuditLog
from app.models.adoption_application import AdoptionApplication
from app.models.animal import Animal
from app.models.conversation import Conversation, Message
from app.models.foundation import Foundation
from app.models.user import User
from app.schemas.admin import (
    AdminConversationDetail, AdminConversationOut, AdminFoundationOut, AdminFoundationPage, AdminMessageOut,
)
from app.schemas.animal import AnimalResponse

MESSAGES_LIMIT = 500
NOT_FOUND_FOUNDATION = "Fundación no encontrada."
NOT_FOUND_CONVERSATION = "Conversación no encontrada."
DB_ERROR = "No pudimos cargar la información. Inténtalo nuevamente."


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Como dependencia, el permiso se revisa antes que cualquier parámetro."""
    if current_user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Solo administración puede ver esta sección.")
    return current_user


router = APIRouter(dependencies=[Depends(require_admin)])


async def _foundation_or_404(db: AsyncSession, foundation_id: int) -> Foundation:
    foundation = await db.get(Foundation, foundation_id)
    if foundation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND_FOUNDATION)
    return foundation


async def _summaries(db: AsyncSession, condition: list, limit: int, offset: int = 0) -> list[AdminFoundationOut]:
    animals = select(func.count(Animal.id)).where(Animal.foundation_id == Foundation.id).scalar_subquery()
    applications = (
        select(func.count(AdoptionApplication.id)).where(AdoptionApplication.foundation_id == Foundation.id).scalar_subquery()
    )
    conversations = select(func.count(Conversation.id)).where(Conversation.foundation_id == Foundation.id).scalar_subquery()
    rows = await db.execute(
        select(Foundation.id, Foundation.name, Foundation.commune, Foundation.is_verified, animals, applications, conversations)
        .where(*condition)
        .order_by(Foundation.name, Foundation.id)
        .limit(limit)
        .offset(offset)
    )
    return [
        AdminFoundationOut(
            id=id_, name=name, commune=commune, is_verified=verified,
            animals_count=animals_count, applications_count=applications_count, conversations_count=conversations_count,
        )
        for id_, name, commune, verified, animals_count, applications_count, conversations_count in rows.all()
    ]


@router.get("/foundations", response_model=AdminFoundationPage, summary="Fundaciones con sus conteos")
async def list_foundations(
    search: str | None = Query(None, max_length=100, description="Busca en el nombre y la comuna"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    condition = []
    term = (search or "").strip()
    if term:
        pattern = f"%{term}%"
        condition.append(or_(Foundation.name.ilike(pattern), Foundation.commune.ilike(pattern)))
    try:
        total = (await db.execute(select(func.count(Foundation.id)).where(*condition))).scalar_one()
        items = await _summaries(db, condition, page_size, (page - 1) * page_size)
    except SQLAlchemyError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=DB_ERROR)
    return AdminFoundationPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/foundations/{foundation_id}", response_model=AdminFoundationOut, summary="Resumen de una fundación")
async def get_foundation(foundation_id: int, db: AsyncSession = Depends(get_db)):
    try:
        items = await _summaries(db, [Foundation.id == foundation_id], 1)
    except SQLAlchemyError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=DB_ERROR)
    if not items:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND_FOUNDATION)
    return items[0]


@router.get(
    "/foundations/{foundation_id}/animals",
    response_model=list[AnimalResponse],
    summary="Animales de una fundación, con su ubicación interna",
)
async def foundation_animals(foundation_id: int, db: AsyncSession = Depends(get_db)):
    try:
        await _foundation_or_404(db, foundation_id)
        result = await db.execute(
            select(Animal).options(selectinload(Animal.foundation)).where(Animal.foundation_id == foundation_id).order_by(Animal.id)
        )
        return result.scalars().all()
    except SQLAlchemyError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=DB_ERROR)


@router.get(
    "/foundations/{foundation_id}/conversations",
    response_model=list[AdminConversationOut],
    summary="Conversaciones de una fundación (sin el texto de los mensajes)",
)
async def foundation_conversations(foundation_id: int, db: AsyncSession = Depends(get_db)):
    try:
        await _foundation_or_404(db, foundation_id)
        count = select(func.count(Message.id)).where(Message.conversation_id == Conversation.id).scalar_subquery()
        last = select(func.max(Message.created_at)).where(Message.conversation_id == Conversation.id).scalar_subquery()
        rows = await db.execute(
            select(Conversation, User.full_name, count, last)
            .join(User, User.id == Conversation.user_id)
            .where(Conversation.foundation_id == foundation_id)
            .order_by(func.coalesce(last, Conversation.created_at).desc(), Conversation.id.desc())
        )
        return [
            AdminConversationOut(
                id=conversation.id, user_name=name, created_at=conversation.created_at,
                last_message_at=last_at, messages_count=messages_count, closed=conversation.closed_at is not None,
            )
            for conversation, name, messages_count, last_at in rows.all()
        ]
    except SQLAlchemyError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=DB_ERROR)


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=AdminConversationDetail,
    summary="Leer una conversación (queda registrado en la auditoría)",
)
async def read_conversation(
    conversation_id: int,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        row = (await db.execute(
            select(Conversation, Foundation.name, User.full_name)
            .join(Foundation, Foundation.id == Conversation.foundation_id)
            .join(User, User.id == Conversation.user_id)
            .where(Conversation.id == conversation_id)
        )).first()
        if row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND_CONVERSATION)
        conversation, foundation_name, user_name = row
        # El registro y la lectura van en la misma transacción: sin registro no se entrega nada
        db.add(AdminAuditLog(admin_id=admin.id, conversation_id=conversation.id, action="read_conversation"))
        messages = (await db.execute(
            select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id.desc()).limit(MESSAGES_LIMIT + 1)
        )).scalars().all()
        await db.commit()
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=DB_ERROR)
    truncated = len(messages) > MESSAGES_LIMIT
    messages = list(reversed(messages[:MESSAGES_LIMIT]))
    return AdminConversationDetail(
        id=conversation.id, foundation_id=conversation.foundation_id, foundation_name=foundation_name,
        user_name=user_name, closed=conversation.closed_at is not None, truncated=truncated,
        messages=[
            AdminMessageOut(
                id=m.id, body=m.body, created_at=m.created_at, kind=m.kind,
                # Los mensajes automáticos (sin remitente) se muestran como de la fundación
                from_foundation=m.sender_user_id != conversation.user_id,
            )
            for m in messages
        ],
    )
