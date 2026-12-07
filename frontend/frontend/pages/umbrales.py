import reflex as rx

from ..states.app_state import AppState


BG = "#061A1E"
PANEL = "#0B2830"
CARD = "#103540"
BORDER = "#1E4853"
TEXT = "#E8F3F1"
TEXT_SOFT = "#9DBBB8"
AMBER = "#F5B642"


def _step_button(label: str, campo: str, direccion: int):
    return rx.button(
        label,
        on_click=AppState.ajustar_valor_umbral_demo(campo, direccion),
        width="68px",
        height="68px",
        flex_shrink="0",
        padding="0",
        background=CARD,
        color=TEXT,
        border=f"2px solid {BORDER}",
        border_radius="15px",
        font_size="38px",
        font_weight="500",
        line_height="1",
        _hover={"background": BORDER},
    )


def _edited_border(modified):
    return rx.cond(
        modified,
        f"2px solid {AMBER}",
        f"2px solid {BORDER}",
    )


def _value_input(value, setter, label: str, modified, width: str = "220px"):
    return rx.input(
        value=value,
        on_change=setter,
        type="text",
        aria_label=label,
        width=width,
        min_width="0",
        height="68px",
        padding="4px 10px",
        background=BG,
        color=TEXT,
        border=_edited_border(modified),
        border_radius="11px",
        font_size="48px",
        font_weight="800",
        text_align="center",
        box_sizing="border-box",
    )


def _parameter_card(
    title: str,
    value,
    original,
    setter,
    unit: str,
    range_text: str,
    campo: str,
):
    return rx.box(
        rx.hstack(
            rx.text(
                title.upper(),
                color=TEXT_SOFT,
                font_size="14px",
                font_weight="800",
                letter_spacing="1px",
            ),
            rx.spacer(),
            rx.text(
                range_text,
                color=TEXT_SOFT,
                font_size="12px",
                white_space="nowrap",
            ),
            width="100%",
            align="center",
            spacing="2",
        ),
        rx.hstack(
            _value_input(value, setter, title, value != original),
            rx.text(
                unit,
                color=TEXT_SOFT,
                font_size="17px",
                font_weight="600",
                white_space="nowrap",
            ),
            rx.box(flex="1", min_width="0"),
            _step_button("−", campo, -1),
            _step_button("+", campo, 1),
            width="100%",
            align="center",
            spacing="2",
        ),
        display="flex",
        flex_direction="column",
        justify_content="space-between",
        gap="12px",
        flex="1 1 460px",
        min_width="min(100%, 460px)",
        min_height="124px",
        padding="12px",
        background=PANEL,
        border=f"1px solid {BORDER}",
        border_radius="17px",
        box_sizing="border-box",
    )


def _time_card():
    time_input_style = {
        "width": "96px",
        "height": "58px",
        "padding": "4px",
        "background": BG,
        "color": TEXT,
        "border_radius": "10px",
        "font_size": "42px",
        "font_weight": "800",
        "text_align": "center",
        "box_sizing": "border-box",
    }

    return rx.box(
        rx.hstack(
            rx.text(
                "ARRANQUE",
                color=TEXT_SOFT,
                font_size="14px",
                font_weight="800",
                letter_spacing="1px",
            ),
            rx.spacer(),
            rx.text("HORA", color=TEXT_SOFT, font_size="12px", font_weight="800"),
            rx.box(width="20px"),
            rx.text("MINUTO", color=TEXT_SOFT, font_size="12px", font_weight="800"),
            width="100%",
            align="center",
            spacing="2",
        ),
        rx.hstack(
            rx.text("INICIO", color=TEXT, font_size="18px", font_weight="800"),
            rx.spacer(),
            rx.input(
                value=AppState.editor_hora_arranque,
                on_change=AppState.set_editor_hora_arranque,
                type="text",
                aria_label="Hora de arranque",
                border=_edited_border(
                    AppState.editor_hora_arranque
                    != AppState.editor_hora_arranque_original
                ),
                **time_input_style,
            ),
            rx.text(":", color=TEXT_SOFT, font_size="30px", font_weight="800"),
            rx.input(
                value=AppState.editor_minuto_arranque,
                on_change=AppState.set_editor_minuto_arranque,
                type="text",
                aria_label="Minuto de arranque",
                border=_edited_border(
                    AppState.editor_minuto_arranque
                    != AppState.editor_minuto_arranque_original
                ),
                **time_input_style,
            ),
            rx.spacer(),
            rx.text(
                "Orden de MARCHA\na esta hora",
                color=TEXT_SOFT,
                font_size="13px",
                line_height="1.25",
                white_space="pre-line",
            ),
            width="100%",
            align="center",
            spacing="2",
        ),
        rx.button(
            rx.hstack(
                rx.icon("house", size=22),
                rx.text("IR A INICIO", font_weight="800", letter_spacing="1px"),
                justify="center",
                align="center",
                spacing="2",
                width="100%",
            ),
            on_click=AppState.ir_principal,
            width="100%",
            height="50px",
            background=CARD,
            color=TEXT,
            border=f"2px solid {BORDER}",
            border_radius="13px",
            font_size="16px",
            _hover={"background": BORDER},
        ),
        display="flex",
        flex_direction="column",
        justify_content="space-between",
        gap="12px",
        flex="1 1 460px",
        min_width="min(100%, 460px)",
        min_height="164px",
        padding="12px",
        background=PANEL,
        border=f"1px solid {BORDER}",
        border_radius="17px",
        box_sizing="border-box",
    )


def umbrales_page():
    return rx.box(
        rx.vstack(
            rx.hstack(
                rx.vstack(
                    rx.text(
                        "CONFIGURACIÓN DE RIEGO",
                        color=TEXT,
                        font_size="28px",
                        font_weight="900",
                        letter_spacing="1px",
                    ),
                    rx.text(
                        "Edita los límites de funcionamiento y el horario de arranque.",
                        color=TEXT_SOFT,
                        font_size="15px",
                    ),
                    align="start",
                    spacing="1",
                ),
                rx.spacer(),
                rx.cond(
                    AppState.configuracion_umbrales_modificada,
                    rx.box(
                        "CAMBIOS SIN GUARDAR",
                        color=AMBER,
                        border=f"1px solid {AMBER}",
                        background="#2B2515",
                        border_radius="999px",
                        padding="8px 14px",
                        font_size="12px",
                        font_weight="800",
                        white_space="nowrap",
                    ),
                    rx.box(
                        "SIN CAMBIOS PENDIENTES",
                        color=TEXT_SOFT,
                        border=f"1px solid {BORDER}",
                        background=PANEL,
                        border_radius="999px",
                        padding="8px 14px",
                        font_size="12px",
                        font_weight="800",
                        white_space="nowrap",
                    ),
                ),
                width="100%",
                justify="between",
                align="center",
                wrap="wrap",
            ),
            rx.flex(
                _parameter_card(
                    "Nivel mínimo del depósito",
                    AppState.editor_nivel_deposito,
                    AppState.editor_nivel_deposito_original,
                    AppState.set_editor_nivel_deposito,
                    "%",
                    "Rango 0 a 100 %",
                    "deposito",
                ),
                _parameter_card(
                    "Humedad de suelo mínima",
                    AppState.editor_humedad_minima,
                    AppState.editor_humedad_minima_original,
                    AppState.set_editor_humedad_minima,
                    "%",
                    "Rango 0 a 100 %",
                    "humedad",
                ),
                _parameter_card(
                    "Viento máximo",
                    AppState.editor_viento_maximo,
                    AppState.editor_viento_maximo_original,
                    AppState.set_editor_viento_maximo,
                    "m/s",
                    "Rango 0 a 30 m/s",
                    "viento",
                ),
                _parameter_card(
                    "Luz máxima",
                    AppState.editor_luz_maxima,
                    AppState.editor_luz_maxima_original,
                    AppState.set_editor_luz_maxima,
                    "W/m²",
                    "Rango 0 a 1800 W/m²",
                    "luz",
                ),
                _parameter_card(
                    "Temperatura mínima",
                    AppState.editor_temperatura_minima,
                    AppState.editor_temperatura_minima_original,
                    AppState.set_editor_temperatura_minima,
                    "°C",
                    "Rango 0 a 100 °C",
                    "temperatura",
                ),
                _time_card(),
                width="100%",
                gap="16px",
                wrap="wrap",
                align="stretch",
            ),
            rx.vstack(
                rx.button(
                    rx.hstack(
                        rx.icon("save", size=20),
                        rx.text("GUARDAR CAMBIOS", font_weight="900"),
                        justify="center",
                        align="center",
                        spacing="2",
                    ),
                    on_click=AppState.guardar_configuracion_db12,
                    disabled=(
                        ~AppState.configuracion_umbrales_modificada
                        | AppState.guardando_configuracion_plc
                    ),
                    is_loading=AppState.guardando_configuracion_plc,
                    width="100%",
                    max_width="460px",
                    height="54px",
                    background="#3DDC84",
                    color="#04210F",
                    border="none",
                    border_radius="13px",
                    font_size="16px",
                    _disabled={"opacity": "0.45", "cursor": "not-allowed"},
                ),
                rx.cond(
                    AppState.mensaje_configuracion_plc != "",
                    rx.text(
                        AppState.mensaje_configuracion_plc,
                        color="#3DDC84",
                        font_size="14px",
                        font_weight="700",
                    ),
                    rx.fragment(),
                ),
                rx.cond(
                    AppState.error_configuracion_plc != "",
                    rx.text(
                        AppState.error_configuracion_plc,
                        color="#FF6B5E",
                        font_size="14px",
                        font_weight="700",
                    ),
                    rx.fragment(),
                ),
                align="start",
                spacing="2",
                width="100%",
            ),
            width="100%",
            max_width="1200px",
            spacing="4",
            align="start",
        ),
        width="100%",
        min_width="0",
        min_height="100%",
        bg=BG,
        overflow_x="hidden",
        padding="18px",
        box_sizing="border-box",
    )
