"""Eliminar la cuenta desde la app (DELETE /users/me): borrado definitivo de la persona y de todo lo suyo."""
import random
import uuid

import pytest
from geoalchemy2.elements import WKTElement
from httpx import AsyncClient
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password
from app.models.adoption_application import AdoptionApplication
from app.models.animal import Animal
from app.models.animal_favorite import AnimalFavorite
from app.models.conversation import Conversation, Message
from app.models.foundation import Foundation
from app.models.report import AbandonedDogReport
from app.models.report_social import ReportComment
from app.models.user import User
from app.services import storage
from app.core.rut import rut_check_digit

URL = "/api/v1/users/me"
PASSWORD = "ClaveSegura123!"


def unique_rut() -> str:
    body = str(random.randint(30_000_000, 99_999_999))
    return f"{body}-{rut_check_digit(body)}"


async def login(client: AsyncClient, email: str) -> dict:
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def count(db: AsyncSession, model, *conditions) -> int:
    return (await db.execute(select(func.count()).select_from(model).where(*conditions))).scalar_one()


@pytest.fixture
async def world(async_client: AsyncClient, db_session: AsyncSession):
    """Una fundación con una mascota, la persona que borrará su cuenta y otra persona que se queda."""
    tag = uuid.uuid4().hex[:8]
    foundation = Foundation(name=f"Test Borrar {tag}", rut=unique_rut(), email=f"test_borrar_f_{tag}@adoptify.cl")
    db_session.add(foundation)
    await db_session.flush()
    animal = Animal(
        foundation_id=foundation.id, name="Test Borrar Animal", species="gato", gender="macho", size="pequeño",
        energy_level=2, status="in_process", location=WKTElement("POINT(-70.6 -33.4)", srid=4326),
    )
    users = {
        label: User(
            email=f"test_borrar_{label}_{tag}@adoptify.cl", rut=unique_rut(), hashed_password=hash_password(PASSWORD),
            full_name=f"Test {label}", role=role, foundation_id=foundation.id if role == "foundation" else None,
            preferences={},
        )
        for label, role in (("leaving", "adopter"), ("staying", "adopter"), ("foundation", "foundation"))
    }
    db_session.add(animal)
    db_session.add_all(users.values())
    await db_session.commit()
    headers = {label: await login(async_client, u.email) for label, u in users.items()}
    foundation_id = foundation.id
    yield {"foundation": foundation, "animal": animal, "users": users, "headers": headers, "tag": tag}

    await db_session.execute(delete(User).where(User.email.like(f"test_borrar_%_{tag}@adoptify.cl")))
    await db_session.execute(delete(AbandonedDogReport).where(AbandonedDogReport.description.like(f"Test borrar {tag}%")))
    await db_session.execute(delete(Foundation).where(Foundation.id == foundation_id))
    await db_session.commit()


async def give_history(db: AsyncSession, world: dict) -> dict:
    """Todo lo que puede tener una persona: postulación aprobada, chat, favorito, reportes y comentarios."""
    leaving, staying = world["users"]["leaving"], world["users"]["staying"]
    animal, tag = world["animal"], world["tag"]
    db.add(AdoptionApplication(
        animal_id=animal.id, foundation_id=world["foundation"].id, adopter_id=leaving.id,
        profile_snapshot={}, status="approved",
    ))
    db.add(AnimalFavorite(user_id=leaving.id, animal_id=animal.id))
    conversation = Conversation(foundation_id=world["foundation"].id, user_id=leaving.id)
    db.add(conversation)
    own_report = AbandonedDogReport(
        description=f"Test borrar {tag} propio", reporter_id=leaving.id, photo_url="storage:reporte-propio.jpg",
        location=WKTElement("POINT(-70.6 -33.4)", srid=4326),
    )
    other_report = AbandonedDogReport(
        description=f"Test borrar {tag} ajeno", reporter_id=staying.id,
        location=WKTElement("POINT(-70.6 -33.4)", srid=4326),
    )
    db.add_all([own_report, other_report])
    await db.flush()
    db.add(Message(conversation_id=conversation.id, sender_user_id=leaving.id, body="Hola"))
    db.add_all([
        ReportComment(report_id=other_report.id, author_id=leaving.id, body="Lo vi en la esquina"),
        ReportComment(report_id=other_report.id, author_id=staying.id, body="Voy en camino"),
        ReportComment(report_id=own_report.id, author_id=staying.id, body="Gracias por avisar"),
    ])
    await db.commit()
    # Solo ids: después de borrar, los objetos de la sesión de prueba quedan vencidos
    return {"own_report": own_report.id, "other_report": other_report.id, "conversation": conversation.id}


async def test_deleting_the_account_removes_everything_of_the_person(async_client, db_session, world):
    history = await give_history(db_session, world)
    leaving = world["users"]["leaving"]
    leaving_id, email, animal_id = leaving.id, leaving.email, world["animal"].id

    response = await async_client.request("DELETE", URL, json={"password": PASSWORD}, headers=world["headers"]["leaving"])
    assert response.status_code == 204

    db_session.expire_all()
    assert await count(db_session, User, User.id == leaving_id) == 0
    assert await count(db_session, AdoptionApplication, AdoptionApplication.adopter_id == leaving_id) == 0
    assert await count(db_session, AnimalFavorite, AnimalFavorite.user_id == leaving_id) == 0
    assert await count(db_session, Conversation, Conversation.id == history["conversation"]) == 0
    assert await count(db_session, Message, Message.conversation_id == history["conversation"]) == 0
    # Su reporte se borra entero (con los comentarios de otros); en reportes ajenos solo se va su comentario
    assert await count(db_session, AbandonedDogReport, AbandonedDogReport.id == history["own_report"]) == 0
    remaining = (await db_session.execute(
        select(ReportComment.body).where(ReportComment.report_id == history["other_report"])
    )).scalars().all()
    assert remaining == ["Voy en camino"]
    # Tenía la postulación aprobada: la mascota vuelve a estar disponible
    assert (await db_session.get(Animal, animal_id)).status == "available"

    # La sesión se cierra y ya no se entra con ese correo y contraseña
    assert (await async_client.get("/api/v1/auth/me", headers=world["headers"]["leaving"])).status_code == 401
    login_again = await async_client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert login_again.status_code == 401
    # La otra persona sigue como estaba
    assert (await async_client.get("/api/v1/auth/me", headers=world["headers"]["staying"])).status_code == 200


async def test_wrong_password_keeps_the_account(async_client, db_session, world):
    headers = world["headers"]["leaving"]
    response = await async_client.request("DELETE", URL, json={"password": "NoEsMiClave1!"}, headers=headers)
    # 400 y no 401: la app no cierra la sesión por una contraseña mal escrita
    assert response.status_code == 400
    assert response.json()["detail"] == "La contraseña no es correcta."
    assert (await async_client.get("/api/v1/auth/me", headers=headers)).status_code == 200


async def test_email_and_rut_are_free_and_the_old_token_does_not_open_the_new_account(async_client, world):
    leaving = world["users"]["leaving"]
    email, rut, old_headers = leaving.email, leaving.rut, world["headers"]["leaving"]
    assert (await async_client.request("DELETE", URL, json={"password": PASSWORD}, headers=old_headers)).status_code == 204

    created = await async_client.post(
        "/api/v1/auth/register", json={"email": email, "rut": rut, "password": PASSWORD, "full_name": "Cuenta Nueva"},
    )
    assert created.status_code == 201
    # El token de la cuenta eliminada no sirve para la nueva, aunque tenga el mismo correo
    assert (await async_client.get("/api/v1/auth/me", headers=old_headers)).status_code == 401
    me = await async_client.get("/api/v1/auth/me", headers=await login(async_client, email))
    assert me.status_code == 200 and me.json()["full_name"] == "Cuenta Nueva"


async def test_only_adopters_delete_their_account_from_the_app(async_client, world):
    headers = world["headers"]["foundation"]
    # El permiso gana a la validación: sin cuerpo también responde 403
    for body in ({"password": PASSWORD}, None):
        response = await async_client.request("DELETE", URL, json=body, headers=headers)
        assert response.status_code == 403
    assert (await async_client.get("/api/v1/auth/me", headers=headers)).status_code == 200


async def test_requires_a_session(async_client):
    assert (await async_client.request("DELETE", URL, json={"password": PASSWORD})).status_code == 401


async def test_photos_of_their_reports_are_deleted_from_the_bucket(async_client, db_session, world, monkeypatch):
    await give_history(db_session, world)
    deleted: list[set[str]] = []

    async def fake_delete(names: set[str]) -> None:
        deleted.append(names)

    monkeypatch.setattr(settings, "SUPABASE_URL", "https://test.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_KEY", "sb_secret_test")
    monkeypatch.setattr(storage, "delete_photos", fake_delete)

    response = await async_client.request("DELETE", URL, json={"password": PASSWORD}, headers=world["headers"]["leaving"])
    assert response.status_code == 204
    assert deleted == [{"reporte-propio.jpg"}]
