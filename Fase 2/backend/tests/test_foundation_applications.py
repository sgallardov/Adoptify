"""Postulación de una fundación nueva (HU-AR): pública para postular, solo admin para aprobar/rechazar."""
import random
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.foundation import Foundation
from app.models.foundation_application import FoundationApplication
from app.models.user import User
from app.core.rut import rut_check_digit

PASSWORD = "ClaveSegura123!"
URL = "/api/v1/foundation-applications"
ADMIN_URL = "/api/v1/admin/foundation-applications"


def unique_rut() -> str:
    body = str(random.randint(30_000_000, 99_999_999))
    return f"{body}-{rut_check_digit(body)}"


def payload(tag: str, **overrides) -> dict:
    data = {
        "foundation_name": f"Patitas Felices {tag}",
        "rut": unique_rut(),
        "contact_name": "Ana Soto",
        "contact_email": f"test_postula_{tag}@adoptify.cl",
        "contact_phone": "+56 9 1234 5678",
        "commune": "Ñuñoa",
        "address": "Av. Grecia 1234, Ñuñoa",
        "website": "https://patitasfelices.cl",
        "description": "Rescatamos y damos en adopción perros y gatos de la zona oriente desde hace cinco años.",
    }
    data.update(overrides)
    return data


@pytest.fixture
async def admin(async_client: AsyncClient, db_session: AsyncSession):
    tag = uuid.uuid4().hex[:8]
    user = User(
        email=f"test_postula_admin_{tag}@adoptify.cl", rut=unique_rut(), hashed_password=hash_password(PASSWORD),
        full_name="Admin Test", role="admin", preferences={},
    )
    db_session.add(user)
    await db_session.commit()
    response = await async_client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
    yield {"headers": {"Authorization": f"Bearer {response.json()['access_token']}"}, "tag": tag}
    await db_session.execute(delete(User).where(User.id == user.id))
    await db_session.commit()


async def _cleanup(db_session: AsyncSession, tag: str):
    await db_session.execute(delete(User).where(User.email.like(f"%{tag}%")))
    await db_session.execute(delete(Foundation).where(Foundation.email.like(f"%{tag}%")))
    await db_session.execute(delete(FoundationApplication).where(FoundationApplication.contact_email.like(f"%{tag}%")))
    await db_session.commit()


async def test_apply_creates_pending_application(async_client: AsyncClient, db_session: AsyncSession):
    tag = uuid.uuid4().hex[:8]
    try:
        response = await async_client.post(URL, json=payload(tag))
        assert response.status_code == 201
        body = response.json()
        assert body["status"] == "pending"
        assert body["rut"] == body["rut"].upper()
    finally:
        await _cleanup(db_session, tag)


async def test_apply_rejects_duplicate_email(async_client: AsyncClient, db_session: AsyncSession):
    tag = uuid.uuid4().hex[:8]
    try:
        first = payload(tag)
        response = await async_client.post(URL, json=first)
        assert response.status_code == 201

        second = payload(tag, rut=unique_rut())
        response = await async_client.post(URL, json=second)
        assert response.status_code == 409
    finally:
        await _cleanup(db_session, tag)


async def test_apply_without_admin_cannot_list(async_client: AsyncClient):
    response = await async_client.get(ADMIN_URL)
    assert response.status_code == 401


async def test_admin_can_approve_and_create_account(async_client: AsyncClient, db_session: AsyncSession, admin):
    tag = admin["tag"]
    try:
        response = await async_client.post(URL, json=payload(tag))
        application_id = response.json()["id"]

        response = await async_client.get(ADMIN_URL, headers=admin["headers"])
        assert response.status_code == 200
        assert any(item["id"] == application_id for item in response.json())

        response = await async_client.post(f"{ADMIN_URL}/{application_id}/approve", headers=admin["headers"])
        assert response.status_code == 200
        assert response.json()["status"] == "approved"

        foundation = (
            await db_session.execute(select(Foundation).where(Foundation.email == f"test_postula_{tag}@adoptify.cl"))
        ).scalar_one_or_none()
        assert foundation is not None
        user = (
            await db_session.execute(select(User).where(User.email == f"test_postula_{tag}@adoptify.cl"))
        ).scalar_one_or_none()
        assert user is not None
        assert user.role == "foundation"
        assert user.foundation_id == foundation.id
    finally:
        await _cleanup(db_session, tag)


async def test_admin_can_reject_with_reason(async_client: AsyncClient, db_session: AsyncSession, admin):
    tag = admin["tag"]
    try:
        response = await async_client.post(URL, json=payload(tag))
        application_id = response.json()["id"]

        response = await async_client.post(f"{ADMIN_URL}/{application_id}/reject", json={"reason": "no"}, headers=admin["headers"])
        assert response.status_code == 422  # motivo muy corto

        response = await async_client.post(
            f"{ADMIN_URL}/{application_id}/reject", json={"reason": "Falta información de contacto"}, headers=admin["headers"]
        )
        assert response.status_code == 200
        assert response.json()["status"] == "rejected"
        assert response.json()["rejection_reason"] == "Falta información de contacto"
    finally:
        await _cleanup(db_session, tag)


async def test_cannot_resolve_application_twice(async_client: AsyncClient, db_session: AsyncSession, admin):
    tag = admin["tag"]
    try:
        response = await async_client.post(URL, json=payload(tag))
        application_id = response.json()["id"]
        response = await async_client.post(f"{ADMIN_URL}/{application_id}/approve", headers=admin["headers"])
        assert response.status_code == 200

        response = await async_client.post(f"{ADMIN_URL}/{application_id}/approve", headers=admin["headers"])
        assert response.status_code == 409
    finally:
        await _cleanup(db_session, tag)


async def test_non_admin_cannot_approve(async_client: AsyncClient, db_session: AsyncSession, admin):
    tag = admin["tag"]
    try:
        response = await async_client.post(URL, json=payload(tag))
        application_id = response.json()["id"]
        adopter = User(
            email=f"test_postula_adoptante_{tag}@adoptify.cl", rut=unique_rut(), hashed_password=hash_password(PASSWORD),
            full_name="Adoptante Test", role="adopter", preferences={},
        )
        db_session.add(adopter)
        await db_session.commit()
        login = await async_client.post("/api/v1/auth/login", json={"email": adopter.email, "password": PASSWORD})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        response = await async_client.post(f"{ADMIN_URL}/{application_id}/approve", headers=headers)
        assert response.status_code == 403
    finally:
        await _cleanup(db_session, tag)
