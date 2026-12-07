import reflex as rx

from . import colores as c

from .states.app_state import AppState

from .services.http_client import http_client_lifespan

from .components.navbar import navbar

from .pages.login import login_page

from .pages.principal import principal_page

from .pages.finca import finca_page

from .pages.historicos import historicos_page

from .pages.umbrales import umbrales_page

from .pages.alarmas import alarmas_page


# ==================================================
# ESTILOS GLOBALES
# ==================================================

ESTILOS_GLOBALES = """
<style>

button:not(:disabled):not([aria-disabled="true"]):not([data-disabled]),
[role="button"]:not(:disabled):not([aria-disabled="true"]):not([data-disabled]),
a[href]:not([aria-disabled="true"]) {
    cursor: pointer !important;
}

button:not(:disabled):not([aria-disabled="true"]):not([data-disabled]) *,
[role="button"]:not(:disabled):not([aria-disabled="true"]):not([data-disabled]) * {
    cursor: pointer !important;
}

button:disabled,
button[aria-disabled="true"],
button[data-disabled],
[role="button"][aria-disabled="true"],
[role="button"][data-disabled],
button:disabled *,
button[aria-disabled="true"] *,
button[data-disabled] *,
[role="button"][aria-disabled="true"] *,
[role="button"][data-disabled] * {
    cursor: not-allowed !important;
}

</style>
"""


# ==================================================
# TEMPORIZADOR DE ACTUALIZACION AUTOMATICA
# ==================================================

def temporizador_sensores():

    return rx.moment(

        format="HH:mm:ss.SSS",

        interval=30000,

        on_change=AppState.actualizacion_automatica.temporal,

        display="none",
    )


def temporizador_estados_plc():

    return rx.moment(

        format="HH:mm:ss.SSS",

        interval=500,

        on_change=AppState.actualizacion_directa_plc.temporal,

        display="none",
    )


# ==================================================
# AVISO GLOBAL DE EMERGENCIA
# ==================================================

def aviso_emergencia():

    return rx.cond(

        AppState.conectado
        & AppState.emergencia_activa,

        rx.box(

            rx.hstack(

                rx.icon(
                    "octagon-alert",
                    size=34,
                    color=c.ROJO_SUAVE,
                ),

                rx.vstack(

                    rx.heading(
                        "EMERGENCIA ACTIVA",
                        color=c.ROJO_SUAVE,
                        font_size="24px",
                        font_weight="700",
                    ),

                    rx.text(
                        "Sistema simulado parado. "
                        "Todas las válvulas cerradas. "
                        "Es necesario realizar el rearme.",
                        color=c.TEXTO_PRINCIPAL,
                        font_size="16px",
                    ),

                    align="start",
                    spacing="1",
                ),

                align="center",
                spacing="4",
            ),

            background=c.ROJO_OSCURO,
            border_bottom=f"2px solid {c.ROJO}",
            padding="14px 24px",
            width="100%",
            box_sizing="border-box",
            role="alert",
        ),

        rx.fragment(),
    )


# ==================================================
# APLICACION AUTENTICADA
# ==================================================

def dashboard():

    return rx.vstack(

        # Estados directos del PLC cada 0,5 s; mediciones cada 30 s.

        temporizador_estados_plc(),

        temporizador_sensores(),

        # CABECERA Y NAVEGACION

        navbar(),

        aviso_emergencia(),

        # CONTENIDO PRINCIPAL

        rx.cond(

            AppState.pantalla == "alarmas",

            alarmas_page(),

            rx.cond(

                AppState.pantalla == "umbrales",

                umbrales_page(),

                rx.cond(

                    AppState.pantalla == "historicos",

                    historicos_page(),

                    rx.cond(

                        AppState.pantalla == "finca",

                        finca_page(),

                        principal_page(),
                    ),
                ),
            ),
        ),

        width="100%",
        min_height="100vh",
        background=c.FONDO_BASE,
        color=c.TEXTO_PRINCIPAL,
        font_family=c.FUENTE,
        align="stretch",
        spacing="0",
    )


# ==================================================
# PAGINA DE ENTRADA
# ==================================================

def index():

    return rx.box(

        # ESTILOS GLOBALES PARA TODAS LAS PANTALLAS

        rx.html(
            ESTILOS_GLOBALES,
            display="none",
        ),

        rx.cond(

            AppState.autenticado,

            dashboard(),

            login_page(),
        ),

        width="100%",
        min_height="100vh",
        background=c.FONDO_BASE,
        color=c.TEXTO_PRINCIPAL,
        font_family=c.FUENTE,
    )


# ==================================================
# CONFIGURACION VISUAL GLOBAL
# ==================================================

app = rx.App(

    stylesheets=["/fonts/fonts.css"],

    theme=rx.theme(

        appearance="dark",

        accent_color="green",

        radius="medium",
    ),

    style={

        "font_family": c.FUENTE,

        "background_color": c.FONDO_BASE,

        "color": c.TEXTO_PRINCIPAL,

        "margin": "0",

        "padding": "0",

        "box_sizing": "border-box",

    },
)

# ==================================================
# CICLO DE VIDA DE LAS CONEXIONES HTTP
# ==================================================

app.register_lifespan_task(
    http_client_lifespan
)

# ==================================================
# REGISTRO DE LA PAGINA PRINCIPAL
# ==================================================

app.add_page(

    index,

    route="/",

    title="Agrotech | Control de riego",

    description=(
        "Sistema de monitorización agrícola "
        "y control SCADA del equipo POKER 5."
    ),
)
