
import reflex as rx

from .. import colores as c
from ..states.app_state import AppState


# ==================================================
# CAMPOS DE CONFIGURACION
# ==================================================

def campo_umbral(titulo, componente):

    return rx.vstack(

        rx.text(
            titulo,
            color=c.TEXTO_SECUNDARIO,
            font_size="15px",
            font_weight="700",
        ),

        componente,

        width="100%",
        align="stretch",
        spacing="2",
    )


# ==================================================
# SELECTORES DE UBICACION Y SENSOR
# ==================================================

def selectores_umbrales():

    return rx.flex(

        campo_umbral(

            "UBICACIÓN",

            rx.select(
                AppState.ubicaciones_umbrales,
                value=AppState.ubicacion_umbrales,
                on_change=AppState.cambiar_ubicacion_umbrales,
                disabled=AppState.guardando_umbrales,
                width="100%",
                size="3",
            ),
        ),

        campo_umbral(

            "SENSOR",

            rx.select(
                AppState.sensores_umbrales,
                value=AppState.sensor_umbrales,
                on_change=AppState.cambiar_sensor_umbrales,
                disabled=AppState.guardando_umbrales,
                width="100%",
                size="3",
            ),
        ),

        direction=rx.breakpoints(
            initial="column",
            md="row",
        ),

        gap="16px",

        background=c.PANEL,
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        padding="20px",
        width="100%",
        box_sizing="border-box",
    )


# ==================================================
# INFORMACION ACTUAL DEL SENSOR
# ==================================================

def informacion_sensor():

    return rx.vstack(

        rx.text(
            "ÚLTIMA MEDICIÓN",
            font_size="16px",
            font_weight="700",
            color=c.TEXTO_SECUNDARIO,
        ),

        rx.hstack(

            rx.text(
                AppState.valor_actual_umbrales,
                color=c.VERDE,
                font_size="64px",
                font_weight="700",
            ),

            rx.text(
                AppState.unidad_umbrales,
                color=c.TEXTO_SECUNDARIO,
                font_size="28px",
            ),

            align="baseline",
            spacing="3",
        ),

        rx.text(
            "Fecha: ",
            AppState.fecha_actual_umbrales,
            font_size="15px",
            color=c.TEXTO_SECUNDARIO,
        ),

        rx.text(
            "Código del sensor: ",
            AppState.codigo_sensor_umbrales,
            font_size="15px",
            color=c.TEXTO_SECUNDARIO,
        ),

        background=c.PANEL,
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        padding="24px",
        width="100%",
        align="start",
        spacing="3",
        box_sizing="border-box",
    )


# ==================================================
# FORMULARIO DE UMBRALES
# ==================================================

def formulario_umbrales():

    return rx.vstack(

        rx.heading(
            "LÍMITES DE ALARMA",
            color=c.TEXTO_PRINCIPAL,
            font_size="24px",
            font_weight="700",
        ),

        rx.text(
            "Configura los valores mínimo y máximo "
            "permitidos para el sensor seleccionado.",
            color=c.TEXTO_SECUNDARIO,
            font_size="16px",
        ),

        rx.flex(

            campo_umbral(

                "UMBRAL INFERIOR",

                rx.input(
                    value=AppState.umbral_inferior,
                    on_change=AppState.cambiar_umbral_inferior,
                    placeholder="Sin límite inferior",
                    disabled=AppState.guardando_umbrales,
                    width="100%",
                    size="3",
                ),
            ),

            campo_umbral(

                "UMBRAL SUPERIOR",

                rx.input(
                    value=AppState.umbral_superior,
                    on_change=AppState.cambiar_umbral_superior,
                    placeholder="Sin límite superior",
                    disabled=AppState.guardando_umbrales,
                    width="100%",
                    size="3",
                ),
            ),

            direction=rx.breakpoints(
                initial="column",
                md="row",
            ),

            width="100%",
            gap="16px",
        ),

        rx.text(
            "Unidad de medida: ",
            AppState.unidad_umbrales,
            color=c.TEXTO_SECUNDARIO,
            font_size="15px",
        ),

        rx.hstack(

            rx.icon(
                "info",
                color=c.AZUL_CLARO,
                size=20,
            ),

            rx.text(
                "Deja un campo vacío para "
                "desactivar ese límite.",
                color=c.TEXTO_SECUNDARIO,
                font_size="15px",
            ),

            align="center",
        ),

        rx.button(

            rx.icon(
                "save",
                size=20,
            ),

            "GUARDAR UMBRALES",

            on_click=AppState.guardar_umbrales,

            loading=AppState.guardando_umbrales,

            disabled=(
                ~AppState.es_admin
                | ~AppState.conectado
                | AppState.guardando_umbrales
                | (AppState.codigo_sensor_umbrales == "")
            ),

            background=c.VERDE,
            color=c.TEXTO_SOBRE_VERDE,
            font_size="18px",
            font_weight="700",
            min_height="46px",
            width="100%",
            cursor="pointer",
        ),

        rx.cond(

            AppState.mensaje_umbrales != "",

            rx.box(

                rx.hstack(

                    rx.icon(
                        "check-circle",
                        color=c.VERDE,
                        size=24,
                    ),

                    rx.text(
                        AppState.mensaje_umbrales,
                        color=c.VERDE,
                        font_size="16px",
                    ),

                    align="center",
                ),

                background=c.VERDE_OSCURO,
                border=f"1px solid {c.VERDE}",
                border_radius=c.RADIO_BOTON,
                padding="14px",
                width="100%",
                box_sizing="border-box",
                role="status",
            ),

            rx.fragment(),
        ),

        rx.cond(

            AppState.error_umbrales != "",

            rx.box(

                rx.hstack(

                    rx.icon(
                        "triangle-alert",
                        color=c.ROJO_SUAVE,
                        size=24,
                    ),

                    rx.text(
                        AppState.error_umbrales,
                        color=c.ROJO_SUAVE,
                        font_size="16px",
                    ),

                    align="center",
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
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        padding="24px",
        width="100%",
        align="stretch",
        spacing="4",
        box_sizing="border-box",
    )


# ==================================================
# PAGINA PRINCIPAL DE UMBRALES
# ==================================================

def umbrales_page():

    return rx.cond(

        AppState.es_admin,

        rx.vstack(

            rx.heading(
                "CONFIGURACIÓN DE UMBRALES",
                color=c.TEXTO_PRINCIPAL,
                font_size="32px",
                font_weight="700",
            ),

            rx.text(
                "Configura los límites de alarma "
                "de los sensores agrícolas.",
                color=c.TEXTO_SECUNDARIO,
                font_size="16px",
            ),

            selectores_umbrales(),

            informacion_sensor(),

            formulario_umbrales(),

            rx.text(
                "Los límites configurados generan "
                "avisos en la aplicación. "
                "No modifican directamente el PLC.",
                color=c.TEXTO_SECUNDARIO,
                font_size="14px",
            ),

            rx.text(
                "AGROTECH · POKER 5 · UMBRALES",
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
        ),

        rx.center(

            rx.text(
                "No tienes permisos para "
                "acceder a esta configuración.",
                color=c.ROJO_SUAVE,
                font_size="20px",
            ),

            min_height="300px",
            width="100%",
        ),
    )
