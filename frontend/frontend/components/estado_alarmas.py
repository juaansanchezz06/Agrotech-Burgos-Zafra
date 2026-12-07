
import reflex as rx

from .. import colores as c

from ..states.app_state import AppState


# ==================================================
# COLOR DEL ESTADO DEL SERVICIO
# ==================================================

def color_monitor():

    return rx.cond(

        AppState.monitor_alarmas_operativo,

        c.VERDE,

        rx.cond(

            AppState.estado_monitor_alarmas
            == "starting",

            c.AZUL_CLARO,

            rx.cond(

                (
                    AppState.estado_monitor_alarmas
                    == "error"
                )

                | (

                    AppState.estado_monitor_alarmas
                    == "unknown"
                ),

                c.AMBAR,

                c.ROJO_SUAVE,
            ),
        ),
    )


# ==================================================
# INDICADOR COMPACTO PARA LA BARRA SUPERIOR
# ==================================================

def indicador_monitor_alarmas():

    color = color_monitor()

    return rx.hstack(

        rx.icon(
            "activity",
            size=18,
            color=color,
        ),

        rx.text(
            AppState.texto_monitor_alarmas,
            color=color,
            font_size="14px",
            font_weight="700",
        ),

        background=c.TARJETA_INTERIOR,

        border_color=color,

        border_width="1px",

        border_style="solid",

        border_radius=c.RADIO_BOTON,

        padding="8px 12px",

        align="center",

        spacing="2",
    )


# ==================================================
# CONTADORES DEL SERVICIO
# ==================================================

def contador_servicio(titulo, valor, color):

    return rx.vstack(

        rx.text(
            titulo,
            color=c.TEXTO_SECUNDARIO,
            font_size="14px",
            font_weight="700",
        ),

        rx.text(
            valor,
            color=color,
            font_size="30px",
            font_weight="700",
        ),

        background=c.TARJETA_INTERIOR,

        border_radius=c.RADIO_BOTON,

        padding="14px",

        flex="1",

        min_width="0",

        align="start",

        spacing="1",

        box_sizing="border-box",
    )


# ==================================================
# PANEL DETALLADO DEL MONITOR
# ==================================================

def panel_monitor_alarmas():

    color = color_monitor()

    return rx.vstack(

        rx.hstack(

            rx.cond(

                AppState.monitor_alarmas_operativo,

                rx.icon(
                    "check-check",
                    size=32,
                    color=c.VERDE,
                ),

                rx.icon(
                    "triangle-alert",
                    size=32,
                    color=color,
                ),
            ),

            rx.vstack(

                rx.text(
                    AppState.texto_monitor_alarmas,
                    color=color,
                    font_size="22px",
                    font_weight="700",
                ),

                rx.text(
                    AppState.descripcion_monitor_alarmas,
                    color=c.TEXTO_SECUNDARIO,
                    font_size="16px",
                ),

                spacing="1",

                align="start",
            ),

            align="center",

            spacing="3",
        ),

        rx.cond(

            AppState.servicio_alarmas_consultado
            & AppState.conectado,

            rx.vstack(

                rx.text(
                    "Última señal: ",
                    AppState.monitor_ultimo_heartbeat,
                    color=c.TEXTO_SECUNDARIO,
                    font_size="15px",
                ),

                rx.text(
                    "Última evaluación correcta: ",
                    AppState.monitor_ultimo_exito,
                    color=c.TEXTO_SECUNDARIO,
                    font_size="15px",
                ),

                width="100%",

                align="start",

                spacing="1",
            ),

            rx.fragment(),
        ),

        # Contadores exclusivos para administradores.

        rx.cond(

            AppState.es_admin

            & AppState.servicio_alarmas_consultado

            & AppState.conectado,

            rx.flex(

                contador_servicio(
                    "EVALUACIONES CORRECTAS",
                    AppState.monitor_ciclos_correctos,
                    c.VERDE,
                ),

                contador_servicio(
                    "EVALUACIONES FALLIDAS",
                    AppState.monitor_ciclos_fallidos,
                    c.ROJO_SUAVE,
                ),

                contador_servicio(
                    "ERRORES CONSECUTIVOS",
                    AppState.monitor_errores_consecutivos,
                    c.AMBAR,
                ),

                direction=rx.breakpoints(
                    initial="column",
                    md="row",
                ),

                width="100%",

                gap="12px",
            ),

            rx.fragment(),
        ),

        # Advertencia cuando no hay confirmacion
        # de funcionamiento del monitor.

        rx.cond(

            ~AppState.monitor_alarmas_operativo,

            rx.box(

                rx.text(

                    "ATENCIÓN: El registro persistente "
                    "de alarmas podría no estar actualizado. "
                    "La ausencia de alarmas no garantiza "
                    "que todos los sensores estén dentro "
                    "de los límites.",

                    color=c.ROJO_SUAVE,

                    font_size="16px",

                    font_weight="600",
                ),

                background=c.ROJO_OSCURO,

                border=f"1px solid {c.ROJO}",

                border_radius=c.RADIO_BOTON,

                padding="14px",

                width="100%",

                box_sizing="border-box",

                role="alert",
            ),

            rx.fragment(),
        ),

        background=c.PANEL,

        border_color=color,

        border_style="solid",

        border_width="1px",

        border_radius=c.RADIO_PANEL,

        padding="20px",

        width="100%",

        align="stretch",

        spacing="3",

        box_sizing="border-box",
    )
