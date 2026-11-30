
import bcrypt

from collections import deque
from threading import Lock
from time import monotonic

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)

from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..schemas import Token
from ..auth import verify_password, create_access_token


router = APIRouter(
    prefix="/api",
    tags=["Autenticación"],
)


# ==================================================
# PROTECCION CONTRA FUERZA BRUTA
# ==================================================

WINDOW_SECONDS = 300

MAX_ATTEMPTS_IP = 20
MAX_ATTEMPTS_USER = 5

MAX_TRACKED_KEYS = 10000

attempts = {}
attempts_lock = Lock()

DUMMY_HASH = bcrypt.hashpw(
    b"agrotech-dummy-password",
    bcrypt.gensalt(rounds=12),
).decode("utf-8")


def check_rate_limit(request: Request, username: str):

    ip = (
        request.client.host
        if request.client
        else "unknown"
    )

    now = monotonic()

    ip_key = ("ip", ip)
    user_key = ("user", ip, username.casefold())

    with attempts_lock:

        # Eliminar intentos caducados.
        for key in list(attempts):

            queue = attempts[key]

            while queue and now - queue[0] >= WINDOW_SECONDS:
                queue.popleft()

            if not queue:
                del attempts[key]

        rules = [
            (ip_key, MAX_ATTEMPTS_IP),
            (user_key, MAX_ATTEMPTS_USER),
        ]

        for key, limit in rules:

            queue = attempts.get(key)

            if queue and len(queue) >= limit:

                retry_after = max(
                    1,
                    int(WINDOW_SECONDS - (now - queue[0])) + 1,
                )

                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Demasiados intentos. Inténtalo más tarde.",
                    headers={
                        "Retry-After": str(retry_after),
                    },
                )

        new_keys = sum(
            key not in attempts
            for key, _ in rules
        )

        if len(attempts) + new_keys > MAX_TRACKED_KEYS:

            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Servicio de autenticación ocupado.",
                headers={"Retry-After": "300"},
            )

        for key, _ in rules:

            if key not in attempts:
                attempts[key] = deque()

            attempts[key].append(now)


# ==================================================
# INICIO DE SESION
# ==================================================

@router.post(
    "/auth/login",
    response_model=Token,
)

@router.post(
    "/login",
    response_model=Token,
    include_in_schema=False,
)

def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):

    username = form_data.username
    password = form_data.password

    invalid_credentials = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Usuario o contraseña incorrectos",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if (
        not username
        or len(username) > 128
        or not password
        or len(password.encode("utf-8")) > 72
    ):
        raise invalid_credentials

    check_rate_limit(request, username)

    user = (
        db.query(User)
        .filter(User.username == username)
        .first()
    )

    # Realizar una comprobacion bcrypt incluso si
    # el usuario no existe.
    password_hash = (
        user.password_hash
        if user and user.password_hash
        else DUMMY_HASH
    )

    valid_password = verify_password(
        password,
        password_hash,
    )

    if user is None or not valid_password:
        raise invalid_credentials

    access_token = create_access_token(
        data={"sub": user.username}
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "username": user.username,
        "role": user.role,
    }
