"""Vista de administración (HU-AD): solo lectura y solo para el rol admin.

Todos los endpoints dependen de `require_admin`, así que un adoptante o una fundación recibe 403
antes de validar nada más. Leer los mensajes de una conversación deja un registro de auditoría.
"""
import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.endpoints.auth import get_current_user
from app.core.security import hash_password
from app.db.database import get_db
from app.models.admin_audit import AdminAuditLog
from app.models.adoption_application import AdoptionApplication
from app.models.animal import Animal
from app.models.conversation import Conversation, Message
from app.models.foundation import Foundation
from app.models.foundation_application import FoundationApplication
from app.models.user import User
from app.schemas.admin import (
    AdminConversationDetail, AdminConversationOut, AdminFoundationOut, AdminFoundationPage, AdminMessageOut,
)
from app.schemas.animal import AnimalResponse
from app.schemas.foundation_application import FoundationApplicationDecision, FoundationApplicationOut
from app.services.email import EmailError, send_foundation_application_approved, send_foundation_application_rejected

MESSAGES_LIMIT = 500
NOT_FOUND_FOUNDATION = "Fundación no encontrada."
NOT_FOUND_CONVERSATION = "Conversación no encontrada."
NOT_FOUND_APPLICATION = "Postulación no encontrada."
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


# --- Postulaciones de fundaciones nuevas (HU-AR) ---

def _generate_password() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(12)) + "!1"


async def _application_or_404(db: AsyncSession, application_id: int) -> FoundationApplication:
    application = await db.get(FoundationApplication, application_id)
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND_APPLICATION)
    return application


@router.get(
    "/foundation-applications",
    response_model=list[FoundationApplicationOut],
    summary="Postulaciones de fundaciones nuevas",
    description="`status` filtra por estado; sin filtro, primero las pendientes y luego el resto, de la más nueva a la más antigua.",
)
async def list_foundation_applications(
    status_filter: str | None = Query(None, alias="status", description="pending, approved o rejected"),
    db: AsyncSession = Depends(get_db),
):
    condition = [FoundationApplication.status == status_filter] if status_filter else []
    pending_first = case((FoundationApplication.status == "pending", 0), else_=1)
    try:
        rows = await db.execute(
            select(FoundationApplication)
            .where(*condition)
            .order_by(pending_first, FoundationApplication.created_at.desc())
        )
    except SQLAlchemyError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=DB_ERROR)
    return rows.scalars().all()


@router.get(
    "/foundation-applications/{application_id}",
    response_model=FoundationApplicationOut,
    summary="Detalle de una postulación",
)
async def get_foundation_application(application_id: int, db: AsyncSession = Depends(get_db)):
    try:
        return await _application_or_404(db, application_id)
    except SQLAlchemyError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=DB_ERROR)


@router.post(
    "/foundation-applications/{application_id}/approve",
    response_model=FoundationApplicationOut,
    summary="Aprobar una postulación: crea la fundación y su cuenta, y avisa por correo",
    responses={
        409: {"description": "La postulación ya fue resuelta, o el RUT o el correo ya están en uso"},
        503: {"description": "No se pudo guardar o no se pudo enviar el correo de aviso"},
    },
)
async def approve_foundation_application(application_id: int, db: AsyncSession = Depends(get_db)):
    try:
        application = await _application_or_404(db, application_id)
        if application.status != "pending":
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Esta postulación ya fue resuelta.")

        in_use = (
            await db.execute(
                select(Foundation).where((Foundation.rut == application.rut) | (Foundation.email == application.contact_email))
            )
        ).scalar_one_or_none()
        if in_use is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Ya existe una fundación con ese RUT o ese correo.")
        existing_user = (await db.execute(select(User).where(User.email == application.contact_email))).scalar_one_or_none()
        if existing_user is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Ya existe una cuenta con ese correo.")

        foundation = Foundation(
            name=application.foundation_name,
            rut=application.rut,
            email=application.contact_email,
            phone=application.contact_phone,
            address=application.address,
            commune=application.commune,
            description=application.description,
        )
        db.add(foundation)
        await db.flush()

        temporary_password = _generate_password()
        db.add(User(
            email=application.contact_email,
            rut=application.rut,
            hashed_password=hash_password(temporary_password),
            full_name=application.contact_name,
            role="foundation",
            foundation_id=foundation.id,
            preferences={},
        ))

        application.status = "approved"
        application.decided_at = func.now()
        application.created_foundation_id = foundation.id
        await db.commit()
    except HTTPException:
        raise
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Ya existe una fundación o una cuenta con ese RUT o ese correo.")
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=DB_ERROR)

    try:
        await send_foundation_application_approved(application.contact_email, application.foundation_name, temporary_password)
    except EmailError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="La fundación se creó, pero no se pudo enviar el correo de aviso. Avísale manualmente.",
        )
    await db.refresh(application)
    return application


@router.post(
    "/foundation-applications/{application_id}/reject",
    response_model=FoundationApplicationOut,
    summary="Rechazar una postulación, con motivo",
    responses={409: {"description": "La postulación ya fue resuelta"}},
)
async def reject_foundation_application(
    application_id: int,
    payload: FoundationApplicationDecision,
    db: AsyncSession = Depends(get_db),
):
    try:
        application = await _application_or_404(db, application_id)
        if application.status != "pending":
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Esta postulación ya fue resuelta.")
        application.status = "rejected"
        application.rejection_reason = payload.reason
        application.decided_at = func.now()
        await db.commit()
    except HTTPException:
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=DB_ERROR)

    try:
        await send_foundation_application_rejected(application.contact_email, application.foundation_name, payload.reason)
    except EmailError:
        pass
    await db.refresh(application)
    return application
