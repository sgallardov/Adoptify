"""Validación del RUT con dígito verificador (módulo 11) al registrarse."""
import uuid

import pytest
from sqlalchemy import delete

from app.core.rut import CHECK_DIGIT_ERROR, FORMAT_ERROR, LEGACY_TEST_RUTS, normalize_rut, rut_check_digit
from app.models.user import User


@pytest.mark.parametrize(
    "rut, expected",
    [
        ("12.345.678-5", "12345678-5"),
        ("12345678-5", "12345678-5"),
        ("11.111.111-1", "11111111-1"),
        ("6.000.000-K", "6000000-K"),
        ("6.000.000-k", "6000000-K"),
        ("1000013-0", "1000013-0"),
        ("  1000005-k ", "1000005-K"),
    ],
)
def test_accepts_valid_check_digit_and_normalizes(rut, expected):
    assert normalize_rut(rut) == expected


def test_check_digit_covers_the_11_and_10_cases():
    # 11 - (suma % 11) da 11 → 0 y da 10 → K
    assert rut_check_digit("1000013") == "0"
    assert rut_check_digit("1000005") == "K"
    assert rut_check_digit("12345678") == "5"


@pytest.mark.parametrize("rut", ["12.345.678-9", "12345678-K", "1000013-1", "6000000-0"])
def test_rejects_wrong_check_digit(rut):
    with pytest.raises(ValueError) as error:
        normalize_rut(rut)
    assert str(error.value) == CHECK_DIGIT_ERROR


@pytest.mark.parametrize("rut", ["12.345.6789-5", "abc", "12345678", "1.234-5"])
def test_bad_format_keeps_the_format_message(rut):
    with pytest.raises(ValueError) as error:
        normalize_rut(rut)
    assert str(error.value) == FORMAT_ERROR


def test_legacy_test_accounts_are_the_only_exception():
    # Excepción temporal documentada en core/rut.py: las cuentas del seed siguen funcionando
    for rut in LEGACY_TEST_RUTS:
        assert normalize_rut(rut) == rut
        body, digit = rut.split("-")
        assert rut_check_digit(body) != digit
    with pytest.raises(ValueError):
        normalize_rut("18765432-2")


async def test_register_with_wrong_check_digit_returns_422_in_spanish(async_client):
    response = await async_client.post(
        "/api/v1/auth/register",
        json={"email": f"rut_dv_{uuid.uuid4().hex[:8]}@adoptify.cl", "rut": "12.345.678-9", "password": "ClaveSegura123!", "full_name": "Ana Prueba"},
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == CHECK_DIGIT_ERROR


async def test_register_with_valid_check_digit_works(async_client, db_session):
    email = f"rut_dv_{uuid.uuid4().hex[:8]}@adoptify.cl"
    rut = f"{uuid.uuid4().int % 60_000_000 + 30_000_000}"
    try:
        response = await async_client.post(
            "/api/v1/auth/register",
            json={"email": email, "rut": f"{rut}-{rut_check_digit(rut).lower()}", "password": "ClaveSegura123!", "full_name": "Ana Prueba"},
        )
        assert response.status_code == 201
    finally:
        await db_session.execute(delete(User).where(User.email == email))
        await db_session.commit()
