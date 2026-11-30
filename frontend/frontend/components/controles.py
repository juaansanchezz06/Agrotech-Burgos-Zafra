
import reflex as rx

from .. import colores as c
from ..states.app_state import AppState


# ==================================================
# BOTON DE CONTROL SCADA
# ==================================================

def indicador_control(
    texto,
    activo,
    color_activo,
    color_texto_activo,
    evento,
):

    return rx.button(

        texto,

        on_click=evento,

        disabled=(
            ~AppState.es_admin
            | ~AppState.conectado
            | AppState.emergencia_activa
            | activo
        ),

        font_weight="700",
        font_size="18px",

        color=rx.cond(
            activo,
            color_texto_activo,
            c.TEXTO_SECUNDARIO,
        ),

        background=rx.cond(
            activo,
            color_activo,
            c.TARJETA_INTERIOR,
        ),

        border=c.BORDE_BOTON_NORMAL,
        border_radius=c.RADIO_BOTON,

        min_height="48px",
        height="auto",
        padding="10px 24px",

        cursor="pointer",

        _disabled={
            "opacity": "0.65",
            "cursor": "not-allowed",
        },

        _hover={
            "filter": "brightness(1.12)",
        },
    )



# ==================================================
# BOTON DE EMERGENCIA SIMULADA
# ==================================================

def boton_emergencia():

    return rx.vstack(

        rx.button(

            rx.image(

                src=rx.cond(

                    AppState.emergencia_activa,

                    "/images/emergencia_activada.png",

                    "/images/emergencia_armada.png",
                ),

                width="180px",
                height="auto",
                object_fit="contain",

                alt=rx.cond(
                    AppState.emergencia_activa,
                    "Emergencia activada",
                    "Emergencia armada",
                ),
            ),

            on_click=AppState.activar_emergencia,

            disabled=(
                ~AppState.es_admin
                | ~AppState.conectado
                | AppState.emergencia_activa
            ),

            background="transparent",
            border="none",
            padding="0",
            height="auto",

            cursor="pointer",

            aria_label="Activar emergencia simulada",

            _hover={
                "background": "transparent",
                "filter": "brightness(1.12)",
            },

            _disabled={
                "opacity": "1",
                "cursor": "not-allowed",
            },
        ),

        rx.text(
            "PARADA DE EMERGENCIA SIMULADA",
            color=c.TEXTO_SECUNDARIO,
            font_size="12px",
        ),

        align="center",
        spacing="1",
    )



# ==================================================
# BOTON DE REARME
# ==================================================

def boton_rearme():

    return rx.alert_dialog.root(

        rx.alert_dialog.trigger(

            rx.button(

                rx.icon(
                    "rotate-ccw",
                    size=18,
                ),

                "REARMAR",

                disabled=(
                    ~AppState.es_admin
                    | ~AppState.conectado
                    | ~AppState.emergencia_activa
                ),

                background=c.AMBAR,
                color=c.TEXTO_SOBRE_AMBAR,
                font_size="16px",
                font_weight="700",
                min_height="48px",
                border_radius=c.RADIO_BOTON,
                cursor="pointer",

                _disabled={
                    "opacity": "0.3",
                    "cursor": "not-allowed",
                },
            ),
        ),

        rx.alert_dialog.content(

            rx.alert_dialog.title(
                "Rearmar sistema simulado"
            ),

            rx.alert_dialog.description(
                "El rearme eliminará el bloqueo de emergencia. "
                "El sistema permanecerá parado y todas las "
                "válvulas seguirán cerradas."
            ),

            rx.flex(

                rx.alert_dialog.cancel(

                    rx.button(
                        "CANCELAR",
                        variant="soft",
                        color_scheme="gray",
                    ),
                ),

                rx.alert_dialog.action(

                    rx.button(

                        "CONFIRMAR REARME",

                        on_click=AppState.rearmar_sistema,

                        background=c.AMBAR,
                        color=c.TEXTO_SOBRE_AMBAR,
                        font_weight="700",
                    ),
                ),

                justify="end",
                gap="12px",
                margin_top="20px",
            ),

            background=c.PANEL,
            color=c.TEXTO_PRINCIPAL,
            border=c.BORDE_PANEL,
            font_family=c.FUENTE,
        ),
    )


# ==================================================
# PANEL DE CONTROLES SCADA
# ==================================================

def controles():

    return rx.vstack(

        rx.flex(

            boton_emergencia(),

            boton_rearme(),

            rx.spacer(),

            rx.cond(

                AppState.conectado,

                rx.flex(

                    indicador_control(
                        "MARCHA",
                        AppState.en_marcha,
                        c.VERDE,
                        c.TEXTO_SOBRE_VERDE,
                        AppState.activar_marcha,
                    ),

                    indicador_control(
                        "PARO",
                        ~AppState.en_marcha,
                        c.ROJO,
                        c.TEXTO_SOBRE_ROJO,
                        AppState.activar_paro,
                    ),

                    indicador_control(
                        "MANUAL",
                        ~AppState.modo_automatico,
                        c.AZUL_CLARO,
                        c.TEXTO_SOBRE_AZUL,
                        AppState.activar_manual,
                    ),

                    indicador_control(
                        "AUTOMÁTICO",
                        AppState.modo_automatico,
                        c.AMBAR,
                        c.TEXTO_SOBRE_AMBAR,
                        AppState.activar_automatico,
                    ),

                    align="center",
                    wrap="wrap",
                    gap="10px",
                ),

                rx.text(
                    "ESTADO DEL SISTEMA DESCONOCIDO",
                    color=c.AMBAR,
                    font_weight="700",
                ),
            ),

            width="100%",
            align="center",
            wrap="wrap",
            gap="14px",
        ),

        # AVISO DE PERMISOS

        rx.cond(

            AppState.es_admin,

            rx.fragment(),

            rx.text(
                "Modo consulta: usuario sin permisos de control.",
                color=c.TEXTO_SECUNDARIO,
                font_size="13px",
            ),
        ),

        # ERRORES DE CONTROL

        rx.cond(

            AppState.error_control != "",

            rx.box(

                rx.text(
                    AppState.error_control,
                    color=c.ROJO_SUAVE,
                    font_size="15px",
                    font_weight="600",
                ),

                background=c.ROJO_OSCURO,
                border=f"1px solid {c.ROJO}",
                border_radius=c.RADIO_BOTON,
                padding="12px",
                width="100%",
                role="alert",
            ),

            rx.fragment(),
        ),

        background=c.PANEL,
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        padding="16px",
        width="100%",
        align="stretch",
        spacing="3",
        box_sizing="border-box",
    )
