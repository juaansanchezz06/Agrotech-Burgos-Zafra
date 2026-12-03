
"""
Servicio de interpretacion de datos del PLC.
Proyecto AGROTECH - POKER 5.
"""

import math
import struct

from .plc_config import (
    OFFSETS_VALVULAS,
    BITS_VALVULA,
    OFFSET_MOTOR,
    BITS_MOTOR,
    SENSORES_DB12,
    OFFSETS_DEPOSITO,
    OFFSET_ESTADO,
    BITS_ESTADO,
    OFFSET_EMERGENCIA,
    BITS_EMERGENCIA,
    PERMISO_HORARIO_RIEGO,
    DB12_READ_SIZE,
)


# ==================================================
# LECTURA DE TIPOS DE DATOS SIEMENS
# ==================================================

def leer_bool(data, byte_offset, bit_offset):
    if not 0 <= bit_offset <= 7:
        raise ValueError("Bit fuera de rango")

    return bool(data[byte_offset] & (1 << bit_offset))


def leer_int(data, byte_offset):
    return struct.unpack_from(
        ">h", data, byte_offset
    )[0]


def leer_real(data, byte_offset):
    valor = struct.unpack_from(
        ">f", data, byte_offset
    )[0]

    if not math.isfinite(valor):
        return None

    return round(valor, 4)


# ==================================================
# INTERPRETACION DE SENSORES
# ==================================================

def interpretar_sensor(data, configuracion):

    lector = (
        leer_int
        if configuracion["tipo"] == "int"
        else leer_real
    )

    byte_alarma, bit_alarma = configuracion["alarma"]

    return {
        "valor": lector(
            data, configuracion["actual"]
        ),
        "minimo": lector(
            data, configuracion["minimo"]
        ),
        "maximo": lector(
            data, configuracion["maximo"]
        ),
        "alarma": leer_bool(
            data, byte_alarma, bit_alarma
        ),
    }


# ==================================================
# INTERPRETACION DE ESTADOS BOOLEANOS
# ==================================================

def interpretar_bits(data, byte_offset, mapa_bits):

    return {
        nombre: leer_bool(
            data, byte_offset, bit_offset
        )
        for nombre, bit_offset in mapa_bits.items()
    }


def interpretar_posicion(activo, inactivo):

    if activo and not inactivo:
        return "ACTIVO"

    if inactivo and not activo:
        return "INACTIVO"

    if activo and inactivo:
        return "INCOHERENTE"

    return "SIN_CONFIRMACION"


# ==================================================
# LECTURA COMPLETA DEL DB12
# ==================================================

def interpretar_db12(data):

    if len(data) < DB12_READ_SIZE:
        raise ValueError(
            "Bloque DB12 incompleto"
        )

    sensores = {
        sensor_id: interpretar_sensor(data, config)
        for sensor_id, config in SENSORES_DB12.items()
    }

    valvulas = {}

    for finca_id, offset in OFFSETS_VALVULAS.items():

        estado = interpretar_bits(
            data, offset, BITS_VALVULA
        )

        estado["confirmacion"] = interpretar_posicion(
            estado["abierta"],
            estado["cerrada"],
        )

        valvulas[finca_id] = estado

    motor = interpretar_bits(
        data, OFFSET_MOTOR, BITS_MOTOR
    )

    motor["confirmacion"] = interpretar_posicion(
        motor["encendido"],
        motor["apagado"],
    )

    deposito = interpretar_sensor(
        data, OFFSETS_DEPOSITO
    )

    estado_instalacion = interpretar_bits(
        data, OFFSET_ESTADO, BITS_ESTADO
    )

    emergencias = interpretar_bits(
        data, OFFSET_EMERGENCIA, BITS_EMERGENCIA
    )

    permiso_byte, permiso_bit = PERMISO_HORARIO_RIEGO

    return {
        "sensores": sensores,
        "valvulas": valvulas,
        "motor": motor,
        "deposito": deposito,
        "estado": estado_instalacion,
        "emergencias": emergencias,
        "emergencia_activa": any(
            emergencias.values()
        ),
        "permiso_horario_riego": leer_bool(
            data, permiso_byte, permiso_bit
        ),
    }
