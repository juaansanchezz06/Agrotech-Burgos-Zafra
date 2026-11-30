import reflex as rx

from .. import colores as c

from ..states.app_state import AppState

from ..components.sensor_card import sensor_card
from ..components.humidity_bar import humidity_bar
from ..components.valve_card import valve_card


# ==================================================
# COLUMNA IZQUIERDA - FINCA
# ==================================================

def panel_finca():

    return rx.vstack(

        humidity_bar(

            titulo=rx.hstack(
                rx.text("HUMEDAD RELATIVA ·"),
                rx.text(AppState.nombre_finca_actual),
                spacing="2",
                wrap="wrap",
            ),

            valor=AppState.humedad_actual,

            posicion=AppState.humedad_posicion,

            estado=AppState.humedad_estado,

            color_estado=AppState.humedad_color,

            tiene_datos=AppState.humedad_tiene_datos,

            tiene_umbrales=AppState.humedad_tiene_umbrales,

            inicio_optimo=AppState.humedad_inicio_optimo,

            ancho_optimo=AppState.humedad_ancho_optimo,

            fin_optimo=AppState.humedad_fin_optimo,

            limite_bajo=AppState.humedad_limite_bajo,

            limite_alto=AppState.humedad_limite_alto,

            ultima_medicion=AppState.humedad_ultima_medicion,
        ),

        rx.vstack(

            sensor_card(

                titulo="SUELO / LÍNEA · PT100",

                valor=AppState.temperatura_actual,

                unidad="°C",

                icono="thermometer",

                altura="150px",
            ),

            rx.text(
                "Última medición: ",
                AppState.temperatura_ultima_medicion,
                color=c.TEXTO_SECUNDARIO,
                font_size="12px",
            ),

            width="100%",
            align="stretch",
            spacing="1",
        ),

        valve_card(

            titulo=rx.hstack(
                rx.text("VÁLVULA DE"),
                rx.text(AppState.nombre_finca_actual),
                spacing="2",
                wrap="wrap",
            ),

            abierta=AppState.valvula_finca_actual,

            conectado=AppState.conectado,
        ),

        width="100%",
        flex="1.8",
        min_width="0",
        align="stretch",
        spacing="3",
    )


# ==================================================
# COLUMNA DERECHA - SENSORES EXTERIORES
# ==================================================

def panel_exterior():

    return rx.vstack(

        rx.text(
            "EXTERIOR · COMÚN A LAS FINCAS",
            color=c.TEXTO_SECUNDARIO,
            font_size="14px",
            font_weight="700",
            letter_spacing="1.5px",
        ),

        sensor_card(

            titulo="PT100 · EXTERIOR",

            valor=AppState.temperatura_exterior,

            unidad="°C",

            icono="thermometer",

            altura="170px",
        ),

        sensor_card(

            titulo="ANEMÓMETRO",

            valor=AppState.velocidad_viento,

            unidad="m/s",

            icono="wind",

            altura="170px",
        ),

        sensor_card(

            titulo="RADIACIÓN SOLAR",

            valor=AppState.radiacion_solar,

            unidad="W/m²",

            icono="sun",

            altura="170px",
        ),

        width="100%",
        flex="1",
        min_width="0",
        align="stretch",
        spacing="3",
    )


# ==================================================
# PANTALLA DE DETALLE
# ==================================================

def finca_page():

    return rx.vstack(

        # CABECERA DE LA FINCA

        rx.flex(

            rx.heading(
                AppState.nombre_finca_actual,
                color=c.TEXTO_PRINCIPAL,
                font_size="26px",
                font_weight="700",
            ),

            rx.spacer(),

            rx.box(

                rx.text(

                    rx.cond(

                        AppState.conectado,

                        rx.cond(
                            AppState.valvula_finca_actual,
                            "VÁLVULA ABIERTA",
                            "VÁLVULA CERRADA",
                        ),

                        "ESTADO DESCONOCIDO",
                    ),

                    color=rx.cond(

                        AppState.conectado,

                        rx.cond(
                            AppState.valvula_finca_actual,
                            c.VERDE,
                            c.TEXTO_SECUNDARIO,
                        ),

                        c.AMBAR,
                    ),

                    font_weight="700",
                    font_size="15px",
                ),

                background=rx.cond(

                    AppState.conectado
                    & AppState.valvula_finca_actual,

                    c.VERDE_OSCURO,

                    c.TARJETA_INTERIOR,
                ),

                border=c.BORDE_BOTON_NORMAL,
                border_radius="30px",
                padding="8px 18px",
            ),

            width="100%",
            align="center",
            wrap="wrap",
            gap="12px",
        ),

        # AVISO DE PERDIDA DE CONEXION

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
                        "Sin conexión con la API. "
                        "Los valores visibles pueden estar desactualizados.",
                        color=c.AMBAR,
                        font_weight="600",
                    ),

                    align="center",
                ),

                width="100%",
                background=c.PANEL,
                border=f"1px solid {c.AMBAR}",
                border_radius=c.RADIO_BOTON,
                padding="12px",
            ),
        ),

        # DISTRIBUCION DE LAS TARJETAS

        rx.flex(

            panel_finca(),

            panel_exterior(),

            direction=rx.breakpoints(
                initial="column",
                md="row",
            ),

            align="stretch",

            gap="12px",

            width="100%",
        ),

        # PIE DE PANTALLA

        rx.flex(

            rx.text(
                "SCADA SIMULADO",
                color=c.AMBAR,
                font_size="13px",
                font_weight="700",
            ),

            rx.spacer(),

            rx.text(
                "Última consulta a la API: ",
                AppState.ultima_actualizacion,
                color=c.TEXTO_SECUNDARIO,
                font_size="13px",
            ),

            width="100%",
            align="center",
            wrap="wrap",
            gap="8px",
        ),

        width="96%",
        max_width="none",
        margin="0 auto",
        box_sizing="border-box",
        padding=["12px", "20px"],
        spacing="3",
        align="stretch",
        font_family=c.FUENTE,
    )
