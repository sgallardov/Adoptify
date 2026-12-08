"""Vista de administración (HU-AD): solo admin, solo lectura, sin RUT y con auditoría de las conversaciones."""
import random
import uuid

import pytest
from sqlalchemy import delete, select

from app.core.security import hash_password
from app.models.admin_audit import AdminAuditLog
from app.models.animal import Animal
from app.models.conversation import Conversation, Message
from app.models.foundation import Foundation
from app.models.user import User
from app.core.rut import rut_check_digit

PASSWORD = "ClaveSegura123!"


def unique_rut() -> str:
    body = str(random.randint(30_000_000, 99_999_999))
    return f"{body}-{rut_check_digit(body)}"


@pytest.fixture
async def world(async_client, db_session):
    """Dos fundaciones (una con animal y conversación), un adoptante, una cuenta de fundación y un admin."""
    tag = uuid.uuid4().hex[:8]
    rich = Foundation(name=f"Zeta Rescate {tag}", rut=unique_rut(), email=f"test_adm_f1_{tag}@adoptify.cl", commune="Ñuñoa", is_verified=True)
    empty = Foundation(name=f"Zeta Vacía {tag}", rut=unique_rut(), email=f"test_adm_f2_{tag}@adoptify.cl", commune="Maipú")
    db_session.add_all([rich, empty])
    await db_session.flush()

    def user(label, role, foundation_id=None):
        return User(
            email=f"test_adm_{label}_{tag}@adoptify.cl", rut=unique_rut(), hashed_password=hash_password(PASSWORD),
            full_name=f"Test {label}", role=role, foundation_id=foundation_id, preferences={},
        )

    users = {"adopter": user("adopter", "adopter"), "foundation": user("foundation", "foundation", rich.id), "admin": user("admin", "admin")}
    db_session.add_all(users.values())
    animal = Animal(
        foundation_id=rich.id, name="Firulais", species="perro", gender="macho", size="mediano", energy_level=3,
        keeping_place_type="refugio", keeping_place_address="Calle Secreta 123, Ñuñoa",
    )
    db_session.add(animal)
    await db_session.flush()
    conversation = Conversation(foundation_id=rich.id, user_id=users["adopter"].id)
    db_session.add(conversation)
    await db_session.flush()
    db_session.add_all([
        Message(conversation_id=conversation.id, sender_user_id=users["adopter"].id, body="Hola, quiero adoptar"),
        Message(conversation_id=conversation.id, sender_user_id=users["foundation"].id, body="Claro, cuéntame más"),
    ])
    await db_session.commit()

    headers = {}
    for key, u in users.items():
        response = await async_client.post("/api/v1/auth/login", json={"email": u.email, "password": PASSWORD})
        headers[key] = {"Authorization": f"Bearer {response.json()['access_token']}"}
    yield {"tag": tag, "rich": rich, "empty": empty, "users": users, "animal": animal, "conversation": conversation, "headers": headers}

    await db_session.execute(delete(AdminAuditLog).where(AdminAuditLog.conversation_id == conversation.id))
    await db_session.execute(delete(Foundation).where(Foundation.id.in_([rich.id, empty.id])))
    await db_session.execute(delete(User).where(User.id.in_([u.id for u in users.values()])))
    await db_session.commit()


def paths(world):
    f, c = world["rich"].id, world["conversation"].id
    return [
        "/api/v1/admin/foundations", f"/api/v1/admin/foundations/{f}", f"/api/v1/admin/foundations/{f}/animals",
        f"/api/v1/admin/foundations/{f}/conversations", f"/api/v1/admin/conversations/{c}/messages",
    ]


# ---------- Permisos ----------

@pytest.mark.parametrize("role", ["adopter", "foundation"])
async def test_non_admin_gets_403_on_every_admin_endpoint(async_client, world, role):
    for path in paths(world):
        response = await async_client.get(path, headers=world["headers"][role])
        assert response.status_code == 403, path
        assert response.json()["detail"] == "Solo administración puede ver esta sección."


async def test_admin_endpoints_require_login(async_client, world):
    for path in paths(world):
        assert (await async_client.get(path)).status_code == 401, path


async def test_permission_wins_over_validation(async_client, world):
    response = await async_client.get("/api/v1/admin/foundations?page=0", headers=world["headers"]["adopter"])
    assert response.status_code == 403


async def test_denied_reads_leave_no_audit_record(async_client, db_session, world):
    await async_client.get(paths(world)[-1], headers=world["headers"]["foundation"])
    logs = (await db_session.execute(select(AdminAuditLog).where(AdminAuditLog.conversation_id == world["conversation"].id))).scalars().all()
    assert logs == []


# ---------- Fundaciones ----------

async def test_list_shows_counts_and_never_the_rut(async_client, world):
    response = await async_client.get("/api/v1/admin/foundations", params={"search": world["tag"]}, headers=world["headers"]["admin"])
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    first = next(i for i in body["items"] if i["id"] == world["rich"].id)
    assert first["is_verified"] is True
    assert (first["animals_count"], first["conversations_count"], first["applications_count"]) == (1, 1, 0)
    assert first["commune"] == "Ñuñoa"
    # El RUT no sale en ninguna parte de la respuesta
    assert "rut" not in first
    assert world["rich"].rut not in response.text and world["empty"].rut not in response.text


async def test_search_by_name_or_commune_and_pagination(async_client, world):
    headers = world["headers"]["admin"]
    by_commune = await async_client.get("/api/v1/admin/foundations", params={"search": "Maipú"}, headers=headers)
    assert world["empty"].id in [i["id"] for i in by_commune.json()["items"]]
    none = await async_client.get("/api/v1/admin/foundations", params={"search": f"no-existe-{uuid.uuid4().hex}"}, headers=headers)
    assert none.json() == {"items": [], "total": 0, "page": 1, "page_size": 20}
    page1 = await async_client.get("/api/v1/admin/foundations", params={"search": world["tag"], "page_size": 1}, headers=headers)
    page2 = await async_client.get("/api/v1/admin/foundations", params={"search": world["tag"], "page_size": 1, "page": 2}, headers=headers)
    assert page1.json()["total"] == 2 and len(page1.json()["items"]) == len(page2.json()["items"]) == 1
    assert page1.json()["items"][0]["id"] != page2.json()["items"][0]["id"]


async def test_unknown_foundation_is_404(async_client, world):
    for suffix in ("", "/animals", "/conversations"):
        response = await async_client.get(f"/api/v1/admin/foundations/99999999{suffix}", headers=world["headers"]["admin"])
        assert response.status_code == 404, suffix
        assert response.json()["detail"] == "Fundación no encontrada."


# ---------- Animales y conversaciones ----------

async def test_animals_include_the_private_keeping_place(async_client, world):
    response = await async_client.get(f"/api/v1/admin/foundations/{world['rich'].id}/animals", headers=world["headers"]["admin"])
    assert response.status_code == 200
    animal = response.json()[0]
    assert animal["name"] == "Firulais"
    assert animal["keeping_place_type"] == "refugio" and animal["keeping_place_address"] == "Calle Secreta 123, Ñuñoa"
    empty = await async_client.get(f"/api/v1/admin/foundations/{world['empty'].id}/animals", headers=world["headers"]["admin"])
    assert empty.json() == []


async def test_conversation_list_has_no_message_text_and_does_not_audit(async_client, db_session, world):
    response = await async_client.get(f"/api/v1/admin/foundations/{world['rich'].id}/conversations", headers=world["headers"]["admin"])
    assert response.status_code == 200
    item = response.json()[0]
    assert item["user_name"] == "Test adopter" and item["messages_count"] == 2 and item["closed"] is False
    assert "Hola, quiero adoptar" not in response.text
    logs = (await db_session.execute(select(AdminAuditLog).where(AdminAuditLog.conversation_id == world["conversation"].id))).scalars().all()
    assert logs == []


async def test_reading_a_conversation_returns_messages_and_leaves_an_audit_record(async_client, db_session, world):
    response = await async_client.get(paths(world)[-1], headers=world["headers"]["admin"])
    assert response.status_code == 200
    body = response.json()
    assert [m["body"] for m in body["messages"]] == ["Hola, quiero adoptar", "Claro, cuéntame más"]
    assert [m["from_foundation"] for m in body["messages"]] == [False, True]
    assert body["foundation_name"] == world["rich"].name and body["truncated"] is False
    # Cada lectura queda registrada: quién, cuándo y cuál conversación
    await async_client.get(paths(world)[-1], headers=world["headers"]["admin"])
    logs = (await db_session.execute(select(AdminAuditLog).where(AdminAuditLog.conversation_id == world["conversation"].id))).scalars().all()
    assert len(logs) == 2
    assert all(log.admin_id == world["users"]["admin"].id and log.created_at is not None for log in logs)


async def test_unknown_conversation_is_404_and_not_audited(async_client, db_session, world):
    before = (await db_session.execute(select(AdminAuditLog))).scalars().all()
    response = await async_client.get("/api/v1/admin/conversations/99999999/messages", headers=world["headers"]["admin"])
    assert response.status_code == 404
    assert len((await db_session.execute(select(AdminAuditLog))).scalars().all()) == len(before)


async def test_admin_view_is_read_only(async_client, world):
    headers = world["headers"]["admin"]
    url = paths(world)[-1]
    for method in ("post", "put", "patch", "delete"):
        assert (await getattr(async_client, method)(url, headers=headers)).status_code == 405, method
    # Los mensajes siguen ahí
    assert len((await async_client.get(url, headers=headers)).json()["messages"]) == 2
