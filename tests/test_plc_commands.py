
from backend.services.plc_commands import traducir_orden


def main():

    pruebas = [
        (
            {"valvula_general": True},
            154, 0, 2,
        ),
        (
            {"valvula_general": False},
            154, 1, 3,
        ),
    ]

    for finca_id, offset in (
        (1, 28),
        (2, 58),
        (3, 88),
    ):

        pruebas.extend([
            (
                {
                    "parcel_id": finca_id,
                    "valvula_abierta": True,
                },
                offset, 0, 2,
            ),
            (
                {
                    "parcel_id": finca_id,
                    "valvula_abierta": False,
                },
                offset, 1, 3,
            ),
        ])

    print("AGROTECH - PRUEBAS DE OFFSETS")
    print("=" * 60)

    for payload, byte, bit, confirmacion in pruebas:

        orden = traducir_orden(payload)

        assert orden["db_number"] == 12
        assert orden["byte_offset"] == byte
        assert orden["bits"][bit] is True
        assert orden["bits"][1 - bit] is False

        assert (
            orden["bit_confirmacion"]
            == confirmacion
        )

        nombre = orden["dispositivo"]

        if "finca_id" in orden:
            nombre += f" finca {orden['finca_id']}"

        print(
            f"OK | {nombre:16} "
            f"{orden['accion']:10} "
            f"DB12.DBX{byte}.{bit} "
            f"| Confirmacion {byte}.{confirmacion}"
        )

    # Rechazar ordenes sin protocolo confirmado.

    invalidas = [
        {},
        {"parcel_id": 4, "valvula_abierta": True},
        {"parcel_id": 1},
        {"valvula_general": "true"},
        {"emergencia": True},
        {"rearme": True},
        {"en_marcha": True},
        {"en_marcha": False},
        {"modo_automatico": False},
        {"modo_automatico": True},
    ]

    for payload in invalidas:

        try:
            traducir_orden(payload)
        except ValueError:
            continue

        raise AssertionError(
            f"Orden no rechazada: {payload}"
        )

    print("=" * 60)
    print("8 ordenes correctas")
    print("10 ordenes invalidas rechazadas")
    print("TODAS LAS PRUEBAS SUPERADAS")
    print("Conexion fisica: NO")
    print("Escrituras PLC: NO")


if __name__ == "__main__":
    main()
