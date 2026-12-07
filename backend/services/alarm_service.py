import math
import logging

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..models import Sensor


logger = logging.getLogger("agrotech.alarms")


# ==================================================
# COMPROBAR VALORES NUMERICOS
# ==================================================

def valor_valido(valor):

    return (
        isinstance(valor, (int, float))
        and math.isfinite(valor)
    )


# ==================================================
# RECUPERAR LAS ULTIMAS MEDICIONES VALIDAS
# ==================================================

def obtener_ultimas_mediciones(db: Session):

    consulta = text("""
        SELECT DISTINCT ON (sensor_id)
            sensor_id,
            value,
            timestamp
        FROM public.sensor_data
        WHERE value IS NOT NULL
          AND timestamp IS NOT NULL
          AND value > '-Infinity'::DOUBLE PRECISION
          AND value < 'Infinity'::DOUBLE PRECISION
        ORDER BY
            sensor_id,
            SUBSTR(
                REPLACE(timestamp, 'T', ' '),
                1,
                19
            ) DESC,
            id DESC
    """)

    registros = (
        db.execute(consulta)
        .mappings()
        .all()
    )

    return {
        registro["sensor_id"]: dict(registro)
        for registro in registros
    }


# ==================================================
# RECUPERAR ALARMAS ABIERTAS
# ==================================================

def obtener_alarmas_abiertas(db: Session):

    consulta = text("""
        SELECT *
        FROM public.sensor_alarms
        WHERE status IN ('active', 'acknowledged')
        ORDER BY id
        FOR UPDATE
    """)

    registros = (
        db.execute(consulta)
        .mappings()
        .all()
    )

    return {
        (registro["sensor_id"], registro["level"]):
            dict(registro)
        for registro in registros
    }


# ==================================================
# CREAR UNA NUEVA ALARMA
# ==================================================

def crear_alarma(
    db: Session,
    sensor,
    nivel: str,
    valor: float,
    umbral: float,
    fecha: str,
):

    consulta = text("""
        INSERT INTO public.sensor_alarms (
            sensor_id,
            level,
            status,
            initial_value,
            last_value,
            threshold,
            last_threshold,
            unit,
            measurement_timestamp,
            last_measurement_timestamp,
            opened_at,
            updated_at
        )
        VALUES (
            :sensor_id,
            :level,
            'active',
            :value,
            :value,
            :threshold,
            :threshold,
            :unit,
            :measurement_timestamp,
            :measurement_timestamp,
            clock_timestamp(),
            clock_timestamp()
        )
        ON CONFLICT (sensor_id, level)
        WHERE status IN ('active', 'acknowledged')
        DO NOTHING
    """)

    db.execute(
        consulta,
        {
            "sensor_id": sensor.id,
            "level": nivel,
            "value": valor,
            "threshold": umbral,
            "unit": sensor.unit or "",
            "measurement_timestamp": fecha,
        },
    )


# ==================================================
# ACTUALIZAR ALARMA EXISTENTE
# ==================================================

def actualizar_alarma(
    db: Session,
    alarma_id: int,
    valor: float,
    umbral: float,
    fecha: str,
):

    consulta = text("""
        UPDATE public.sensor_alarms
        SET
            last_value = :value,
            last_threshold = :threshold,
            last_measurement_timestamp = :fecha,
            updated_at = clock_timestamp()
        WHERE id = :id
          AND status IN ('active', 'acknowledged')
          AND (
              last_value IS DISTINCT FROM :value
              OR last_threshold IS DISTINCT FROM :threshold
              OR last_measurement_timestamp
                  IS DISTINCT FROM :fecha
          )
    """)

    db.execute(
        consulta,
        {
            "id": alarma_id,
            "value": valor,
            "threshold": umbral,
            "fecha": fecha,
        },
    )


# ==================================================
# RESOLVER ALARMA
# ==================================================

def resolver_alarma(
    db: Session,
    alarma_id: int,
    motivo: str,
    valor: float,
    umbral: float,
    fecha: str,
):

    consulta = text("""
        UPDATE public.sensor_alarms
        SET
            status = 'resolved',
            resolved_at = clock_timestamp(),
            resolution_reason = :reason,
            last_value = :value,
            last_threshold = :threshold,
            last_measurement_timestamp = :fecha,
            updated_at = clock_timestamp()
        WHERE id = :id
          AND status IN ('active', 'acknowledged')
    """)

    db.execute(
        consulta,
        {
            "id": alarma_id,
            "reason": motivo,
            "value": valor,
            "threshold": umbral,
            "fecha": fecha,
        },
    )


# ==================================================
# EVALUAR LOS SENSORES
# ==================================================

def sincronizar_alarmas(db: Session):

    try:

        # Bloquear la configuracion de los sensores
        # durante la evaluacion de los umbrales.

        sensores = (
            db.query(Sensor)
            .order_by(Sensor.id)
            .with_for_update(of=Sensor)
            .all()
        )

        mediciones = obtener_ultimas_mediciones(db)

        abiertas = obtener_alarmas_abiertas(db)

        for sensor in sensores:

            medicion = mediciones.get(sensor.id)

            limites = (
                ("low", sensor.threshold_low),
                ("high", sensor.threshold_high),
            )

            for nivel, umbral in limites:

                alarma = abiertas.get(
                    (sensor.id, nivel)
                )

                # ==================================
                # UMBRAL DESACTIVADO
                # ==================================

                if umbral is None:

                    if alarma is not None:

                        resolver_alarma(
                            db=db,
                            alarma_id=alarma["id"],
                            motivo="THRESHOLD_DISABLED",
                            valor=alarma["last_value"],
                            umbral=alarma["last_threshold"],
                            fecha=alarma[
                                "last_measurement_timestamp"
                            ],
                        )

                    continue

                # Un umbral invalido no debe resolver
                # ni generar alarmas.

                if not valor_valido(umbral):
                    continue

                # La ausencia de datos no implica
                # que una incidencia se haya resuelto.

                if medicion is None:
                    continue

                valor = medicion["value"]

                fecha = str(
                    medicion["timestamp"]
                )

                if not valor_valido(valor):
                    continue

                # ==================================
                # COMPROBAR EL UMBRAL
                # ==================================

                fuera_de_limites = (
                    valor < umbral
                    if nivel == "low"
                    else valor > umbral
                )

                # ==================================
                # ALARMA ACTIVA
                # ==================================

                if fuera_de_limites:

                    if alarma is None:

                        crear_alarma(
                            db=db,
                            sensor=sensor,
                            nivel=nivel,
                            valor=valor,
                            umbral=umbral,
                            fecha=fecha,
                        )

                    else:

                        actualizar_alarma(
                            db=db,
                            alarma_id=alarma["id"],
                            valor=valor,
                            umbral=umbral,
                            fecha=fecha,
                        )

                # ==================================
                # RESOLUCION
                # ==================================

                elif alarma is not None:

                    motivo = (
                        "THRESHOLD_CHANGED"
                        if umbral != alarma["last_threshold"]
                        else "VALUE_NORMALIZED"
                    )

                    resolver_alarma(
                        db=db,
                        alarma_id=alarma["id"],
                        motivo=motivo,
                        valor=valor,
                        umbral=umbral,
                        fecha=fecha,
                    )

        db.commit()

    except Exception:

        db.rollback()

        logger.exception(
            "Error al sincronizar las alarmas"
        )

        raise
