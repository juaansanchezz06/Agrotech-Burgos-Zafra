"""
Worker independiente de pruebas PLC.
Proyecto AGROTECH - POKER 5.

Utiliza exclusivamente memoria simulada
y el esquema de pruebas plc_test.
"""

import argparse
import logging
import time

from uuid import UUID

from sqlalchemy import text

from ..database import SessionLocal

from .plc_simulator import PLCSimulator

from .plc_commands import traducir_orden

from .plc_command_processor import (
    verificar_confirmacion,
)


INTERVALO = 0.5
TIEMPO_MAXIMO = 60

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger("agrotech.plc_test")


def recoger_orden(db, run_id):

    # Caducar ordenes pendientes de esta prueba.

    db.execute(
        text("""
            UPDATE plc_test.commands
            SET
                status = 'expired',
                completed_at = clock_timestamp(),
                error_message = 'Orden caducada'
            WHERE run_id = CAST(:run_id AS uuid)
              AND status = 'pending'
              AND expires_at <= clock_timestamp()
        """),
        {"run_id": run_id},
    )

    # Recoger exclusivamente una orden de esta prueba.

    registro = db.execute(
        text("""
            WITH siguiente AS (
                SELECT id
                FROM plc_test.commands
                WHERE run_id = CAST(:run_id AS uuid)
                  AND status = 'pending'
                  AND expires_at > clock_timestamp()
                ORDER BY id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            UPDATE plc_test.commands AS c
            SET
                status = 'processing',
                processing_at = clock_timestamp()
            FROM siguiente
            WHERE c.id = siguiente.id
            RETURNING c.*
        """),
        {"run_id": run_id},
    ).mappings().one_or_none()

    if registro is None:
        return None

    return dict(registro)


def procesar_orden(db, orden, simulador):

    import json

    payload = orden["payload"]

    if isinstance(payload, str):
        payload = json.loads(payload)

    try:

        traduccion = traducir_orden(payload)

        dispositivo = traduccion["dispositivo"]

        if dispositivo == "motor":

            deseado = payload["valvula_general"]

        else:

            deseado = payload["valvula_abierta"]

        estado = simulador.aplicar_orden_simulada(
            payload
        )

        confirmado = verificar_confirmacion(
            {
                "device": dispositivo,
                "parcel_id": traduccion.get("finca_id"),
                "desired_state": deseado,
            },
            estado,
        )

        resultado = db.execute(
            text("""
                UPDATE plc_test.commands
                SET
                    status = 'confirmed',
                    confirmed_state = :confirmado,
                    completed_at = clock_timestamp()
                WHERE id = :id
                  AND status = 'processing'
                  AND expires_at > clock_timestamp()
            """),
            {
                "id": orden["id"],
                "confirmado": confirmado,
            },
        )

        if resultado.rowcount != 1:

            raise RuntimeError(
                "Orden caducada durante el procesamiento"
            )

    except (ValueError, RuntimeError) as error:

        db.execute(
            text("""
                UPDATE plc_test.commands
                SET
                    status = 'failed',
                    completed_at = clock_timestamp(),
                    error_message = :error
                WHERE id = :id
                  AND status = 'processing'
            """),
            {
                "id": orden["id"],
                "error": str(error),
            },
        )

        return "failed"

    return "confirmed"


def ejecutar_worker(run_id):

    simulador = PLCSimulator()

    inicio = time.monotonic()

    logger.info("Worker de pruebas iniciado")
    logger.info("Conexion fisica PLC: NO")

    while time.monotonic() - inicio < TIEMPO_MAXIMO:

        with SessionLocal() as db:

            # Bloqueo exclusivo para este conjunto de pruebas.
            # Se libera al confirmar la transaccion.

            adquirido = db.execute(
                text("""
                    SELECT pg_try_advisory_xact_lock(
                        hashtextextended(:run_id, 0)
                    )
                """),
                {"run_id": run_id},
            ).scalar_one()

            if not adquirido:

                db.rollback()

            else:

                orden = recoger_orden(db, run_id)

                if orden is None:

                    db.commit()

                else:

                    # Conservar la memoria anterior para
                    # poder restaurarla si falla la operacion.

                    memoria_anterior = bytes(
                        simulador.memoria
                    )

                    try:

                        resultado = procesar_orden(
                            db,
                            orden,
                            simulador,
                        )

                        if resultado != "confirmed":

                            simulador.memoria[:] = (
                                memoria_anterior
                            )

                        db.commit()

                    except Exception:

                        db.rollback()

                        simulador.memoria[:] = (
                            memoria_anterior
                        )

                        raise

                    logger.info(
                        "Orden %s: %s",
                        orden["id"],
                        resultado,
                    )

                pendientes = db.execute(
                    text("""
                        SELECT COUNT(*)
                        FROM plc_test.commands
                        WHERE run_id = CAST(:run_id AS uuid)
                          AND status IN (
                              'pending', 'processing'
                          )
                    """),
                    {"run_id": run_id},
                ).scalar_one()

                db.commit()

                if pendientes == 0:

                    logger.info(
                        "Todas las ordenes procesadas"
                    )

                    return

        time.sleep(INTERVALO)

    raise RuntimeError(
        "Tiempo maximo de prueba superado"
    )


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--run-id",
        required=True,
        type=UUID,
    )

    args = parser.parse_args()

    ejecutar_worker(str(args.run_id))
