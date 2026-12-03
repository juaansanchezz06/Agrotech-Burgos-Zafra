"""
Procesamiento de ordenes PLC exclusivamente simuladas.
Proyecto AGROTECH - POKER 5.

No permite ejecutar ordenes reales.
"""

from sqlalchemy import text


# ==================================================
# RECOGER ORDEN PENDIENTE
# ==================================================

def recoger_orden_simulada(db, orden_id):

    consulta = text("""
        UPDATE public.plc_commands
        SET
            status = 'processing',
            processing_at = clock_timestamp()
        WHERE id = :id
          AND mode = 'simulation'
          AND status = 'pending'
          AND expires_at > clock_timestamp()
        RETURNING *
    """)

    registro = db.execute(
        consulta,
        {"id": orden_id},
    ).mappings().one_or_none()

    if registro is None:
        return None

    return dict(registro)


# ==================================================
# RECONSTRUIR PAYLOAD
# ==================================================

def reconstruir_payload(orden):

    if orden["device"] == "motor":

        return {
            "valvula_general":
                orden["desired_state"],
        }

    if orden["device"] == "valvula":

        return {
            "parcel_id":
                orden["parcel_id"],

            "valvula_abierta":
                orden["desired_state"],
        }

    raise ValueError(
        "Dispositivo no reconocido"
    )


# ==================================================
# COMPROBAR CONFIRMACION
# ==================================================

def verificar_confirmacion(orden, estado):

    if orden["device"] == "motor":

        dispositivo = estado["motor"]

    elif orden["device"] == "valvula":

        dispositivo = estado["valvulas"][
            orden["parcel_id"]
        ]

    else:

        raise ValueError(
            "Dispositivo no reconocido"
        )

    if dispositivo["alarma"]:

        raise RuntimeError(
            "El dispositivo presenta una alarma"
        )

    confirmacion = dispositivo["confirmacion"]

    if confirmacion == "ACTIVO":

        estado_confirmado = True

    elif confirmacion == "INACTIVO":

        estado_confirmado = False

    else:

        raise RuntimeError(
            "Estado no confirmado o incoherente"
        )

    if estado_confirmado != orden["desired_state"]:

        raise RuntimeError(
            "El estado no coincide con la orden"
        )

    return estado_confirmado


# ==================================================
# GUARDAR CONFIRMACION
# ==================================================

def confirmar_orden(db, orden_id, estado):

    resultado = db.execute(
        text("""
            UPDATE public.plc_commands
            SET
                status = 'confirmed',
                confirmed_state = :estado,
                completed_at = clock_timestamp(),
                error_message = NULL
            WHERE id = :id
              AND mode = 'simulation'
              AND status = 'processing'
              AND desired_state = :estado
              AND expires_at > clock_timestamp()
        """),
        {
            "id": orden_id,
            "estado": estado,
        },
    )

    if resultado.rowcount != 1:

        raise RuntimeError(
            "No se ha podido confirmar la orden"
        )


# ==================================================
# REGISTRAR ERROR
# ==================================================

def registrar_fallo(db, orden_id, mensaje):

    db.execute(
        text("""
            UPDATE public.plc_commands
            SET
                status = 'failed',
                completed_at = clock_timestamp(),
                confirmed_state = NULL,
                error_message = :mensaje
            WHERE id = :id
              AND mode = 'simulation'
              AND status = 'processing'
        """),
        {
            "id": orden_id,
            "mensaje": mensaje,
        },
    )


# ==================================================
# PROCESAR ORDEN SIMULADA
# ==================================================

def procesar_orden_simulada(
    db,
    orden_id,
    simulador,
):

    from .plc_simulator import PLCSimulator

    if type(simulador) is not PLCSimulator:

        raise TypeError(
            "Solo se admite el simulador local"
        )

    orden = recoger_orden_simulada(
        db,
        orden_id,
    )

    if orden is None:

        return {
            "id": orden_id,
            "status": "not_available",
        }

    try:

        payload = reconstruir_payload(
            orden
        )

        estado = simulador.aplicar_orden_simulada(
            payload
        )

        confirmado = verificar_confirmacion(
            orden,
            estado,
        )

        confirmar_orden(
            db,
            orden_id,
            confirmado,
        )

        return {
            "id": orden_id,
            "status": "confirmed",
            "confirmed_state": confirmado,
        }

    except (ValueError, RuntimeError) as error:

        registrar_fallo(
            db,
            orden_id,
            str(error),
        )

        return {
            "id": orden_id,
            "status": "failed",
            "error": str(error),
        }
