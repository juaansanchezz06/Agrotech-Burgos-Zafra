import reflex as rx

from .. import colores as c
from ..states.app_state import AppState


# ==================================================
# TARJETAS DE RESUMEN
# ==================================================

def contador_alarmas(titulo, valor, color):

    return rx.vstack(

        rx.text(
            titulo,
            font_size="15px",
            font_weight="700",
            color=c.TEXTO_SECUNDARIO,
        ),

        rx.text(
            valor,
            font_size="48px",
            font_weight="700",
            color=color,
        ),

        background=c.PANEL,
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        padding="20px",
        flex="1",
        min_width="0",
        align="start",
        spacing="2",
        box_sizing="border-box",
    )


def resumen_alarmas():

    return rx.flex(

        contador_alarmas(
            "ALARMAS DETECTADAS",
            AppState.total_alarmas,
            c.ROJO_SUAVE,
        ),

        contador_alarmas(
            "LÍMITES SUPERIORES",
            AppState.total_alarmas_altas,
            c.ROJO_SUAVE,
        ),

        contador_alarmas(
            "LÍMITES INFERIORES",
            AppState.total_alarmas_bajas,
            c.AMBAR,
        ),

        direction=rx.breakpoints(
            initial="column",
            md="row",
        ),

        width="100%",
        gap="12px",
    )


# ==================================================
# VALORES DE CADA ALARMA
# ==================================================

def dato_alarma(titulo, valor, color):

    return rx.vstack(

        rx.text(
            titulo,
            font_size="14px",
            font_weight="700",
            color=c.TEXTO_SECUNDARIO,
        ),

        rx.text(
            valor,
            font_size="32px",
            font_weight="700",
            color=color,
        ),

        flex="1",
        min_width="0",
        align="start",
        spacing="1",
    )


# ==================================================
# TARJETA INDIVIDUAL DE ALARMA
# ==================================================

def tarjeta_alarma(alarma):

    alta = alarma["alta"].to(bool)

    color = rx.cond(
        alta,
        c.ROJO_SUAVE,
        c.AMBAR,
    )

    return rx.vstack(

        rx.flex(

            rx.icon(
                "triangle-alert",
                size=36,
                color=color,
            ),

            rx.vstack(

                rx.text(
                    alarma["ubicacion"].to(str),
                    font_size="15px",
                    color=c.TEXTO_SECUNDARIO,
                    font_weight="700",
                ),

                rx.text(
                    alarma["titulo"].to(str),
                    font_size="24px",
                    color=color,
                    font_weight="700",
                ),

                align="start",
                spacing="1",
            ),

            rx.spacer(),

            rx.box(

                rx.text(
                    "FUERA DE LÍMITES",
                    color=color,
                    font_size="14px",
                    font_weight="700",
                ),

                background=c.TARJETA_INTERIOR,
                padding="8px 14px",
                border_radius=c.RADIO_BOTON,
            ),

            align="center",
            width="100%",
            gap="14px",
            wrap="wrap",
        ),

        rx.flex(

            dato_alarma(
                "ÚLTIMA MEDICIÓN",
                alarma["valor"].to(str),
                color,
            ),

            dato_alarma(
                "UMBRAL CONFIGURADO",
                alarma["limite"].to(str),
                c.TEXTO_PRINCIPAL,
            ),

            dato_alarma(
                "DESVIACIÓN",
                alarma["desviacion"].to(str),
                color,
            ),

            direction=rx.breakpoints(
                initial="column",
                md="row",
            ),

            width="100%",
            gap="16px",
        ),

        rx.box(
            width="100%",
            height="1px",
            background=c.LINEA_PANEL,
        ),

        rx.flex(

            rx.text(
                "Sensor: ",
                alarma["sensor_id"].to(str),
                color=c.TEXTO_SECUNDARIO,
                font_size="14px",
            ),

            rx.spacer(),

            rx.text(
                "Fecha de medición: ",
                alarma["fecha"].to(str),
                color=c.TEXTO_SECUNDARIO,
                font_size="14px",
            ),

            width="100%",
            wrap="wrap",
            gap="10px",
        ),

        background=c.PANEL,

        border_color=color,
        border_style="solid",
        border_width="1px",
        border_left_width="5px",

        border_radius=c.RADIO_PANEL,

        padding="22px",
        width="100%",
        align="stretch",
        spacing="4",
        box_sizing="border-box",
    )


# ==================================================
# PANEL SIN ALARMAS
# ==================================================

def panel_sin_alarmas():

    return rx.center(

        rx.vstack(

            rx.icon(
                "shield-check",
                size=64,
                color=c.VERDE,
            ),

            rx.heading(
                "SIN ALARMAS DETECTADAS",
                color=c.VERDE,
                font_size="28px",
                font_weight="700",
                text_align="center",
            ),

            rx.text(
                "No se han detectado valores fuera "
                "de los umbrales configurados.",
                color=c.TEXTO_SECUNDARIO,
                font_size="17px",
                text_align="center",
            ),

            rx.text(
                "Los sensores sin mediciones o sin "
                "umbrales no generan alarmas de límite.",
                color=c.TEXTO_SECUNDARIO,
                font_size="14px",
                text_align="center",
            ),

            align="center",
            spacing="3",
        ),

        background=c.PANEL,
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        min_height="300px",
        width="100%",
        padding="24px",
        box_sizing="border-box",
    )


# ==================================================
# PANEL SIN CONEXION
# ==================================================

def aviso_alarmas_desconexion():

    return rx.box(

        rx.hstack(

            rx.icon(
                "triangle-alert",
                size=28,
                color=c.AMBAR,
            ),

            rx.vstack(

                rx.text(
                    "ESTADO DE ALARMAS DESCONOCIDO",
                    color=c.AMBAR,
                    font_size="20px",
                    font_weight="700",
                ),

                rx.text(
                    "No hay conexión con el servidor. "
                    "No se puede confirmar el estado "
                    "actual de las alarmas.",
                    color=c.TEXTO_PRINCIPAL,
                    font_size="16px",
                ),

                spacing="1",
                align="start",
            ),

            spacing="3",
            align="center",
        ),

        background=c.PANEL,
        border=f"1px solid {c.AMBAR}",
        border_radius=c.RADIO_PANEL,
        padding="20px",
        width="100%",
        box_sizing="border-box",
        role="alert",
    )


# ==================================================
# PAGINA PRINCIPAL DE ALARMAS
# ==================================================

def alarmas_page():

    return rx.vstack(

        rx.flex(

            rx.vstack(

                rx.heading(
                    "CENTRO DE ALARMAS",
                    color=c.TEXTO_PRINCIPAL,
                    font_size="32px",
                    font_weight="700",
                ),

                rx.text(
                    "Monitorización de los límites "
                    "configurados en los sensores.",
                    color=c.TEXTO_SECUNDARIO,
                    font_size="16px",
                ),

                align="start",
                spacing="1",
            ),

            rx.spacer(),

            rx.button(

                rx.icon(
                    "refresh-cw",
                    size=18,
                ),

                "ACTUALIZAR",

                on_click=AppState.actualizar_datos,

                background=c.TARJETA_INTERIOR,
                color=c.TEXTO_PRINCIPAL,
                border=c.BORDE_BOTON_NORMAL,
                font_weight="700",
                min_height="42px",
                cursor="pointer",
            ),

            width="100%",
            align="center",
            wrap="wrap",
            gap="12px",
        ),

        rx.cond(

            AppState.conectado,

            rx.vstack(

                resumen_alarmas(),

                rx.cond(

                    AppState.total_alarmas > 0,

                    rx.vstack(

                        rx.foreach(
                            AppState.alarmas_visualizacion,
                            tarjeta_alarma,
                        ),

                        width="100%",
                        align="stretch",
                        spacing="3",
                    ),

                    panel_sin_alarmas(),
                ),

                width="100%",
                align="stretch",
                spacing="4",
            ),

            aviso_alarmas_desconexion(),
        ),

        rx.box(

            rx.hstack(

                rx.icon(
                    "info",
                    size=20,
                    color=c.AZUL_CLARO,
                ),

                rx.text(
                    "Las alarmas se calculan sobre la "
                    "última medición disponible de cada "
                    "sensor. Consulta su fecha para "
                    "conocer su antigüedad. No representan "
                    "necesariamente las condiciones "
                    "físicas actuales.",
                    color=c.TEXTO_SECUNDARIO,
                    font_size="15px",
                ),

                align="center",
                spacing="3",
            ),

            background=c.PANEL,
            border=c.BORDE_PANEL,
            border_radius=c.RADIO_PANEL,
            padding="16px",
            width="100%",
            box_sizing="border-box",
        ),

        rx.text(
            "Última consulta a la API: ",
            AppState.ultima_actualizacion,
            color=c.TEXTO_SECUNDARIO,
            font_size="13px",
        ),

        rx.text(
            "AGROTECH · POKER 5 · ALARMAS",
            color=c.TEXTO_SECUNDARIO,
            font_size="13px",
        ),

        width="96%",
        max_width="none",
        margin="0 auto",
        padding="20px",
        spacing="4",
        align="stretch",
        box_sizing="border-box",
    )
