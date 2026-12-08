import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.rut import normalize_rut

# Acceso desde el que se inicia sesión: "user" (app) o "foundation" (portal). La app no lo envía.
AccountType = Literal["user", "foundation"]

# bcrypt solo admite contraseñas de hasta 72 bytes (una "ñ" o una tilde ocupan 2)
MAX_PASSWORD_BYTES = 72


def normalize_email(value: str) -> str:
    """Los correos se guardan y comparan en minúsculas: Prueba@x.cl y prueba@x.cl son la misma cuenta."""
    return value.strip().lower()


def validate_password_strength(value: str) -> str:
    """
    Reglas de la contraseña al crearla o cambiarla (HU-AN): 8 caracteres como mínimo (lo exige el Field),
    72 bytes como máximo, y al menos una mayúscula, una minúscula, un número y un símbolo.
    Las cuentas ya creadas con contraseñas más simples siguen entrando: esto no se aplica al iniciar sesión.
    """
    if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("La contraseña es demasiado larga (máximo 72 bytes; las letras con tilde o ñ cuentan doble)")
    missing = [
        label
        for label, ok in (
            ("una mayúscula", any(c.isupper() for c in value)),
            ("una minúscula", any(c.islower() for c in value)),
            ("un número", any(c.isdigit() for c in value)),
            ("un símbolo", any(not c.isalnum() and not c.isspace() for c in value)),
        )
        if not ok
    ]
    if missing:
        raise ValueError(f"La contraseña debe incluir al menos {', '.join(missing)}")
    return value


NormalizedEmail = Annotated[EmailStr, AfterValidator(normalize_email)]
NormalizedRut = Annotated[str, AfterValidator(normalize_rut)]


class UserCreate(BaseModel):
    """
    Datos para registrar un nuevo usuario.
    """
    email: NormalizedEmail = Field(..., examples=["adoptante@adoptify.cl"])
    rut: NormalizedRut = Field(..., description="RUT con o sin puntos; se guarda como 12345678-5", examples=["12.345.678-5"])
    password: str = Field(..., min_length=8, description="8 caracteres o más (máximo 72 bytes), con mayúscula, minúscula, número y símbolo")
    full_name: str = Field(..., min_length=2, max_length=255)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        clean = value.strip()
        if len(clean) < 2:
            raise ValueError("El nombre debe tener al menos 2 caracteres")
        return clean


_CHILEAN_MOBILE = re.compile(r"^(?:\+?56)?9\d{8}$")


def normalize_phone(value: str | None) -> str | None:
    """Celular chileno guardado como +569XXXXXXXX. Vacío = sin teléfono."""
    if value is None:
        return None
    digits = re.sub(r"[\s\-().]", "", value)
    if not digits:
        return None
    if not _CHILEAN_MOBILE.match(digits):
        raise ValueError("El teléfono debe ser un celular chileno, por ejemplo +56 9 1234 5678")
    return "+56" + digits[-9:]


class ProfileUpdate(BaseModel):
    """
    Datos que la persona puede cambiar de su cuenta. Mismas reglas del nombre que en el registro.
    El teléfono es opcional: si no viene se deja como está; si viene vacío se borra.
    """
    full_name: str = Field(..., min_length=2, max_length=255)
    phone: str | None = Field(None, max_length=50, description="Celular chileno (+56 9 XXXX XXXX); vacío lo borra")

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        return UserCreate.validate_full_name(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_phone(value)


class PasswordChange(BaseModel):
    """Cambio de contraseña con sesión iniciada: se pide la actual para confirmar que es la misma persona."""
    current_password: str = Field(..., min_length=1, max_length=200)
    new_password: str = Field(..., min_length=8, description="8 caracteres o más (máximo 72 bytes), con mayúscula, minúscula, número y símbolo")

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return validate_password_strength(value)


class UserPublic(BaseModel):
    """
    Datos de un usuario que se pueden devolver al cliente (nunca incluye la contraseña).
    """
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    rut: str
    full_name: str
    phone: str | None = None
    role: str
    two_factor_enabled: bool = False


class LoginRequest(BaseModel):
    """
    Credenciales para iniciar sesión.
    """
    email: NormalizedEmail
    password: str
    # La app usa un solo login (sin tipo): entra cualquier cuenta y la app muestra la vista según el rol.
    # El portal web manda 'foundation' para que solo entren fundaciones.
    account_type: AccountType | None = Field(
        None, description="Opcional. 'user' solo adoptantes, 'foundation' solo fundaciones; sin valor, cualquier cuenta"
    )


class TokenResponse(BaseModel):
    """
    Token de acceso que el cliente envía en el header Authorization: Bearer <token>.
    """
    access_token: str
    token_type: str = "bearer"
    role: str


# Código de 6 dígitos que llega al correo (HU-I)
VerificationCode = Annotated[str, Field(pattern=r"^\d{6}$", description="Código de 6 dígitos recibido por correo")]


class ChallengeResponse(BaseModel):
    """
    Se envió un código al correo. Con la verificación en dos pasos activa, POST /auth/login responde esto
    (202) en vez del token; el token llega después con POST /auth/verify-code.
    """
    challenge_id: str
    email_hint: str = Field(..., description="Correo al que se envió, parcialmente oculto: m***r@gmail.com")
    expires_in_minutes: int
    resend_in_seconds: int


class VerifyCodeRequest(BaseModel):
    challenge_id: str = Field(..., max_length=36)
    code: VerificationCode


class ResendCodeRequest(BaseModel):
    challenge_id: str = Field(..., max_length=36)


class AccountDeleteRequest(BaseModel):
    """Eliminar la cuenta pide la contraseña actual, para confirmar que es la misma persona."""
    password: str = Field(..., min_length=1, max_length=200)


class TwoFactorDisableRequest(BaseModel):
    """Desactivar la verificación en dos pasos pide la contraseña actual."""
    password: str
