"""
Prueba asincrona de comunicacion entre procesos.
Proyecto AGROTECH - POKER 5.
"""

import json
import subprocess
import sys
import time

from uuid import uuid4

from sqlalchemy import text

from backend.database import SessionLocal


def registrar_pruebas(run_id):

    pruebas = [
        {"valvula_general": True},
    ]

    for finca_id in (1, 2, 3):

        pruebas.append({
            "parcel_id": finca_id,
            "valvula_abierta": True,
        })

    for finca_id in (1, 2, 3):

        pruebas.append({
            "parcel_id": finca_id,
            "valvula_abierta": False,
        })

    pruebas.append({
        "valvula_general": False,
    })

    with SessionLocal() as db:

        for payload in pruebas:

            db.execute(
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
                            + INTERVAL '30 seconds'
                    )
                """),
                {
                    "run_id": run_id,
                    "payload": json.dumps(payload),
                },
            )

        # Introducir una orden intencionadamente caducada.

        db.execute(
            text("""
                INSERT INTO plc_test.commands (
                    run_id,
                    payload,
                    created_at,
                    expires_at
                )
                VALUES (
                    CAST(:run_id AS uuid),
                    CAST(:payload AS jsonb),
                    clock_timestamp()
                        - INTERVAL '30 seconds',
                    clock_timestamp()
                        - INTERVAL '1 second'
                )
            """),
            {
                "run_id": run_id,
                "payload": json.dumps({
                    "valvula_general": True,
                }),
            },
        )

        db.commit()


def consultar_resultados(run_id):

    with SessionLocal() as db:

        registros = db.execute(
            text("""
                SELECT
                    id,
                    payload,
                    status,
                    confirmed_state,
                    error_message
                FROM plc_test.commands
                WHERE run_id = CAST(:run_id AS uuid)
                ORDER BY id
            """),
            {"run_id": run_id},
        ).mappings().all()

        return [dict(r) for r in registros]


def main():

    run_id = str(uuid4())

    print("AGROTECH - PRUEBA ASINCRONA")
    print("=" * 60)
    print("Identificador de prueba:", run_id)

    registrar_pruebas(run_id)

    print("9 ordenes registradas")
    print("Iniciando proceso PLC Worker...")

    proceso = subprocess.Popen([
        sys.executable,
        "-m",
        "backend.services.plc_test_worker",
        "--run-id",
        run_id,
    ])

    try:

        inicio = time.monotonic()

        while proceso.poll() is None:

            registros = consultar_resultados(run_id)

            confirmadas = sum(
                r["status"] == "confirmed"
                for r in registros
            )

            print(
                f"Ordenes confirmadas: {confirmadas}/8"
            )

            if time.monotonic() - inicio > 75:

                raise RuntimeError(
                    "El Worker no ha terminado"
                )

            time.sleep(1)

        if proceso.returncode != 0:

            raise RuntimeError(
                "El Worker ha finalizado con errores"
            )

    finally:

        if proceso.poll() is None:

            proceso.terminate()

            try:
                proceso.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proceso.kill()
                proceso.wait()

    registros = consultar_resultados(run_id)

    print("=" * 60)

    for registro in registros:

        print(
            f"Orden {registro['id']} | "
            f"{registro['status']} | "
            f"Confirmado: "
            f"{registro['confirmed_state']}"
        )

    assert len(registros) == 9

    confirmadas = [
        r for r in registros
        if r["status"] == "confirmed"
    ]

    caducadas = [
        r for r in registros
        if r["status"] == "expired"
    ]

    assert len(confirmadas) == 8
    assert len(caducadas) == 1

    for registro in confirmadas:

        payload = registro["payload"]

        if isinstance(payload, str):
            payload = json.loads(payload)

        deseado = payload.get(
            "valvula_general",
            payload.get("valvula_abierta"),
        )

        assert registro["confirmed_state"] == deseado

    assert caducadas[0]["confirmed_state"] is None

    print("=" * 60)
    print("8 ordenes confirmadas")
    print("1 orden caducada correctamente")
    print("COMUNICACION ENTRE PROCESOS: OK")
    print("Conexion fisica PLC: NO")
    print("TODAS LAS PRUEBAS SUPERADAS")


if __name__ == "__main__":

    main()
