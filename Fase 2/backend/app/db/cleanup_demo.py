"""Limpieza de datos de prueba antes de la presentación.

Borra TODAS las mascotas (animals), TODOS los reportes del mapa (abandoned_dog_reports) y TODOS los chats
(conversations). Lo que cuelga de ellos se va por ON DELETE CASCADE, sin dejar referencias rotas:
favoritos, postulaciones de adopción, cuestionarios, comentarios y "me enteré" de los reportes, mensajes
y lecturas del chat. Después borra del bucket de fotos las de esas mascotas y reportes, y cualquier foto
que ya no use ninguna fila (huérfana).

No toca usuarios, fundaciones ni postulaciones a hogar temporal.

Uso (desde Fase 2/; respaldar la BD antes, ver README "Limpiar los datos de prueba"):
    docker compose exec backend python -m app.db.cleanup_demo          # solo muestra qué borraría
    docker compose exec backend python -m app.db.cleanup_demo --yes    # borra

Se puede volver a ejecutar: si ya no queda nada, no borra nada.
"""
import argparse
import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.database import AsyncSessionLocal, engine
from app.models.adoption_application import AdoptionApplication
from app.models.adoption_form import AdoptionFormRequest
from app.models.animal import Animal
from app.models.animal_favorite import AnimalFavorite
from app.models.conversation import Conversation, ConversationRead, Message
from app.models.report import AbandonedDogReport
from app.models.report_social import ReportComment, ReportLike
from app.services import storage

# Una foto recién subida todavía no tiene fila (se sube antes de guardar la mascota o el reporte):
# las sin usar más nuevas que esto no se tocan, por si alguien está publicando justo ahora
MIN_ORPHAN_AGE = timedelta(hours=1)
PAGE = 1000
DELETE_BATCH = 100

# Tablas que se vacían por completo, con sus fotos
CLEARED_PHOTO_TABLES = ("animals", "abandoned_dog_reports")
# Tablas que se quedan y tienen fotos del bucket. Si se agrega otra columna de foto, va aquí, o sus
# fotos se borrarían como huérfanas.
KEPT_PHOTO_TABLES = ("foundations",)


@dataclass
class BucketFile:
    name: str
    created_at: datetime | None


def files_to_delete(
    files: list[BucketFile], cleared_files: set[str], referenced: set[str], now: datetime
) -> list[str]:
    """Fotos a borrar: las de las mascotas y reportes borrados, y las huérfanas con más de MIN_ORPHAN_AGE.

    Nunca una que siga usando una fila que se queda (referenced: fotos de las fundaciones).
    """
    result = []
    for file in files:
        if file.name in referenced:
            continue
        old_enough = file.created_at is not None and now - file.created_at >= MIN_ORPHAN_AGE
        if file.name in cleared_files or old_enough:
            result.append(file.name)
    return sorted(result)


async def _counts(db: AsyncSession) -> dict[str, int]:
    models = {
        "mascotas": Animal, "favoritos": AnimalFavorite, "postulaciones de adopción": AdoptionApplication,
        "cuestionarios": AdoptionFormRequest, "chats": Conversation, "mensajes": Message,
        "lecturas del chat": ConversationRead, "reportes": AbandonedDogReport,
        "comentarios de reportes": ReportComment, "me enteré de reportes": ReportLike,
    }
    return {label: (await db.execute(select(func.count()).select_from(model))).scalar_one() for label, model in models.items()}


async def _photo_files(db: AsyncSession, tables: tuple[str, ...]) -> set[str]:
    """Archivos del bucket a los que apuntan las fotos de esas tablas."""
    files: set[str] = set()
    for table in tables:
        values = (await db.execute(text(f"SELECT photo_url FROM {table} WHERE photo_url IS NOT NULL"))).scalars().all()
        files |= {name for value in values if (name := storage.filename_of(value))}
    return files


def _parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def _bucket_files(client: httpx.AsyncClient) -> list[BucketFile]:
    """Todos los archivos del bucket (están en la raíz, con nombre aleatorio)."""
    url = f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/list/{settings.SUPABASE_BUCKET}"
    files: list[BucketFile] = []
    offset = 0
    while True:
        response = await client.post(
            url, json={"prefix": "", "limit": PAGE, "offset": offset, "sortBy": {"column": "name", "order": "asc"}},
            headers=storage._headers(),
        )
        response.raise_for_status()
        page = response.json()
        # Las carpetas vienen sin id: no son archivos
        files += [BucketFile(item["name"], _parse_time(item.get("created_at"))) for item in page if item.get("id")]
        if len(page) < PAGE:
            return files
        offset += PAGE


async def _delete_files(client: httpx.AsyncClient, names: list[str]) -> None:
    url = f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/{settings.SUPABASE_BUCKET}"
    for start in range(0, len(names), DELETE_BATCH):
        response = await client.request(
            "DELETE", url, json={"prefixes": names[start:start + DELETE_BATCH]}, headers=storage._headers()
        )
        response.raise_for_status()


async def cleanup(confirm: bool) -> None:
    host = urlsplit(settings.async_database_url).hostname
    print(f"BD: {host}{' (compartida)' if settings.DATABASE_URL else ' (local)'}")
    async with AsyncSessionLocal() as db:
        before = await _counts(db)
        cleared_files = await _photo_files(db, CLEARED_PHOTO_TABLES)
        for label, count in before.items():
            print(f"  {label}: {count}")
        if confirm:
            # Todo en una transacción: si algo falla, no queda nada a medias
            await db.execute(text("DELETE FROM conversations"))
            await db.execute(text("DELETE FROM animals"))
            await db.execute(text("DELETE FROM abandoned_dog_reports"))
            await db.commit()
            after = await _counts(db)
            print("Borrado. Ahora: " + ", ".join(f"{label} {count}" for label, count in after.items()))
        referenced = await _photo_files(db, KEPT_PHOTO_TABLES)

    if not settings.storage_enabled:
        print("Sin SUPABASE_SERVICE_KEY: las fotos están en disco local y no se revisan.")
        return
    if not settings.DATABASE_URL:
        # El bucket es de la BD compartida: comparado con la local, sus fotos parecerían huérfanas
        print("BD local: no se tocan las fotos del bucket compartido.")
        return
    async with httpx.AsyncClient(timeout=30) as client:
        files = await _bucket_files(client)
        names = files_to_delete(files, cleared_files, referenced, datetime.now(timezone.utc))
        print(f"Fotos en el bucket: {len(files)}; a borrar (de mascotas, reportes y huérfanas): {len(names)}")
        if confirm and names:
            await _delete_files(client, names)
            print(f"Fotos borradas: {len(names)}")
    if not confirm:
        print("No se borró nada. Para borrar, vuelve a correrlo con --yes.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Borra las mascotas, reportes y chats de prueba, con sus fotos.")
    parser.add_argument("--yes", action="store_true", help="borra de verdad (sin esto solo muestra qué borraría)")
    args = parser.parse_args()

    async def run() -> None:
        try:
            await cleanup(args.yes)
        finally:
            await engine.dispose()

    asyncio.run(run())


if __name__ == "__main__":
    main()
