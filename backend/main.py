
import os
import logging
from pathlib import Path

from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError

from .routers import auth_router, data_router


# ==================================================
# CONFIGURACION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")

APP_ENV = os.getenv("APP_ENV", "development")

IS_PRODUCTION = APP_ENV == "production"

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        ""
    ).split(",")
    if origin.strip()
]

if not IS_PRODUCTION and not ALLOWED_ORIGINS:
    ALLOWED_ORIGINS = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

if "*" in ALLOWED_ORIGINS:
    raise RuntimeError(
        "No se permiten origenes CORS universales."
    )

if IS_PRODUCTION:
    for origin in ALLOWED_ORIGINS:
        if not origin.startswith("https://"):
            raise RuntimeError(
                "Los origenes de produccion deben usar HTTPS."
            )


# ==================================================
# APLICACION FASTAPI
# ==================================================

app = FastAPI(
    title="Agrotech API",
    description="API de monitorizacion agricola",
    version="1.0.0",
    debug=False,
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)

logger = logging.getLogger("agrotech.api")


@app.exception_handler(DBAPIError)
async def handle_database_error(request, exc: DBAPIError):
    if not (
        exc.connection_invalidated
        or isinstance(exc, (InterfaceError, OperationalError))
    ):
        raise exc

    logger.warning(
        "Base de datos temporalmente inaccesible durante %s %s",
        request.method,
        request.url.path,
    )
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Base de datos temporalmente inaccesible. Inténtalo de nuevo."
        },
        headers={"Retry-After": "5"},
    )


# ==================================================
# CABECERAS DE SEGURIDAD
# ==================================================

@app.middleware("http")
async def security_headers(request, call_next):

    response = await call_next(request)

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"

    if IS_PRODUCTION:
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000"
        )

    return response


# ==================================================
# CONFIGURACION CORS
# ==================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


# ==================================================
# RUTA PRINCIPAL
# ==================================================

@app.get("/")
def root():

    return {
        "status": "online",
        "docs": None if IS_PRODUCTION else "/docs",
    }


# ==================================================
# COMPROBACION DEL SERVICIO
# ==================================================

@app.get("/health", tags=["Sistema"])
def health_check(response: Response):

    response.headers["Cache-Control"] = "no-store"

    return {
        "status": "ok",
        "service": "agrotech-api",
    }


# ==================================================
# RUTAS DE LA APLICACION
# ==================================================

app.include_router(auth_router.router)
app.include_router(data_router.router)
