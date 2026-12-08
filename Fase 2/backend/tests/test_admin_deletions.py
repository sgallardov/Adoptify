"""Administración: listado de cuentas y eliminar cuentas y fundaciones, con motivo en la auditoría."""
import pytest
from geoalchemy2.elements import WKTElement
from sqlalchemy import delete, func, select

from app.core.config import settings
from app.models.admin_audit import AdminAuditLog
from app.models.animal import Animal
from app.models.conversation import Conversation
from app.models.foundation import Foundation
from app.models.foundation_application import FoundationApplication
from app.models.report import AbandonedDogReport
from app.models.user import User
from app.services import storage
from tests.test_admin import PASSWORD, world  # noqa: F401  (world es un fixture)

USERS = "/api/v1/admin/users"
FOUNDATIONS = "/api/v1/admin/foundations"


@pytest.fixture(autouse=True)
async def cleanup_audit(db_session, world):
    yield
    tag = world["tag"]
    await db_session.execute(delete(AdminAuditLog).where(AdminAuditLog.reason.like(f"%{tag}%")))
    await db_session.execute(delete(AbandonedDogReport).where(AbandonedDogReport.description.like(f"Test admin {tag}%")))
    await db_session.execute(delete(FoundationApplication).where(FoundationApplication.foundation_name.like(f"%{tag}%")))
    await db_session.commit()


async def count(db, model, *conditions) -> int:
    return (await db.execute(select(func.count()).select_from(model).where(*conditions))).scalar_one()


async def remove(client, path: str, headers: dict, reason: str | None):
    body = {"reason": reason} if reason is not None else None
    return await client.request("DELETE", path, json=body, headers=headers)


async def can_login(client, email: str) -> bool:
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    return response.status_code == 200


# ---------- Listado de cuentas ----------

async def test_lists_accounts_with_search_and_role_filter(async_client, world):
    admin = world["headers"]["admin"]
    response = await async_client.get(USERS, params={"search": world["tag"]}, headers=admin)
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == 3
    by_role = {item["role"]: item for item in page["items"]}
    assert set(by_role) == {"adopter", "foundation", "admin"}
    assert by_role["foundation"]["foundation_name"] == world["rich"].name
    # Solo la cuenta de quien consulta viene marcada; nunca el RUT ni la contraseña
    assert [item["is_self"] for item in page["items"] if item["is_self"]] == [True]
    assert by_role["admin"]["is_self"] is True
    assert not {"rut", "hashed_password", "rut_encrypted"} & set(by_role["adopter"])

    only_adopters = (await async_client.get(USERS, params={"search": world["tag"], "role": "adopter"}, headers=admin)).json()
    assert [item["role"] for item in only_adopters["items"]] == ["adopter"]
    # También busca por nombre
    by_name = (await async_client.get(USERS, params={"search": "Test adopter", "role": "adopter"}, headers=admin)).json()
    assert world["users"]["adopter"].email in {item["email"] for item in by_name["items"]}


async def test_only_admin_lists_and_deletes(async_client, world):
    target = world["users"]["adopter"].id
    for who in ("adopter", "foundation"):
        headers = world["headers"][who]
        assert (await async_client.get(USERS, headers=headers)).status_code == 403
        # El permiso gana a la validación: sin motivo también responde 403
        for body in ({"reason": f"Cuenta falsa {world['tag']}"}, None):
            assert (await async_client.request("DELETE", f"{USERS}/{target}", json=body, headers=headers)).status_code == 403
            assert (await async_client.request("DELETE", f"{FOUNDATIONS}/{world['rich'].id}", json=body, headers=headers)).status_code == 403
    assert await can_login(async_client, world["users"]["adopter"].email)


# ---------- Eliminar una cuenta ----------

async def test_deleting_an_account_requires_a_reason_and_leaves_an_audit_record(async_client, db_session, world):
    admin, adopter = world["headers"]["admin"], world["users"]["adopter"]
    adopter_id, email, conversation_id = adopter.id, adopter.email, world["conversation"].id
    for reason in (None, "   ", "abc"):
        response = await remove(async_client, f"{USERS}/{adopter_id}", admin, reason)
        assert response.status_code == 422
    assert await can_login(async_client, email)

    reason = f"Cuenta duplicada {world['tag']}"
    assert (await remove(async_client, f"{USERS}/{adopter_id}", admin, f"  {reason}  ")).status_code == 204

    # Misma lógica que cuando la persona elimina su cuenta (HU-AU): ya no entra y su chat se fue
    assert not await can_login(async_client, email)
    assert (await async_client.get("/api/v1/auth/me", headers=world["headers"]["adopter"])).status_code == 401
    assert await count(db_session, User, User.id == adopter_id) == 0
    assert await count(db_session, Conversation, Conversation.id == conversation_id) == 0
    log = (await db_session.execute(select(AdminAuditLog).where(AdminAuditLog.target_id == adopter_id, AdminAuditLog.action == "delete_user"))).scalar_one()
    assert (log.admin_id, log.target_type, log.reason) == (world["users"]["admin"].id, "user", reason)


async def test_admin_cannot_delete_their_own_account(async_client, world):
    admin = world["users"]["admin"]
    response = await remove(async_client, f"{USERS}/{admin.id}", world["headers"]["admin"], f"Probando {world['tag']}")
    # 400 y no 401: el portal no cierra la sesión
    assert response.status_code == 400
    assert response.json()["detail"] == "No puedes eliminar tu propia cuenta."
    assert await can_login(async_client, admin.email)


async def test_unknown_account_or_foundation_is_404(async_client, world):
    admin = world["headers"]["admin"]
    assert (await remove(async_client, f"{USERS}/999999999", admin, f"No existe {world['tag']}")).status_code == 404
    assert (await remove(async_client, f"{FOUNDATIONS}/999999999", admin, f"No existe {world['tag']}")).status_code == 404


async def test_deleting_a_foundation_account_keeps_the_foundation(async_client, db_session, world):
    account = world["users"]["foundation"]
    account_id, email, rich_id, animal_id = account.id, account.email, world["rich"].id, world["animal"].id
    response = await remove(async_client, f"{USERS}/{account_id}", world["headers"]["admin"], f"Socio que se fue {world['tag']}")
    assert response.status_code == 204
    assert not await can_login(async_client, email)
    assert await count(db_session, Foundation, Foundation.id == rich_id) == 1
    assert await count(db_session, Animal, Animal.id == animal_id) == 1


# ---------- Eliminar una fundación completa ----------

async def test_deleting_a_foundation_removes_everything_and_frees_its_reports(async_client, db_session, world, monkeypatch):
    tag, rich = world["tag"], world["rich"]
    rich_id, animal_id, conversation_id = rich.id, world["animal"].id, world["conversation"].id
    account_email, empty_id = world["users"]["foundation"].email, world["empty"].id
    location = WKTElement("POINT(-70.6 -33.4)", srid=4326)
    taken = AbandonedDogReport(description=f"Test admin {tag} tomado", status="in_rescue", taken_by_foundation_id=rich_id,
                               seen_by_foundation_id=rich_id, location=location)
    resolved = AbandonedDogReport(description=f"Test admin {tag} resuelto", status="resolved", taken_by_foundation_id=rich_id,
                                  location=location)
    other = AbandonedDogReport(description=f"Test admin {tag} de otra", status="in_rescue", taken_by_foundation_id=empty_id,
                               location=location)
    db_session.add_all([taken, resolved, other, FoundationApplication(
        foundation_name=f"Zeta Rescate {tag}", rut="76.123.456-7", contact_name="Contacto", contact_email=f"test_adm_post_{tag}@adoptify.cl",
        contact_phone="+56911112222", commune="Ñuñoa", address="Calle 1", description="Postulación", status="approved",
        created_foundation_id=rich_id,
    )])
    await db_session.execute(Animal.__table__.update().where(Animal.id == animal_id).values(photo_url="storage:animal-zeta.jpg"))
    await db_session.execute(Foundation.__table__.update().where(Foundation.id == rich_id).values(photo_url="storage:logo-zeta.jpg"))
    await db_session.commit()
    taken_id, resolved_id, other_id = taken.id, resolved.id, other.id

    deleted_photos: list[set[str]] = []

    async def fake_delete(names: set[str]) -> None:
        deleted_photos.append(names)

    monkeypatch.setattr(settings, "SUPABASE_URL", "https://test.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_KEY", "sb_secret_test")
    monkeypatch.setattr(storage, "delete_photos", fake_delete)

    reason = f"Fundación falsa {tag}"
    assert (await remove(async_client, f"{FOUNDATIONS}/{rich_id}", world["headers"]["admin"], reason)).status_code == 204

    # La fundación y todo lo suyo, hasta sus filas
    assert await count(db_session, Foundation, Foundation.id == rich_id) == 0
    assert await count(db_session, Animal, Animal.foundation_id == rich_id) == 0
    assert await count(db_session, Conversation, Conversation.id == conversation_id) == 0
    assert await count(db_session, User, User.foundation_id == rich_id) == 0
    assert await count(db_session, FoundationApplication, FoundationApplication.created_foundation_id == rich_id) == 0
    assert not await can_login(async_client, account_email)
    assert deleted_photos == [{"animal-zeta.jpg", "logo-zeta.jpg"}]

    # Sus reportes tomados vuelven a quedar disponibles; uno resuelto sigue resuelto; los de otra fundación no cambian
    rows = {row.id: row for row in (await db_session.execute(
        select(AbandonedDogReport.id, AbandonedDogReport.status, AbandonedDogReport.taken_by_foundation_id,
               AbandonedDogReport.seen_by_foundation_id)
        .where(AbandonedDogReport.id.in_([taken_id, resolved_id, other_id]))
    )).all()}
    assert (rows[taken_id].status, rows[taken_id].taken_by_foundation_id, rows[taken_id].seen_by_foundation_id) == ("reported", None, None)
    assert (rows[resolved_id].status, rows[resolved_id].taken_by_foundation_id) == ("resolved", None)
    assert (rows[other_id].status, rows[other_id].taken_by_foundation_id) == ("in_rescue", empty_id)

    # La otra fundación sigue y la eliminación queda en la auditoría con el motivo
    assert await count(db_session, Foundation, Foundation.id == empty_id) == 1
    log = (await db_session.execute(select(AdminAuditLog).where(AdminAuditLog.target_id == rich_id, AdminAuditLog.action == "delete_foundation"))).scalar_one()
    assert (log.target_type, log.reason) == ("foundation", reason)
