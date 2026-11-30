import reflex as rx

from .. import colores as c
from ..states.app_state import AppState

from .deposito import deposito
from .valve_card import valve_symbol


# ==================================================
# TUBERIA HORIZONTAL
# ==================================================

def tuberia_horizontal(activa, ancho="45px"):

    return rx.box(
        width=ancho,
        height="8px",

        background=rx.cond(
            activa,
            c.AZUL_AGUA,
            c.LINEA_PANEL,
        ),

        flex_shrink="0",
        transition="background 0.3s ease",
    )


# ==================================================
# BOTON DE APERTURA Y CIERRE
# ==================================================

def boton_valvula(
    abierta,
    habilitado,
    evento,
):

    return rx.button(

        rx.cond(
            abierta,
            "CERRAR",
            "ABRIR",
        ),

        on_click=evento,

        disabled=~habilitado,

        background=rx.cond(
            abierta,
            c.ROJO,
            c.VERDE,
        ),

        color=rx.cond(
            abierta,
            c.TEXTO_SOBRE_ROJO,
            c.TEXTO_SOBRE_VERDE,
        ),

        font_weight="700",
        font_size="14px",

        border_radius=c.RADIO_BOTON,

        min_height="36px",
        padding="8px 16px",

        cursor="pointer",

        _disabled={
            "opacity": "0.35",
            "cursor": "not-allowed",
        },

        _hover={
            "filter": "brightness(1.12)",
        },
    )


# ==================================================
# VALVULA GENERAL
# ==================================================

def valvula_general():

    abierta = (
        AppState.conectado
        & AppState.valvula_general
    )

    color = rx.cond(
        abierta,
        c.VERDE,
        c.TEXTO_SECUNDARIO,
    )

    return rx.vstack(

        rx.text(
            "VÁLVULA GENERAL",
            font_size="15px",
            font_weight="700",
            color=c.TEXTO_SECUNDARIO,
            text_align="center",
        ),

        valve_symbol(color, "80px"),

        rx.text(

            rx.cond(

                AppState.conectado,

                rx.cond(
                    AppState.valvula_general,
                    "ABIERTA",
                    "CERRADA",
                ),

                "SIN CONEXIÓN",
            ),

            color=color,
            font_size="22px",
            font_weight="700",
        ),

        # CONTROL MANUAL DE VALVULA GENERAL

        rx.cond(

            AppState.es_admin,

            boton_valvula(

                abierta,

                AppState.puede_controlar_general,

                AppState.controlar_valvula_general(
                    ~AppState.valvula_general
                ),
            ),

            rx.fragment(),
        ),

        background=rx.cond(
            abierta,
            c.VERDE_OSCURO,
            c.TARJETA_INTERIOR,
        ),

        border=rx.cond(
            abierta,
            f"2px solid {c.VERDE}",
            c.BORDE_BOTON_NORMAL,
        ),

        border_radius=c.RADIO_PANEL,
        width="180px",
        flex_shrink="0",
        padding="20px",
        box_sizing="border-box",
        align="center",
        spacing="3",
    )


# ==================================================
# RAMAL DE CADA FINCA
# ==================================================

def ramal_finca(finca):

    estado_valvula = (
        finca["valvula_abierta"].to(bool)
    )

    abierta = (
        AppState.conectado
        & estado_valvula
    )

    flujo = (
        AppState.flujo_general_simulado
        & abierta
    )

    color = rx.cond(
        abierta,
        c.VERDE,
        c.TEXTO_SECUNDARIO,
    )

    return rx.hstack(

        tuberia_horizontal(
            flujo,
            "40px",
        ),

        rx.flex(

            # BOTON DE NAVEGACION A LA FINCA

            rx.button(

                rx.vstack(

                    rx.text(
                        "FINCA ",
                        finca["id"].to(int),
                        color=c.TEXTO_PRINCIPAL,
                        font_size="28px",
                        font_weight="700",
                    ),

                    rx.text(

                        rx.cond(

                            AppState.conectado,

                            rx.cond(
                                abierta,
                                "VÁLVULA ABIERTA",
                                "VÁLVULA CERRADA",
                            ),

                            "SIN CONEXIÓN",
                        ),

                        color=color,
                        font_size="15px",
                        font_weight="700",
                    ),

                    spacing="1",
                    align="start",
                ),

                on_click=AppState.seleccionar_finca(
                    finca["id"].to(int)
                ),

                background="transparent",
                padding="0",
                height="auto",
                flex="1",
                min_width="0",
                justify="start",
                cursor="pointer",

                _hover={
                    "filter": "brightness(1.15)",
                    "background": "transparent",
                },
            ),

            # SIMBOLO DE LA VALVULA

            valve_symbol(
                color,
                "60px",
            ),

            # BOTON INDEPENDIENTE DE CONTROL

            rx.cond(

                AppState.es_admin,

                boton_valvula(

                    abierta,

                    AppState.puede_controlar_fincas,

                    AppState.controlar_valvula_finca(

                        finca["id"].to(int),

                        ~estado_valvula,
                    ),
                ),

                rx.fragment(),
            ),

            background=rx.cond(
                abierta,
                c.VERDE_OSCURO,
                c.TARJETA_INTERIOR,
            ),

            border=rx.cond(
                abierta,
                f"2px solid {c.VERDE}",
                c.BORDE_BOTON_NORMAL,
            ),

            border_radius=c.RADIO_BOTON,

            padding="18px",
            min_height="110px",

            flex="1",
            width="auto",
            min_width="0",

            box_sizing="border-box",
            align="center",
            wrap="wrap",
            gap="12px",
        ),

        width="100%",
        min_width="0",
        box_sizing="border-box",
        align="center",
        spacing="0",
    )


# ==================================================
# INDICACION DEL ESTADO DE CONTROL
# ==================================================


def estado_control_valvulas():

    return rx.text(

        rx.cond(

            ~AppState.conectado,

            "Control no disponible: sin conexión.",

            rx.cond(

                AppState.emergencia_activa,

                "EMERGENCIA ACTIVA. "
                "Control de válvulas bloqueado.",

                rx.cond(

                    ~AppState.es_admin,

                    "Modo consulta: sin permisos de control.",

                    rx.cond(

                        ~AppState.en_marcha,

                        "Sistema parado. Pulsa MARCHA.",

                        rx.cond(

                            AppState.modo_automatico,

                            "Activa el modo MANUAL "
                            "para controlar las válvulas.",

                            rx.cond(

                                ~AppState.valvula_general,

                                "Abre la válvula general "
                                "para habilitar las fincas.",

                                "Control manual de válvulas habilitado.",
                            ),
                        ),
                    ),
                ),
            ),
        ),

        color=rx.cond(

            AppState.emergencia_activa
            & AppState.conectado,

            c.ROJO_SUAVE,

            rx.cond(
                AppState.puede_controlar_fincas,
                c.VERDE,
                c.TEXTO_SECUNDARIO,
            ),
        ),

        font_weight="600",
        font_size="14px",
    )


# ==================================================
# ESQUEMA GENERAL
# ==================================================

def esquema_riego():

    return rx.vstack(

        rx.text(
            "ESQUEMA GENERAL DE RIEGO",
            color=c.TEXTO_SECUNDARIO,
            font_size="16px",
            font_weight="700",
            letter_spacing="1.5px",
        ),

        rx.box(

            rx.flex(

                rx.box(
                    deposito(),
                    flex_shrink="0",
                ),

                tuberia_horizontal(
                    AppState.flujo_general_simulado,
                    "50px",
                ),

                valvula_general(),

                tuberia_horizontal(
                    AppState.flujo_general_simulado,
                    "50px",
                ),

                rx.vstack(

                    rx.foreach(
                        AppState.fincas,
                        ramal_finca,
                    ),

                    border_left=rx.cond(

                        AppState.flujo_general_simulado,

                        f"6px solid {c.AZUL_AGUA}",

                        f"6px solid {c.LINEA_PANEL}",
                    ),

                    spacing="4",
                    align="stretch",
                    flex="1",
                    min_width="300px",
                    box_sizing="border-box",
                ),

                align="center",
                justify="center",

                width="100%",
                min_width="900px",
                box_sizing="border-box",
                gap="0",
            ),

            width="100%",
            min_width="0",
            overflow_x="auto",
            box_sizing="border-box",
        ),

        estado_control_valvulas(),

        rx.text(
            "Representación del circuito simulado. "
            "No confirma flujo físico de agua.",
            color=c.TEXTO_SECUNDARIO,
            font_size="13px",
        ),

        background=c.PANEL,
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        padding="24px",
        width="100%",
        min_width="0",
        box_sizing="border-box",
        spacing="4",
        align="stretch",
    )
