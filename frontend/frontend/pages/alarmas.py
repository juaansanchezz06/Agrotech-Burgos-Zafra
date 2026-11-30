
import reflex as rx

from .. import colores as c

from ..states.app_state import AppState

from ..components.estado_alarmas import (
    panel_monitor_alarmas,
)

# ==================================================
# CONTADORES
# ==================================================

def contador(titulo, valor, color):

    return rx.vstack(

        rx.text(
            titulo,
            color=c.TEXTO_SECUNDARIO,
            font_size="15px",
            font_weight="700",
        ),

        rx.text(
            valor,
            color=color,
            font_size="44px",
            font_weight="700",
        ),

        background=c.PANEL,
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        padding="18px",
        flex="1",
        min_width="0",
        align="start",
        spacing="1",
        box_sizing="border-box",
    )


def resumen_alarmas():

    return rx.flex(

        contador(
            "ACTIVAS",
            AppState.total_alarmas_persistentes,
            c.ROJO_SUAVE,
        ),

        contador(
            "SIN RECONOCER",
            AppState.total_alarmas_sin_reconocer,
            c.AMBAR,
        ),

        contador(
            "RECONOCIDAS",
            AppState.total_alarmas_reconocidas,
            c.AZUL_CLARO,
        ),

        contador(
            "ÚLTIMAS RESUELTAS",
            AppState.total_alarmas_resueltas,
            c.VERDE,
        ),

        direction=rx.breakpoints(
            initial="column",
            md="row",
        ),

        width="100%",
        gap="12px",
    )


# ==================================================
# SELECTOR DE VISTA
# ==================================================

def boton_vista(titulo, evento, activo):

    return rx.button(

        titulo,

        on_click=evento,

        background=rx.cond(
            activo,
            c.VERDE,
            c.TARJETA_INTERIOR,
        ),

        color=rx.cond(
            activo,
            c.TEXTO_SOBRE_VERDE,
            c.TEXTO_PRINCIPAL,
        ),

        border=c.BORDE_BOTON_NORMAL,
        border_radius=c.RADIO_BOTON,
        font_size="17px",
        font_weight="700",
        min_height="44px",
        flex="1",
        cursor="pointer",
    )


def selector_vista():

    return rx.hstack(

        boton_vista(
            "ALARMAS ACTIVAS",
            AppState.mostrar_alarmas_activas,
            AppState.vista_alarmas == "activas",
        ),

        boton_vista(
            "HISTÓRICO",
            AppState.mostrar_alarmas_historico,
            AppState.vista_alarmas == "historico",
        ),

        width="100%",
        spacing="3",
    )


# ==================================================
# DATOS DE LA ALARMA
# ==================================================

def dato_alarma(titulo, valor, color):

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

        align="start",
        spacing="1",
        flex="1",
        min_width="0",
    )


def separador():

    return rx.box(
        background=c.LINEA_PANEL,
        height="1px",
        width="100%",
    )


def detalle(titulo, valor):

    return rx.flex(

        rx.text(
            titulo,
            color=c.TEXTO_SECUNDARIO,
            font_size="15px",
        ),

        rx.text(
            valor,
            color=c.TEXTO_PRINCIPAL,
            font_size="15px",
            font_weight="600",
        ),

        width="100%",
        justify="between",
        wrap="wrap",
        gap="8px",
    )


# ==================================================
# INFORMACION DE RECONOCIMIENTO
# ==================================================

def bloque_reconocimiento(alarma):

    return rx.cond(

        alarma["reconocida"].to(bool),

        rx.vstack(

            rx.hstack(

                rx.icon(
                    "check-circle",
                    color=c.AMBAR,
                    size=22,
                ),

                rx.text(
                    "ALARMA RECONOCIDA",
                    color=c.AMBAR,
                    font_weight="700",
                    font_size="17px",
                ),

                align="center",
            ),

            rx.cond(

                AppState.es_admin,

                detalle(
                    "Reconocida por",
                    alarma[
                        "usuario_reconocimiento"
                    ].to(str),
                ),

                rx.fragment(),
            ),

            detalle(
                "Fecha de reconocimiento",
                alarma[
                    "fecha_reconocimiento"
                ].to(str),
            ),

            rx.cond(

                ~alarma["resuelta"].to(bool),

                rx.text(
                    "La incidencia continúa activa.",
                    color=c.TEXTO_SECUNDARIO,
                    font_size="14px",
                ),

                rx.fragment(),
            ),

            background=c.TARJETA_INTERIOR,
            border_radius=c.RADIO_BOTON,
            padding="14px",
            width="100%",
            align="stretch",
            spacing="2",
            box_sizing="border-box",
        ),

        rx.cond(

            alarma["resuelta"].to(bool),

            rx.text(
                "Resuelta sin reconocimiento previo.",
                color=c.TEXTO_SECUNDARIO,
                font_size="14px",
            ),

            rx.cond(

                AppState.es_admin,

                rx.button(

                    rx.icon(
                        "check-circle",
                        size=20,
                    ),

                    "RECONOCER ALARMA",

                    on_click=lambda: (
                        AppState.reconocer_alarma(
                            alarma["id"].to(int)
                        )
                    ),

                    disabled=(
                        AppState.reconociendo_alarma
                        | ~AppState.conectado
                        | ~AppState.alarmas_consultadas
                    ),

                    background=c.AMBAR,
                    color=c.TEXTO_SOBRE_AMBAR,
                    font_size="17px",
                    font_weight="700",
                    min_height="44px",
                    width="100%",
                    cursor="pointer",
                ),

                rx.text(
                    "Pendiente de reconocimiento "
                    "por un administrador.",
                    color=c.AMBAR,
                    font_size="15px",
                ),
            ),
        ),
    )


# ==================================================
# INFORMACION DE RESOLUCION
# ==================================================

def bloque_resolucion(alarma):

    return rx.vstack(

        rx.hstack(

            rx.icon(
                "check-circle",
                size=22,
                color=c.VERDE,
            ),

            rx.text(
                "ALARMA RESUELTA",
                color=c.VERDE,
                font_weight="700",
                font_size="17px",
            ),

            align="center",
        ),

        detalle(
            "Fecha de resolución",
            alarma["fecha_resolucion"].to(str),
        ),

        detalle(
            "Motivo",
            alarma["motivo_resolucion"].to(str),
        ),

        detalle(
            "Duración",
            alarma["duracion"].to(str),
        ),

        background=c.VERDE_OSCURO,
        border=f"1px solid {c.VERDE}",
        border_radius=c.RADIO_BOTON,
        padding="14px",
        width="100%",
        align="stretch",
        spacing="2",
        box_sizing="border-box",
    )


# ==================================================
# TARJETA INDIVIDUAL
# ==================================================

def tarjeta_alarma(alarma):

    alta = alarma["alta"].to(bool)

    resuelta = alarma["resuelta"].to(bool)

    reconocida = alarma["reconocida"].to(bool)

    color_incidencia = rx.cond(
        alta,
        c.ROJO_SUAVE,
        c.AMBAR,
    )

    color_borde = rx.cond(
        resuelta,
        c.VERDE,
        color_incidencia,
    )

    color_estado = rx.cond(

        resuelta,

        c.VERDE,

        rx.cond(
            reconocida,
            c.AMBAR,
            color_incidencia,
        ),
    )

    return rx.vstack(

        # CABECERA

        rx.flex(

            rx.cond(

                resuelta,

                rx.icon(
                    "check-circle",
                    size=34,
                    color=c.VERDE,
                ),

                rx.icon(
                    "triangle-alert",
                    size=34,
                    color=color_incidencia,
                ),
            ),

            rx.vstack(

                rx.text(
                    alarma["ubicacion"].to(str),
                    color=c.TEXTO_SECUNDARIO,
                    font_size="15px",
                    font_weight="700",
                ),

                rx.text(
                    alarma["titulo"].to(str),
                    color=color_borde,
                    font_size="23px",
                    font_weight="700",
                ),

                rx.text(
                    "Sensor: ",
                    alarma["sensor_id"].to(str),
                    color=c.TEXTO_SECUNDARIO,
                    font_size="14px",
                ),

                align="start",
                spacing="1",
            ),

            rx.spacer(),

            rx.box(

                rx.text(
                    alarma["estado"].to(str),
                    color=color_estado,
                    font_size="14px",
                    font_weight="700",
                ),

                background=c.TARJETA_INTERIOR,
                padding="8px 14px",
                border_radius=c.RADIO_BOTON,
            ),

            align="center",
            width="100%",
            wrap="wrap",
            gap="12px",
        ),

        separador(),

        # MEDICIONES Y UMBRALES

        rx.flex(

            dato_alarma(
                "VALOR INICIAL",
                alarma["valor_inicial"].to(str),
                c.TEXTO_PRINCIPAL,
            ),

            dato_alarma(
                "ÚLTIMO VALOR EVALUADO",
                alarma["ultimo_valor"].to(str),
                color_borde,
            ),

            dato_alarma(
                "UMBRAL INICIAL",
                alarma["umbral_inicial"].to(str),
                c.TEXTO_PRINCIPAL,
            ),

            dato_alarma(
                "ÚLTIMO UMBRAL EVALUADO",
                alarma["ultimo_umbral"].to(str),
                c.TEXTO_PRINCIPAL,
            ),

            direction=rx.breakpoints(
                initial="column",
                md="row",
            ),

            width="100%",
            gap="14px",
        ),

        separador(),

        # FECHAS

        detalle(
            "Detectada el",
            alarma["fecha_apertura"].to(str),
        ),

        detalle(
            "Última medición evaluada",
            alarma["fecha_medicion"].to(str),
        ),

        # RECONOCIMIENTO

        bloque_reconocimiento(alarma),

        # RESOLUCION

        rx.cond(

            resuelta,

            bloque_resolucion(alarma),

            rx.fragment(),
        ),

        background=c.PANEL,
        border_color=color_borde,
        border_style="solid",
        border_width="1px",
        border_left_width="5px",
        border_radius=c.RADIO_PANEL,
        padding="20px",
        width="100%",
        align="stretch",
        spacing="3",
        box_sizing="border-box",
    )


# ==================================================
# PANEL VACIO
# ==================================================

def panel_vacio(titulo, descripcion, icono):

    return rx.center(

        rx.vstack(

            rx.icon(
                icono,
                size=60,
                color=c.VERDE,
            ),

            rx.heading(
                titulo,
                color=c.VERDE,
                font_size="26px",
                font_weight="700",
                text_align="center",
            ),

            rx.text(
                descripcion,
                color=c.TEXTO_SECUNDARIO,
                font_size="16px",
                text_align="center",
            ),

            align="center",
            spacing="3",
        ),

        background=c.PANEL,
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        min_height="240px",
        padding="20px",
        width="100%",
        box_sizing="border-box",
    )


# ==================================================
# ALARMAS ACTIVAS
# ==================================================


def vista_activas():

    return rx.cond(

        AppState.total_alarmas_persistentes > 0,

        rx.vstack(

            rx.foreach(
                AppState.alarmas_activas_visualizacion,
                tarjeta_alarma,
            ),

            width="100%",
            align="stretch",
            spacing="3",
        ),

        rx.cond(

            AppState.monitor_alarmas_operativo,

            panel_vacio(

                "SIN ALARMAS ABIERTAS REGISTRADAS",

                "No existen incidencias abiertas "
                "en el registro persistente.",

                "shield-check",
            ),

            aviso(

                "No existen alarmas abiertas registradas, "
                "pero el monitor no está operativo. "
                "No se puede confirmar la ausencia "
                "de nuevas incidencias.",

                c.AMBAR,

                c.PANEL,

                "triangle-alert",
            ),
        ),
    )


# ==================================================
# HISTORICO
# ==================================================

def vista_historico():

    return rx.vstack(

        rx.text(
            "Últimas 100 alarmas resueltas, "
            "ordenadas por fecha de apertura.",
            color=c.TEXTO_SECUNDARIO,
            font_size="15px",
        ),

        rx.cond(

            AppState.total_alarmas_resueltas > 0,

            rx.vstack(

                rx.foreach(
                    AppState.alarmas_historico_visualizacion,
                    tarjeta_alarma,
                ),

                width="100%",
                align="stretch",
                spacing="3",
            ),

            panel_vacio(
                "SIN ALARMAS RESUELTAS",
                "Todavía no existen incidencias "
                "finalizadas en el histórico.",
                "history",
            ),
        ),

        width="100%",
        align="stretch",
        spacing="3",
    )


# ==================================================
# AVISOS
# ==================================================

def aviso(texto, color, fondo, icono):

    return rx.box(

        rx.hstack(

            rx.icon(
                icono,
                color=color,
                size=23,
            ),

            rx.text(
                texto,
                color=color,
                font_size="16px",
            ),

            align="center",
            spacing="3",
        ),

        background=fondo,
        border=f"1px solid {color}",
        border_radius=c.RADIO_BOTON,
        padding="14px",
        width="100%",
        box_sizing="border-box",
    )


# ==================================================
# PAGINA PRINCIPAL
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
                    "Monitorización, reconocimiento "
                    "e histórico de incidencias.",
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

                on_click=AppState.actualizar_alarmas,

                loading=AppState.cargando_alarmas,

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

        # ESTADO DEL SERVICIO DE ALARMAS

        panel_monitor_alarmas(),

        # AVISO DE DESCONEXION

        rx.cond(

            ~AppState.conectado,

            aviso(
                "Sin conexión con FastAPI. "
                "No se puede confirmar el estado "
                "actual de los sensores.",
                c.AMBAR,
                c.PANEL,
                "triangle-alert",
            ),

            rx.fragment(),
        ),

        # MENSAJES DE ERROR

        rx.cond(

            AppState.error_alarmas != "",

            aviso(
                AppState.error_alarmas,
                c.ROJO_SUAVE,
                c.ROJO_OSCURO,
                "triangle-alert",
            ),

            rx.fragment(),
        ),

        # MENSAJES DE CONFIRMACION

        rx.cond(

            AppState.mensaje_alarmas != "",

            aviso(
                AppState.mensaje_alarmas,
                c.VERDE,
                c.VERDE_OSCURO,
                "check-circle",
            ),

            rx.fragment(),
        ),

        # LISTADO DE ALARMAS

        rx.cond(

            AppState.alarmas_consultadas,

            rx.vstack(

                resumen_alarmas(),

                selector_vista(),

                rx.cond(

                    AppState.vista_alarmas == "activas",

                    vista_activas(),

                    vista_historico(),
                ),

                width="100%",
                align="stretch",
                spacing="4",
            ),

            rx.center(

                rx.text(

                    rx.cond(
                        AppState.cargando_alarmas,
                        "Consultando alarmas...",
                        "Estado de alarmas no confirmado.",
                    ),

                    color=c.TEXTO_SECUNDARIO,
                    font_size="18px",
                ),

                min_height="180px",
                width="100%",
            ),
        ),

        # INFORMACION DEL SISTEMA

        rx.box(

            rx.hstack(

                rx.icon(
                    "info",
                    size=20,
                    color=c.AZUL_CLARO,
                ),

                rx.text(
                    "Reconocer una alarma no resuelve "
                    "la incidencia. La resolución se "
                    "registra automáticamente al "
                    "normalizarse la medición o "
                    "modificarse el umbral. "
                    "El registro depende del servicio "
                    "de monitorización de alarmas.",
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
