# ==================================================
# AGROTECH - PALETA CORPORATIVA SCADA
# ==================================================

# FONDOS Y ESTRUCTURA

FONDO_BASE = "#061A1F"
PANEL = "#0B2830"
TARJETA_INTERIOR = "#103540"
HUECO_DEPOSITO = "#08222A"
LINEA_PANEL = "#1E4853"
BORDE_BOTON = "#2C5A66"
BORDE_DEPOSITO = "#3A6B78"


# TEXTO

TEXTO_PRINCIPAL = "#E8F3F1"
TEXTO_SECUNDARIO = "#9DBBB8"


# ESTADOS OPERATIVOS

VERDE = "#3DDC84"
VERDE_OSCURO = "#0F3A2B"

AZUL_AGUA = "#38BDF8"
AZUL_CLARO = "#7DD3FC"
AZUL_NIVEL = "#1D9BC7"

AMBAR = "#F5B642"

ROJO = "#FF6B5E"
ROJO_SUAVE = "#FF8A80"
ROJO_OSCURO = "#3A1612"


# TEXTO SOBRE BOTONES ACTIVOS

TEXTO_SOBRE_VERDE = "#04210F"
TEXTO_SOBRE_ROJO = "#2A0A07"
TEXTO_SOBRE_AZUL = "#04202E"
TEXTO_SOBRE_AMBAR = "#2B1B00"


# TIPOGRAFIA

FUENTE = "'Barlow Semi Condensed', sans-serif"

PESO_MEDIO = "500"
PESO_SEMIBOLD = "600"
PESO_NEGRITA = "700"


# DIMENSIONES

RADIO_PANEL = "14px"
RADIO_BOTON = "8px"

BORDE_PANEL = f"1px solid {LINEA_PANEL}"

BORDE_BOTON_NORMAL = f"1px solid {BORDE_BOTON}"

BORDE_DEPOSITO_NORMAL = f"2px solid {BORDE_DEPOSITO}"


# ESTILOS COMUNES

ESTILO_PANEL = {
    "background": PANEL,
    "border": BORDE_PANEL,
    "border_radius": RADIO_PANEL,
    "padding": "16px",
}

ESTILO_TARJETA = {
    "background": TARJETA_INTERIOR,
    "border": BORDE_PANEL,
    "border_radius": RADIO_BOTON,
    "padding": "12px",
}

ESTILO_ETIQUETA = {
    "color": TEXTO_SECUNDARIO,
    "font_weight": PESO_SEMIBOLD,
    "letter_spacing": "1px",
    "font_size": "13px",
}

ESTILO_VALOR = {
    "color": TEXTO_PRINCIPAL,
    "font_weight": PESO_NEGRITA,
}

ESTILO_BOTON = {
    "background": TARJETA_INTERIOR,
    "color": TEXTO_PRINCIPAL,
    "border": BORDE_BOTON_NORMAL,
    "border_radius": RADIO_BOTON,
    "font_weight": PESO_NEGRITA,
    "cursor": "pointer",
}
