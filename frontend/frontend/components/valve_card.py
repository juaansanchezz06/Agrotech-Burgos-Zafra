import reflex as rx

from .. import colores as c


# ==================================================
# SIMBOLO DE ELECTROVALVULA
# ==================================================

def valve_symbol(color, tamano="64px"):

    return rx.box(

        # CUERPO IZQUIERDO

        rx.box(
            position="absolute",
            left="5%",
            top="30%",
            width="45%",
            height="60%",
            background=color,
            clip_path="polygon(0 0, 100% 50%, 0 100%)",
        ),

        # CUERPO DERECHO

        rx.box(
            position="absolute",
            right="5%",
            top="30%",
            width="45%",
            height="60%",
            background=color,
            clip_path="polygon(100% 0, 0 50%, 100% 100%)",
        ),

        # EJE VERTICAL

        rx.box(
            position="absolute",
            left="47%",
            top="8%",
            width="6%",
            height="50%",
            background=color,
            border_radius="2px",
        ),

        # MANETA SUPERIOR

        rx.box(
            position="absolute",
            left="32%",
            top="8%",
            width="36%",
            height="7%",
            background=color,
            border_radius="2px",
        ),

        position="relative",
        width=tamano,
        height=tamano,
        flex_shrink="0",
    )


# ==================================================
# TARJETA DE ESTADO DE VALVULA
# ==================================================

def valve_card(
    titulo,
    abierta,
    conectado=True,
):

    color_estado = rx.cond(

        conectado,

        rx.cond(
            abierta,
            c.VERDE,
            c.TEXTO_SECUNDARIO,
        ),

        c.AMBAR,
    )

    fondo = rx.cond(
        conectado & abierta,
        c.VERDE_OSCURO,
        c.PANEL,
    )

    borde = rx.cond(

        conectado,

        rx.cond(
            abierta,
            f"2px solid {c.VERDE}",
            f"2px solid {c.LINEA_PANEL}",
        ),

        f"2px solid {c.AMBAR}",
    )

    estado = rx.cond(

        conectado,

        rx.cond(
            abierta,
            "ABIERTA",
            "CERRADA",
        ),

        "SIN CONEXIÓN",
    )

    return rx.vstack(

        rx.text(
            titulo,
            color=c.TEXTO_SECUNDARIO,
            font_size="14px",
            font_weight="700",
            letter_spacing="1.5px",
        ),

        rx.hstack(

            rx.text(
                estado,
                color=color_estado,
                font_size=["30px", "42px", "52px"],
                font_weight="700",
                line_height="1.1",
            ),

            rx.spacer(),

            valve_symbol(
                color_estado,
                "70px",
            ),

            width="100%",
            align="center",
        ),

        background=fondo,
        border=borde,
        border_radius=c.RADIO_PANEL,
        padding="18px",
        width="100%",
        min_height="135px",
        align="stretch",
        justify="between",
        spacing="3",
        font_family=c.FUENTE,
    )
