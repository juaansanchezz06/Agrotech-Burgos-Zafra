import reflex as rx

from .. import colores as c
from ..states.app_state import AppState


# ==================================================
# CAMPOS DE FILTRADO
# ==================================================

def campo_filtro(titulo, componente):

    return rx.vstack(

        rx.text(
            titulo,
            font_size="14px",
            font_weight="700",
            color=c.TEXTO_SECUNDARIO,
        ),

        componente,

        width="100%",
        align="stretch",
        spacing="2",
    )


# ==================================================
# FILTROS DEL HISTORICO
# ==================================================

def boton_descargar_csv():

    return rx.button(

        rx.icon(
            "download",
            size=20,
        ),

        "DESCARGAR CSV",

        on_click=(
            AppState.descargar_historico_csv
        ),

        disabled=(

            ~AppState.autenticado

            | AppState.cargando_historico

            | ~AppState.historico_consultado

            | (AppState.historico_total == 0)
        ),

        background=c.AZUL_AGUA,

        color=c.TEXTO_SOBRE_AZUL,

        font_size="17px",

        font_weight="700",

        min_height="46px",

        width="100%",

        cursor="pointer",
    )

def filtros_historico():

    return rx.vstack(

        rx.flex(

            campo_filtro(

                "UBICACIÓN",

                rx.select(
                    AppState.ubicaciones_historico,
                    value=AppState.ubicacion_historico,

                    on_change=(
                        AppState.cambiar_ubicacion_historico
                    ),

                    disabled=AppState.cargando_historico,

                    width="100%",
                    size="3",
                ),
            ),

            campo_filtro(

                "SENSOR",

                rx.select(

                    AppState.sensores_historico,

                    value=AppState.sensor_historico,

                    on_change=(
                        AppState.cambiar_sensor_historico
                    ),

                    disabled=AppState.cargando_historico,

                    width="100%",
                    size="3",
                ),
            ),

            campo_filtro(

                "DESDE",

                rx.input(

                    type="date",

                    value=AppState.fecha_desde,

                    on_change=(
                        AppState.cambiar_fecha_desde
                    ),

                    disabled=AppState.cargando_historico,

                    width="100%",
                    size="3",
                ),
            ),

            campo_filtro(

                "HASTA",

                rx.input(

                    type="date",

                    value=AppState.fecha_hasta,

                    on_change=(
                        AppState.cambiar_fecha_hasta
                    ),

                    disabled=AppState.cargando_historico,

                    width="100%",
                    size="3",
                ),
            ),

            direction=rx.breakpoints(
                initial="column",
                md="row",
            ),

            gap="16px",

            width="100%",
            align="stretch",
        ),

        rx.button(

            rx.icon("search", size=20),

            "CONSULTAR HISTÓRICO",

            on_click=AppState.consultar_historico,

            loading=AppState.cargando_historico,

            disabled=(
                ~AppState.conectado
                | AppState.cargando_historico
            ),

            background=c.VERDE,
            color=c.TEXTO_SOBRE_VERDE,

            font_size="17px",
            font_weight="700",

            min_height="44px",
            padding="10px 24px",

            cursor="pointer",
        ),

        boton_descargar_csv(),
                
        rx.text(

            "El archivo CSV contiene las mediciones "
            "de la consulta realizada, con un máximo "
            "de 500 registros.",

            color=c.TEXTO_SECUNDARIO,

            font_size="14px",
        ),


        background=c.PANEL,
        border=c.BORDE_PANEL,

        border_radius=c.RADIO_PANEL,

        padding="20px",
        width="100%",

        align="stretch",
        spacing="4",

        box_sizing="border-box",
    )


# ==================================================
# TARJETAS DE ESTADISTICAS
# ==================================================

def estadistica(titulo, valor, unidad):

    return rx.vstack(

        rx.text(
            titulo,
            color=c.TEXTO_SECUNDARIO,
            font_size="15px",
            font_weight="700",
        ),

        rx.hstack(

            rx.text(
                valor,
                color=c.VERDE,
                font_size="42px",
                font_weight="700",
            ),

            rx.text(
                unidad,
                color=c.TEXTO_SECUNDARIO,
                font_size="20px",
            ),

            align="baseline",
            spacing="2",
        ),

        background=c.PANEL,
        border=c.BORDE_PANEL,

        border_radius=c.RADIO_PANEL,

        padding="18px",
        flex="1",
        min_width="0",

        align="start",
        spacing="2",

        box_sizing="border-box",
    )


def estadisticas_historico():

    return rx.flex(

        estadistica(
            "MÍNIMO",
            AppState.historico_minimo,
            AppState.unidad_historico,
        ),

        estadistica(
            "MÁXIMO",
            AppState.historico_maximo,
            AppState.unidad_historico,
        ),

        estadistica(
            "MEDIA",
            AppState.historico_media,
            AppState.unidad_historico,
        ),

        estadistica(
            "REGISTROS",
            AppState.historico_total,
            "",
        ),

        direction=rx.breakpoints(
            initial="column",
            md="row",
        ),

        width="100%",
        gap="12px",
    )



# ==================================================
# GRAFICA DEL HISTORICO
# ==================================================

def grafica_historico():

    return rx.vstack(

        rx.heading(
            "EVOLUCIÓN DE LAS MEDICIONES",
            font_size="22px",
            font_weight="700",
            color=c.TEXTO_PRINCIPAL,
        ),

        rx.text(
            AppState.ubicacion_historico,
            " · ",
            AppState.sensor_historico,
            color=c.TEXTO_SECUNDARIO,
            font_size="16px",
        ),

        # AVISO DE MEDICION UNICA

        rx.cond(
            AppState.historico_total == 1,

            rx.box(
                rx.hstack(
                    rx.icon(
                        "info",
                        size=20,
                        color=c.AZUL_CLARO,
                    ),
                    rx.text(
                        "Solo existe una medición en "
                        "el intervalo seleccionado.",
                        color=c.TEXTO_PRINCIPAL,
                        font_size="15px",
                    ),
                    align="center",
                    spacing="3",
                ),
                background=c.TARJETA_INTERIOR,
                border=c.BORDE_BOTON_NORMAL,
                border_radius=c.RADIO_BOTON,
                padding="12px",
                width="100%",
                box_sizing="border-box",
            ),

            rx.fragment(),
        ),

        # GRAFICA PRINCIPAL

        rx.recharts.line_chart(

            rx.recharts.cartesian_grid(
                stroke=c.LINEA_PANEL,
                stroke_dasharray="3 3",
            ),

            # EJE HORIZONTAL

            
            rx.recharts.x_axis(
                data_key="fecha",
                type_="category",
                stroke=c.TEXTO_SECUNDARIO,
                min_tick_gap=80,
                height=45,
                interval="preserveStartEnd",
            ),


            # EJE VERTICAL

            rx.recharts.y_axis(
                type_="number",
                domain=AppState.historico_dominio_y,
                allow_data_overflow=False,
                stroke=c.TEXTO_SECUNDARIO,
                width=60,
            ),

            # INFORMACION AL PASAR EL RATON

            rx.recharts.graphing_tooltip(
                content_style={
                    "backgroundColor": c.PANEL,
                    "borderColor": c.LINEA_PANEL,
                    "color": c.TEXTO_PRINCIPAL,
                },
            ),

                        # UMBRAL INFERIOR

            rx.recharts.reference_line(
                y=AppState.historico_umbral_bajo.to_string(),
                stroke=rx.cond(
                    AppState.historico_tiene_umbral_bajo,
                    c.AMBAR,
                    "transparent",
                ),
                stroke_dasharray="6 4",
                stroke_width=2,
            ),

            # UMBRAL SUPERIOR

            rx.recharts.reference_line(
                y=AppState.historico_umbral_alto.to_string(),
                stroke=rx.cond(
                    AppState.historico_tiene_umbral_alto,
                    c.ROJO_SUAVE,
                    "transparent",
                ),
                stroke_dasharray="6 4",
                stroke_width=2,
            ),

            # MEDICIONES

            rx.recharts.line(
                data_key="valor",
                name="Medición",
                stroke=c.VERDE,
                stroke_width=3,
                type_="linear",
                dot=True,
                is_animation_active=False,
            ),

            data=AppState.datos_historico,
            width="100%",
            height=360,

            margin={
                "top": 15,
                "right": 25,
                "bottom": 20,
                "left": 10,
            },
        ),

        # LEYENDA

        rx.flex(

            rx.hstack(
                rx.box(
                    width="25px",
                    height="3px",
                    background=c.VERDE,
                ),
                rx.text(
                    "Mediciones",
                    font_size="14px",
                    color=c.TEXTO_SECUNDARIO,
                ),
                align="center",
            ),

            rx.cond(
                AppState.historico_tiene_umbral_bajo,

                rx.hstack(
                    rx.box(
                        width="25px",
                        border_top=f"2px dashed {c.AMBAR}",
                    ),
                    rx.text(
                        "Umbral inferior: ",
                        AppState.historico_umbral_bajo,
                        " ",
                        AppState.unidad_historico,
                        color=c.AMBAR,
                        font_size="14px",
                    ),
                    align="center",
                ),

                rx.fragment(),
            ),

            rx.cond(
                AppState.historico_tiene_umbral_alto,

                rx.hstack(
                    rx.box(
                        width="25px",
                        border_top=f"2px dashed {c.ROJO_SUAVE}",
                    ),
                    rx.text(
                        "Umbral superior: ",
                        AppState.historico_umbral_alto,
                        " ",
                        AppState.unidad_historico,
                        color=c.ROJO_SUAVE,
                        font_size="14px",
                    ),
                    align="center",
                ),

                rx.fragment(),
            ),

            wrap="wrap",
            gap="24px",
        ),

        # INFORMACION TEMPORAL

        rx.text(
            "Primera medición: ",
            AppState.historico_fecha_inicial,
            color=c.TEXTO_SECUNDARIO,
            font_size="14px",
        ),

        rx.text(
            "Eje horizontal: fecha y hora de las mediciones. "
            "Las líneas entre puntos no representan "
            "mediciones adicionales.",
            color=c.TEXTO_SECUNDARIO,
            font_size="13px",
        ),

        # ESTILO DEL PANEL

        background=c.PANEL,
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        padding="20px",
        width="100%",
        min_width="0",
        align="stretch",
        spacing="3",
        box_sizing="border-box",
    )

# ==================================================
# TABLA DE MEDICIONES
# ==================================================

def fila_medicion(registro):

    return rx.table.row(

        rx.table.cell(
            registro["fecha"].to(str),
        ),

        rx.table.cell(
            registro["valor"].to(float),
        ),

        rx.table.cell(
            AppState.unidad_historico,
        ),
    )


def tabla_historico():

    return rx.vstack(

        rx.heading(

            "REGISTRO DE MEDICIONES",

            font_size="22px",

            font_weight="700",
        ),

        rx.box(

            rx.table.root(

                rx.table.header(

                    rx.table.row(

                        rx.table.column_header_cell(
                            "FECHA Y HORA"
                        ),

                        rx.table.column_header_cell(
                            "VALOR"
                        ),

                        rx.table.column_header_cell(
                            "UNIDAD"
                        ),
                    ),
                ),

                rx.table.body(

                    rx.foreach(

                        AppState.datos_historico,

                        fila_medicion,
                    ),
                ),

                width="100%",

                variant="surface",
            ),

            width="100%",

            max_height="400px",

            overflow_y="auto",
        ),

        background=c.PANEL,

        border=c.BORDE_PANEL,

        border_radius=c.RADIO_PANEL,

        padding="20px",

        width="100%",

        align="stretch",

        box_sizing="border-box",
    )


# ==================================================
# PAGINA PRINCIPAL DE HISTORICOS
# ==================================================

def historicos_page():

    return rx.vstack(

        rx.heading(

            "HISTÓRICO DE MEDICIONES",

            color=c.TEXTO_PRINCIPAL,

            font_size="32px",

            font_weight="700",
        ),

        rx.text(

            "Consulta y análisis de los sensores registrados.",

            color=c.TEXTO_SECUNDARIO,

            font_size="16px",
        ),

        filtros_historico(),

        rx.cond(

            AppState.error_historico != "",

            rx.box(

                rx.text(
                    AppState.error_historico,
                    color=c.ROJO_SUAVE,
                ),

                background=c.ROJO_OSCURO,

                border=f"1px solid {c.ROJO}",

                padding="14px",

                border_radius=c.RADIO_BOTON,

                width="100%",

                role="alert",
            ),

            rx.fragment(),
        ),

        rx.cond(

            AppState.aviso_historico != "",

            rx.text(

                AppState.aviso_historico,

                color=c.AMBAR,

                font_size="15px",
            ),

            rx.fragment(),
        ),

        rx.cond(

            AppState.historico_total > 0,

            rx.vstack(

                estadisticas_historico(),

                grafica_historico(),

                tabla_historico(),

                width="100%",

                align="stretch",

                spacing="4",
            ),

            rx.center(

                rx.vstack(

                    rx.icon(
                        "chart-no-axes-combined",
                        size=50,
                        color=c.TEXTO_SECUNDARIO,
                    ),

                    rx.text(

                        rx.cond(

                            AppState.historico_consultado,

                            "No existen mediciones "
                            "para este intervalo.",

                            "Selecciona un sensor y un "
                            "intervalo para consultar sus datos.",
                        ),

                        color=c.TEXTO_SECUNDARIO,

                        font_size="18px",

                        text_align="center",
                    ),

                    align="center",

                    spacing="4",
                ),

                background=c.PANEL,

                border=c.BORDE_PANEL,

                border_radius=c.RADIO_PANEL,

                min_height="280px",

                width="100%",

                padding="24px",

                box_sizing="border-box",
            ),
        ),

        rx.text(

            "AGROTECH · POKER 5 · HISTÓRICOS",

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
