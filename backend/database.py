
import os
import ssl
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker


# ==================================================
# CONFIGURACION DEL PROYECTO
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL no configurada en el archivo .env"
    )


# ==================================================
# CONFIGURACION POSTGRESQL
# ==================================================

try:
    database_url = make_url(DATABASE_URL)

except Exception:
    raise RuntimeError(
        "DATABASE_URL tiene un formato incorrecto."
    ) from None

if database_url.get_backend_name() != "postgresql":
    raise RuntimeError(
        "La base de datos debe ser PostgreSQL."
    )


# Utilizamos pg8000 en lugar de psycopg.
database_url = database_url.set(
    drivername="postgresql+pg8000"
)

# Eliminamos los parametros propios de libpq.
database_url = database_url.difference_update_query([
    "sslmode",
    "sslrootcert",
    "connect_timeout",
])


# ==================================================
# CERTIFICADO SSL DE AIVEN
# ==================================================

certificate_path = Path(
    os.getenv(
        "DB_SSL_ROOT_CERT",
        "certs/ca.pem"
    )
)

if not certificate_path.is_absolute():
    certificate_path = PROJECT_ROOT / certificate_path

certificate_path = certificate_path.resolve()

if not certificate_path.is_file():
    raise RuntimeError(
        "No se encuentra el certificado CA de Aiven."
    )


# ==================================================
# CONTEXTO SSL SEGURO
# ==================================================

ssl_context = ssl.create_default_context(
    purpose=ssl.Purpose.SERVER_AUTH,
    cafile=str(certificate_path),
)

ssl_context.minimum_version = ssl.TLSVersion.TLSv1_2

ssl_context.verify_mode = ssl.CERT_REQUIRED

ssl_context.check_hostname = True


# ==================================================
# MOTOR SQLALCHEMY
# ==================================================

engine = create_engine(
    database_url,
    connect_args={
        "ssl_context": ssl_context,
        "timeout": 10,
    },
    pool_pre_ping=True,
    pool_recycle=300,
    pool_size=5,
    max_overflow=5,
    pool_timeout=15,
    echo=False,
    hide_parameters=True,
)


# ==================================================
# SESIONES
# ==================================================

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


# ==================================================
# DEPENDENCIA DE BASE DE DATOS
# ==================================================

def get_db():

    db = SessionLocal()

    try:
        yield db

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
