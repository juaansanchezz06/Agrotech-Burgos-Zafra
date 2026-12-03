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
from ..database import engine
from sqlalchemy.orm import Session

from sqlalchemy import text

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

    with engine.connect() as conexion:

        try:

            bloqueo = conexion.execute(
                text("""
                    SELECT pg_try_advisory_lock(
                        hashtextextended(
                            'plc_test:' || :run_id,
                            0
                        )
                    )
                """),
                {"run_id": run_id},
            ).scalar_one()

            conexion.commit()

            if not bloqueo:

                logger.warning(
                    "Ya existe otro Worker "
                    "para esta ejecucion"
                )

                return

            logger.info(
                "Bloqueo exclusivo adquirido"
            )

            # ======================================
            # COMPROBAR EJECUCIONES ANTERIORES
            # ======================================

            with Session(bind=conexion) as db:

                anterior = db.execute(
                    text("""
                        SELECT status
                        FROM plc_test.runs
                        WHERE run_id =
                            CAST(:run_id AS uuid)
                    """),
                    {"run_id": run_id},
                ).scalar_one_or_none()

                if anterior is not None:

                    if anterior == "running":

                        # No reanudar ordenes antiguas.

                        db.execute(
                            text("""
                                UPDATE plc_test.commands
                                SET
                                    status = 'failed',
                                    completed_at =
                                        clock_timestamp(),
                                    confirmed_state = NULL,
                                    error_message =
                                        'Ejecucion interrumpida'
                                WHERE run_id =
                                    CAST(:run_id AS uuid)
                                  AND status IN (
                                      'pending',
                                      'processing'
                                  )
                            """),
                            {"run_id": run_id},
                        )

                        db.execute(
                            text("""
                                UPDATE plc_test.runs
                                SET
                                    status = 'interrupted',
                                    completed_at =
                                        clock_timestamp(),
                                    last_heartbeat =
                                        clock_timestamp()
                                WHERE run_id =
                                    CAST(:run_id AS uuid)
                            """),
                            {"run_id": run_id},
                        )

                        db.commit()

                        logger.warning(
                            "Ejecucion anterior interrumpida. "
                            "Ordenes antiguas descartadas"
                        )

                    else:

                        logger.info(
                            "Ejecucion ya finalizada"
                        )

                    return

                # Registrar nueva ejecucion.

                db.execute(
                    text("""
                        INSERT INTO plc_test.runs (
                            run_id,
                            status,
                            memory
                        )
                        VALUES (
                            CAST(:run_id AS uuid),
                            'running',
                            :memory
                        )
                    """),
                    {
                        "run_id": run_id,
                        "memory": bytes(
                            simulador.memoria
                        ),
                    },
                )

                db.commit()

            # ======================================
            # PROCESAMIENTO
            # ======================================

            while (
                time.monotonic() - inicio
                < TIEMPO_MAXIMO
            ):

                if conexion.invalidated:

                    raise RuntimeError(
                        "Conexion exclusiva perdida"
                    )

                with Session(bind=conexion) as db:

                    memoria_anterior = bytes(
                        simulador.memoria
                    )

                    try:

                        orden = recoger_orden(
                            db,
                            run_id,
                        )

                        if orden is not None:

                            resultado = procesar_orden(
                                db,
                                orden,
                                simulador,
                            )

                            if resultado != "confirmed":

                                simulador.memoria[:] = (
                                    memoria_anterior
                                )

                        # Actualizar memoria y heartbeat
                        # en la misma transaccion.

                        db.execute(
                            text("""
                                UPDATE plc_test.runs
                                SET
                                    memory = :memory,
                                    last_heartbeat =
                                        clock_timestamp()
                                WHERE run_id =
                                    CAST(:run_id AS uuid)
                            """),
                            {
                                "run_id": run_id,
                                "memory": bytes(
                                    simulador.memoria
                                ),
                            },
                        )

                        pendientes = db.execute(
                            text("""
                                SELECT COUNT(*)
                                FROM plc_test.commands
                                WHERE run_id =
                                    CAST(:run_id AS uuid)
                                  AND status IN (
                                      'pending',
                                      'processing'
                                  )
                            """),
                            {"run_id": run_id},
                        ).scalar_one()

                        if pendientes == 0:

                            db.execute(
                                text("""
                                    UPDATE plc_test.runs
                                    SET
                                        status = 'completed',
                                        completed_at =
                                            clock_timestamp()
                                    WHERE run_id =
                                        CAST(:run_id AS uuid)
                                """),
                                {"run_id": run_id},
                            )

                        db.commit()

                    except Exception:

                        db.rollback()

                        simulador.memoria[:] = (
                            memoria_anterior
                        )

                        raise

                    if orden is not None:

                        logger.info(
                            "Orden %s: %s",
                            orden["id"],
                            resultado,
                        )

                    if pendientes == 0:

                        logger.info(
                            "Todas las ordenes procesadas"
                        )

                        return

                time.sleep(INTERVALO)

            raise RuntimeError(
                "Tiempo maximo de prueba superado"
            )

        finally:

            # Cerrar la conexion fisica de PostgreSQL.
            # No devolver al pool una sesion bloqueada.

            conexion.invalidate()

            logger.info(
                "Worker de pruebas detenido"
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
