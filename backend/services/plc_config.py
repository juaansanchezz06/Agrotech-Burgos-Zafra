"""
Configuracion y mapa de memoria del PLC Siemens S7-1500.

Bloque Global_Data (DB12).
Proyecto AGROTECH - POKER 5.
"""

import os

from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(PROJECT_ROOT / ".env")


# ==================================================
# CONFIGURACION DE CONEXION
# ==================================================

PLC_ENABLED = os.getenv(
    "PLC_ENABLED", "true"
).lower() == "true"

PLC_WRITE_ENABLED = os.getenv(
    "PLC_WRITE_ENABLED", "true"
).lower() == "true"

PLC_IP = os.getenv(
    "PLC_IP",
    os.getenv("AGROTECH_PLC_IP", "192.168.1.1"),
)
PLC_RACK = int(os.getenv(
    "PLC_RACK",
    os.getenv("AGROTECH_PLC_RACK", "0"),
))
PLC_SLOT = int(os.getenv(
    "PLC_SLOT",
    os.getenv("AGROTECH_PLC_SLOT", "1"),
))

PLC_PORT = 102
PLC_DB_NUMBER = 12

PLC_READ_INTERVAL = 5.0

AREA_PE = 0x81
AREA_DB = 0x84


# ==================================================
# VALVULAS DE LAS FINCAS
# ==================================================

OFFSETS_VALVULAS = {
    1: 28,
    2: 58,
    3: 88,
}

BITS_VALVULA = {
    "orden_abrir": 0,
    "orden_cerrar": 1,
    "abierta": 2,
    "cerrada": 3,
    "alarma": 4,
}


# ==================================================
# MOTOR
# ==================================================

OFFSET_MOTOR = 154

BITS_MOTOR = {
    "orden_encender": 0,
    "orden_apagar": 1,
    "encendido": 2,
    "apagado": 3,
    "alarma": 4,
}


# ==================================================
# SENSORES - ENTRADAS DEL PLC (%IW)
# ==================================================

SENSORES_ENTRADAS = {
    "SENSOR_RADIACCION": 0,
    "SENSOR_ULTRASONICO": 2,
    "SENSOR_HUMEDADP1": 130,
    "SENSOR_HUMEDADP2": 132,
    "SENSOR_HUMEDADP3": 134,
    "PT100_P1": 136,
    "PT100_P2": 138,
    "PT100_P3": 140,
    "PT100EXTERIOR": 142,
    "SENSOR_ANEMOMETRO": 144,
}


# ==================================================
# SENSORES - VALORES PROCESADOS EN DB12
# ==================================================

SENSORES_DB12 = {
    "PT100_P1": {
        "actual": 0,
        "minimo": 4,
        "maximo": 8,
        "alarma": (12, 0),
        "tipo": "real",
    },
    "SENSOR_HUMEDADP1": {
        "actual": 14,
        "minimo": 18,
        "maximo": 22,
        "alarma": (26, 0),
        "tipo": "real",
    },
    "PT100_P2": {
        "actual": 30,
        "minimo": 34,
        "maximo": 38,
        "alarma": (42, 0),
        "tipo": "real",
    },
    "SENSOR_HUMEDADP2": {
        "actual": 44,
        "minimo": 48,
        "maximo": 52,
        "alarma": (56, 0),
        "tipo": "real",
    },
    "PT100_P3": {
        "actual": 60,
        "minimo": 64,
        "maximo": 68,
        "alarma": (72, 0),
        "tipo": "real",
    },
    "SENSOR_HUMEDADP3": {
        "actual": 44,
        "minimo": 78,
        "maximo": 82,
        "alarma": (86, 0),
        "tipo": "real",
    },
    "SENSOR_ANEMOMETRO": {
        "actual": 98,
        "minimo": 102,
        "maximo": 106,
        "alarma": (110, 0),
        "tipo": "real",
    },
    "SENSOR_RADIACCION": {
        "actual": 112,
        "minimo": 116,
        "maximo": 120,
        "alarma": (124, 0),
        "tipo": "real",
    },
    "SENSOR_ULTRASONICO": {
        "actual": 126,
        "minimo": 130,
        "maximo": 134,
        "alarma": (138, 0),
        "tipo": "real",
    },
    "PT100EXTERIOR": {
        "actual": 140,
        "minimo": 144,
        "maximo": 148,
        "alarma": (152, 0),
        "tipo": "real",
    },
}


# ==================================================
# DEPOSITO
# ==================================================

OFFSETS_DEPOSITO = {
    "minimo": 90,
    "maximo": 92,
    "actual": 94,
    "alarma": (96, 0),
    "tipo": "int",
}


# ==================================================
# ESTADOS DE LA INSTALACION
# ==================================================

OFFSET_ESTADO = 154

BITS_ESTADO = {
    "manual": 1,
    "automatico": 3,
}


# ==================================================
# ESTADOS DE EMERGENCIA
# ==================================================

OFFSET_EMERGENCIA = 158

BITS_EMERGENCIA = {
    "seta_emergencia": 0,
    "calor_extremo": 1,
    "viento_superior": 2,
    "helada": 3,
    "tanque_minimo": 4,
    "tanque_superior": 5,
}


# ==================================================
# PERMISOS
# ==================================================

PERMISO_HORARIO_RIEGO = (160, 0)


# ==================================================
# TAMANO DEL BLOQUE PARA LECTURAS
# ==================================================

DB12_READ_SIZE = 163
