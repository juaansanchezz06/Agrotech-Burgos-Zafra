
import reflex as rx

from .. import colores as c


# ==================================================
# RANGO ORIENTATIVO DE HUMEDAD
# ==================================================

HUMEDAD_OPTIMA_MIN = 40
HUMEDAD_OPTIMA_MAX = 70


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
    ancho_optimo="30%",
    fin_optimo="70%",
    limite_bajo="40",
    limite_alto="70",
    ultima_medicion="",
):

    # Si existen umbrales, utilizar los configurados.
    # En caso contrario, mostrar el rango orientativo.

    inicio_rango = rx.cond(
        tiene_umbrales,
        inicio_optimo,
        f"{HUMEDAD_OPTIMA_MIN}%",
    )

    ancho_rango = rx.cond(
        tiene_umbrales,
        ancho_optimo,
        f"{HUMEDAD_OPTIMA_MAX - HUMEDAD_OPTIMA_MIN}%",
    )

    fin_rango = rx.cond(
        tiene_umbrales,
        fin_optimo,
        f"{HUMEDAD_OPTIMA_MAX}%",
    )

    minimo_rango = rx.cond(
        tiene_umbrales,
        limite_bajo,
        str(HUMEDAD_OPTIMA_MIN),
    )

    maximo_rango = rx.cond(
        tiene_umbrales,
        limite_alto,
        str(HUMEDAD_OPTIMA_MAX),
    )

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

        # ==========================================
        # BARRA PRINCIPAL
        # ==========================================

        rx.box(

            # Franja verde del rango optimo.

            rx.box(
                position="absolute",
                left=inicio_rango,
                width=ancho_rango,
                height="100%",
                background=c.VERDE,
                opacity="0.35",
                transition="left 0.3s ease, width 0.3s ease",
            ),

            # Indicador blanco de la medicion real.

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
                    transition="left 0.4s ease",
                    z_index="2",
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

        # ==========================================
        # ESCALA DE HUMEDAD
        # ==========================================

        rx.box(

            rx.text(
                "0",
                position="absolute",
                left="0%",
                color=c.TEXTO_SECUNDARIO,
                font_size="12px",
            ),

            rx.text(
                minimo_rango,
                position="absolute",
                left=inicio_rango,
                transform="translateX(-50%)",
                color=c.TEXTO_SECUNDARIO,
                font_size="12px",
            ),

            rx.text(
                maximo_rango,
                position="absolute",
                left=fin_rango,
                transform="translateX(-50%)",
                color=c.TEXTO_SECUNDARIO,
                font_size="12px",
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

        # ==========================================
        # LEYENDA DEL RANGO
        # ==========================================

        rx.flex(

            rx.text(
                rx.cond(
                    tiene_umbrales,
                    "RANGO CONFIGURADO:",
                    "ÓPTIMA ORIENTATIVA:",
                ),
            ),

            rx.text(minimo_rango),

            rx.text("–"),

            rx.text(maximo_rango),

            rx.text("%"),

            justify="center",
            align="center",
            wrap="wrap",
            gap="4px",
            width="100%",
            color=c.VERDE,
            font_size="13px",
            font_weight="600",
        ),

        # ==========================================
        # INFORMACION DE UMBRALES
        # ==========================================

        rx.cond(

            tiene_umbrales,

            rx.fragment(),

            rx.text(
                "Rango orientativo independiente de las alarmas.",
                color=c.TEXTO_SECUNDARIO,
                font_size="12px",
                text_align="center",
                width="100%",
            ),
        ),

        # ==========================================
        # ULTIMA MEDICION
        # ==========================================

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
        min_width="0",
        min_height="280px",
        box_sizing="border-box",
        align="stretch",
        spacing="3",
        font_family=c.FUENTE,
    )
