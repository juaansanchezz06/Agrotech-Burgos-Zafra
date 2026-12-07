
"""
Conexion de lectura con el PLC Siemens S7-1500.
Proyecto AGROTECH - POKER 5.
"""

import threading

from .plc_config import (
    PLC_ENABLED,
    PLC_IP,
    PLC_RACK,
    PLC_SLOT,
    PLC_DB_NUMBER,
    DB12_READ_SIZE,
)

from .plc_service import interpretar_db12


class PLCConnection:

    def __init__(self):

        self._client = None
        self._lock = threading.RLock()

    def conectar(self):

        with self._lock:

            if not PLC_ENABLED:
                raise RuntimeError(
                    "La conexion real al PLC esta deshabilitada"
                )

            if self.conectado():
                return

            from snap7.client import Client

            self._client = Client()

            try:
                self._client.connect(
                    PLC_IP,
                    PLC_RACK,
                    PLC_SLOT,
                )

                if not self._client.get_connected():
                    raise ConnectionError(
                        "No se pudo conectar al PLC"
                    )

            except Exception:
                self.desconectar()
                raise

    def conectado(self):

        with self._lock:

            if self._client is None:
                return False

            try:
                return bool(
                    self._client.get_connected()
                )
            except Exception:
                return False

    def desconectar(self):

        with self._lock:

            if self._client is not None:

                try:
                    self._client.disconnect()
                finally:
                    self._client = None

    def leer_db12(self):

        with self._lock:

            try:
                self.conectar()

                data = self._client.db_read(
                    PLC_DB_NUMBER,
                    0,
                    DB12_READ_SIZE,
                )

                if len(data) != DB12_READ_SIZE:
                    raise ValueError(
                        "Lectura incompleta del DB12"
                    )

                return bytes(data)

            except Exception:
                self.desconectar()
                raise

    def obtener_estado(self):

        return interpretar_db12(
            self.leer_db12()
        )
