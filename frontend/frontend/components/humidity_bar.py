import reflex as rx

from .. import colores as c


# ==================================================
# INDICADOR DE HUMEDAD
# ==================================================

def humidity_bar(
    titulo,
    valor,
    posicion="0%",
    estado="SIN UMBRALES",
    color_estado=c.TEXTO_SECUNDARIO,
    tiene_datos=True,
    tiene_umbrales=False,
    inicio_optimo="40%",
    ancho_optimo="35%",
    fin_optimo="75%",
    limite_bajo="40",
    limite_alto="75",
    ultima_medicion="",
):

    return rx.vstack(

        rx.text(
            titulo,
            color=c.TEXTO_SECUNDARIO,
            font_size="14px",
            font_weight="700",
            letter_spacing="1.5px",
        ),

        rx.flex(

            rx.hstack(

                rx.text(
                    valor,
                    color=c.TEXTO_PRINCIPAL,
                    font_size=["64px", "80px", "110px"],
                    font_weight="700",
                    line_height="1",
                ),

                rx.text(
                    "%",
                    color=c.TEXTO_SECUNDARIO,
                    font_size="32px",
                ),

                align="baseline",
                spacing="2",
            ),

            rx.spacer(),

            rx.text(
                estado,
                color=color_estado,
                font_size=["22px", "30px"],
                font_weight="700",
            ),

            width="100%",
            align="center",
            wrap="wrap",
        ),

        # BARRA PRINCIPAL

        rx.box(

            rx.cond(

                tiene_umbrales,

                rx.box(
                    position="absolute",
                    left=inicio_optimo,
                    width=ancho_optimo,
                    height="100%",
                    background=c.VERDE,
                    opacity="0.35",
                ),

                rx.fragment(),
            ),

            rx.cond(

                tiene_datos,

                rx.box(
                    position="absolute",
                    left=posicion,
                    top="-4px",
                    width="6px",
                    height="24px",
                    background=c.TEXTO_PRINCIPAL,
                    border_radius="4px",
                    transform="translateX(-50%)",
                ),

                rx.fragment(),
            ),

            position="relative",
            background=c.HUECO_DEPOSITO,
            width="100%",
            height="16px",
            border_radius="8px",
            margin_top="20px",
        ),

        # ESCALA

        rx.box(

            rx.text(
                "0",
                position="absolute",
                left="0%",
                color=c.TEXTO_SECUNDARIO,
                font_size="12px",
            ),

            rx.cond(

                tiene_umbrales,

                rx.fragment(

                    rx.text(
                        limite_bajo,
                        position="absolute",
                        left=inicio_optimo,
                        transform="translateX(-50%)",
                        color=c.TEXTO_SECUNDARIO,
                        font_size="12px",
                    ),

                    rx.text(
                        limite_alto,
                        position="absolute",
                        left=fin_optimo,
                        transform="translateX(-50%)",
                        color=c.TEXTO_SECUNDARIO,
                        font_size="12px",
                    ),
                ),

                rx.fragment(),
            ),

            rx.text(
                "100",
                position="absolute",
                right="0",
                color=c.TEXTO_SECUNDARIO,
                font_size="12px",
            ),

            position="relative",
            width="100%",
            height="20px",
        ),

        rx.cond(

            tiene_umbrales,

            rx.hstack(
                rx.text("ÓPTIMA"),
                rx.text(limite_bajo),
                rx.text("-"),
                rx.text(limite_alto),
                rx.text("%"),
                justify="center",
                width="100%",
                color=c.TEXTO_SECUNDARIO,
                font_size="13px",
            ),

            rx.text(
                "UMBRALES PENDIENTES DE CONFIGURAR",
                color=c.TEXTO_SECUNDARIO,
                font_size="12px",
                text_align="center",
                width="100%",
            ),
        ),

        rx.text(
            "Última medición: ",
            ultima_medicion,
            color=c.TEXTO_SECUNDARIO,
            font_size="12px",
        ),

        background=c.PANEL,
        border=c.BORDE_PANEL,
        border_radius=c.RADIO_PANEL,
        padding="20px",
        width="100%",
        min_height="280px",
        align="stretch",
        spacing="3",
        font_family=c.FUENTE,
    )
