
import httpx

from contextlib import asynccontextmanager
from http.cookiejar import CookieJar, DefaultCookiePolicy


# ==================================================
# CONFIGURACION DE CONEXIONES HTTP
# ==================================================

REQUEST_TIMEOUT = 10.0

MAX_CONNECTIONS = 20

MAX_KEEPALIVE_CONNECTIONS = 10

KEEPALIVE_EXPIRY = 30.0


# ==================================================
# IMPEDIR COOKIES COMPARTIDAS ENTRE USUARIOS
# ==================================================

class NoCookiePolicy(DefaultCookiePolicy):

    def set_ok(self, cookie, request):
        return False

    def return_ok(self, cookie, request):
        return False


# ==================================================
# CLIENTE HTTP COMPARTIDO
# ==================================================

_client: httpx.AsyncClient | None = None


# ==================================================
# CICLO DE VIDA DEL CLIENTE HTTP
# ==================================================

@asynccontextmanager
async def http_client_lifespan():

    global _client

    cookies = CookieJar(
        policy=NoCookiePolicy()
    )

    async with httpx.AsyncClient(

        timeout=REQUEST_TIMEOUT,

        follow_redirects=False,

        trust_env=False,

        cookies=cookies,

        limits=httpx.Limits(

            max_connections=MAX_CONNECTIONS,

            max_keepalive_connections=(
                MAX_KEEPALIVE_CONNECTIONS
            ),

            keepalive_expiry=KEEPALIVE_EXPIRY,
        ),

    ) as client:

        _client = client

        try:

            yield

        finally:

            _client = None


# ==================================================
# OBTENER CLIENTE HTTP
# ==================================================

@asynccontextmanager
async def get_http_client():

    if _client is not None and not _client.is_closed:

        yield _client

        return

    # Cliente temporal para pruebas independientes
    # o ejecuciones fuera del ciclo de vida de Reflex.

    async with httpx.AsyncClient(

        timeout=REQUEST_TIMEOUT,

        follow_redirects=False,

        trust_env=False,

    ) as client:

        yield client
