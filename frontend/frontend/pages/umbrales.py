import reflex as rx

from ..states.app_state import AppState


BG = "#061A1E"
PANEL = "#0B2830"
CARD = "#103540"
BORDER = "#1E4853"

TEXT = "#E8F3F1"
TEXT_SOFT = "#9DBBB8"

GREEN = "#3DDC84"
RED = "#FF6B5E"
AMBER = "#F5B642"
AMBER_TEXT = "#2B1B00"


def _card(*children, **kwargs):

    estilos = {
        "bg": PANEL,
        "border": f"1px solid {BORDER}",
        "border_radius": "18px",
        "padding": "18px",
        "min_width": "0",
        "box_sizing": "border-box",
    }

    estilos.update(kwargs)

    return rx.box(
        *children,
        **estilos,
    )


def _input_block(
    label: str,
    placeholder: str,
    value,
    on_change,
):
    return rx.vstack(
        rx.text(
            label,
            color=TEXT_SOFT,
            font_size="14px",
            font_weight="700",
        ),
        rx.input(
            value=value,
            on_change=on_change,
            placeholder=placeholder,
            bg=CARD,
            color=TEXT,
            border=f"1px solid {BORDER}",
            border_radius="12px",
            height="46px",
        ),
        align_items="start",
        width="100%",
        spacing="1",
    )


def umbrales_page():
    return rx.box(
        rx.vstack(
            rx.text(
                "CONFIGURACIÓN DE UMBRALES",
                color=TEXT,
                font_size="30px",
                font_weight="900",
            ),
            rx.text(
                "Los valores que guardes aquí se aplicarán a las 3 fincas. "
                "La configuración deja de ser individual por finca.",
                color=TEXT_SOFT,
                font_size="16px",
                max_width="900px",
            ),
            rx.flex(
                _card(
                    rx.vstack(
                        rx.text(
                            "TEMPERATURA",
                            color=TEXT,
                            font_size="22px",
                            font_weight="900",
                        ),
                        _input_block(
                            "Límite mínimo (°C)",
                            "Ejemplo: 5",
                            AppState.temp_min_global,
                            AppState.set_temp_min_global,
                        ),
                        _input_block(
                            "Límite máximo (°C)",
                            "Ejemplo: 45",
                            AppState.temp_max_global,
                            AppState.set_temp_max_global,
                        ),
                        width="100%",
                        spacing="4",
                        align_items="start",
                    ),
                    flex="1 1 320px",
                    min_width="300px",
                    width="100%",
                ),
                _card(
                    rx.vstack(
                        rx.text(
                            "HUMEDAD",
                            color=TEXT,
                            font_size="22px",
                            font_weight="900",
                        ),
                        _input_block(
                            "Límite mínimo (%)",
                            "Ejemplo: 40",
                            AppState.hum_min_global,
                            AppState.set_hum_min_global,
                        ),
                        _input_block(
                            "Límite máximo (%)",
                            "Ejemplo: 75",
                            AppState.hum_max_global,
                            AppState.set_hum_max_global,
                        ),
                        width="100%",
                        spacing="4",
                        align_items="start",
                    ),
                    flex="1 1 320px",
                    min_width="300px",
                    width="100%",
                ),
                width="100%",
                gap="16px",
                wrap="wrap",
            ),
            _card(
                rx.vstack(
                    rx.hstack(
                        rx.button(
                            "GUARDAR UMBRALES GLOBALES",
                            on_click=AppState.guardar_umbrales_globales,
                            bg=GREEN,
                            color="#04210F",
                            border="none",
                            border_radius="14px",
                            min_height="52px",
                            padding_x="24px",
                            font_size="16px",
                            font_weight="900",
                            is_loading=AppState.cargando_umbrales_globales,
                        ),
                        spacing="4",
                        wrap="wrap",
                    ),
                    rx.cond(
                        AppState.mensaje_umbrales_globales != "",
                        rx.text(
                            AppState.mensaje_umbrales_globales,
                            color=GREEN,
                            font_size="15px",
                            font_weight="800",
                        ),
                        rx.fragment(),
                    ),
                    rx.cond(
                        AppState.error_umbrales_globales != "",
                        rx.text(
                            AppState.error_umbrales_globales,
                            color=RED,
                            font_size="15px",
                            font_weight="800",
                        ),
                        rx.fragment(),
                    ),
                    width="100%",
                    spacing="3",
                    align_items="start",
                ),
                width="100%",
            ),
            width="100%",
            spacing="5",
            align_items="start",
        ),
        width="100%",
        min_width="0",
        bg=BG,
        overflow_x="hidden",
        padding="18px",
    )