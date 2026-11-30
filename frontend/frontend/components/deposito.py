
import reflex as rx

from .. import colores as c
from ..states.app_state import AppState


# ==================================================
# MARCAS DE NIVEL
# ==================================================

def marca_nivel(nivel: int):

    return rx.hstack(
        rx.box(
            width="12px",
            height="1px",
            background=c.TEXTO_SECUNDARIO,
        ),
        rx.text(
            f"{nivel}%",
            font_size="12px",
            color=c.TEXTO_SECUNDARIO,
        ),
        position="absolute",
        right="-48px",
        bottom=f"{nivel}%",
        transform="translateY(50%)",
        align="center",
        spacing="1",
    )


# ==================================================
# DEPOSITO DE AGUA
# ==================================================

def deposito():

    return rx.vstack(

        rx.text(
            "DEPÓSITO DE AGUA",
            color=c.TEXTO_SECUNDARIO,
            font_weight="700",
            font_size="14px",
            letter_spacing="1.5px",
        ),

        rx.box(

            rx.box(

                rx.cond(
                    AppState.deposito_tiene_datos,

                    rx.box(
                        position="absolute",
                        bottom="0",
                        left="0",
                        width="100%",
                        height=AppState.deposito_porcentaje,
                        background=c.AZUL_NIVEL,
                        border_top=f"2px solid {c.AZUL_CLARO}",
                        transition="height 0.5s ease",
                    ),

                    rx.fragment(),
                ),

                rx.center(

                    rx.cond(
                        AppState.deposito_tiene_datos,

                        rx.hstack(
                            rx.text(
                                AppState.nivel_deposito,
                                font_size="48px",
                                font_weight="700",
                                color=c.TEXTO_PRINCIPAL,
                            ),
                            rx.text(
                                "%",
                                font_size="22px",
                                color=c.TEXTO_PRINCIPAL,
                            ),
                            align="baseline",
                            spacing="1",
                        ),

                        rx.text(
                            "SIN DATOS",
                            color=c.TEXTO_SECUNDARIO,
                            font_weight="700",
                            font_size="16px",
                        ),
                    ),

                    position="absolute",
                    inset="0",
                ),

                position="absolute",
                inset="0",
                overflow="hidden",
                border_radius="10px",
                background=c.HUECO_DEPOSITO,
            ),

            marca_nivel(0),
            marca_nivel(25),
            marca_nivel(50),
            marca_nivel(75),
            marca_nivel(100),

            position="relative",
            width="150px",
            height="250px",
            border=c.BORDE_DEPOSITO_NORMAL,
            border_radius="12px",
            margin_right="48px",
        ),

        rx.text(
            "SENSOR ULTRASÓNICO",
            color=c.TEXTO_SECUNDARIO,
            font_size="12px",
            font_weight="600",
        ),

        rx.cond(
            AppState.conectado,

            rx.text(
                AppState.deposito_ultima_medicion,
                color=c.TEXTO_SECUNDARIO,
                font_size="12px",
            ),

            rx.text(
                "SIN CONEXIÓN",
                color=c.AMBAR,
                font_size="13px",
                font_weight="700",
            ),
        ),

        align="center",
        justify="center",
        spacing="4",
        padding="16px",
        font_family=c.FUENTE,
    )
