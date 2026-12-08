import logging

from fastapi import APIRouter, Body, Depends, HTTPException, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.auth import get_current_user
from app.core.config import settings
from app.core.security import verify_password
from app.db.database import get_db
from app.models.user import User
from app.schemas.adoption_profile import AdoptionProfile
from app.schemas.user import AccountDeleteRequest
from app.services import storage
from app.services.account_deletion import delete_account
from app.services.adoption_profile import to_preferences

router = APIRouter()
logger = logging.getLogger("adoptify")


@router.get(
    "/me/adoption-profile",
    response_model=AdoptionProfile | None,
    summary="Obtener el formulario 'Quiero adoptar' de la sesión actual",
    responses={401: {"description": "Token ausente, inválido o expirado"}},
)
async def get_adoption_profile(current_user: User = Depends(get_current_user)):
    """Retorna null si la persona aún no lo completó (solo usa la app para reportar)."""
    saved = (current_user.preferences or {}).get("adoption_profile")
    return AdoptionProfile.model_validate(saved) if saved else None


@router.put(
    "/me/adoption-profile",
    response_model=AdoptionProfile,
    summary="Crear o actualizar el formulario 'Quiero adoptar'",
    responses={
        401: {"description": "Token ausente, inválido o expirado"},
        403: {"description": "Solo las cuentas de adoptante pueden adoptar"},
    },
)
async def save_adoption_profile(
    payload: AdoptionProfile,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.role != "adopter":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo las cuentas de adoptante pueden adoptar")
    # Se asigna un diccionario nuevo: SQLAlchemy no detecta cambios dentro de una columna JSON
    current_user.preferences = to_preferences(payload)
    await db.commit()
    return payload


def require_adopter(current_user: User = Depends(get_current_user)) -> User:
    """Como dependencia, para que el 403 gane a la validación del cuerpo."""
    if current_user.role != "adopter":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Las cuentas de fundación o de administración no se eliminan desde la app.",
        )
    return current_user


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar mi cuenta",
    description=(
        "Borrado definitivo de la cuenta de adoptante y de todo lo suyo: datos personales, postulaciones, chats, "
        "favoritos, postulación a hogar temporal, reportes publicados (con sus fotos) y comentarios. Si tenía una "
        "postulación aprobada, la mascota vuelve a estar disponible. El correo y el RUT quedan libres y el token "
        "deja de servir. Pide la contraseña actual: si no es correcta responde 400 y no 401, para que la app no "
        "cierre la sesión por un dato mal escrito."
    ),
    responses={
        400: {"description": "La contraseña no es correcta"},
        401: {"description": "Token ausente, inválido o expirado"},
        403: {"description": "Solo las cuentas de adoptante se eliminan desde la app"},
    },
)
async def delete_my_account(
    payload: AccountDeleteRequest = Body(...),
    current_user: User = Depends(require_adopter),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(payload.password, current_user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="La contraseña no es correcta.")
    try:
        photos = await delete_account(db, current_user)
        await db.commit()
    except SQLAlchemyError as exc:
        await db.rollback()
        raise HTTPException(status_code=503, detail="No se pudo eliminar la cuenta. Inténtalo nuevamente.") from exc

    # La cuenta ya no existe: si el bucket falla, las fotos quedan huérfanas y las borra cleanup_demo
    if settings.storage_enabled:
        try:
            await storage.delete_photos(photos)
        except storage.StorageError:
            logger.warning("No se pudieron borrar %d fotos de una cuenta eliminada", len(photos))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
