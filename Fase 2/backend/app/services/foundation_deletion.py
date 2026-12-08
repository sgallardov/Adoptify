"""Eliminar una fundación desde administración: borrado definitivo de la fundación y de todo lo suyo.

Decisión del equipo: "Eliminar fundación" borra TODO lo de la fundación, hasta sus filas en las tablas:
- sus cuentas (cada una con delete_account, igual que cuando una persona elimina su cuenta, HU-AU);
- la fila de foundations y, por ON DELETE CASCADE, sus animales (con sus postulaciones, favoritos y
  cuestionarios), chats (mensajes y lecturas), postulaciones de adopción, preguntas del cuestionario y socios;
- la postulación con la que se registró (foundation_applications.created_foundation_id, que no tiene FK);
- las fotos del bucket de sus animales y de su perfil (las devuelve para borrarlas después del commit).

Los reportes no son de la fundación (los publicaron otras personas): los que había tomado vuelven a quedar
disponibles ("reported", sin fundación, igual que "Deshacer toma") y se olvida que los había visto. Uno ya
resuelto sigue resuelto. Las postulaciones a hogar temporal que había decidido quedan sin quién decidió (SET NULL).
"""
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.animal import Animal
from app.models.foundation import Foundation
from app.models.foundation_application import FoundationApplication
from app.models.report import AbandonedDogReport
from app.models.user import User
from app.services import storage
from app.services.account_deletion import delete_account


async def delete_foundation(db: AsyncSession, foundation: Foundation) -> set[str]:
    """Borra la fundación sin hacer commit. Devuelve las fotos del bucket que quedan sin uso."""
    foundation_id = foundation.id
    photo_values = list((await db.execute(
        select(Animal.photo_url).where(Animal.foundation_id == foundation_id, Animal.photo_url.is_not(None))
    )).scalars().all())
    if foundation.photo_url:
        photo_values.append(foundation.photo_url)
    photos = {name for value in photo_values if (name := storage.filename_of(value))}

    for account in (await db.execute(select(User).where(User.foundation_id == foundation_id))).scalars().all():
        photos |= await delete_account(db, account)

    # Sus reportes tomados vuelven a estar disponibles para otra fundación
    await db.execute(
        update(AbandonedDogReport)
        .where(AbandonedDogReport.taken_by_foundation_id == foundation_id, AbandonedDogReport.status == "in_rescue")
        .values(status="reported")
    )
    await db.execute(
        update(AbandonedDogReport)
        .where(AbandonedDogReport.taken_by_foundation_id == foundation_id)
        .values(taken_by_foundation_id=None, taken_at=None)
    )
    await db.execute(
        update(AbandonedDogReport)
        .where(AbandonedDogReport.seen_by_foundation_id == foundation_id)
        .values(seen_by_foundation_id=None, seen_at=None)
    )

    await db.execute(delete(FoundationApplication).where(FoundationApplication.created_foundation_id == foundation_id))
    # DELETE directo (no db.delete): así la base aplica los ON DELETE CASCADE de cada tabla
    await db.execute(delete(Foundation).where(Foundation.id == foundation_id))
    return photos
