"""Eliminar una cuenta de adoptante: borrado definitivo de la persona y de todo lo suyo.

Se borra la fila de users y, con ella, por ON DELETE CASCADE: postulaciones de adopción, chats con
fundaciones (con sus mensajes, cuestionarios y lecturas), favoritos, postulación a hogar temporal,
"me enteré" y códigos de verificación. Lo que las FK dejarían huérfano con SET NULL (reportes publicados
y comentarios en reportes) se borra antes, a mano: la decisión del equipo es no dejar nada de la persona.
El correo y el RUT quedan libres para crear una cuenta nueva.
"""
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.adoption_application import AdoptionApplication
from app.models.animal import Animal
from app.models.report import AbandonedDogReport
from app.models.report_social import ReportComment
from app.models.user import User
from app.services import storage


async def delete_account(db: AsyncSession, user: User) -> set[str]:
    """Borra la cuenta sin hacer commit. Devuelve las fotos del bucket que quedan sin uso (las de sus reportes)."""
    user_id = user.id

    # Una postulación aprobada deja a la mascota "en proceso" con esta persona: al borrarla, vuelve a estar disponible
    approved = select(AdoptionApplication.animal_id).where(
        AdoptionApplication.adopter_id == user_id, AdoptionApplication.status == "approved"
    )
    await db.execute(
        update(Animal).where(Animal.id.in_(approved), Animal.status == "in_process").values(status="available")
    )

    photos = (await db.execute(
        select(AbandonedDogReport.photo_url).where(
            AbandonedDogReport.reporter_id == user_id, AbandonedDogReport.photo_url.is_not(None)
        )
    )).scalars().all()
    # Sus reportes (con los comentarios y "me enteré" de otros, por CASCADE) y sus comentarios en reportes ajenos
    await db.execute(delete(AbandonedDogReport).where(AbandonedDogReport.reporter_id == user_id))
    await db.execute(delete(ReportComment).where(ReportComment.author_id == user_id))
    # DELETE directo (no db.delete): así la base aplica los ON DELETE CASCADE de cada tabla
    await db.execute(delete(User).where(User.id == user_id))
    return {name for value in photos if (name := storage.filename_of(value))}
