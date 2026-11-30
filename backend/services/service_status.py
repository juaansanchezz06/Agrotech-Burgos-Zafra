
from sqlalchemy import text
from sqlalchemy.orm import Session


# ==================================================
# CONFIGURACION
# ==================================================

ALARM_SERVICE = "alarm_worker"

HEARTBEAT_TIMEOUT = 20


# ==================================================
# REGISTRAR ARRANQUE DEL SERVICIO
# ==================================================

def registrar_arranque(
    db: Session,
    servicio: str,
):

    consulta = text("""
        UPDATE public.service_status
        SET
            status = 'starting',
            started_at = clock_timestamp(),
            last_heartbeat = clock_timestamp(),
            last_success = NULL,
            last_error_at = NULL,
            last_error = NULL,
            consecutive_errors = 0,
            updated_at = clock_timestamp()
        WHERE service_name = :servicio
    """)

    db.execute(
        consulta,
        {"servicio": servicio},
    )

    db.commit()


# ==================================================
# REGISTRAR EVALUACION CORRECTA
# ==================================================

def registrar_exito(
    db: Session,
    servicio: str,
):

    consulta = text("""
        UPDATE public.service_status
        SET
            status = 'running',
            last_heartbeat = clock_timestamp(),
            last_success = clock_timestamp(),
            last_error = NULL,
            successful_cycles = successful_cycles + 1,
            consecutive_errors = 0,
            updated_at = clock_timestamp()
        WHERE service_name = :servicio
    """)

    db.execute(
        consulta,
        {"servicio": servicio},
    )

    db.commit()


# ==================================================
# REGISTRAR ERROR
# ==================================================

def registrar_error(
    db: Session,
    servicio: str,
):

    consulta = text("""
        UPDATE public.service_status
        SET
            status = 'error',
            last_heartbeat = clock_timestamp(),
            last_error_at = clock_timestamp(),
            last_error = 'Error durante la evaluacion',
            failed_cycles = failed_cycles + 1,
            consecutive_errors = consecutive_errors + 1,
            updated_at = clock_timestamp()
        WHERE service_name = :servicio
    """)

    db.execute(
        consulta,
        {"servicio": servicio},
    )

    db.commit()


# ==================================================
# REGISTRAR CIERRE DEL SERVICIO
# ==================================================

def registrar_parada(
    db: Session,
    servicio: str,
):

    consulta = text("""
        UPDATE public.service_status
        SET
            status = 'stopped',
            last_heartbeat = clock_timestamp(),
            updated_at = clock_timestamp()
        WHERE service_name = :servicio
    """)

    db.execute(
        consulta,
        {"servicio": servicio},
    )

    db.commit()


# ==================================================
# CONSULTAR ESTADO REAL DEL SERVICIO
# ==================================================

def obtener_estado_servicio(
    db: Session,
    servicio: str,
):

    consulta = text("""
        SELECT
            service_name,
            status,
            started_at,
            last_heartbeat,
            last_success,
            last_error_at,
            last_error,
            successful_cycles,
            failed_cycles,
            consecutive_errors,
            EXTRACT(
                EPOCH FROM (
                    clock_timestamp() - last_heartbeat
                )
            ) AS segundos_desde_heartbeat,
            EXTRACT(
                EPOCH FROM (
                    clock_timestamp() - last_success
                )
            ) AS segundos_desde_exito
        FROM public.service_status
        WHERE service_name = :servicio
    """)

    registro = (
        db.execute(
            consulta,
            {"servicio": servicio},
        )
        .mappings()
        .one_or_none()
    )

    if registro is None:

        return {
            "service_name": servicio,
            "estado_real": "unknown",
            "operativo": False,
        }

    resultado = dict(registro)

    antiguedad = resultado[
        "segundos_desde_heartbeat"
    ]

    ultimo_exito = resultado[
        "segundos_desde_exito"
    ]

    estado = resultado["status"]

    if estado == "stopped":

        estado_real = "stopped"

    elif (
        antiguedad is None
        or antiguedad > HEARTBEAT_TIMEOUT
    ):

        estado_real = "offline"

    elif estado == "error":

        estado_real = "error"

    elif estado == "starting":

        estado_real = "starting"

    elif (
        estado == "running"
        and ultimo_exito is not None
        and ultimo_exito <= HEARTBEAT_TIMEOUT
    ):

        estado_real = "running"

    else:

        estado_real = "unknown"

    resultado["estado_real"] = estado_real

    resultado["operativo"] = (
        estado_real == "running"
    )

    if antiguedad is not None:

        resultado["segundos_desde_heartbeat"] = round(
            float(antiguedad),
            2,
        )

    if ultimo_exito is not None:

        resultado["segundos_desde_exito"] = round(
            float(ultimo_exito),
            2,
        )

    return resultado
