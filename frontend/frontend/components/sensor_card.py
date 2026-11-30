import reflex as rx

from .. import colores as c


# ==================================================
# TARJETA REUTILIZABLE DE SENSOR
# ==================================================

def sensor_card(
    titulo,
    valor,
    unidad,
    icono="",
    altura="160px",
    tamano_valor="64px",
):

    return rx.vstack(

        rx.hstack(

            rx.text(
                titulo,
                color=c.TEXTO_SECUNDARIO,
                font_size="14px",
                font_weight="700",
                letter_spacing="1.5px",
            ),

            rx.spacer(),

            rx.icon(
                icono,
                size=22,
                color=c.TEXTO_SECUNDARIO,
            ) if icono else rx.fragment(),

            width="100%",
            align="center",
        ),

        rx.flex(

            rx.hstack(

                rx.text(
                    valor,
                    color=c.TEXTO_PRINCIPAL,
                    font_size=tamano_valor,
                    font_weight="700",
                    line_height="1",
                ),

                rx.text(
                    unidad,
                    color=c.TEXTO_SECUNDARIO,
                    font_size="24px",
                    font_weight="500",
                ),

                align="baseline",
                spacing="2",
            ),

            width="100%",
            flex="1",
            align="center",
            justify="start",
        ),

        background=c.PANEL,
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        padding="16px",
        width="100%",
        min_height=altura,
        align="stretch",
        spacing="3",
        font_family=c.FUENTE,
    )
