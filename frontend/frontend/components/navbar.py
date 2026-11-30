import reflex as rx

from .. import colores as c

from ..states.app_state import AppState

from .estado_alarmas import indicador_monitor_alarmas

# ==================================================
# BOTON DE NAVEGACION
# ==================================================

def boton_navegacion(texto, evento, activo):

    return rx.button(

        texto,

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

        border=rx.cond(
            activo,
            f"1px solid {c.VERDE}",
            c.BORDE_BOTON_NORMAL,
        ),

        border_radius=c.RADIO_BOTON,
        font_size="16px",
        font_weight="700",
        height="40px",
        padding_x="18px",
        cursor="pointer",

        _hover={
            "filter": "brightness(1.12)",
        },
    )


# ==================================================
# NAVEGACION DE FINCAS
# ==================================================


def boton_finca(finca):

    return boton_navegacion(

        rx.hstack(
            rx.text("FINCA"),
            rx.text(finca["id"].to(int)),
            spacing="1",
        ),

        AppState.seleccionar_finca(
            finca["id"].to(int)
        ),

        (
            (AppState.pantalla == "finca")
            &
            (
                AppState.finca_seleccionada
                == finca["id"].to(int)
            )
        ),
    )



# ==================================================
# ESTADO DE CONEXION
# ==================================================

def indicador_conexion():

    return rx.hstack(

        rx.box(
            width="9px",
            height="9px",
            border_radius="50%",

            background=rx.cond(
                AppState.conectado,
                c.VERDE,
                c.ROJO,
            ),
        ),

        rx.text(

            AppState.estado_conexion,

            color=rx.cond(
                AppState.conectado,
                c.VERDE,
                c.ROJO_SUAVE,
            ),

            font_weight="700",
            font_size="13px",
        ),

        background=rx.cond(
            AppState.conectado,
            c.VERDE_OSCURO,
            c.ROJO_OSCURO,
        ),

        border=rx.cond(
            AppState.conectado,
            f"1px solid {c.VERDE}",
            f"1px solid {c.ROJO}",
        ),

        border_radius="20px",
        padding_x="12px",
        padding_y="6px",
        align="center",
    )


# ==================================================
# CABECERA PRINCIPAL
# ==================================================

def navbar():

    return rx.vstack(

        # PRIMERA FILA

        rx.flex(

            rx.hstack(

                rx.icon(
                    "sprout",
                    size=26,
                    color=c.VERDE,
                ),

                rx.text(
                    "AGROTECH",
                    color=c.TEXTO_PRINCIPAL,
                    font_size="24px",
                    font_weight="700",
                    letter_spacing="2px",
                ),

                rx.text(
                    "Control de riego",
                    color=c.TEXTO_SECUNDARIO,
                    font_size="15px",
                ),

                align="center",
                spacing="3",
            ),

            rx.spacer(),

            rx.hstack(

                rx.text(
                    "SCADA SIMULADO",
                    color=c.AMBAR,
                    font_size="12px",
                    font_weight="700",
                ),

                indicador_conexion(),

                indicador_monitor_alarmas(),

                rx.text(
                    AppState.usuario,
                    color=c.TEXTO_PRINCIPAL,
                    font_size="15px",
                    font_weight="600",
                ),

                rx.button(

                    rx.icon(
                        "refresh-cw",
                        size=17,
                    ),

                    on_click=AppState.actualizar_datos,

                    background=c.TARJETA_INTERIOR,
                    color=c.TEXTO_PRINCIPAL,
                    border=c.BORDE_BOTON_NORMAL,

                    cursor="pointer",
                    aria_label="Actualizar mediciones",
                ),

                rx.button(

                    rx.icon(
                        "log-out",
                        size=17,
                    ),

                    "Salir",

                    on_click=AppState.cerrar_sesion,

                    background=c.TARJETA_INTERIOR,
                    color=c.ROJO_SUAVE,
                    border=c.BORDE_BOTON_NORMAL,

                    cursor="pointer",
                ),

                align="center",
                wrap="wrap",
                spacing="3",
            ),

            width="100%",
            align="center",
            wrap="wrap",
            gap="12px",
        ),

        rx.box(
            width="100%",
            height="1px",
            background=c.LINEA_PANEL,
        ),

        # SEGUNDA FILA

        rx.flex(

            boton_navegacion(

                "← PRINCIPAL",

                AppState.ir_principal,

                AppState.pantalla == "principal",
            ),

            rx.foreach(
                AppState.fincas,
                boton_finca,
            ),
            
            boton_navegacion(

                "HISTÓRICOS",

                AppState.ir_historicos,

                AppState.pantalla == "historicos",
            ),

            rx.cond(

                AppState.es_admin,

                boton_navegacion(

                    "UMBRALES",

                    AppState.ir_umbrales,

                    AppState.pantalla == "umbrales",
                ),

                rx.fragment(),
            ),


            rx.button(

                rx.icon(
                    "bell",
                    size=18,
                ),

                AppState.texto_boton_alarmas,

                on_click=AppState.ir_alarmas,

                background=rx.cond(

                    AppState.conectado,

                    rx.cond(

                        AppState.total_alarmas > 0,

                        c.ROJO,

                        rx.cond(
                            AppState.pantalla == "alarmas",
                            c.VERDE,
                            c.TARJETA_INTERIOR,
                        ),
                    ),

                    c.TARJETA_INTERIOR,
                ),

                color=rx.cond(

                    AppState.conectado,

                    rx.cond(

                        AppState.total_alarmas > 0,

                        c.TEXTO_SOBRE_ROJO,

                        rx.cond(
                            AppState.pantalla == "alarmas",
                            c.TEXTO_SOBRE_VERDE,
                            c.TEXTO_PRINCIPAL,
                        ),
                    ),

                    c.AMBAR,
                ),

                border=c.BORDE_BOTON_NORMAL,
                border_radius=c.RADIO_BOTON,
                font_weight="700",
                font_size="16px",
                min_height="40px",
                padding="8px 16px",
                cursor="pointer",
            ),


            width="100%",
            wrap="wrap",
            gap="8px",
            align="center",
        ),

        background=c.PANEL,
        border_bottom=c.BORDE_PANEL,
        padding="12px 18px",
        width="100%",
        spacing="3",
        align="stretch",
        font_family=c.FUENTE,
    )
