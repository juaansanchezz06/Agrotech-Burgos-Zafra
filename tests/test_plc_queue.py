"""
Prueba de la cola de ordenes PLC.

Todas las inserciones se revierten al finalizar.
No se conecta al PLC.
"""

from sqlalchemy import text

from backend.database import SessionLocal
from backend.models import User

from backend.services.plc_command_service import (
    registrar_orden_simulada,
    consultar_orden_simulada,
    caducar_ordenes_simuladas,
)


def main():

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

            pruebas = [
                {"valvula_general": True},
                {"valvula_general": False},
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

            print("AGROTECH - PRUEBAS DE COLA PLC")
            print("=" * 60)

            ids = []

            for payload in pruebas:

                orden_id = registrar_orden_simulada(
                    db,
                    payload,
                    usuario,
                )

                ids.append(orden_id)

                orden = consultar_orden_simulada(
                    db,
                    orden_id,
                )

                assert orden is not None
                assert orden["mode"] == "simulation"
                assert orden["status"] == "pending"
                assert orden["confirmed_state"] is None

                if orden["device"] == "motor":

                    assert orden["desired_state"] == (
                        payload["valvula_general"]
                    )

                else:

                    assert orden["parcel_id"] == (
                        payload["parcel_id"]
                    )

                    assert orden["desired_state"] == (
                        payload["valvula_abierta"]
                    )

                print(
                    f"OK | Orden {orden_id} | "
                    f"{orden['device']} | "
                    f"Estado solicitado: "
                    f"{orden['desired_state']} | "
                    f"{orden['status']}"
                )

            # Provocar la caducidad de una orden.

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
                {"id": ids[0]},
            )

            caducar_ordenes_simuladas(db)

            orden = consultar_orden_simulada(
                db,
                ids[0],
            )

            assert orden["status"] == "expired"

            print("OK | Caducidad de orden")

            print("=" * 60)
            print("8 ordenes registradas correctamente")
            print("Prueba de caducidad correcta")
            print("TODAS LAS PRUEBAS SUPERADAS")

        finally:

            # Nunca confirmar las ordenes de prueba.

            db.rollback()

            print("ROLLBACK realizado")
            print("Ordenes de prueba descartadas")
            print("Conexion fisica PLC: NO")


if __name__ == "__main__":

    main()
