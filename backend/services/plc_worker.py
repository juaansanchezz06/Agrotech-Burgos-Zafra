"""
Servicio de adquisicion de datos del PLC.
Proyecto AGROTECH - POKER 5.
"""

import argparse
import json
import logging
import math
import os
import signal
import threading
import time

from datetime import datetime, timezone

from .plc_config import (
    PLC_ENABLED,
    PLC_READ_INTERVAL,
    SENSORES_DB12,
)

from .plc_connection import PLCConnection
from .plc_simulator import PLCSimulator


# ==================================================
# CONFIGURACION
# ==================================================

PLC_SERVICE = "plc_worker"

PLC_LOCK_ID = 72605002

PLC_PERSIST_ENABLED = (
    os.getenv(
        "PLC_PERSIST_ENABLED",
        os.getenv("AGROTECH_PLC_PERSIST_ENABLED", "true"),
    ).lower() == "true"
)

detener_servicio = threading.Event()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(
    "agrotech.plc_worker"
)


# ==================================================
# GESTION DEL CIERRE
# ==================================================

def solicitar_parada(signum, frame):

    detener_servicio.set()


def configurar_senales():

    signal.signal(
        signal.SIGINT,
        solicitar_parada,
    )

    signal.signal(
        signal.SIGTERM,
        solicitar_parada,
    )

    if hasattr(signal, "SIGBREAK"):

        signal.signal(
            signal.SIGBREAK,
            solicitar_parada,
        )


# ==================================================
# PREPARAR MEDICIONES
# ==================================================

def preparar_mediciones(estado, fecha, ids_registrados=None):

    registros = []

    ids_registrados = set(ids_registrados or ())

    for sensor_id in SENSORES_DB12:

        sensor = estado["sensores"][sensor_id]

        valor = sensor["valor"]

        if valor is None or not math.isfinite(valor):

            raise ValueError(
                f"Medicion no valida: {sensor_id}"
            )

        registros.append({
            "sensor_id": sensor_id,
            "timestamp": fecha.strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            "value": float(valor),
        })

    estados = {
        "ESTADO_MOTOR_AGUA": estado["motor"]["encendido"],
        "ESTADO_SISTEMA_AUTOMATICO": estado["estado"]["automatico"],
        "ESTADO_SISTEMA_MANUAL": estado["estado"]["manual"],
        "ESTADO_SETA": estado["emergencias"]["seta_emergencia"],
        "ESTADO_VALVULA_P1": estado["valvulas"][1]["abierta"],
        "ESTADO_VALVULA_P2": estado["valvulas"][2]["abierta"],
        "ESTADO_VALVULA_P3": estado["valvulas"][3]["abierta"],
    }

    timestamp = fecha.strftime("%Y-%m-%d %H:%M:%S")

    for sensor_id, valor in estados.items():
        if sensor_id not in ids_registrados:
            continue

        registros.append({
            "sensor_id": sensor_id,
            "timestamp": timestamp,
            "value": 1.0 if bool(valor) else 0.0,
        })

    return registros


# ==================================================
# PRUEBA LOCAL SIN BASE DE DATOS
# ==================================================

def ejecutar_simulacion():

    plc = PLCSimulator()

    estado = plc.obtener_estado()

    fecha = datetime.now(timezone.utc)

    registros = preparar_mediciones(
        estado,
        fecha,
    )

    print("\nAGROTECH - SIMULACION PLC")
    print("=" * 50)

    for registro in registros:

        print(
            f"{registro['sensor_id']:25} "
            f"{registro['value']:10.4f}"
        )

    print("=" * 50)

    print(
        f"Mediciones preparadas: {len(registros)}"
    )

    print(
        "Motor:",
        estado["motor"]["confirmacion"],
    )

    for finca_id, valvula in estado["valvulas"].items():

        print(
            f"Valvula finca {finca_id}:",
            valvula["confirmacion"],
        )

    print("Conexion fisica: NO")
    print("Escritura en PostgreSQL: NO")


# ==================================================
# COMPROBAR SENSORES REGISTRADOS
# ==================================================

def consultar_sensores(db):

    from sqlalchemy import select
    from ..models import Sensor

    consulta = select(
        Sensor.id,
        Sensor.type,
        Sensor.unit,
        Sensor.parcel_id,
    ).order_by(Sensor.id)

    registros = db.execute(
        consulta
    ).mappings().all()

    return [dict(registro) for registro in registros]


def validar_sensores(db):

    registros = consultar_sensores(db)

    existentes = {
        registro["id"]
        for registro in registros
    }

    faltantes = (
        set(SENSORES_DB12) - existentes
    )

    if faltantes:

        raise RuntimeError(
            "Sensores no registrados: "
            + ", ".join(sorted(faltantes))
        )


# ==================================================
# COMPROBACION DE POSTGRESQL
# ==================================================

def comprobar_base_datos():

    from sqlalchemy import text
    from ..database import SessionLocal

    with SessionLocal() as db:

        registros = consultar_sensores(db)

        print("\nSENSORES REGISTRADOS")
        print("=" * 60)

        for registro in registros:

            print(
                f"{registro['id']:25} "
                f"{registro['type']:15} "
                f"{registro['unit']:8} "
                f"Parcela: {registro['parcel_id']}"
            )

        validar_sensores(db)

        print("\nMapa de sensores: CORRECTO")

        servicios = db.execute(
            text("""
                SELECT service_name, status
                FROM public.service_status
                ORDER BY service_name
            """)
        ).mappings().all()

        print("\nSERVICIOS REGISTRADOS")

        for servicio in servicios:

            print(
                servicio["service_name"],
                servicio["status"],
            )

        columnas = db.execute(
            text("""
                SELECT
                    column_name,
                    data_type,
                    is_nullable,
                    column_default
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'service_status'
                ORDER BY ordinal_position
            """)
        ).mappings().all()

        print("\nESTRUCTURA DE SERVICE_STATUS")

        for columna in columnas:

            print(dict(columna))

        tabla_snapshot = db.execute(
            text("""
                SELECT to_regclass(
                    'public.plc_snapshot'
                )
            """)
        ).scalar()

        print(
            "\nTabla de estados PLC:",
            tabla_snapshot or "PENDIENTE",
        )

        print("Conexion PostgreSQL: CORRECTA")
        print("Escrituras realizadas: NINGUNA")


# ==================================================
# ADQUISICION REAL
# ==================================================

def ejecutar_real():

    if not PLC_ENABLED:

        raise RuntimeError(
            "La conexion real al PLC esta deshabilitada"
        )

    if not PLC_PERSIST_ENABLED:

        raise RuntimeError(
            "La persistencia de datos PLC esta deshabilitada"
        )

    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from ..database import engine
    from ..models import SensorData

    from .service_status import (
        registrar_arranque,
        registrar_exito,
        registrar_error,
        registrar_parada,
    )

    configurar_senales()

    plc = PLCConnection()

    try:

        # Conexion dedicada para conservar
        # el bloqueo durante toda la ejecucion.

        with engine.connect() as conexion:

            try:

                bloqueo = conexion.execute(
                    text("""
                        SELECT pg_try_advisory_lock(
                            :clave
                        )
                    """),
                    {"clave": PLC_LOCK_ID},
                ).scalar_one()

                conexion.commit()

                if not bloqueo:

                    logger.warning(
                        "Ya existe otro PLC Worker activo"
                    )

                    return

                logger.info(
                    "Bloqueo exclusivo PLC adquirido"
                )

                # Comprobar infraestructura antes
                # de intentar conectar al PLC.

                with Session(bind=conexion) as db:

                    validar_sensores(db)

                    ids_registrados = {
                        registro["id"]
                        for registro in consultar_sensores(db)
                    }

                    servicio = db.execute(
                        text("""
                            SELECT service_name
                            FROM public.service_status
                            WHERE service_name = :nombre
                        """),
                        {"nombre": PLC_SERVICE},
                    ).scalar_one_or_none()

                    if servicio is None:

                        raise RuntimeError(
                            "PLC Worker no registrado "
                            "en service_status"
                        )

                    tabla_snapshot = db.execute(
                        text("""
                            SELECT to_regclass(
                                'public.plc_snapshot'
                            )
                        """)
                    ).scalar()

                    if tabla_snapshot is None:

                        raise RuntimeError(
                            "Falta la tabla plc_snapshot"
                        )

                    registrar_arranque(
                        db,
                        PLC_SERVICE,
                    )

                logger.info(
                    "PLC Worker iniciado"
                )

                while not detener_servicio.is_set():

                    inicio = time.monotonic()

                    try:

                        estado = plc.obtener_estado()

                        fecha = datetime.now(
                            timezone.utc
                        )

                        registros = preparar_mediciones(
                            estado,
                            fecha,
                            ids_registrados,
                        )

                    except Exception:

                        logger.warning(
                            "Error leyendo datos del PLC"
                        )

                        with Session(
                            bind=conexion
                        ) as db:

                            registrar_error(
                                db,
                                PLC_SERVICE,
                            )

                    else:

                        if detener_servicio.is_set():
                            break

                        with Session(
                            bind=conexion
                        ) as db:

                            db.add_all([
                                SensorData(**registro)
                                for registro in registros
                            ])

                            db.flush()

                            db.execute(
                                text("""
                                    INSERT INTO
                                        public.plc_snapshot
                                    (
                                        id,
                                        captured_at,
                                        payload
                                    )
                                    VALUES (
                                        1,
                                        :fecha,
                                        CAST(:payload AS jsonb)
                                    )
                                    ON CONFLICT (id)
                                    DO UPDATE SET
                                        captured_at =
                                            EXCLUDED.captured_at,
                                        payload =
                                            EXCLUDED.payload
                                """),
                                {
                                    "fecha": fecha,
                                    "payload": json.dumps(
                                        estado,
                                        allow_nan=False,
                                    ),
                                },
                            )

                            # Confirma conjuntamente
                            # mediciones, estados y heartbeat.

                            registrar_exito(
                                db,
                                PLC_SERVICE,
                            )

                        logger.info(
                            "%s mediciones guardadas",
                            len(registros),
                        )

                    duracion = (
                        time.monotonic() - inicio
                    )

                    detener_servicio.wait(
                        max(
                            0.1,
                            PLC_READ_INTERVAL - duracion,
                        )
                    )

                with Session(bind=conexion) as db:

                    registrar_parada(
                        db,
                        PLC_SERVICE,
                    )

            finally:

                # Cerrar la conexion fisica para
                # liberar el bloqueo de PostgreSQL.
                # No devolver una conexion bloqueada
                # al pool de SQLAlchemy.

                conexion.invalidate()

    finally:

        plc.desconectar()

        logger.info("PLC Worker detenido")


# ==================================================
# ARRANQUE PRINCIPAL
# ==================================================

def main():

    parser = argparse.ArgumentParser(
        description="AGROTECH - PLC Worker"
    )

    modo = parser.add_mutually_exclusive_group(
        required=True
    )

    modo.add_argument(
        "--simular",
        action="store_true",
    )

    modo.add_argument(
        "--comprobar-db",
        action="store_true",
    )

    modo.add_argument(
        "--real",
        action="store_true",
    )

    args = parser.parse_args()

    if args.simular:

        ejecutar_simulacion()

    elif args.comprobar_db:

        comprobar_base_datos()

    elif args.real:
        from sqlalchemy.exc import SQLAlchemyError

        while not detener_servicio.is_set():
            try:
                ejecutar_real()
                break
            except SQLAlchemyError:
                if detener_servicio.is_set():
                    break

                logger.exception(
                    "Error temporal de PostgreSQL en PLC Worker; "
                    "se reintentará en 5 segundos"
                )
                detener_servicio.wait(5)


if __name__ == "__main__":

    main()
