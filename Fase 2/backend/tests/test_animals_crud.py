import random
import uuid

import pytest
from geoalchemy2.elements import WKTElement
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.animal import Animal
from app.models.animal_favorite import AnimalFavorite
from app.models.foundation import Foundation
from app.models.user import User
from app.core.rut import rut_check_digit

PASSWORD = "ClaveSegura123!"
NEW_ANIMAL = {
    "name": "Test Nuevo",
    "species": "perro",
    "gender": "macho",
    "size": "mediano",
    "energy_level": 4,
    "keeping_place_type": "hogar_temporal",
    "keeping_place_address": "Pasaje de resguardo 123, Ñuñoa",
    "photo_url": "https://example.com/test-animal.jpg",
    "latitude": -45.5712,
    "longitude": -72.0685,
}


def unique_rut() -> str:
    body = str(random.randint(30_000_000, 99_999_999))
    return f"{body}-{rut_check_digit(body)}"


async def login_headers(client: AsyncClient, email: str, account_type: str) -> dict:
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD, "account_type": account_type}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def world(async_client: AsyncClient, db_session: AsyncSession):
    """Dos fundaciones con una cuenta y un animal cada una, más un administrador y un adoptante."""
    tag = uuid.uuid4().hex[:8]
    foundations = [
        Foundation(name=f"Test Fundación {n}", rut=unique_rut(), email=f"test_f{n}_{tag}@adoptify.cl")
        for n in ("A", "B")
    ]
    db_session.add_all(foundations)
    await db_session.flush()

    def user(label: str, role: str, foundation_id: int | None = None) -> User:
        return User(
            email=f"test_{label}_{tag}@adoptify.cl", rut=unique_rut(), hashed_password=hash_password(PASSWORD),
            full_name=f"Test {label}", role=role, foundation_id=foundation_id, preferences={},
        )

    users = {
        "a": user("a", "foundation", foundations[0].id),
        "b": user("b", "foundation", foundations[1].id),
        "sin_fundacion": user("sinf", "foundation"),
        "admin": user("admin", "admin"),
        "adopter": user("adopter", "adopter"),
    }
    db_session.add_all(users.values())
    animals = [
        Animal(
            foundation_id=f.id, name=f"Test Animal {n}", species="gato", gender="hembra", size="pequeño",
            energy_level=2, location=WKTElement("POINT(-72.0685 -45.5712)", srid=4326),
        )
        for f, n in zip(foundations, ("A", "B"))
    ]
    db_session.add_all(animals)
    await db_session.commit()

    headers = {
        key: await login_headers(async_client, u.email, "user" if key == "adopter" else "foundation")
        for key, u in users.items()
    }
    yield {"foundations": foundations, "animals": animals, "users": users, "headers": headers}

    await db_session.execute(delete(Animal).where(Animal.foundation_id.in_([f.id for f in foundations])))
    await db_session.execute(delete(User).where(User.id.in_([u.id for u in users.values()])))
    await db_session.execute(delete(Foundation).where(Foundation.id.in_([f.id for f in foundations])))
    await db_session.commit()


async def test_foundation_creates_animal_in_its_own_foundation(async_client, world):
    response = await async_client.post("/api/v1/animals", json=NEW_ANIMAL, headers=world["headers"]["a"])
    assert response.status_code == 201
    data = response.json()
    assert data["foundation_id"] == world["foundations"][0].id
    assert data["status"] == "available"
    assert data["latitude"] == pytest.approx(-45.5712)
    assert data["longitude"] == pytest.approx(-72.0685)
    assert "keeping_place_type" not in data
    assert "keeping_place_address" not in data
    assert "location" not in data


async def test_foundation_cannot_create_in_another_foundation(async_client, world):
    body = {**NEW_ANIMAL, "foundation_id": world["foundations"][1].id}
    response = await async_client.post("/api/v1/animals", json=body, headers=world["headers"]["a"])
    assert response.status_code == 403


async def test_create_requires_login(async_client, world):
    response = await async_client.post("/api/v1/animals", json=NEW_ANIMAL)
    assert response.status_code in (401, 403)  # HTTPBearer responde 403 o 401 según la versión de FastAPI


async def test_adopter_and_unlinked_foundation_cannot_create(async_client, world):
    for key in ("adopter", "sin_fundacion"):
        response = await async_client.post("/api/v1/animals", json=NEW_ANIMAL, headers=world["headers"][key])
        assert response.status_code == 403, key


async def test_create_validates_fields_in_spanish_friendly_shape(async_client, world):
    headers = world["headers"]["a"]
    for patch in (
        {"species": "dragón"},
        {"size": "gigante"},
        {"energy_level": 9},
        {"name": "   "},
        {"latitude": None},  # coordenadas incompletas
    ):
        response = await async_client.post("/api/v1/animals", json={**NEW_ANIMAL, **patch}, headers=headers)
        assert response.status_code == 422, patch


async def test_admin_must_choose_foundation_when_creating(async_client, world):
    headers = world["headers"]["admin"]
    assert (await async_client.post("/api/v1/animals", json=NEW_ANIMAL, headers=headers)).status_code == 422
    body = {**NEW_ANIMAL, "foundation_id": world["foundations"][1].id}
    response = await async_client.post("/api/v1/animals", json=body, headers=headers)
    assert response.status_code == 201
    assert response.json()["foundation_id"] == world["foundations"][1].id


async def test_foundation_updates_own_animal_and_changes_status(async_client, world):
    animal = world["animals"][0]
    response = await async_client.patch(
        f"/api/v1/animals/{animal.id}",
        json={"status": "in_process", "name": "Test Renombrado", "latitude": -45.6, "longitude": -72.1},
        headers=world["headers"]["a"],
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "in_process"
    assert data["name"] == "Test Renombrado"
    assert data["latitude"] == pytest.approx(-45.6)
    assert data["species"] == "gato"  # lo no enviado no cambia


async def test_update_rejects_null_required_fields_and_bad_status(async_client, world):
    url = f"/api/v1/animals/{world['animals'][0].id}"
    headers = world["headers"]["a"]
    assert (await async_client.patch(url, json={"name": None}, headers=headers)).status_code == 422
    assert (await async_client.patch(url, json={"status": "perdido"}, headers=headers)).status_code == 422
    assert (await async_client.patch(url, json={"latitude": -45.0}, headers=headers)).status_code == 422


async def test_follow_up_only_after_adoption(async_client, world):
    """Seguimiento (HU-Y): solo se entra desde Adoptado y se puede volver a Adoptado."""
    url = f"/api/v1/animals/{world['animals'][0].id}"
    headers = world["headers"]["a"]

    rejected = await async_client.patch(url, json={"status": "follow_up"}, headers=headers)
    assert rejected.status_code == 400
    assert rejected.json()["detail"] == "Solo un animal adoptado puede pasar a Seguimiento."

    assert (await async_client.patch(url, json={"status": "adopted"}, headers=headers)).status_code == 200
    to_follow_up = await async_client.patch(url, json={"status": "follow_up"}, headers=headers)
    assert to_follow_up.status_code == 200
    assert to_follow_up.json()["status"] == "follow_up"
    # Y de Seguimiento se vuelve a Adoptado
    back = await async_client.patch(url, json={"status": "adopted"}, headers=headers)
    assert back.status_code == 200
    assert back.json()["status"] == "adopted"


async def test_create_rejects_follow_up_status(async_client, world):
    body = {**NEW_ANIMAL, "status": "follow_up"}
    response = await async_client.post("/api/v1/animals", json=body, headers=world["headers"]["a"])
    assert response.status_code == 422


async def test_foundation_cannot_edit_or_delete_another_foundations_animal(async_client, world):
    other = world["animals"][1]
    headers = world["headers"]["a"]
    patch = await async_client.patch(f"/api/v1/animals/{other.id}", json={"status": "adopted"}, headers=headers)
    delete_response = await async_client.delete(f"/api/v1/animals/{other.id}", headers=headers)
    assert patch.status_code == 403
    assert delete_response.status_code == 403


async def test_missing_animal_returns_404(async_client, world):
    response = await async_client.patch(
        "/api/v1/animals/999999999", json={"status": "adopted"}, headers=world["headers"]["a"]
    )
    assert response.status_code == 404


async def test_adopter_cannot_edit_or_delete(async_client, world):
    url = f"/api/v1/animals/{world['animals'][0].id}"
    headers = world["headers"]["adopter"]
    assert (await async_client.patch(url, json={"status": "adopted"}, headers=headers)).status_code == 403
    assert (await async_client.delete(url, headers=headers)).status_code == 403


async def test_foundation_deletes_own_animal(async_client, world):
    url = f"/api/v1/animals/{world['animals'][0].id}"
    assert (await async_client.delete(url, headers=world["headers"]["a"])).status_code == 204
    assert (await async_client.delete(url, headers=world["headers"]["a"])).status_code == 404


async def test_admin_edits_and_deletes_any_animal(async_client, world):
    headers = world["headers"]["admin"]
    url = f"/api/v1/animals/{world['animals'][1].id}"
    assert (await async_client.patch(url, json={"status": "adopted"}, headers=headers)).status_code == 200
    assert (await async_client.delete(url, headers=headers)).status_code == 204


async def test_list_is_filtered_for_foundations_but_not_for_others(async_client, world):
    own, other = world["animals"]

    def ids(response):
        return {a["id"] for a in response.json()}

    as_a = await async_client.get("/api/v1/animals", headers=world["headers"]["a"])
    assert own.id in ids(as_a) and other.id not in ids(as_a)
    assert {a["foundation_id"] for a in as_a.json()} == {world["foundations"][0].id}

    for headers in (None, world["headers"]["admin"], world["headers"]["adopter"]):
        response = await async_client.get("/api/v1/animals", headers=headers)
        assert {own.id, other.id} <= ids(response)

    unlinked = await async_client.get("/api/v1/animals", headers=world["headers"]["sin_fundacion"])
    assert unlinked.json() == []


async def test_invalid_token_is_treated_as_visitor_on_public_list(async_client, world):
    response = await async_client.get("/api/v1/animals", headers={"Authorization": "Bearer token-falso"})
    assert response.status_code == 200


async def test_private_location_only_for_owner_or_admin(async_client, world):
    animal = world["animals"][0]
    url = f"/api/v1/animals/management/{animal.id}"
    for role in ("a", "admin"):
        response = await async_client.get(url, headers=world["headers"][role])
        assert response.status_code == 200
        assert response.json()["latitude"] == pytest.approx(-45.5712)
        # Animales existentes antes de HU-A pueden no tener esta información.
        assert response.json()["keeping_place_type"] is None
        assert response.json()["keeping_place_address"] is None
    for role in ("b", "adopter", "sin_fundacion"):
        assert (await async_client.get(url, headers=world["headers"][role])).status_code == 403
    assert (await async_client.get(url)).status_code in (401, 403)
    listed = await async_client.get("/api/v1/animals/management", headers=world["headers"]["a"])
    assert [a["id"] for a in listed.json()] == [animal.id]
    assert (await async_client.get("/api/v1/animals/management", headers=world["headers"]["adopter"])).status_code == 403
    assert (await async_client.get("/api/v1/animals/management")).status_code in (401, 403)


async def test_foundation_sees_only_safe_interested_users_for_its_animals(async_client, db_session, world):
    own, other = world["animals"]
    adopter = world["users"]["adopter"]
    db_session.add_all([
        AnimalFavorite(user_id=adopter.id, animal_id=own.id),
        AnimalFavorite(user_id=adopter.id, animal_id=other.id),
    ])
    await db_session.commit()

    response = await async_client.get("/api/v1/animals/interested", headers=world["headers"]["a"])
    assert response.status_code == 200
    payload = response.json()
    assert [item["animal_id"] for item in payload] == [own.id]
    interested = payload[0]["interested"]
    # Sin "Quiero adoptar" el match queda vacío; sin "Conversar" no hay cuestionario (HU-G3)
    assert interested == [{
        "user_id": adopter.id, "full_name": adopter.full_name,
        "favorited_at": interested[0]["favorited_at"], "match_score": None, "questionnaire": None,
    }]
    assert not {"email", "rut", "phone", "rut_hash", "preferences"}.intersection(interested[0])

    # La otra fundación solo ve su propio animal, nunca los interesados del primero.
    other_response = await async_client.get("/api/v1/animals/interested", headers=world["headers"]["b"])
    assert [item["animal_id"] for item in other_response.json()] == [other.id]
    assert (await async_client.get("/api/v1/animals/interested", headers=world["headers"]["adopter"])).status_code == 403


async def test_interested_of_one_animal_is_only_for_its_foundation(async_client, db_session, world):
    own, _ = world["animals"]
    adopter = world["users"]["adopter"]
    url = f"/api/v1/animals/{own.id}/interested"

    # Sin interesados: lista vacía, no error
    empty = await async_client.get(url, headers=world["headers"]["a"])
    assert empty.status_code == 200
    assert empty.json() == {"animal_id": own.id, "animal_name": own.name, "animal_status": "available", "interested": []}

    db_session.add(AnimalFavorite(user_id=adopter.id, animal_id=own.id))
    await db_session.commit()
    assert len((await async_client.get(url, headers=world["headers"]["a"])).json()["interested"]) == 1

    # Otra fundación y el adoptante reciben 403; el administrador sí lo ve
    assert (await async_client.get(url, headers=world["headers"]["b"])).status_code == 403
    assert (await async_client.get(url, headers=world["headers"]["adopter"])).status_code == 403
    assert (await async_client.get(url, headers=world["headers"]["admin"])).status_code == 200
    assert (await async_client.get("/api/v1/animals/999999999/interested", headers=world["headers"]["a"])).status_code == 404

    # Al quitar el favorito, desaparece de la lista
    removed = await async_client.delete(f"/api/v1/animals/{own.id}/favorite", headers=world["headers"]["adopter"])
    assert removed.status_code == 204
    assert (await async_client.get(url, headers=world["headers"]["a"])).json()["interested"] == []


async def test_interested_shows_match_score_with_adoption_profile(async_client, db_session, world):
    own, _ = world["animals"]
    adopter = world["users"]["adopter"]
    # Gato pequeño de energía 2: coincide especie y tamaño, no la energía → (30 + 25) / 75
    adopter.preferences = {
        "adoption_profile": {"housing_type": "departamento"},
        "preferred_species": "gato", "preferred_size": "pequeño", "preferred_energy_level": 5,
    }
    db_session.add(adopter)
    db_session.add(AnimalFavorite(user_id=adopter.id, animal_id=own.id))
    await db_session.commit()

    response = await async_client.get(f"/api/v1/animals/{own.id}/interested", headers=world["headers"]["a"])
    assert response.json()["interested"][0]["match_score"] == 73.33


async def test_keeping_place_is_private_and_validated(async_client, world):
    headers = world["headers"]["a"]
    missing = {key: value for key, value in NEW_ANIMAL.items() if key != "keeping_place_type"}
    assert (await async_client.post("/api/v1/animals", json=missing, headers=headers)).status_code == 422
    bad_type = {**NEW_ANIMAL, "keeping_place_type": "casa"}
    assert (await async_client.post("/api/v1/animals", json=bad_type, headers=headers)).status_code == 422
    bad_address = {**NEW_ANIMAL, "keeping_place_address": "   "}
    assert (await async_client.post("/api/v1/animals", json=bad_address, headers=headers)).status_code == 422
    missing_photo = {key: value for key, value in NEW_ANIMAL.items() if key != "photo_url"}
    assert (await async_client.post("/api/v1/animals", json=missing_photo, headers=headers)).status_code == 422
    blank_photo = {**NEW_ANIMAL, "photo_url": "   "}
    assert (await async_client.post("/api/v1/animals", json=blank_photo, headers=headers)).status_code == 422

    created = await async_client.post("/api/v1/animals", json=NEW_ANIMAL, headers=headers)
    assert created.status_code == 201
    animal_id = created.json()["id"]
    private = await async_client.get(f"/api/v1/animals/management/{animal_id}", headers=headers)
    assert private.json()["keeping_place_address"] == NEW_ANIMAL["keeping_place_address"]
    updated = await async_client.patch(
        f"/api/v1/animals/{animal_id}",
        json={"keeping_place_type": "refugio", "keeping_place_address": "Refugio central"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert "keeping_place_type" not in updated.json()
    assert (await async_client.patch(f"/api/v1/animals/{animal_id}", json={"keeping_place_address": None}, headers=headers)).status_code == 422

    for endpoint in [
        "/api/v1/animals",
        "/api/v1/animals/nearby?lat=-45.5712&lng=-72.0685&radius_km=1",
        "/api/v1/foundations",
    ]:
        payload = (await async_client.get(endpoint)).json()
        serialized = str(payload)
        assert "keeping_place_type" not in serialized
        assert "keeping_place_address" not in serialized


async def test_commune_is_independent_of_private_point_on_create_and_update(async_client, world):
    headers = world["headers"]["a"]
    public_commune = "Ñuñoa"
    catalog = (await async_client.get("/api/v1/animals/communes")).json()
    assert public_commune in catalog
    body = {**NEW_ANIMAL, "public_commune": public_commune}
    created = await async_client.post("/api/v1/animals", json=body, headers=headers)
    assert created.status_code == 201
    animal = created.json()
    assert animal["commune_point"] != [body["latitude"], body["longitude"]]
    url = f"/api/v1/animals/{animal['id']}"
    updated = await async_client.patch(url, headers=headers, json={"latitude": -33.45, "longitude": -70.67})
    assert updated.status_code == 200
    assert updated.json()["commune_point"] == animal["commune_point"]
    assert updated.json()["latitude"] == -33.45
    for endpoint in ["/api/v1/animals", "/api/v1/animals/nearby?lat=-33.45&lng=-70.67&radius_km=1"]:
        items = (await async_client.get(endpoint)).json()
        public = next(item for item in items if item["id"] == animal["id"])
        assert public["commune_point"] == animal["commune_point"]
        assert public["public_commune"] == public_commune
        assert not {"latitude", "longitude", "distance_km", "location"}.intersection(public)
    assert (await async_client.patch(url, headers=headers, json={"public_commune": "Dirección particular"})).status_code == 422
    cleared = await async_client.patch(url, headers=headers, json={"public_commune": None})
    assert cleared.json()["commune_point"] is None
    assert cleared.json()["latitude"] == -33.45
