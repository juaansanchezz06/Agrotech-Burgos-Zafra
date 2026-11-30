import reflex as rx

from .. import colores as c
from ..states.app_state import AppState

from ..components.tuberias import esquema_riego
from ..components.controles import controles
from ..components.sensor_card import sensor_card


# ==================================================
# ESTADO GENERAL
# ==================================================

def estado_general():

    return rx.flex(

        rx.heading(
            "CONTROL GENERAL DE RIEGO",
            color=c.TEXTO_PRINCIPAL,
            font_size="26px",
            font_weight="700",
        ),

        rx.spacer(),

        rx.box(

            rx.text(
                AppState.estado_sistema,

                color=rx.cond(

                    AppState.conectado,

                    rx.cond(
                        AppState.en_marcha,
                        c.VERDE,
                        c.ROJO_SUAVE,
                    ),

                    c.AMBAR,
                ),

                font_size="16px",
                font_weight="700",
            ),

            background=rx.cond(

                AppState.conectado,

                rx.cond(
                    AppState.en_marcha,
                    c.VERDE_OSCURO,
                    c.ROJO_OSCURO,
                ),

                c.PANEL,
            ),

            border=c.BORDE_BOTON_NORMAL,
            border_radius="24px",
            padding="8px 20px",
        ),

        width="100%",
        align="center",
        wrap="wrap",
        gap="12px",
    )


# ==================================================
# SENSORES EXTERIORES
# ==================================================

def sensores_exteriores():

    return rx.flex(

        rx.box(

            sensor_card(
                titulo="TEMPERATURA EXTERIOR",
                valor=AppState.temperatura_exterior,
                unidad="°C",
                icono="thermometer",
                altura="130px",
                tamano_valor="46px",
            ),

            flex="1",
            min_width="0",
        ),

        rx.box(

            sensor_card(
                titulo="ANEMÓMETRO",
                valor=AppState.velocidad_viento,
                unidad="m/s",
                icono="wind",
                altura="130px",
                tamano_valor="46px",
            ),

            flex="1",
            min_width="0",
        ),

        rx.box(

            sensor_card(
                titulo="RADIACIÓN SOLAR",
                valor=AppState.radiacion_solar,
                unidad="W/m²",
                icono="sun",
                altura="130px",
                tamano_valor="46px",
            ),

            flex="1",
            min_width="0",
        ),

        direction=rx.breakpoints(
            initial="column",
            md="row",
        ),

        width="100%",
        align="stretch",
        gap="12px",
    )


# ==================================================
# PANTALLA PRINCIPAL
# ==================================================

def principal_page():

    return rx.vstack(

        estado_general(),

        rx.cond(

            AppState.conectado,

            rx.fragment(),

            rx.box(

                rx.hstack(

                    rx.icon(
                        "triangle-alert",
                        color=c.AMBAR,
                        size=20,
                    ),

                    rx.text(
                        "Sin conexión con FastAPI. "
                        "Los datos pueden estar desactualizados.",
                        color=c.AMBAR,
                        font_weight="600",
                    ),
                ),

                background=c.PANEL,
                border=f"1px solid {c.AMBAR}",
                border_radius=c.RADIO_BOTON,
                padding="12px",
                width="100%",
            ),
        ),

        rx.cond(

            AppState.fincas.length() > 0,

            esquema_riego(),

            rx.box(

                rx.text(
                    "No hay fincas disponibles "
                    "para este usuario.",
                    color=c.TEXTO_SECUNDARIO,
                    font_size="18px",
                ),

                background=c.PANEL,
                border=c.BORDE_PANEL,
                border_radius=c.RADIO_PANEL,
                padding="30px",
                width="100%",
            ),
        ),

        sensores_exteriores(),

        controles(),

        rx.flex(

            rx.text(
                "AGROTECH · POKER 5",
                color=c.TEXTO_SECUNDARIO,
                font_size="13px",
            ),

            rx.spacer(),

            rx.text(
                "SCADA SIMULADO",
                color=c.AMBAR,
                font_weight="700",
                font_size="13px",
            ),

            rx.spacer(),

            rx.text(
                "Última consulta a la API: ",
                AppState.ultima_actualizacion,
                color=c.TEXTO_SECUNDARIO,
                font_size="13px",
            ),

            width="100%",
            wrap="wrap",
            align="center",
            gap="10px",
        ),

        width="96%",
        max_width="none",
        margin="0 auto",
        box_sizing="border-box",
        padding="18px",
        spacing="3",
        align="stretch",
        font_family=c.FUENTE,
    )
