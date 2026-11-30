import os
from pathlib import Path
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import User


# ==================================================
# CONFIGURACION DE SEGURIDAD
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")

SECRET_KEY = os.getenv("SECRET_KEY", "")

if (
    len(SECRET_KEY.encode("utf-8")) < 32
    or SECRET_KEY == "cambia_esta_clave_en_el_env"
):
    raise RuntimeError(
        "SECRET_KEY no configurada correctamente."
    )

ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

if not 1 <= ACCESS_TOKEN_EXPIRE_MINUTES <= 60:
    raise RuntimeError(
        "La caducidad del token debe estar entre 1 y 60 minutos."
    )

TOKEN_ISSUER = "agrotech-api"
TOKEN_AUDIENCE = "agrotech-frontend"

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login"
)


# ==================================================
# GESTION DE CONTRASEÑAS
# ==================================================

def get_password_hash(password: str) -> str:

    password_bytes = password.encode("utf-8")

    if len(password) < 12:
        raise ValueError(
            "La contraseña debe tener al menos 12 caracteres."
        )

    if len(password_bytes) > 72:
        raise ValueError(
            "La contraseña supera el limite de bcrypt."
        )

    return bcrypt.hashpw(
        password_bytes,
        bcrypt.gensalt(rounds=12),
    ).decode("utf-8")


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:

    if not isinstance(plain_password, str):
        return False

    if not isinstance(hashed_password, str):
        return False

    if not hashed_password.startswith(
        ("$2a$", "$2b$", "$2y$")
    ):
        return False

    password_bytes = plain_password.encode("utf-8")

    if not password_bytes or len(password_bytes) > 72:
        return False

    try:
        return bcrypt.checkpw(
            password_bytes,
            hashed_password.encode("utf-8"),
        )

    except (ValueError, TypeError):
        return False


# ==================================================
# GENERACION DE TOKENS JWT
# ==================================================

def create_access_token(data: dict) -> str:

    subject = data.get("sub")

    if not isinstance(subject, str) or not subject:
        raise ValueError("Identidad de usuario no valida.")

    now = datetime.now(timezone.utc)

    payload = {
        "sub": subject,
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        ),
        "iss": TOKEN_ISSUER,
        "aud": TOKEN_AUDIENCE,
        "token_type": "access",
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


# ==================================================
# VALIDACION DE TOKENS JWT
# ==================================================

def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token invalido o expirado",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            issuer=TOKEN_ISSUER,
            audience=TOKEN_AUDIENCE,
            options={
                "require": [
                    "sub",
                    "iat",
                    "nbf",
                    "exp",
                    "iss",
                    "aud",
                    "token_type",
                ]
            },
        )

        username = payload.get("sub")

        if not isinstance(username, str) or not username:
            raise credentials_exception

        if payload.get("token_type") != "access":
            raise credentials_exception

    except jwt.PyJWTError:
        raise credentials_exception

    user = (
        db.query(User)
        .filter(User.username == username)
        .first()
    )

    if user is None:
        raise credentials_exception

    return user

# ==================================================
# AUTORIZACION DE ADMINISTRADORES
# ==================================================

def require_admin(
    current_user: User = Depends(get_current_user),
) -> User:

    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para esta operacion",
        )

    return current_user