import reflex as rx

from ..states.app_state import AppState


BG = "#061A1E"
PANEL = "#0B2830"
CARD = "#103540"
BORDER = "#1E4853"
BORDER_BTN = "#2C5A66"

TEXT = "#E8F3F1"
TEXT_SOFT = "#9DBBB8"

GREEN = "#3DDC84"
GREEN_DARK = "#0F3A2B"

RED = "#FF6B5E"
RED_DARK = "#3A1612"

AMBER = "#F5B642"
AMBER_TEXT = "#2B1B00"

BLUE = "#38BDF8"
BLUE_LIGHT = "#7DD3FC"
BLUE_LEVEL = "#1D9BC7"


def _shell(*children, **kwargs):

    estilos = {
        "bg": PANEL,
        "border": f"1px solid {BORDER}",
        "border_radius": "18px",
        "padding": "18px",
        "box_shadow": "0 0 0 1px rgba(255,255,255,0.02)",
        "min_width": "0",
        "box_sizing": "border-box",
    }

    estilos.update(kwargs)

    return rx.box(
        *children,
        **estilos,
    )


def _sensor_card(
    title: str,
    value_expr,
    unit: str,
    width: str = "100%",
):
    return _shell(
        rx.vstack(
            rx.text(
                title,
                color=TEXT_SOFT,
                font_size="15px",
                font_weight="700",
                letter_spacing="0.04em",
            ),
            rx.hstack(
                rx.text(
                    value_expr,
                    color=TEXT,
                    font_size="28px",
                    font_weight="800",
                    line_height="1",
                ),
                rx.text(
                    unit,
                    color=TEXT_SOFT,
                    font_size="18px",
                    font_weight="600",
                    align_self="end",
                    margin_bottom="2px",
                ),
                align="end",
                spacing="2",
            ),
            align_items="start",
            spacing="3",
            width="100%",
        ),
        width=width,
    )


def _deposit_panel():
    return _shell(
        rx.vstack(
            rx.text(
                "DEPÓSITO",
                color=TEXT,
                font_size="22px",
                font_weight="800",
                letter_spacing="0.02em",
            ),
            rx.hstack(
                rx.box(
                    rx.vstack(
                        rx.box(height="1px", width="100%", bg=BORDER, opacity="0.7"),
                        rx.spacer(),
                        rx.text(
                            "SIN DATOS",
                            color=TEXT_SOFT,
                            font_size="16px",
                            font_weight="700",
                        ),
                        rx.spacer(),
                        rx.box(height="1px", width="100%", bg=BORDER, opacity="0.7"),
                        spacing="0",
                        width="100%",
                        height="100%",
                        align_items="center",
                        justify="center",
                    ),
                    width="120px",
                    height="280px",
                    border=f"3px solid {BORDER_BTN}",
                    border_radius="18px",
                    bg="#08222A",
                    overflow="hidden",
                    position="relative",
                    min_width="120px",
                ),
                rx.vstack(
                    rx.text("0%", color=TEXT, font_size="58px", font_weight="900"),
                    rx.text(
                        "NIVEL",
                        color=TEXT_SOFT,
                        font_size="18px",
                        font_weight="700",
                    ),
                    spacing="0",
                    align_items="start",
                    justify="end",
                    height="280px",
                    min_width="110px",
                ),
                spacing="6",
                width="100%",
                align="end",
                wrap="wrap",
            ),
            width="100%",
            spacing="5",
            align_items="start",
        ),
        flex="1 1 260px",
        min_width="260px",
    )


def _general_valve_box():
    return _shell(
        rx.vstack(
            rx.text(
                "Válvula general",
                color=TEXT,
                font_size="18px",
                font_weight="800",
            ),
            rx.text(
                rx.cond(
                    AppState.valvula_general_abierta,
                    "ABIERTA",
                    "CERRADA",
                ),
                color=rx.cond(
                    AppState.valvula_general_abierta,
                    GREEN,
                    TEXT_SOFT,
                ),
                font_size="24px",
                font_weight="900",
            ),
            spacing="2",
            align_items="center",
            justify="center",
            width="100%",
            height="100%",
        ),
        bg=rx.cond(
            AppState.valvula_general_abierta,
            GREEN_DARK,
            CARD,
        ),
        border=rx.cond(
            AppState.valvula_general_abierta,
            f"2px solid {GREEN}",
            f"1px solid {BORDER}",
        ),
        width="180px",
        min_width="180px",
        height="120px",
        padding="16px",
    )


def _valve_box(finca):
    return rx.box(
        rx.vstack(
            rx.hstack(
                rx.vstack(
                    rx.text(
                        finca["display_name"],
                        color=TEXT,
                        font_size="22px",
                        font_weight="900",
                    ),
                    rx.text(
                        rx.cond(
                            finca["valvula_abierta"],
                            "VÁLVULA ABIERTA",
                            "VÁLVULA CERRADA",
                        ),
                        color=rx.cond(
                            finca["valvula_abierta"],
                            GREEN,
                            TEXT_SOFT,
                        ),
                        font_size="16px",
                        font_weight="800",
                    ),
                    align_items="start",
                    spacing="1",
                ),
                rx.spacer(),
                rx.text(
                    rx.cond(
                        finca["valvula_abierta"],
                        "●",
                        "◌",
                    ),
                    color=rx.cond(
                        finca["valvula_abierta"],
                        GREEN,
                        TEXT_SOFT,
                    ),
                    font_size="34px",
                    line_height="1",
                    font_weight="900",
                ),
                width="100%",
                align="start",
            ),
            width="100%",
            spacing="0",
        ),
        bg=rx.cond(
            finca["valvula_abierta"],
            GREEN_DARK,
            CARD,
        ),
        border=rx.cond(
            finca["valvula_abierta"],
            f"2px solid {GREEN}",
            f"1px solid {BORDER}",
        ),
        border_radius="18px",
        padding="20px",
        width="100%",
        min_height="116px",
        cursor="pointer",
        transition="all 0.18s ease",
        box_shadow=rx.cond(
            finca["valvula_abierta"],
            "0 0 0 1px rgba(61,220,132,0.12), 0 0 20px rgba(61,220,132,0.08)",
            "0 0 0 1px rgba(255,255,255,0.02)",
        ),
        _hover={
            "transform": "translateY(-2px)",
            "boxShadow": "0 10px 26px rgba(0,0,0,0.20)",
        },
        on_click=lambda: AppState.toggle_valvula_finca(finca["id"]),
    )


def _detail_card(finca):
    return _shell(
        rx.vstack(
            rx.hstack(
                rx.text(
                    finca["display_name"],
                    color=TEXT,
                    font_size="18px",
                    font_weight="900",
                ),
                rx.spacer(),
                rx.vstack(
                    rx.hstack(
                        rx.text(
                            finca["humedad_valor"],
                            color=TEXT,
                            font_size="18px",
                            font_weight="900",
                        ),
                        rx.text(
                            finca["humedad_unit"],
                            color=TEXT_SOFT,
                            font_size="14px",
                            font_weight="700",
                        ),
                        spacing="1",
                    ),
                    rx.hstack(
                        rx.text(
                            finca["temperatura_valor"],
                            color=TEXT,
                            font_size="18px",
                            font_weight="900",
                        ),
                        rx.text(
                            finca["temperatura_unit"],
                            color=TEXT_SOFT,
                            font_size="14px",
                            font_weight="700",
                        ),
                        spacing="1",
                    ),
                    align_items="end",
                    spacing="1",
                ),
                width="100%",
                align="start",
            ),
            rx.text(
                "VER DETALLE →",
                color=GREEN,
                font_size="14px",
                font_weight="800",
            ),
            rx.text(
                rx.cond(
                    finca["valvula_abierta"],
                    "VÁLVULA ABIERTA",
                    "VÁLVULA CERRADA",
                ),
                color=TEXT_SOFT,
                font_size="14px",
                font_weight="700",
            ),
            width="100%",
            align_items="start",
            spacing="1",
        ),
        width="100%",
        padding="16px",
    )


def _bottom_controls():
    return _shell(
        rx.flex(
            rx.button(
                rx.cond(
                    AppState.emergencia_activa,
                    "REARME",
                    "EMERGENCIA",
                ),
                on_click=AppState.toggle_emergencia,
                bg=rx.cond(
                    AppState.emergencia_activa,
                    AMBER,
                    RED,
                ),
                color=rx.cond(
                    AppState.emergencia_activa,
                    AMBER_TEXT,
                    "#2A0A07",
                ),
                border="none",
                border_radius="14px",
                min_height="58px",
                padding_x="26px",
                font_size="18px",
                font_weight="900",
                cursor="pointer",
                _hover={"filter": "brightness(0.98)"},
            ),
            rx.spacer(),
            rx.flex(
                rx.button(
                    "MARCHA",
                    on_click=AppState.activar_marcha,
                    bg=rx.cond(
                        AppState.en_marcha,
                        GREEN,
                        CARD,
                    ),
                    color=rx.cond(
                        AppState.en_marcha,
                        "#04210F",
                        TEXT,
                    ),
                    border=f"1px solid {BORDER_BTN}",
                    border_radius="12px",
                    min_height="54px",
                    min_width="132px",
                    font_weight="800",
                ),
                rx.button(
                    "PARO",
                    on_click=AppState.activar_paro,
                    bg=rx.cond(
                        ~AppState.en_marcha,
                        RED,
                        CARD,
                    ),
                    color=rx.cond(
                        ~AppState.en_marcha,
                        "#2A0A07",
                        TEXT,
                    ),
                    border=f"1px solid {BORDER_BTN}",
                    border_radius="12px",
                    min_height="54px",
                    min_width="132px",
                    font_weight="800",
                ),
                rx.button(
                    "MANUAL",
                    on_click=AppState.activar_modo_manual,
                    bg=rx.cond(
                        ~AppState.modo_automatico,
                        BLUE_LIGHT,
                        CARD,
                    ),
                    color=rx.cond(
                        ~AppState.modo_automatico,
                        "#04202E",
                        TEXT,
                    ),
                    border=f"1px solid {BORDER_BTN}",
                    border_radius="12px",
                    min_height="54px",
                    min_width="132px",
                    font_weight="800",
                ),
                rx.button(
                    "AUTOMÁTICO",
                    on_click=AppState.activar_modo_automatico,
                    bg=rx.cond(
                        AppState.modo_automatico,
                        AMBER,
                        CARD,
                    ),
                    color=rx.cond(
                        AppState.modo_automatico,
                        AMBER_TEXT,
                        TEXT,
                    ),
                    border=f"1px solid {BORDER_BTN}",
                    border_radius="12px",
                    min_height="54px",
                    min_width="152px",
                    font_weight="900",
                ),
                spacing="3",
                wrap="wrap",
                justify="end",
            ),
            width="100%",
            align="center",
            wrap="wrap",
            gap="16px",
        ),
        width="100%",
    )


def principal_page():
    return rx.box(
        rx.vstack(
            rx.hstack(
                rx.text(
                    "CONTROL DE RIEGO",
                    color=TEXT,
                    font_size="30px",
                    font_weight="900",
                ),
                rx.spacer(),
                rx.hstack(
                    rx.box(
                        rx.text(
                            AppState.estado_principal,
                            color=rx.cond(
                                AppState.en_marcha,
                                "#04210F",
                                "#FFD2CC",
                            ),
                            font_size="14px",
                            font_weight="900",
                        ),
                        bg=rx.cond(
                            AppState.en_marcha,
                            GREEN,
                            RED_DARK,
                        ),
                        border=rx.cond(
                            AppState.en_marcha,
                            f"1px solid {GREEN}",
                            f"1px solid {RED}",
                        ),
                        border_radius="999px",
                        padding_x="16px",
                        padding_y="8px",
                    ),
                    rx.box(
                        rx.text(
                            AppState.hora_actual,
                            color=TEXT,
                            font_size="14px",
                            font_weight="900",
                        ),
                        bg=CARD,
                        border=f"1px solid {BORDER}",
                        border_radius="999px",
                        padding_x="16px",
                        padding_y="8px",
                    ),
                    spacing="3",
                    wrap="wrap",
                ),
                width="100%",
                align="center",
                wrap="wrap",
            ),
            rx.flex(
                _deposit_panel(),
                rx.vstack(
                    rx.hstack(
                        _general_valve_box(),
                        rx.spacer(),
                        width="100%",
                        align="center",
                        wrap="wrap",
                    ),
                    rx.vstack(
                        rx.foreach(
                            AppState.fincas_principales,
                            _valve_box,
                        ),
                        width="100%",
                        spacing="3",
                    ),
                    spacing="4",
                    width="100%",
                    flex="1 1 420px",
                    min_width="320px",
                ),
                _shell(
                    rx.vstack(
                        rx.text(
                            "DETALLE POR FINCA",
                            color=TEXT,
                            font_size="22px",
                            font_weight="900",
                        ),
                        rx.vstack(
                            rx.foreach(
                                AppState.fincas_principales,
                                _detail_card,
                            ),
                            width="100%",
                            spacing="3",
                        ),
                        rx.text(
                            "VIENTO Y RADIACIÓN",
                            color=TEXT,
                            font_size="20px",
                            font_weight="900",
                            margin_top="4px",
                        ),
                        rx.flex(
                            _sensor_card(
                                "Anemómetro",
                                AppState.anemometro_valor,
                                "m/s",
                            ),
                            _sensor_card(
                                "Radiación",
                                AppState.radiacion_valor,
                                "W/m²",
                            ),
                            width="100%",
                            gap="12px",
                            wrap="wrap",
                        ),
                        width="100%",
                        spacing="4",
                        align_items="start",
                    ),
                    flex="1 1 340px",
                    min_width="300px",
                    width="100%",
                ),
                width="100%",
                gap="16px",
                wrap="wrap",
                align="stretch",
            ),
            _bottom_controls(),
            width="100%",
            spacing="4",
            align_items="stretch",
        ),
        width="100%",
        min_width="0",
        bg=BG,
        overflow_x="hidden",
        padding="18px",
    )