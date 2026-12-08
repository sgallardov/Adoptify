from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt

from app.core.config import settings

ALGORITHM = "HS256"


def hash_password(plain: str) -> str:
    """Convierte una contraseña en texto plano en un hash bcrypt."""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Compara una contraseña con su hash. Un hash inválido nunca coincide."""
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(subject: str, user_id: Optional[int] = None) -> str:
    """Genera un JWT firmado que expira según ACCESS_TOKEN_EXPIRE_MINUTES.

    user_id va en el claim "uid": si la cuenta se elimina y alguien crea otra con el mismo correo,
    el token antiguo no sirve para la cuenta nueva (tiene otro id).
    """
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    claims: dict = {"sub": subject, "exp": expire}
    if user_id is not None:
        claims["uid"] = user_id
    return jwt.encode(claims, settings.SECRET_KEY, algorithm=ALGORITHM)


def decode_access_claims(token: str) -> Optional[dict]:
    """Retorna los claims del token o None si no es válido o expiró."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None


def decode_access_token(token: str) -> Optional[str]:
    """Retorna el 'sub' del token (el email) o None si el token no es válido o expiró."""
    claims = decode_access_claims(token)
    return claims.get("sub") if claims else None
