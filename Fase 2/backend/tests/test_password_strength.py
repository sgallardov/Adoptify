"""Contraseña segura al registrarse y al cambiarla (HU-AN): mayúscula, minúscula, número y símbolo."""
import pytest
from pydantic import ValidationError

from app.schemas.user import PasswordChange, UserCreate, validate_password_strength

VALID = ["ClaveSegura123!", "Aa1!aaaa", "Ñandú-2026x", "con_Guion_bajo9"]


@pytest.mark.parametrize("password", VALID)
def test_accepts_passwords_that_meet_every_rule(password):
    assert validate_password_strength(password) == password


@pytest.mark.parametrize(
    "password, missing",
    [
        ("clavesegura123!", "una mayúscula"),
        ("CLAVESEGURA123!", "una minúscula"),
        ("ClaveSegura!!!!", "un número"),
        ("ClaveSegura1234", "un símbolo"),
        ("clavesegura", "una mayúscula, un número, un símbolo"),
    ],
)
def test_names_exactly_what_is_missing(password, missing):
    with pytest.raises(ValueError) as error:
        validate_password_strength(password)
    assert str(error.value) == f"La contraseña debe incluir al menos {missing}"


def test_spaces_do_not_count_as_symbol():
    with pytest.raises(ValueError, match="un símbolo"):
        validate_password_strength("Clave Segura 123")


def test_over_72_bytes_is_rejected_first():
    with pytest.raises(ValueError, match="demasiado larga"):
        validate_password_strength("Ñ" * 40 + "a1!")


def test_register_and_change_use_the_same_rules():
    with pytest.raises(ValidationError):
        UserCreate(email="a@b.cl", rut="12345678-5", password="sinmayuscula1!", full_name="Ana Prueba")
    with pytest.raises(ValidationError):
        PasswordChange(current_password="x", new_password="SinNumero!!")
    assert PasswordChange(current_password="x", new_password="Nueva#Clave9").new_password == "Nueva#Clave9"


async def test_register_rejects_weak_password_in_spanish_without_echoing_it(async_client):
    response = await async_client.post(
        "/api/v1/auth/register",
        json={"email": "debil_hu_an@adoptify.cl", "rut": "11111111-1", "password": "clavedebil1", "full_name": "Ana Prueba"},
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "La contraseña debe incluir al menos una mayúscula, un símbolo"
    assert "clavedebil1" not in response.text
