"""Vista de administración (HU-AD): solo para el rol admin.

Todos los endpoints dependen de `require_admin`, así que un adoptante o una fundación recibe 403
antes de validar nada más. Leer los mensajes de una conversación deja un registro de auditoría, y
también eliminar una cuenta o una fundación (con el motivo).
"""
import logging
import secrets
import string
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.endpoints.auth import get_current_user
from app.core.config import settings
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
    AdminConversationDetail, AdminConversationOut, AdminDeletionRequest, AdminFoundationOut, AdminFoundationPage,
    AdminMessageOut, AdminUserOut, AdminUserPage,
)
from app.schemas.animal import AnimalResponse
from app.schemas.foundation_application import FoundationApplicationDecision, FoundationApplicationOut
from app.services import storage
from app.services.account_deletion import delete_account
from app.services.email import EmailError, send_foundation_application_approved, send_foundation_application_rejected
from app.services.foundation_deletion import delete_foundation

MESSAGES_LIMIT = 500
NOT_FOUND_FOUNDATION = "Fundación no encontrada."
NOT_FOUND_CONVERSATION = "Conversación no encontrada."
NOT_FOUND_APPLICATION = "Postulación no encontrada."
DB_ERROR = "No pudimos cargar la información. Inténtalo nuevamente."
NOT_FOUND_USER = "Cuenta no encontrada."
logger = logging.getLogger("adoptify")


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


# ---------- Cuentas: listar y eliminar ----------

@router.get("/users", response_model=AdminUserPage, summary="Cuentas de la plataforma, con buscador")
async def list_users(
    search: str | None = Query(None, max_length=100, description="Busca en el nombre y el correo"),
    role: Literal["adopter", "foundation", "admin"] | None = Query(None, description="Filtra por rol"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    condition = []
    term = (search or "").strip()
    if term:
        pattern = f"%{term}%"
        condition.append(or_(User.full_name.ilike(pattern), User.email.ilike(pattern)))
    if role:
        condition.append(User.role == role)
    try:
        total = (await db.execute(select(func.count(User.id)).where(*condition))).scalar_one()
        rows = (await db.execute(
            select(User, Foundation.name)
            .outerjoin(Foundation, Foundation.id == User.foundation_id)
            .where(*condition)
            .order_by(User.full_name, User.id)
            .limit(page_size)
            .offset((page - 1) * page_size)
        )).all()
    except SQLAlchemyError:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=DB_ERROR)
    items = [
        AdminUserOut(
            id=user.id, full_name=user.full_name, email=user.email, role=user.role, foundation_id=user.foundation_id,
            foundation_name=foundation_name, created_at=user.created_at, is_self=user.id == admin.id,
        )
        for user, foundation_name in rows
    ]
    return AdminUserPage(items=items, total=total, page=page, page_size=page_size)


async def _delete_photos(photos: set[str]) -> None:
    """Después del commit: si el bucket falla, las fotos quedan huérfanas y las borra cleanup_demo."""
    if not settings.storage_enabled:
        return
    try:
        await storage.delete_photos(photos)
    except storage.StorageError:
        logger.warning("No se pudieron borrar %d fotos de una eliminación desde administración", len(photos))


@router.delete(
    "/users/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar una cuenta, con motivo",
    description=(
        "Borrado definitivo, con la misma lógica que cuando una persona elimina su cuenta desde la app (HU-AU): "
        "sus datos, postulaciones, chats, favoritos, reportes y comentarios. Una cuenta de fundación se borra "
        "sola: la fundación sigue (para borrarla entera, DELETE /admin/foundations/{id}). El motivo queda en la "
        "auditoría. No se puede eliminar la propia cuenta."
    ),
    responses={
        400: {"description": "Es tu propia cuenta"},
        404: {"description": "La cuenta no existe"},
        422: {"description": "Falta el motivo o es muy corto"},
    },
)
async def delete_user(
    user_id: int,
    payload: AdminDeletionRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="No puedes eliminar tu propia cuenta.")
    try:
        user = await db.get(User, user_id)
        if user is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND_USER)
        photos = await delete_account(db, user)
        db.add(AdminAuditLog(admin_id=admin.id, action="delete_user", target_type="user", target_id=user_id, reason=payload.reason))
        await db.commit()
    except HTTPException:
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="No se pudo eliminar la cuenta. Inténtalo nuevamente.")
    await _delete_photos(photos)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/foundations/{foundation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar una fundación completa, con motivo",
    description=(
        "Borrado definitivo de la fundación y de todo lo suyo: sus cuentas, animales (con fotos), chats, "
        "postulaciones, preguntas del cuestionario, socios y la postulación con que se registró. Los reportes que "
        "había tomado vuelven a quedar disponibles. El motivo queda en la auditoría."
    ),
    responses={404: {"description": "La fundación no existe"}, 422: {"description": "Falta el motivo o es muy corto"}},
)
async def delete_foundation_endpoint(
    foundation_id: int,
    payload: AdminDeletionRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    try:
        foundation = await _foundation_or_404(db, foundation_id)
        photos = await delete_foundation(db, foundation)
        db.add(AdminAuditLog(
            admin_id=admin.id, action="delete_foundation", target_type="foundation", target_id=foundation_id,
            reason=payload.reason,
        ))
        await db.commit()
    except HTTPException:
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="No se pudo eliminar la fundación. Inténtalo nuevamente.")
    await _delete_photos(photos)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
