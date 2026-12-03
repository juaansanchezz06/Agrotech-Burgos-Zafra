"""Pantalla principal de Agrotech: esquema hidráulico y detalle por finca."""
import reflex as rx

from .. import colores as c
from ..states.app_state import AppState


# Estilos exclusivos de la pantalla principal. No modifican otras páginas.
ESTILOS = """
<style>
.ag-dashboard-grid {
    display: grid;
    grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
    gap: 10px;
    align-items: stretch;
}
.ag-hydraulic {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, .9fr) minmax(0, 1.65fr);
    align-items: center;
    gap: 0;
    width: 100%;
    min-width: 0;
}
.ag-tank-column {
    padding-right: 12px;
}
.ag-tank-connection, .ag-general-connection {
    height: 7px;
    background: #204B56;
    flex-shrink: 0;
}
.ag-general-column {
    display: flex;
    align-items: center;
    min-width: 0;
}
.ag-general-connection {
    flex: 1;
    min-width: 6px;
}
.ag-branches {
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 0;
}
.ag-branch-row {
    position: relative;
    display: flex;
    align-items: center;
    padding: 9px 0;
    width: 100%;
    min-width: 0;
    box-sizing: border-box;
}
.ag-branch-trunk {
    position: absolute;
    left: 0;
    width: 7px;
    top: 0;
    bottom: 0;
    background: #204B56;
}
.ag-branch-row:first-child .ag-branch-trunk { top: 50%; }
.ag-branch-row:last-child .ag-branch-trunk { bottom: 50%; }
.ag-branch-row:only-child .ag-branch-trunk { display: none; }
.ag-branch-pipe {
    width: 19px;
    height: 7px;
    flex-shrink: 0;
    background: #204B56;
}
.ag-flow {
    background: repeating-linear-gradient(
        90deg, #1d9bc7 0px, #1d9bc7 12px, #7dd3fc 12px, #7dd3fc 19px
    );
    background-size: 38px 100%;
    animation: ag-flow-motion .8s linear infinite;
}
.ag-trunk-flow {
    background: repeating-linear-gradient(
        0deg, #1d9bc7 0px, #1d9bc7 12px, #7dd3fc 12px, #7dd3fc 19px
    );
}
@keyframes ag-flow-motion {
    from { background-position: 0 0; }
    to { background-position: 38px 0; }
}
.ag-control-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.55fr) repeat(4, minmax(0, 1fr));
    gap: 10px;
}
.ag-sensor-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
}
@media (max-width: 1050px) {
    .ag-dashboard-grid { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 560px) {
    .ag-hydraulic { grid-template-columns: minmax(0, 1fr); gap: 12px; }
    .ag-tank-column { padding-right: 0; }
    .ag-general-column { justify-content: center; }
    .ag-general-connection { display: none; }
    .ag-branch-pipe, .ag-branch-trunk { display: none; }
    .ag-branch-row { padding: 4px 0; }
    .ag-control-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .ag-emergency { grid-column: 1 / -1; }
}
@media (max-width: 330px) {
    .ag-sensor-grid { grid-template-columns: minmax(0, 1fr); }
    .ag-control-grid { grid-template-columns: minmax(0, 1fr); }
}
@media (prefers-reduced-motion: reduce) {
    .ag-flow { animation: none; }
}
</style>
"""

VALVE_SYMBOL = """
<svg viewBox="0 0 48 40" width="100%" height="100%"
     fill="none" stroke="currentColor" stroke-width="2.2"
     stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <path d="M5 10 L24 23 L5 36 Z M43 10 L24 23 L43 36 Z"/>
  <path d="M24 23 V4 M15 4 H33"/>
</svg>
"""


def _panel(*children, **kwargs):
    estilos = {
        "background": c.PANEL,
        "border": c.BORDE_PANEL,
        "border_radius": c.RADIO_PANEL,
        "padding": "12px",
        "min_width": "0",
        "width": "100%",
        "box_sizing": "border-box",
    }
    estilos.update(kwargs)
    return rx.box(*children, **estilos)


def _heading(text):
    return rx.text(
        text,
        color=c.TEXTO_SECUNDARIO,
        font_size="16px",
        font_weight=c.PESO_NEGRITA,
        margin_bottom="8px",
    )


def _valve_icon(abierta, size="36px"):
    return rx.box(
        rx.html(VALVE_SYMBOL),
        width=size,
        height=size,
        flex_shrink="0",
        color=rx.cond(abierta, c.VERDE, c.TEXTO_SECUNDARIO),
    )


def _pipe(activo, tipo):
    return rx.box(
        class_name=rx.cond(
            activo,
            tipo + " ag-flow",
            tipo,
        ),
        aria_hidden="true",
    )


def _deposito():
    """Nivel confirmado; un dato ausente no equivale a cero."""
    return rx.vstack(
        rx.box(
            rx.cond(
                AppState.deposito_tiene_datos,
                rx.box(
                    height=AppState.deposito_porcentaje,
                    position="absolute",
                    bottom="0",
                    left="0",
                    right="0",
                    background=f"linear-gradient(180deg, {c.AZUL_AGUA}, {c.AZUL_NIVEL})",
                    transition="height 0.65s ease",
                ),
                rx.center(
                    rx.text(
                        "SIN DATOS",
                        color=c.TEXTO_SECUNDARIO,
                        font_size="13px",
                        text_align="center",
                    ),
                    position="absolute",
                    inset="0",
                ),
            ),
            *[
                rx.box(
                    position="absolute",
                    top=f"{marca}%",
                    left="0",
                    right="0",
                    height="1px",
                    background=c.BORDE_DEPOSITO,
                    opacity="0.55",
                )
                for marca in (25, 50, 75)
            ],
            width="100%",
            height=rx.breakpoints(initial="220px", sm="300px"),
            max_width="165px",
            border=c.BORDE_DEPOSITO_NORMAL,
            border_radius="16px",
            background=c.HUECO_DEPOSITO,
            position="relative",
            overflow="hidden",
            box_sizing="border-box",
        ),
        rx.text(
            AppState.nivel_deposito,
            " %",
            color=c.TEXTO_PRINCIPAL,
            font_size="clamp(28px, 4vw, 42px)",
            font_weight=c.PESO_NEGRITA,
            line_height="1.1",
            text_align="center",
            overflow_wrap="anywhere",
        ),
        rx.text("NIVEL", color=c.TEXTO_SECUNDARIO, font_size="14px"),
        width="100%",
        min_width="0",
        align="center",
        spacing="1",
        class_name="ag-tank-column",
        box_sizing="border-box",
    )


def _general():
    return rx.box(
        _pipe(AppState.flujo_general_simulado, "ag-general-connection"),
        rx.button(
            rx.vstack(
                rx.icon(
                    "power",
                    size=40,
                    color=rx.cond(
                        AppState.valvula_general,
                        c.VERDE,
                        c.TEXTO_SECUNDARIO,
                    ),
                ),
                rx.text(
                    "MOTOR",
                    font_size="14px",
                    font_weight=c.PESO_NEGRITA,
                    white_space="normal",
                    text_align="center",
                ),
                rx.text(
                    rx.cond(
                        AppState.es_admin & AppState.conectado,
                        rx.cond(AppState.valvula_general, "ENCENDIDO", "APAGADO"),
                        "NO DISPONIBLE",
                    ),
                    color=rx.cond(AppState.valvula_general, c.VERDE, c.TEXTO_SECUNDARIO),
                    font_size="13px",
                    white_space="normal",
                ),
                align="center",
                spacing="1",
                width="100%",
                min_width="0",
            ),
            on_click=lambda: AppState.controlar_valvula_general(~AppState.valvula_general),
            disabled=~AppState.puede_controlar_general,
            background=rx.cond(AppState.valvula_general, c.VERDE_OSCURO, c.TARJETA_INTERIOR),
            color=c.TEXTO_PRINCIPAL,
            border=c.BORDE_BOTON_NORMAL,
            border_radius="12px",
            height="auto",
            min_height="92px",
            min_width="0",
            width="100%",
            max_width="145px",
            padding="8px 5px",
            cursor=rx.cond(AppState.puede_controlar_general, "pointer", "default"),
            _disabled={"opacity": "1"},
        ),
        _pipe(AppState.flujo_general_simulado, "ag-general-connection"),
        class_name="ag-general-column",
    )


def _valvula_finca(finca):
    abierta = finca["valvula_abierta"].to(bool)
    finca_id = finca["id"].to(int)
    flujo = AppState.flujo_general_simulado & abierta

    return rx.box(
        rx.box(
            class_name=rx.cond(
                AppState.flujo_general_simulado,
                "ag-branch-trunk ag-trunk-flow",
                "ag-branch-trunk",
            ),
            aria_hidden="true",
        ),
        _pipe(flujo, "ag-branch-pipe"),
        rx.button(
            rx.flex(
                rx.vstack(
                    rx.text(
                        finca["display_name"].to(str),
                        font_size="clamp(19px, 2vw, 26px)",
                        font_weight=c.PESO_NEGRITA,
                        white_space="normal",
                        text_align="left",
                    ),
                    rx.text(
                        rx.cond(
                            AppState.conectado,
                            rx.cond(abierta, "VÁLVULA ABIERTA", "VÁLVULA CERRADA"),
                            "ESTADO NO CONFIRMADO",
                        ),
                        font_size="13px",
                        color=rx.cond(abierta & AppState.conectado, c.VERDE, c.TEXTO_SECUNDARIO),
                        font_weight=c.PESO_SEMIBOLD,
                        white_space="normal",
                        text_align="left",
                    ),
                    align="start",
                    spacing="1",
                    min_width="0",
                    flex="1",
                ),
                _valve_icon(abierta),
                align="center",
                justify="between",
                width="100%",
                gap="7px",
                min_width="0",
            ),
            on_click=lambda: AppState.toggle_valvula_finca(finca_id),
            disabled=~AppState.puede_controlar_general,
            flex="1 1 0%",
            width="auto",
            max_width="100%",
            min_width="0",
            box_sizing="border-box",
            height="auto",
            min_height="100px",
            padding="12px",
            color=c.TEXTO_PRINCIPAL,
            background=rx.cond(abierta, c.VERDE_OSCURO, c.TARJETA_INTERIOR),
            border=rx.cond(abierta, f"1px solid {c.VERDE}", c.BORDE_BOTON_NORMAL),
            border_radius="12px",
            cursor=rx.cond(AppState.puede_controlar_general, "pointer", "default"),
            transition="background 0.2s ease, border-color 0.2s ease",
            _disabled={"opacity": "1"},
        ),
        class_name="ag-branch-row",
    )


def _esquema():
    return _panel(
        _heading("DEPÓSITO"),
        rx.box(
            _deposito(),
            _general(),
            rx.box(
                rx.foreach(AppState.fincas_principales, _valvula_finca),
                class_name="ag-branches",
            ),
            class_name="ag-hydraulic",
        ),
    )


def _medicion(valor, unidad, size="24px"):
    return rx.flex(
        rx.text(
            valor,
            font_size=size,
            color=c.TEXTO_PRINCIPAL,
            font_weight=c.PESO_NEGRITA,
            line_height="1.05",
            overflow_wrap="anywhere",
        ),
        rx.text(
            unidad,
            color=c.TEXTO_SECUNDARIO,
            font_size="13px",
            white_space="nowrap",
        ),
        align="baseline",
        justify="end",
        gap="7px",
        wrap="wrap",
        min_width="0",
    )


def _detalle_finca(finca):
    abierta = finca["valvula_abierta"].to(bool)
    return _panel(
        rx.flex(
            rx.vstack(
                rx.text(
                    finca["display_name"].to(str),
                    font_size="23px",
                    font_weight=c.PESO_NEGRITA,
                    color=c.TEXTO_PRINCIPAL,
                    line_height="1.1",
                ),
                rx.button(
                    "VER DETALLE →",
                    on_click=lambda: AppState.seleccionar_finca(finca["id"].to(int)),
                    variant="ghost",
                    color=c.VERDE,
                    font_size="14px",
                    font_weight=c.PESO_SEMIBOLD,
                    cursor="pointer",
                    margin="0",
                    padding="0",
                    height="auto",
                    white_space="normal",
                    text_align="left",
                ),
                align="start",
                spacing="2",
                min_width="0",
                flex="1 1 105px",
            ),
            rx.vstack(
                _medicion(
                    finca["humedad_valor"].to(str),
                    finca["humedad_unit"].to(str),
                    "27px",
                ),
                _medicion(
                    finca["temperatura_valor"].to(str),
                    finca["temperatura_unit"].to(str),
                    "23px",
                ),
                rx.text(
                    rx.cond(
                        AppState.conectado,
                        rx.cond(abierta, "VÁLVULA ABIERTA", "VÁLVULA CERRADA"),
                        "ESTADO NO CONFIRMADO",
                    ),
                    font_size="12px",
                    color=rx.cond(abierta & AppState.conectado, c.VERDE, c.TEXTO_SECUNDARIO),
                    text_align="right",
                    white_space="normal",
                ),
                align="end",
                spacing="1",
                min_width="0",
                flex="1 1 105px",
            ),
            width="100%",
            align="start",
            justify="between",
            gap="8px",
            wrap="wrap",
        ),
        background=c.TARJETA_INTERIOR,
        padding="12px",
        border_radius="12px",
    )


def _sensor(title, value, unit):
    return _panel(
        rx.text(title, color=c.TEXTO_SECUNDARIO, font_size="14px"),
        rx.flex(
            rx.text(
                value,
                font_size="30px",
                font_weight=c.PESO_NEGRITA,
                color=c.TEXTO_PRINCIPAL,
                line_height="1.1",
                overflow_wrap="anywhere",
            ),
            rx.text(unit, color=c.TEXTO_SECUNDARIO, font_size="13px"),
            align="end",
            justify="between",
            wrap="wrap",
            gap="5px",
            min_width="0",
        ),
        background=c.TARJETA_INTERIOR,
        border="none",
        padding="9px",
        border_radius="10px",
    )


def _detalles():
    return _panel(
        _heading("DETALLE POR FINCA"),
        rx.vstack(
            rx.foreach(AppState.fincas_principales, _detalle_finca),
            width="100%",
            align="stretch",
            spacing="2",
        ),
        rx.box(height="12px"),
        _heading("VIENTO Y RADIACIÓN"),
        rx.box(
            _sensor("Anemómetro", AppState.velocidad_viento, "m/s"),
            _sensor("Radiación", AppState.radiacion_solar, "W/m²"),
            class_name="ag-sensor-grid",
        ),
    )


def _boton_control(texto, evento, activo, color, texto_activo, bloqueado):
    return rx.button(
        texto,
        on_click=evento,
        disabled=bloqueado,
        background=rx.cond(activo, color, c.TARJETA_INTERIOR),
        color=rx.cond(activo, texto_activo, c.TEXTO_PRINCIPAL),
        border=c.BORDE_BOTON_NORMAL,
        border_radius=c.RADIO_BOTON,
        font_weight=c.PESO_NEGRITA,
        font_size="17px",
        min_width="0",
        width="100%",
        height="auto",
        min_height="52px",
        padding="10px 6px",
        white_space="normal",
        text_align="center",
        _disabled={"opacity": "0.65"},
    )


def _controles():
    sin_permiso = ~AppState.es_admin | ~AppState.conectado
    bloqueado = sin_permiso | AppState.emergencia_activa
    return _panel(
        rx.box(
            rx.button(
                rx.icon("octagon-alert", size=24),
                rx.cond(AppState.emergencia_activa, "REARME", "EMERGENCIA"),
                on_click=AppState.toggle_emergencia,
                disabled=sin_permiso,
                background=rx.cond(AppState.emergencia_activa, c.AMBAR, c.ROJO),
                color=c.TEXTO_SOBRE_ROJO,
                font_size="18px",
                font_weight=c.PESO_NEGRITA,
                width="100%",
                min_width="0",
                min_height="52px",
                height="auto",
                white_space="normal",
                padding="8px",
                border_radius=c.RADIO_BOTON,
                class_name="ag-emergency",
            ),
            _boton_control("MARCHA", AppState.activar_marcha, AppState.en_marcha,
                           c.VERDE, c.TEXTO_SOBRE_VERDE, bloqueado),
            _boton_control("PARO", AppState.activar_paro, ~AppState.en_marcha,
                           c.ROJO, c.TEXTO_SOBRE_ROJO, sin_permiso),
            _boton_control("MANUAL", AppState.activar_manual, ~AppState.modo_automatico,
                           c.AZUL_CLARO, c.TEXTO_SOBRE_AZUL, bloqueado),
            _boton_control("AUTOMÁTICO", AppState.activar_automatico, AppState.modo_automatico,
                           c.AMBAR, c.TEXTO_SOBRE_AMBAR, bloqueado),
            class_name="ag-control-grid",
        ),
        rx.cond(
            AppState.error_control != "",
            rx.text(
                AppState.error_control,
                color=c.ROJO_SUAVE,
                font_size="15px",
                margin_top="8px",
                role="alert",
            ),
            rx.fragment(),
        ),
    )


def _cabecera():
    return rx.flex(
        rx.text(
            "CONTROL DE RIEGO",
            color=c.TEXTO_PRINCIPAL,
            font_size="22px",
            font_weight=c.PESO_NEGRITA,
        ),
        rx.flex(
            rx.box(
                rx.text(
                    AppState.estado_sistema,
                    font_size="14px",
                    font_weight=c.PESO_NEGRITA,
                    text_align="center",
                ),
                background=rx.cond(
                    AppState.en_marcha & AppState.conectado & ~AppState.emergencia_activa,
                    c.VERDE_OSCURO,
                    c.ROJO_OSCURO,
                ),
                color=rx.cond(
                    AppState.en_marcha & AppState.conectado & ~AppState.emergencia_activa,
                    c.VERDE,
                    c.ROJO_SUAVE,
                ),
                border_radius="999px",
                padding="5px 15px",
                border=c.BORDE_BOTON_NORMAL,
            ),
            rx.box(
                rx.moment(format="HH:mm:ss", interval=1000),
                color=c.TEXTO_PRINCIPAL,
                font_size="17px",
                font_weight=c.PESO_NEGRITA,
                white_space="nowrap",
            ),
            align="center",
            gap="10px",
            wrap="wrap",
        ),
        align="center",
        justify="between",
        wrap="wrap",
        gap="8px",
        width="100%",
        min_width="0",
    )


def principal_page():
    return rx.vstack(
        rx.html(ESTILOS, display="none"),
        _cabecera(),
        rx.cond(
            AppState.conectado,
            rx.fragment(),
            rx.text(
                "Sin conexión: las últimas mediciones pueden estar desactualizadas.",
                color=c.AMBAR,
                role="alert",
            ),
        ),
        rx.box(
            _esquema(),
            _detalles(),
            class_name="ag-dashboard-grid",
            width="100%",
            min_width="0",
        ),
        rx.cond(AppState.es_admin, _controles(), rx.fragment()),
        background=c.FONDO_BASE,
        color=c.TEXTO_PRINCIPAL,
        font_family=c.FUENTE,
        width="100%",
        min_width="0",
        padding="10px",
        box_sizing="border-box",
        align="stretch",
        spacing="3",
    )
