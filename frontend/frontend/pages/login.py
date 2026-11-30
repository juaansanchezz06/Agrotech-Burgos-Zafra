import reflex as rx

from .. import colores as c
from ..states.app_state import AppState


# ==================================================
# CAMPOS DEL FORMULARIO
# ==================================================

def campo_login(
    etiqueta: str,
    nombre: str,
    placeholder: str,
    tipo: str = "text",
):

    return rx.vstack(

        rx.text(
            etiqueta,
            color=c.TEXTO_SECUNDARIO,
            font_size="14px",
            font_weight="600",
        ),

        rx.input(
            name=nombre,
            placeholder=placeholder,
            type=tipo,
            required=True,
            max_length=128,
            auto_complete=(
                "current-password"
                if tipo == "password"
                else "username"
            ),
            width="100%",
            height="48px",
            font_size="17px",
            background=c.HUECO_DEPOSITO,
            color=c.TEXTO_PRINCIPAL,
            border=c.BORDE_BOTON_NORMAL,
            border_radius=c.RADIO_BOTON,

            _focus={
                "border_color": c.VERDE,
                "outline": f"1px solid {c.VERDE}",
            },
        ),

        spacing="2",
        width="100%",
        align="start",
    )


# ==================================================
# PANTALLA DE INICIO DE SESION
# ==================================================

def login_page():

    return rx.center(

        rx.vstack(

            # IDENTIDAD VISUAL

            rx.center(

                rx.icon(
                    "sprout",
                    size=42,
                    color=c.VERDE,
                ),

                width="76px",
                height="76px",
                background=c.VERDE_OSCURO,
                border=f"1px solid {c.VERDE}",
                border_radius="20px",
            ),

            rx.heading(
                "AGROTECH",
                color=c.TEXTO_PRINCIPAL,
                font_size="36px",
                font_weight="700",
                letter_spacing="3px",
            ),

            rx.text(
                "Sistema de monitorización agrícola",
                color=c.TEXTO_SECUNDARIO,
                font_size="17px",
                text_align="center",
            ),

            rx.box(
                width="100%",
                height="1px",
                background=c.LINEA_PANEL,
                margin_y="12px",
            ),

            rx.heading(
                "INICIAR SESIÓN",
                color=c.TEXTO_PRINCIPAL,
                font_size="22px",
                font_weight="600",
            ),

            # FORMULARIO

            rx.form(

                rx.vstack(

                    campo_login(
                        "USUARIO",
                        "username",
                        "Introduce tu usuario",
                    ),

                    campo_login(
                        "CONTRASEÑA",
                        "password",
                        "Introduce tu contraseña",
                        "password",
                    ),

                    rx.cond(

                        AppState.error_login != "",

                        rx.box(

                            rx.text(
                                AppState.error_login,
                                color=c.ROJO_SUAVE,
                                font_size="15px",
                            ),

                            background=c.ROJO_OSCURO,
                            border=f"1px solid {c.ROJO}",
                            border_radius=c.RADIO_BOTON,
                            padding="12px",
                            width="100%",
                            role="alert",
                        ),

                        rx.fragment(),
                    ),

                    rx.button(

                        rx.cond(
                            AppState.cargando,
                            "ACCEDIENDO...",
                            "INICIAR SESIÓN",
                        ),

                        type="submit",

                        disabled=AppState.cargando,
                        loading=AppState.cargando,

                        width="100%",
                        height="48px",
                        font_size="17px",
                        font_weight="700",

                        background=c.VERDE,
                        color=c.TEXTO_SOBRE_VERDE,
                        border_radius=c.RADIO_BOTON,

                        cursor="pointer",

                        _hover={
                            "background": c.VERDE,
                            "filter": "brightness(1.08)",
                        },
                    ),

                    spacing="4",
                    width="100%",
                    align="stretch",
                ),

                on_submit=AppState.iniciar_sesion,
                reset_on_submit=True,
                width="100%",
            ),

            rx.hstack(

                rx.icon(
                    "shield-check",
                    size=16,
                    color=c.VERDE,
                ),

                rx.text(
                    "Acceso restringido a usuarios autorizados",
                    color=c.TEXTO_SECUNDARIO,
                    font_size="13px",
                ),

                align="center",
                justify="center",
                width="100%",
            ),

            rx.text(
                "POKER 5 · AGROTECH 2026",
                color=c.TEXTO_SECUNDARIO,
                font_size="12px",
                letter_spacing="1px",
            ),

            background=c.PANEL,
            border=c.BORDE_PANEL,
            border_radius="20px",
            padding=["24px", "36px"],
            width="100%",
            max_width="440px",
            align="center",
            spacing="4",
            box_shadow="0 12px 40px rgba(0,0,0,0.25)",
        ),

        min_height="100vh",
        width="100%",
        background=c.FONDO_BASE,
        padding="20px",
        font_family=c.FUENTE,
    )
