
"""
Simulador local de memoria DB12.
No establece conexiones con un PLC real.
"""

import struct

from .plc_config import (
    DB12_READ_SIZE,
    SENSORES_DB12,
    OFFSETS_VALVULAS,
    OFFSET_MOTOR,
    OFFSET_ESTADO,
    OFFSETS_DEPOSITO,
    PERMISO_HORARIO_RIEGO,
)

from .plc_service import interpretar_db12


class PLCSimulator:

    def __init__(self):

        self.memoria = bytearray(DB12_READ_SIZE)

        self.cargar_datos_iniciales()

    def escribir_bool(self, byte_offset, bit_offset, valor):

        if not 0 <= bit_offset <= 7:
            raise ValueError("Bit fuera de rango")

        if valor:
            self.memoria[byte_offset] |= (
                1 << bit_offset
            )
        else:
            self.memoria[byte_offset] &= ~(
                1 << bit_offset
            )

    def escribir_real(self, byte_offset, valor):

        struct.pack_into(
            ">f",
            self.memoria,
            byte_offset,
            float(valor),
        )

    def escribir_int(self, byte_offset, valor):

        struct.pack_into(
            ">h",
            self.memoria,
            byte_offset,
            int(valor),
        )

    def configurar_sensor(
        self, sensor_id, valor, minimo, maximo
    ):

        config = SENSORES_DB12[sensor_id]

        self.escribir_real(config["actual"], valor)
        self.escribir_real(config["minimo"], minimo)
        self.escribir_real(config["maximo"], maximo)

        byte_alarma, bit_alarma = config["alarma"]

        self.escribir_bool(
            byte_alarma,
            bit_alarma,
            valor < minimo or valor > maximo,
        )

    def cargar_datos_iniciales(self):

        # Temperatura de las fincas
        self.configurar_sensor(
            "PT100_P1", 25.5, 10, 35
        )
        self.configurar_sensor(
            "PT100_P2", 28.2, 10, 35
        )
        self.configurar_sensor(
            "PT100_P3", 24.7, 10, 35
        )

        # Humedad de las fincas
        self.configurar_sensor(
            "SENSOR_HUMEDADP1", 55, 40, 70
        )
        self.configurar_sensor(
            "SENSOR_HUMEDADP2", 25, 40, 70
        )
        self.configurar_sensor(
            "SENSOR_HUMEDADP3", 62, 40, 70
        )

        # Sensores exteriores
        self.configurar_sensor(
            "PT100EXTERIOR", 23.8, 0, 40
        )
        self.configurar_sensor(
            "SENSOR_ANEMOMETRO", 12, 0, 50
        )
        self.configurar_sensor(
            "SENSOR_RADIACCION", 450, 0, 1000
        )
        self.configurar_sensor(
            "SENSOR_ULTRASONICO", 65, 20, 100
        )

        # Deposito
        self.escribir_int(
            OFFSETS_DEPOSITO["actual"], 65
        )
        self.escribir_int(
            OFFSETS_DEPOSITO["minimo"], 20
        )
        self.escribir_int(
            OFFSETS_DEPOSITO["maximo"], 100
        )

        # Valvulas inicialmente cerradas
        for offset in OFFSETS_VALVULAS.values():
            self.escribir_bool(offset, 2, False)
            self.escribir_bool(offset, 3, True)

        # Motor inicialmente apagado
        self.escribir_bool(OFFSET_MOTOR, 2, False)
        self.escribir_bool(OFFSET_MOTOR, 3, True)

        # Estado inicial
        self.escribir_bool(OFFSET_ESTADO, 0, True)
        self.escribir_bool(OFFSET_ESTADO, 1, False)
        self.escribir_bool(OFFSET_ESTADO, 4, True)

        # Permiso horario
        byte, bit = PERMISO_HORARIO_RIEGO

        self.escribir_bool(byte, bit, True)

    def leer_db12(self):

        return bytes(self.memoria)

    def obtener_estado(self):

        return interpretar_db12(
            self.leer_db12()
        )

    def aplicar_orden_simulada(self, payload):

        from .plc_commands import traducir_orden

        orden = traducir_orden(payload)

        offset = orden["byte_offset"]

        if orden["dispositivo"] == "motor":

            activo = payload["valvula_general"]

        else:

            activo = payload["valvula_abierta"]

        # Registrar la orden en la memoria ficticia.

        for bit, valor in orden["bits"].items():

            self.escribir_bool(
                offset,
                bit,
                valor,
            )

        # Simular la respuesta del dispositivo.
        # Estos bits nunca se escribiran en el PLC real
        # desde este metodo.

        self.escribir_bool(offset, 2, activo)

        self.escribir_bool(offset, 3, not activo)

        # Finalizar la orden ficticia.

        self.escribir_bool(offset, 0, False)

        self.escribir_bool(offset, 1, False)

        return self.obtener_estado()
