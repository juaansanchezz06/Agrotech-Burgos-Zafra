"""
Prueba completa de ordenes PLC simuladas.

Todas las operaciones de PostgreSQL se revierten.
No se conecta al PLC real.
"""

from sqlalchemy import text

from backend.database import SessionLocal
from backend.models import User

from backend.services.plc_simulator import (
    PLCSimulator,
)

from backend.services.plc_command_service import (
    registrar_orden_simulada,
    consultar_orden_simulada,
)

from backend.services.plc_command_processor import (
    procesar_orden_simulada,
    verificar_confirmacion,
)


def main():

    simulador = PLCSimulator()

    with SessionLocal() as db:

        try:

            usuario = (
                db.query(User)
                .filter(User.role == "admin")
                .order_by(User.id)
                .first()
            )

            if usuario is None:

                raise RuntimeError(
                    "No existe un administrador"
                )

            print("AGROTECH - PROCESADOR PLC")
            print("=" * 60)

            pruebas = [
                {"valvula_general": True},
            ]

            for finca_id in (1, 2, 3):

                pruebas.extend([
                    {
                        "parcel_id": finca_id,
                        "valvula_abierta": True,
                    },
                    {
                        "parcel_id": finca_id,
                        "valvula_abierta": False,
                    },
                ])

            pruebas.append({
                "valvula_general": False,
            })

            for payload in pruebas:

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

                orden = consultar_orden_simulada(
                    db,
                    orden_id,
                )

                assert resultado["status"] == (
                    "confirmed"
                )

                assert orden["status"] == (
                    "confirmed"
                )

                assert orden["confirmed_state"] == (
                    orden["desired_state"]
                )

                assert orden["processing_at"] is not None

                assert orden["completed_at"] is not None

                print(
                    f"OK | {orden['device']} | "
                    f"Finca: {orden['parcel_id']} | "
                    f"Solicitado: {orden['desired_state']} | "
                    f"Confirmado: {orden['confirmed_state']}"
                )

            # ======================================
            # IMPEDIR REPETICION DE ORDENES
            # ======================================

            repetida = procesar_orden_simulada(
                db,
                orden_id,
                simulador,
            )

            assert repetida["status"] == (
                "not_available"
            )

            print("OK | Orden repetida rechazada")

            # ======================================
            # IMPEDIR ORDENES CADUCADAS
            # ======================================

            caducada_id = registrar_orden_simulada(
                db,
                {"valvula_general": True},
                usuario,
            )

            db.execute(
                text("""
                    UPDATE public.plc_commands
                    SET
                        created_at =
                            clock_timestamp()
                            - INTERVAL '30 seconds',

                        expires_at =
                            clock_timestamp()
                            - INTERVAL '1 second'

                    WHERE id = :id
                """),
                {"id": caducada_id},
            )

            resultado = procesar_orden_simulada(
                db,
                caducada_id,
                simulador,
            )

            assert resultado["status"] == (
                "not_available"
            )

            assert simulador.obtener_estado()[
                "motor"
            ]["encendido"] is False

            print("OK | Orden caducada rechazada")

            # ======================================
            # CONFIRMACION INCOHERENTE
            # ======================================

            simulador.escribir_bool(154, 2, True)
            simulador.escribir_bool(154, 3, True)

            try:

                verificar_confirmacion(
                    {
                        "device": "motor",
                        "desired_state": True,
                    },
                    simulador.obtener_estado(),
                )

            except RuntimeError:

                print(
                    "OK | Confirmacion incoherente "
                    "rechazada"
                )

            else:

                raise AssertionError(
                    "Se ha aceptado un estado incoherente"
                )

            # Restablecer memoria ficticia.

            simulador = PLCSimulator()

            print("=" * 60)
            print("8 ordenes confirmadas")
            print("3 comprobaciones adicionales correctas")
            print("TODAS LAS PRUEBAS SUPERADAS")

        finally:

            db.rollback()

            print("ROLLBACK realizado")
            print("Conexion fisica PLC: NO")
            print("Escrituras permanentes: NO")


if __name__ == "__main__":

    main()
