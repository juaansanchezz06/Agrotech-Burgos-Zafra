import json

import logging

from copy import deepcopy

from contextlib import contextmanager

from sqlalchemy import text

from sqlalchemy.orm import Session

from sqlalchemy.exc import SQLAlchemyError

from fastapi import HTTPException

from .plc_simulator import PLCSimulator

from .plc_command_service import (
    registrar_orden_simulada,
)

from .plc_command_processor import (
    procesar_orden_simulada,
)


logger = logging.getLogger("agrotech.scada")


# ==================================================
# CONVERTIR FILA DE POSTGRESQL A ESTADO SCADA
# ==================================================

def convertir_estado(row):

    estado = dict(row)

    valvulas = estado["valvulas_fincas"]

    if isinstance(valvulas, str):
        valvulas = json.loads(valvulas)

    estado["valvulas_fincas"] = {
        int(pid): abierta
        for pid, abierta in valvulas.items()
    }

    for campo in (
        "emergencia_fecha",
        "rearme_fecha",
    ):

        if estado[campo] is not None:

            estado[campo] = (
                estado[campo].isoformat()
            )

    estado["simulado"] = True

    return estado


# ==================================================
# CONSULTAR ESTADO
# ==================================================

def leer_estado(
    db: Session,
    bloquear: bool = False,
):

    consulta = """
        SELECT
            en_marcha,
            modo_automatico,
            valvula_general,
            valvulas_fincas,
            emergencia_activa,
            emergencia_fecha,
            emergencia_usuario_id,
            rearme_fecha,
            rearme_usuario_id
        FROM public.scada_state
        WHERE id = 1
    """

    if bloquear:
        consulta += " FOR UPDATE"

    row = (
        db.execute(text(consulta))
        .mappings()
        .one_or_none()
    )

    if row is None:

        raise HTTPException(
            status_code=503,
            detail="Estado SCADA no disponible",
        )

    return convertir_estado(row)


# ==================================================
# GUARDAR ESTADO
# ==================================================

def guardar_estado(
    db: Session,
    estado: dict,
):

    consulta = text("""
        UPDATE public.scada_state
        SET
            en_marcha = :en_marcha,

            modo_automatico = :modo_automatico,

            valvula_general = :valvula_general,

            valvulas_fincas =
                CAST(:valvulas_fincas AS JSONB),

            emergencia_activa = :emergencia_activa,

            emergencia_fecha =
                CAST(:emergencia_fecha AS TIMESTAMPTZ),

            emergencia_usuario_id =
                :emergencia_usuario_id,

            rearme_fecha =
                CAST(:rearme_fecha AS TIMESTAMPTZ),

            rearme_usuario_id =
                :rearme_usuario_id,

            updated_at = NOW()

        WHERE id = 1
    """)

    db.execute(

        consulta,

        {
            "en_marcha":
                estado["en_marcha"],

            "modo_automatico":
                estado["modo_automatico"],

            "valvula_general":
                estado["valvula_general"],

            "valvulas_fincas":
                json.dumps(estado["valvulas_fincas"]),

            "emergencia_activa":
                estado["emergencia_activa"],

            "emergencia_fecha":
                estado["emergencia_fecha"],

            "emergencia_usuario_id":
                estado["emergencia_usuario_id"],

            "rearme_fecha":
                estado["rearme_fecha"],

            "rearme_usuario_id":
                estado["rearme_usuario_id"],
        },
    )


# ==================================================
# IDENTIFICAR TIPO DE OPERACION
# ==================================================

def identificar_accion(payload: dict):

    if payload.get("emergencia") is True:
        return "EMERGENCIA"

    if payload.get("rearme") is True:
        return "REARME"

    if "parcel_id" in payload:

        if len(payload) != 2:
            return "ACCION_MULTIPLE"

        return (
            "ABRIR_FINCA"
            if payload["valvula_abierta"]
            else "CERRAR_FINCA"
        )

    if len(payload) > 1:
        return "ACCION_MULTIPLE"

    if "en_marcha" in payload:

        return (
            "MARCHA"
            if payload["en_marcha"]
            else "PARO"
        )

    if "modo_automatico" in payload:

        return (
            "AUTOMATICO"
            if payload["modo_automatico"]
            else "MANUAL"
        )

    if "valvula_general" in payload:

        return (
            "ABRIR_GENERAL"
            if payload["valvula_general"]
            else "CERRAR_GENERAL"
        )

    return "CONTROL"


# ==================================================
# REGISTRO DE AUDITORIA
# ==================================================

def registrar_evento(
    db: Session,
    accion: str,
    payload: dict,
    anterior: dict,
    nuevo: dict,
    usuario=None,
):

    consulta = text("""
        INSERT INTO public.scada_events (
            user_id,
            username,
            action,
            payload,
            previous_state,
            new_state
        )
        VALUES (
            :user_id,
            :username,
            :action,
            CAST(:payload AS JSONB),
            CAST(:previous_state AS JSONB),
            CAST(:new_state AS JSONB)
        )
    """)

    db.execute(

        consulta,

        {
            "user_id":
                usuario.id
                if usuario is not None
                else None,

            "username":
                usuario.username
                if usuario is not None
                else "SISTEMA",

            "action": accion,

            "payload":
                json.dumps(payload),

            "previous_state":
                json.dumps(anterior),

            "new_state":
                json.dumps(nuevo),
        },
    )


def procesar_cambios_plc_simulados(
    db,
    usuario,
    anterior,
    nuevo,
):

    simulador = PLCSimulator()

    # Reconstruir el estado anterior en memoria.
    # No se generan ordenes durante esta reconstruccion.

    motor_activo = anterior["valvula_general"]

    simulador.escribir_bool(154, 2, motor_activo)
    simulador.escribir_bool(154, 3, not motor_activo)

    from .plc_config import OFFSETS_VALVULAS

    for finca_id, offset in OFFSETS_VALVULAS.items():

        abierta = anterior["valvulas_fincas"].get(
            finca_id, False
        )

        simulador.escribir_bool(offset, 2, abierta)
        simulador.escribir_bool(offset, 3, not abierta)

    # Detectar cambios reales en el estado simulado.

    ordenes = []

    for finca_id in OFFSETS_VALVULAS:

        antes = anterior["valvulas_fincas"].get(
            finca_id, False
        )

        despues = nuevo["valvulas_fincas"].get(
            finca_id, False
        )

        if antes != despues:

            ordenes.append({
                "parcel_id": finca_id,
                "valvula_abierta": despues,
            })

    if anterior["valvula_general"] != nuevo["valvula_general"]:

        ordenes.append({
            "valvula_general": nuevo["valvula_general"],
        })

    # Procesar exclusivamente contra el simulador.

    for payload in ordenes:

        orden_id = registrar_orden_simulada(
            db,
            payload,
            usuario,
        )

        resultado = procesar_orden_simulada(
            db,
            orden_id,
            simulador,
        )

        if resultado["status"] != "confirmed":

            raise HTTPException(
                status_code=409,
                detail=(
                    "No se ha podido confirmar "
                    "la orden PLC simulada."
                ),
            )

        logger.info(
            "PLC simulado: orden %s confirmada",
            orden_id,
        )


# ==================================================
# TRANSACCION DE CONTROL SCADA
# ==================================================

@contextmanager
def transaccion_scada(
    db: Session,
    usuario,
    payload: dict,
):

    try:

        # Bloquear la fila mientras se procesa la orden.

        estado = leer_estado(
            db,
            bloquear=True,
        )

        anterior = deepcopy(estado)

        # Ejecutar la logica de control existente.

        yield estado

        # Procesar y confirmar cambios PLC simulados.

        procesar_cambios_plc_simulados(
            db,
            usuario,
            anterior,
            estado,
        )

        # Guardar estado y auditoria conjuntamente.
        
        guardar_estado(
            db,
            estado,
        )

        registrar_evento(
            db=db,
            accion=identificar_accion(payload),
            payload=payload,
            anterior=anterior,
            nuevo=estado,
            usuario=usuario,
        )

        db.commit()

    except HTTPException:

        db.rollback()
        raise

    except SQLAlchemyError:

        db.rollback()

        logger.exception(
            "Error de persistencia SCADA"
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "No se ha podido guardar "
                "la operación SCADA"
            ),
        )

    except Exception:

        db.rollback()
        raise


# ==================================================
# INICIALIZACION DEL SCADA AL ARRANCAR
# ==================================================

def inicializar_scada(db: Session):

    try:

        estado = leer_estado(
            db,
            bloquear=True,
        )

        anterior = deepcopy(estado)

        # Nunca arrancar automaticamente.

        estado["en_marcha"] = False

        estado["valvula_general"] = False

        estado["valvulas_fincas"] = {
            pid: False
            for pid in estado["valvulas_fincas"]
        }

        # No eliminar el enclavamiento de emergencia.
        # Tampoco modificar sus fechas ni usuarios.

        guardar_estado(
            db,
            estado,
        )

        registrar_evento(
            db=db,
            accion="ARRANQUE_SERVIDOR",
            payload={},
            anterior=anterior,
            nuevo=estado,
        )

        db.commit()

        logger.info(
            "SCADA inicializado. Emergencia activa: %s",
            estado["emergencia_activa"],
        )

    except Exception:

        db.rollback()

        logger.exception(
            "No se ha podido inicializar el SCADA"
        )

        raise
