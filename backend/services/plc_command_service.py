"""
Gestion de ordenes PLC simuladas en PostgreSQL.
Proyecto AGROTECH - POKER 5.

No establece conexiones fisicas con el PLC.
"""

from sqlalchemy import text

from .plc_commands import traducir_orden


CADUCIDAD_SEGUNDOS = 15


# ==================================================
# REGISTRAR ORDEN SIMULADA
# ==================================================

def registrar_orden_simulada(
    db,
    payload: dict,
    usuario,
):

    if usuario.role != "admin":

        raise PermissionError(
            "Operacion exclusiva para administradores"
        )

    orden = traducir_orden(payload)

    dispositivo = orden["dispositivo"]

    finca_id = orden.get("finca_id")

    if dispositivo == "motor":

        estado = payload["valvula_general"]

    else:

        estado = payload["valvula_abierta"]

    consulta = text("""
        INSERT INTO public.plc_commands (
            user_id,
            username,
            mode,
            device,
            parcel_id,
            desired_state,
            status,
            expires_at
        )
        VALUES (
            :user_id,
            :username,
            'simulation',
            :device,
            :parcel_id,
            :desired_state,
            'pending',
            clock_timestamp()
                + :segundos * INTERVAL '1 second'
        )
        RETURNING id
    """)

    orden_id = db.execute(
        consulta,
        {
            "user_id": usuario.id,
            "username": usuario.username,
            "device": dispositivo,
            "parcel_id": finca_id,
            "desired_state": estado,
            "segundos": CADUCIDAD_SEGUNDOS,
        },
    ).scalar_one()

    return orden_id


# ==================================================
# CADUCAR ORDENES SIMULADAS
# ==================================================

def caducar_ordenes_simuladas(db):

    resultado = db.execute(
        text("""
            UPDATE public.plc_commands
            SET
                status = 'expired',
                completed_at = clock_timestamp(),
                error_message = 'Orden caducada'
            WHERE mode = 'simulation'
              AND status = 'pending'
              AND expires_at <= clock_timestamp()
        """)
    )

    return resultado.rowcount


# ==================================================
# CONSULTAR ORDEN
# ==================================================

def consultar_orden_simulada(
    db,
    orden_id: int,
):

    consulta = text("""
        SELECT *
        FROM public.plc_commands
        WHERE id = :id
          AND mode = 'simulation'
    """)

    registro = db.execute(
        consulta,
        {"id": orden_id},
    ).mappings().one_or_none()

    if registro is None:
        return None

    return dict(registro)
