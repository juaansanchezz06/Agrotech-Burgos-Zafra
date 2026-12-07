"""
Traduccion de ordenes SCADA a offsets del PLC.

Este modulo no establece conexiones ni realiza
escrituras fisicas. Solo prepara las ordenes.
"""

from .plc_config import (
    PLC_DB_NUMBER,
    OFFSETS_VALVULAS,
    BITS_VALVULA,
    OFFSET_MOTOR,
    BITS_MOTOR,
)


def preparar_orden_motor(encender: bool):

    if type(encender) is not bool:
        raise ValueError("Estado del motor no valido")

    return {
        "dispositivo": "motor",
        "db_number": PLC_DB_NUMBER,
        "byte_offset": OFFSET_MOTOR,
        "accion": (
            "ENCENDER" if encender else "APAGAR"
        ),
        "bits": {
            BITS_MOTOR["orden_encender"]: encender,
            BITS_MOTOR["orden_apagar"]: not encender,
        },
        "bit_confirmacion": (
            BITS_MOTOR["encendido"]
            if encender
            else BITS_MOTOR["apagado"]
        ),
    }


def preparar_orden_valvula(
    finca_id: int,
    abrir: bool,
):

    if type(finca_id) is not int:
        raise ValueError("Identificador no valido")

    if finca_id not in OFFSETS_VALVULAS:
        raise ValueError("Finca no valida")

    if type(abrir) is not bool:
        raise ValueError("Estado de valvula no valido")

    return {
        "dispositivo": "valvula",
        "finca_id": finca_id,
        "db_number": PLC_DB_NUMBER,
        "byte_offset": OFFSETS_VALVULAS[finca_id],
        "accion": (
            "ABRIR" if abrir else "CERRAR"
        ),
        "bits": {
            BITS_VALVULA["orden_abrir"]: abrir,
            BITS_VALVULA["orden_cerrar"]: not abrir,
        },
        "bit_confirmacion": (
            BITS_VALVULA["abierta"]
            if abrir
            else BITS_VALVULA["cerrada"]
        ),
    }


def traducir_orden(payload: dict):

    if not isinstance(payload, dict):
        raise ValueError("Orden no valida")

    if set(payload) == {"valvula_general"}:

        return preparar_orden_motor(
            payload["valvula_general"]
        )

    if set(payload) == {
        "parcel_id",
        "valvula_abierta",
    }:

        return preparar_orden_valvula(
            payload["parcel_id"],
            payload["valvula_abierta"],
        )

    raise ValueError(
        "Orden sin protocolo PLC confirmado"
    )
