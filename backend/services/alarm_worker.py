import time
import logging

from contextlib import closing

from ..database import get_db
from .alarm_service import sincronizar_alarmas


INTERVALO = 5


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger("agrotech.alarm_worker")


# ==================================================
# SERVICIO DE MONITORIZACION DE ALARMAS
# ==================================================

def main():

    logger.info(
        "AGROTECH - Servicio de alarmas iniciado"
    )

    logger.info(
        "Intervalo de evaluacion: %s segundos",
        INTERVALO,
    )

    try:

        while True:

            inicio = time.monotonic()

            try:

                with closing(get_db()) as generator:

                    db = next(generator)

                    sincronizar_alarmas(db)

            except Exception:

                logger.exception(
                    "Error evaluando los sensores. "
                    "Se volvera a intentar."
                )

            duracion = time.monotonic() - inicio

            time.sleep(
                max(0.1, INTERVALO - duracion)
            )

    except KeyboardInterrupt:

        logger.info(
            "Servicio de alarmas detenido"
        )


if __name__ == "__main__":

    main()
