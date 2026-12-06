"""Chat cerrado al rechazar una postulación (HU-AJ): solo lectura, y se reabre con el siguiente caso."""
from geoalchemy2.elements import WKTElement
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.animal import Animal
from app.models.animal_favorite import AnimalFavorite
from tests.test_conversations import URL, open_chat, world  # noqa: F401  (world es un fixture)

APPLICATIONS = "/api/v1/adoption-applications"
PROFILE = {
    "housing_type": "departamento", "has_kids": "no", "has_pets": "si", "hours_alone": "2_5",
    "wanted_species": ["gato"], "wanted_sizes": ["pequeño"],
}
CLOSED = "Esta conversación está cerrada: la postulación fue rechazada."


async def apply(client: AsyncClient, world: dict, animal_id: int, who: str = "liker"):
    response = await client.post(f"{APPLICATIONS}/animals/{animal_id}", json={"profile": PROFILE}, headers=world["headers"][who])
    assert response.status_code == 201
    return response


async def application_id(client: AsyncClient, world: dict, animal_id: int, foundation: str = "a") -> int:
    listed = (await client.get(f"{APPLICATIONS}/foundation", headers=world["headers"][foundation])).json()
    return next(item["id"] for item in listed if item["animal_id"] == animal_id)


async def set_status(client: AsyncClient, world: dict, application: int, status: str, foundation: str = "a"):
    response = await client.patch(
        f"{APPLICATIONS}/{application}/status", json={"status": status}, headers=world["headers"][foundation],
    )
    assert response.status_code == 200
    return response


async def chat(client: AsyncClient, world: dict, conversation_id: int, who: str) -> dict:
    listed = (await client.get(URL, headers=world["headers"][who])).json()
    return next(c for c in listed if c["id"] == conversation_id)


async def send(client: AsyncClient, world: dict, conversation_id: int, who: str, body: str = "Hola"):
    return await client.post(f"{URL}/{conversation_id}/messages", json={"body": body}, headers=world["headers"][who])


async def second_animal(db: AsyncSession, world: dict, foundation: int = 0) -> Animal:
    animal = Animal(
        foundation_id=world["foundations"][foundation].id, name="Test Chat Animal Otro", species="gato",
        gender="macho", size="pequeño", energy_level=2, location=WKTElement("POINT(-70.6 -33.4)", srid=4326),
    )
    db.add(animal)
    await db.commit()
    return animal


async def test_rejecting_an_application_closes_the_chat_in_read_only(async_client, world):
    animal_id = world["animals"][0].id
    await apply(async_client, world, animal_id)
    conversation_id = (await open_chat(async_client, world, "a", "liker")).json()["id"]
    await send(async_client, world, conversation_id, "a", "Revisamos tu ficha")
    assert (await chat(async_client, world, conversation_id, "liker"))["closed"] is False

    await set_status(async_client, world, await application_id(async_client, world, animal_id), "rejected")

    # Los dos lados lo ven cerrado y ninguno puede escribir
    assert (await chat(async_client, world, conversation_id, "liker"))["closed"] is True
    assert (await chat(async_client, world, conversation_id, "a"))["closed"] is True
    for who in ("liker", "a", "a2"):
        refused = await send(async_client, world, conversation_id, who)
        assert refused.status_code == 409
        assert refused.json()["detail"] == CLOSED
    # El historial se sigue viendo
    history = await async_client.get(f"{URL}/{conversation_id}/messages", headers=world["headers"]["liker"])
    assert [m["body"] for m in history.json()] == ["Revisamos tu ficha"]


async def test_other_statuses_do_not_close_the_chat(async_client, world):
    animal_id = world["animals"][0].id
    await apply(async_client, world, animal_id)
    conversation_id = (await open_chat(async_client, world, "a", "liker")).json()["id"]
    application = await application_id(async_client, world, animal_id)
    for status in ("reviewing", "invited_to_chat", "approved"):
        await set_status(async_client, world, application, status)
        assert (await chat(async_client, world, conversation_id, "liker"))["closed"] is False
    assert (await send(async_client, world, conversation_id, "liker")).status_code == 201


async def test_chats_with_other_foundations_are_not_affected(async_client, world, db_session):
    # Matías (liker) también conversa con la fundación B
    db_session.add(AnimalFavorite(user_id=world["users"]["liker"].id, animal_id=world["animals"][1].id))
    await db_session.commit()
    animal_id = world["animals"][0].id
    await apply(async_client, world, animal_id)
    with_a = (await open_chat(async_client, world, "a", "liker")).json()["id"]
    with_b = (await open_chat(async_client, world, "b", "liker")).json()["id"]

    await set_status(async_client, world, await application_id(async_client, world, animal_id), "rejected")

    assert (await chat(async_client, world, with_a, "liker"))["closed"] is True
    assert (await chat(async_client, world, with_b, "liker"))["closed"] is False
    assert (await send(async_client, world, with_b, "liker")).status_code == 201


async def test_a_new_application_reopens_the_chat(async_client, world, db_session):
    animal_id = world["animals"][0].id
    await apply(async_client, world, animal_id)
    conversation_id = (await open_chat(async_client, world, "a", "liker")).json()["id"]
    await set_status(async_client, world, await application_id(async_client, world, animal_id), "rejected")
    assert (await chat(async_client, world, conversation_id, "liker"))["closed"] is True

    other = await second_animal(db_session, world)
    await apply(async_client, world, other.id)
    assert (await chat(async_client, world, conversation_id, "liker"))["closed"] is False
    assert (await send(async_client, world, conversation_id, "liker", "¡Postulé a otro!")).status_code == 201


async def test_conversar_and_inviting_reopen_the_chat(async_client, world, db_session):
    animal_id = world["animals"][0].id
    other = await second_animal(db_session, world)
    await apply(async_client, world, animal_id)
    await apply(async_client, world, other.id)
    conversation_id = (await open_chat(async_client, world, "a", "liker")).json()["id"]

    # Rechazar una cierra el chat aunque quede otra postulación activa
    await set_status(async_client, world, await application_id(async_client, world, animal_id), "rejected")
    assert (await chat(async_client, world, conversation_id, "a"))["closed"] is True
    # "Invitar a conversar" en la otra lo reabre
    await set_status(async_client, world, await application_id(async_client, world, other.id), "invited_to_chat")
    assert (await chat(async_client, world, conversation_id, "a"))["closed"] is False

    # Cerrado de nuevo, "Conversar" también lo reabre
    await set_status(async_client, world, await application_id(async_client, world, other.id), "rejected")
    assert (await chat(async_client, world, conversation_id, "a"))["closed"] is True
    reopened = await open_chat(async_client, world, "a", "liker")
    assert reopened.json()["closed"] is False


async def test_rejecting_the_questionnaire_closes_the_chat_and_accepting_does_not(async_client, world, db_session):
    one_question = {"questions": [{"label": "¿Tienes patio?", "kind": "yes_no", "options": [], "required": True}]}
    saved = await async_client.put("/api/v1/foundations/me/adoption-form", json=one_question, headers=world["headers"]["a"])
    assert saved.status_code == 200
    other = await second_animal(db_session, world)

    async def answered_questionnaire(animal_id: int) -> tuple[int, int]:
        opened = await async_client.post(
            URL, json={"user_id": world["users"]["liker"].id, "animal_id": animal_id}, headers=world["headers"]["a"],
        )
        conversation_id = opened.json()["id"]
        messages = (await async_client.get(f"{URL}/{conversation_id}/messages", headers=world["headers"]["liker"])).json()
        form_id = [m for m in messages if m["kind"] == "question"][-1]["question"]["form_id"]
        answered = await async_client.post(
            f"{URL}/{conversation_id}/forms/{form_id}/answer", json={"answer": True}, headers=world["headers"]["liker"],
        )
        assert answered.status_code == 201
        return conversation_id, form_id

    async def decide(form_id: int, decision: str):
        response = await async_client.post(
            f"/api/v1/adoption-form-requests/{form_id}/decision",
            json={"decision": decision, "message": f"Decisión: {decision}"}, headers=world["headers"]["a"],
        )
        assert response.status_code == 200

    conversation_id, form_id = await answered_questionnaire(world["animals"][0].id)
    await decide(form_id, "rejected")
    closed = await chat(async_client, world, conversation_id, "liker")
    assert closed["closed"] is True
    # El mensaje del rechazo alcanza a llegar: es lo último del historial
    assert closed["last_message"]["body"] == "Decisión: rejected"

    # "Conversar" por otra mascota lo reabre con su cuestionario; aceptarla lo deja abierto
    conversation_id, form_id = await answered_questionnaire(other.id)
    await decide(form_id, "accepted")
    assert (await chat(async_client, world, conversation_id, "liker"))["closed"] is False


async def test_a_closed_chat_does_not_accept_questionnaire_answers(async_client, world):
    opened = await async_client.post(
        URL, json={"user_id": world["users"]["liker"].id, "animal_id": world["animals"][0].id}, headers=world["headers"]["a"],
    )
    conversation_id = opened.json()["id"]
    messages = (await async_client.get(f"{URL}/{conversation_id}/messages", headers=world["headers"]["liker"])).json()
    question = next(m for m in messages if m["kind"] == "question")["question"]
    # La persona también postuló por ficha y la fundación la rechaza: el cuestionario a medias queda cerrado
    await apply(async_client, world, world["animals"][0].id)
    await set_status(async_client, world, await application_id(async_client, world, world["animals"][0].id), "rejected")
    refused = await async_client.post(
        f"{URL}/{conversation_id}/forms/{question['form_id']}/answer",
        json={"answer": True if question["kind"] == "yes_no" else (question["options"] or ["Sí"])[0]},
        headers=world["headers"]["liker"],
    )
    assert refused.status_code == 409
    assert refused.json()["detail"] == CLOSED
