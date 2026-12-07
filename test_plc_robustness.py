"""
Pruebas de robustez del PLC Worker.
Proyecto AGROTECH - POKER 5.

Utiliza exclusivamente el esquema plc_test.
No establece conexiones fisicas con el PLC.
"""

import subprocess
import sys
import json

from uuid import uuid4

from sqlalchemy import text

from backend.database import SessionLocal, engine

from backend.services.plc_simulator import PLCSimulator


def crear_orden(run_id):

    with SessionLocal() as db:

        orden_id = db.execute(
            text("""
                INSERT INTO plc_test.commands (
                    run_id,
                    payload,
                    expires_at
                )
                VALUES (
                    CAST(:run_id AS uuid),
                    CAST(:payload AS jsonb),
                    clock_timestamp()
                        + INTERVAL '120 seconds'
                )
                RETURNING id
            """),
            {
                "run_id": run_id,
                "payload": json.dumps({
                    "valvula_general": True,
                }),
            },
        ).scalar_one()

        db.commit()

        return orden_id


def ejecutar_worker(run_id):

    resultado = subprocess.run(
        [
            sys.executable,
            "-m",
            "backend.services.plc_test_worker",
            "--run-id",
            run_id,
        ],
        capture_output=True,
        text=True,
        timeout=90,
    )

    print(resultado.stdout)
    print(resultado.stderr)

    if resultado.returncode != 0:

        raise RuntimeError(
            "El Worker ha terminado con errores"
        )

    return resultado.stdout + resultado.stderr


def consultar_orden(orden_id):

    with SessionLocal() as db:

        registro = db.execute(
            text("""
                SELECT *
                FROM plc_test.commands
                WHERE id = :id
            """),
            {"id": orden_id},
        ).mappings().one()

        return dict(registro)


def consultar_ejecucion(run_id):

    with SessionLocal() as db:

        registro = db.execute(
            text("""
                SELECT *
                FROM plc_test.runs
                WHERE run_id = CAST(:run_id AS uuid)
            """),
            {"run_id": run_id},
        ).mappings().one()

        return dict(registro)


# ==================================================
# PRUEBA 1: BLOQUEO OCUPADO
# ==================================================

def probar_exclusividad():

    print("\nPRUEBA 1 - EXCLUSIVIDAD")
    print("=" * 60)

    run_id = str(uuid4())

    orden_id = crear_orden(run_id)

    with engine.connect() as conexion:

        try:

            adquirido = conexion.execute(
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

            assert adquirido is True

            resultado = ejecutar_worker(run_id)

            assert "Ya existe otro Worker" in resultado

            orden = consultar_orden(orden_id)

            assert orden["status"] == "pending"

            print("OK | Segundo Worker rechazado")
            print("OK | Orden pendiente sin modificar")

        finally:

            conexion.invalidate()

    # Ejecutar nuevamente con el bloqueo liberado.

    ejecutar_worker(run_id)

    orden = consultar_orden(orden_id)

    assert orden["status"] == "confirmed"

    assert orden["confirmed_state"] is True

    print("OK | Procesamiento tras liberar bloqueo")


# ==================================================
# PRUEBA 2: EJECUCION INTERRUMPIDA
# ==================================================

def probar_interrupcion():

    print("\nPRUEBA 2 - RECUPERACION")
    print("=" * 60)

    run_id = str(uuid4())

    orden_pendiente = crear_orden(run_id)

    orden_interrumpida = crear_orden(run_id)

    simulador = PLCSimulator()

    memoria_inicial = bytes(simulador.memoria)

    with SessionLocal() as db:

        # Reproducir el registro de una ejecucion
        # anterior que no finalizo correctamente.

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
                "memory": memoria_inicial,
            },
        )

        db.execute(
            text("""
                UPDATE plc_test.commands
                SET
                    status = 'processing',
                    processing_at = clock_timestamp()
                WHERE id = :id
            """),
            {"id": orden_interrumpida},
        )

        db.commit()

    ejecutar_worker(run_id)

    pendiente = consultar_orden(orden_pendiente)

    interrumpida = consultar_orden(
        orden_interrumpida
    )

    ejecucion = consultar_ejecucion(run_id)

    assert pendiente["status"] == "failed"

    assert interrumpida["status"] == "failed"

    assert pendiente["confirmed_state"] is None

    assert interrumpida["confirmed_state"] is None

    assert ejecucion["status"] == "interrupted"

    assert bytes(ejecucion["memory"]) == memoria_inicial

    print("OK | Orden pendiente descartada")
    print("OK | Orden interrumpida descartada")
    print("OK | Memoria simulada sin modificar")
    print("OK | Ejecucion marcada como interrupted")


# ==================================================
# PRUEBA 3: EVITAR REPETICIONES
# ==================================================

def probar_repeticion():

    print("\nPRUEBA 3 - REPETICION")
    print("=" * 60)

    run_id = str(uuid4())

    orden_id = crear_orden(run_id)

    ejecutar_worker(run_id)

    anterior = consultar_orden(orden_id)

    ejecucion_anterior = consultar_ejecucion(
        run_id
    )

    assert anterior["status"] == "confirmed"

    resultado = ejecutar_worker(run_id)

    assert "Ejecucion ya finalizada" in resultado

    posterior = consultar_orden(orden_id)

    ejecucion_posterior = consultar_ejecucion(
        run_id
    )

    assert posterior["completed_at"] == (
        anterior["completed_at"]
    )

    assert posterior["processing_at"] == (
        anterior["processing_at"]
    )

    assert bytes(ejecucion_posterior["memory"]) == (
        bytes(ejecucion_anterior["memory"])
    )

    assert ejecucion_posterior["completed_at"] == (
        ejecucion_anterior["completed_at"]
    )

    print("OK | Ejecucion duplicada rechazada")
    print("OK | Orden confirmada sin modificar")
    print("OK | Memoria conservada")


# ==================================================
# EJECUTAR TODAS LAS PRUEBAS
# ==================================================

def main():

    print("AGROTECH - ROBUSTEZ PLC WORKER")

    probar_exclusividad()

    probar_interrupcion()

    probar_repeticion()

    print("\n" + "=" * 60)
    print("Exclusividad: OK")
    print("Recuperacion: OK")
    print("Proteccion contra repeticion: OK")
    print("Conexion fisica PLC: NO")
    print("TODAS LAS PRUEBAS SUPERADAS")


if __name__ == "__main__":

    main()
