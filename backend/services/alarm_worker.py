
import time
import signal
import logging
import threading

from contextlib import closing

from ..database import get_db

from .alarm_service import sincronizar_alarmas

from .service_status import (
    ALARM_SERVICE,
    registrar_arranque,
    registrar_exito,
    registrar_error,
    registrar_parada,
)


# ==================================================
# CONFIGURACION
# ==================================================

INTERVALO = 5

detener_servicio = threading.Event()


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(
    "agrotech.alarm_worker"
)


# ==================================================
# GESTION DE CIERRE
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

    # Cierre desde el arrancador en Windows.

    if hasattr(signal, "SIGBREAK"):

        signal.signal(
            signal.SIGBREAK,
            solicitar_parada,
        )


# ==================================================
# ACTUALIZAR ESTADO DEL SERVICIO
# ==================================================

def actualizar_estado(funcion):

    with closing(get_db()) as generator:

        db = next(generator)

        funcion(
            db,
            ALARM_SERVICE,
        )


# ==================================================
# SERVICIO DE MONITORIZACION DE ALARMAS
# ==================================================

def main():

    configurar_senales()

    logger.info(
        "AGROTECH - Servicio de alarmas iniciado"
    )

    logger.info(
        "Intervalo de evaluacion: %s segundos",
        INTERVALO,
    )

    arranque_registrado = False

    errores_consecutivos = 0

    try:

        while not detener_servicio.is_set():

            inicio = time.monotonic()

            try:

                # Registrar arranque si todavia
                # no se ha podido comunicar.

                if not arranque_registrado:

                    actualizar_estado(
                        registrar_arranque
                    )

                    arranque_registrado = True

                # Evaluar sensores.

                with closing(get_db()) as generator:

                    db = next(generator)

                    sincronizar_alarmas(db)

                    registrar_exito(
                        db,
                        ALARM_SERVICE,
                    )

                if errores_consecutivos > 0:

                    logger.info(
                        "Servicio de alarmas recuperado"
                    )

                errores_consecutivos = 0

            except Exception:

                errores_consecutivos += 1

                logger.error(
                    "Error evaluando los sensores. "
                    "Errores consecutivos: %s",
                    errores_consecutivos,
                )

                # Utilizar una nueva sesion para
                # registrar el error.

                try:

                    actualizar_estado(
                        registrar_error
                    )

                except Exception:

                    logger.warning(
                        "No se ha podido actualizar "
                        "el estado del servicio"
                    )

            duracion = (
                time.monotonic() - inicio
            )

            # Permitir que el cierre interrumpa
            # inmediatamente el tiempo de espera.

            detener_servicio.wait(
                timeout=max(
                    0.1,
                    INTERVALO - duracion,
                )
            )

    except KeyboardInterrupt:

        detener_servicio.set()

    finally:

        if arranque_registrado:

            try:

                actualizar_estado(
                    registrar_parada
                )

                logger.info(
                    "Parada registrada correctamente"
                )

            except Exception:

                logger.warning(
                    "No se ha podido registrar "
                    "la parada del servicio"
                )

        logger.info(
            "Servicio de alarmas detenido"
        )


if __name__ == "__main__":

    main()
