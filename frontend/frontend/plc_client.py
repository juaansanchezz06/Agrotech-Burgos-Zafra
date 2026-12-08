import os
import math
import struct
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv
import snap7
from snap7.util import get_bool, set_bool, set_int

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

PLC_IP = os.getenv(
    "AGROTECH_PLC_IP",
    os.getenv("PLC_IP", "192.168.1.1"),
)
RACK = int(os.getenv(
    "AGROTECH_PLC_RACK",
    os.getenv("PLC_RACK", "0"),
))
SLOT = int(os.getenv(
    "AGROTECH_PLC_SLOT",
    os.getenv("PLC_SLOT", "1"),
))
AREA_DB = 0x84
DB_NUMBER = int(os.getenv("AGROTECH_PLC_DB", "12"))
PLC_LOCK = threading.Lock()
_PLC_CLIENT = None


@contextmanager
def cliente_plc():
    """Reutiliza una conexión S7 y la descarta si una operación falla."""
    global _PLC_CLIENT
    with PLC_LOCK:
        conectado = False
        if _PLC_CLIENT is not None:
            try:
                conectado = bool(_PLC_CLIENT.get_connected())
            except Exception:
                conectado = False

        if not conectado:
            if _PLC_CLIENT is not None:
                try:
                    _PLC_CLIENT.disconnect()
                except Exception:
                    pass
            _PLC_CLIENT = snap7.client.Client()
            try:
                _PLC_CLIENT.connect(PLC_IP, RACK, SLOT)
                if not _PLC_CLIENT.get_connected():
                    raise ConnectionError(
                        f"No se pudo conectar al PLC ({PLC_IP})."
                    )
            except Exception:
                try:
                    _PLC_CLIENT.disconnect()
                finally:
                    _PLC_CLIENT = None
                raise

        try:
            yield _PLC_CLIENT
        except Exception:
            try:
                _PLC_CLIENT.disconnect()
            except Exception:
                pass
            _PLC_CLIENT = None
            raise

# Offsets amarillos en DB12 (byte, bit) para acciones Bool por inversión
OFFSETS_VALVULA_ORDEN_ABRIR = {
    0: (28, 0),  # Valvula P1 Orden_Abrir -> 28.0
    1: (58, 0),  # Valvula P2 Orden_Abrir -> 58.0
    2: (88, 0),  # Valvula P3 Orden_Abrir -> 88.0
}

OFFSET_MOTOR_ORDEN_ENCENDER = (152, 0)      # Motor Orden_Encender -> 152.0
OFFSET_MOTOR_ORDEN_APAGAR = (152, 1)        # Motor Orden_Apagar -> 152.1
OFFSET_PETICION_MANUAL = (154, 0)           # Peticion_Manual -> 154.0
OFFSET_MODO_MANUAL = (154, 1)               # Estado Manual -> 154.1
OFFSET_PETICION_AUTOMATICO = (154, 2)       # Peticion_Automatico -> 154.2
OFFSET_MODO_AUTOMATICO = (154, 3)           # Estado Automatico -> 154.3
OFFSET_EMERGENCIA_PERMISO = (156, 1)        # Emergencia Permiso -> 156.1
OFFSET_EMERGENCIA_ACTIVA = (156, 0)         # Estado de emergencia -> 156.0
OFFSET_TEMPERATURA_EXTERIOR = 138           # REAL de temperatura exterior -> 138.0
OFFSET_ANEMOMETRO_DB12 = 96                 # REAL escalado -> 96.0
OFFSET_RADIACION_DB12 = 110                 # REAL escalado -> 110.0
OFFSET_NIVEL_DEPOSITO = 90                  # REAL del nivel del depósito -> 90.0
OFFSETS_SENSORES_FINCAS = {
    1: {"humedad": 14, "temperatura": 0},
    2: {"humedad": 44, "temperatura": 30},
    3: {"humedad": 74, "temperatura": 60},
}

OFFSETS_ESTADO_VALVULAS = {
    0: (28, 2),  # Finca 1: Abierta -> 28.2
    1: (58, 2),  # Finca 2: Abierta -> 58.2
    2: (88, 2),  # Finca 3: Abierta -> 88.2
}
OFFSET_ESTADO_MOTOR = (152, 2)               # Motor Encendido -> 152.2

TIMEOUT_CONFIRMACION_MODO = 5.0
INTERVALO_LECTURA_MODO = 0.1
TIMEOUT_CONFIRMACION_ACTUADOR = 5.0
INTERVALO_LECTURA_ACTUADOR = 0.1

OFFSET_HMI_GUARDAR = (186, 0)               # HMI_Configuracion.Guardar -> 186.0
OFFSET_HMI_CANCELAR = (186, 1)              # HMI_Configuracion.Cancelar -> 186.1
OFFSET_HMI_VALORES_PREDETERMINADOS = (186, 2)  # Valores_Predeterminados -> 186.2

# Datos_Configuracion en DB12 (REAL desde 188.0, luego Hora y Minuto INT).
OFFSETS_CONFIG_REAL = {
    "nivel_minimo_deposito": 188,
    "viento_maximo": 192,
    "temperatura_minima": 196,
    "humedad_minima_riego": 200,
    "luz_maxima": 204,
}
OFFSETS_CONFIG_INT = {
    "horario_hora": 208,
    "horario_minuto": 210,
}
CONFIG_DB_START = 188
CONFIG_DB_LENGTH = 24


def invertir_bit_db(
    byte_offset: int,
    bit_offset: int,
    db_number: int = DB_NUMBER,
) -> bool:
  """Lee 'byte_offset.bit_offset', invierte su valor Bool y lo escribe preservando el byte."""
  with cliente_plc() as cliente:
      data = cliente.read_area(AREA_DB, db_number, byte_offset, 1)
      actual = get_bool(data, 0, bit_offset)
      nuevo = not bool(actual)
      set_bool(data, 0, bit_offset, nuevo)
      cliente.write_area(AREA_DB, db_number, byte_offset, data)
      return nuevo


def escribir_int_db(
    byte_offset: int,
    valor: int,
    db_number: int = DB_NUMBER,
) -> int:
  """Escribe un entero de 16 bits (Int) en 'byte_offset' de DB12."""
  valor_int = int(valor)
  with PLC_LOCK:
    cliente = snap7.client.Client()
    try:
      cliente.connect(PLC_IP, RACK, SLOT)
      if not cliente.get_connected():
        raise ConnectionError(
            f"No se pudo conectar al PLC ({PLC_IP}) para escribir Int en DB{db_number} byte {byte_offset}."
        )
      data = bytearray(2)
      set_int(data, 0, valor_int)
      cliente.write_area(AREA_DB, db_number, byte_offset, data)
      return valor_int
    finally:
      if cliente.get_connected():
        cliente.disconnect()


def escribir_bool_db(
    byte_offset: int,
    bit_offset: int,
    valor: bool,
    db_number: int = DB_NUMBER,
) -> bool:
    """Escribe un valor Bool en una posición concreta conservando el resto del byte."""
    with PLC_LOCK:
        cliente = snap7.client.Client()
        try:
            cliente.connect(PLC_IP, RACK, SLOT)
            if not cliente.get_connected():
                raise ConnectionError(
                    f"No se pudo conectar al PLC ({PLC_IP}) para escribir DB{db_number} offset {byte_offset}.{bit_offset}."
                )
            data = cliente.read_area(AREA_DB, db_number, byte_offset, 1)
            set_bool(data, 0, bit_offset, bool(valor))
            cliente.write_area(AREA_DB, db_number, byte_offset, data)
            return bool(valor)
        finally:
            if cliente.get_connected():
                cliente.disconnect()


# Mantenemos el nombre histórico por compatibilidad, pero esta función ya no
# invierte el estado ni consulta si la válvula está abierta: siempre dispara
# exclusivamente la orden amarilla Orden_Abrir.
def toggle_valvula_finca_amarilla(finca_idx: int) -> bool:
    """Invierte Orden_Abrir para P1, P2 o P3 en DB12."""
    if finca_idx not in OFFSETS_VALVULA_ORDEN_ABRIR:
        raise ValueError("finca_idx debe ser 0, 1 o 2.")
    byte_offset, bit_offset = OFFSETS_VALVULA_ORDEN_ABRIR[finca_idx]
    return invertir_bit_db(byte_offset, bit_offset, DB_NUMBER)


def abrir_valvula_finca_amarilla(finca_idx: int) -> bool:
    """Nombre compatible: invierte Orden_Abrir en cada pulsación."""
    return toggle_valvula_finca_amarilla(finca_idx)


def motor_encender_orden() -> bool:
    """Invierte Motor.Orden_Encender en DB12 offset 152.0."""
    byte_offset, bit_offset = OFFSET_MOTOR_ORDEN_ENCENDER
    return invertir_bit_db(byte_offset, bit_offset, DB_NUMBER)


def motor_apagar_orden() -> bool:
    """Invierte Motor.Orden_Apagar en DB12 offset 152.1."""
    byte_offset, bit_offset = OFFSET_MOTOR_ORDEN_APAGAR
    return invertir_bit_db(byte_offset, bit_offset, DB_NUMBER)


def toggle_motor_encender() -> bool:
    """Nombre compatible para invertir el bit 152.0."""
    return motor_encender_orden()


def toggle_motor_apagar() -> bool:
    """Invierte explícitamente el bit 152.1."""
    return motor_apagar_orden()


def toggle_peticion_manual() -> tuple[bool, bool]:
    """Compatibilidad: solicita modo manual sin invertir los bits de estado."""
    return seleccionar_modo_operacion("manual")


def toggle_peticion_automatico() -> tuple[bool, bool]:
    """Compatibilidad: solicita modo automático sin invertir los bits de estado."""
    return seleccionar_modo_operacion("automatico")


def leer_estado_modos() -> tuple[bool, bool]:
    """Lee los estados reales Manual (154.1) y Automático (154.3) del DB12."""
    byte_manual, bit_manual = OFFSET_MODO_MANUAL
    byte_automatico, bit_automatico = OFFSET_MODO_AUTOMATICO
    if byte_manual != byte_automatico:
        raise ValueError("Los bits de estado deben estar en el mismo byte del DB12.")

    with PLC_LOCK:
        cliente = snap7.client.Client()
        try:
            cliente.connect(PLC_IP, RACK, SLOT)
            if not cliente.get_connected():
                raise ConnectionError(
                    f"No se pudo conectar al PLC ({PLC_IP}) para leer el modo."
                )

            data = cliente.read_area(AREA_DB, DB_NUMBER, byte_manual, 1)
            return (
                get_bool(data, 0, bit_manual),
                get_bool(data, 0, bit_automatico),
            )
        finally:
            if cliente.get_connected():
                cliente.disconnect()


def _leer_estados_dashboard_con_cliente(cliente) -> dict:
    byte_motor, bit_motor = OFFSET_ESTADO_MOTOR
    byte_estado, bit_manual = OFFSET_MODO_MANUAL
    _, bit_automatico = OFFSET_MODO_AUTOMATICO
    byte_emergencia, bit_emergencia = OFFSET_EMERGENCIA_ACTIVA

    offsets_mediciones = [
        OFFSET_NIVEL_DEPOSITO,
        OFFSET_TEMPERATURA_EXTERIOR,
        OFFSET_ANEMOMETRO_DB12,
        OFFSET_RADIACION_DB12,
        *(
            offset
            for sensores in OFFSETS_SENSORES_FINCAS.values()
            for offset in sensores.values()
        ),
    ]
    bytes_estado = [
        byte_offset
        for byte_offset, _ in OFFSETS_ESTADO_VALVULAS.values()
    ] + [byte_motor, byte_estado, byte_emergencia, *offsets_mediciones]
    byte_inicio = min(bytes_estado)
    byte_fin = max(max(bytes_estado), OFFSET_NIVEL_DEPOSITO + 3)
    data = cliente.read_area(
        AREA_DB,
        DB_NUMBER,
        byte_inicio,
        byte_fin - byte_inicio + 1,
    )
    def leer_real(offset: int) -> float | None:
        valor = struct.unpack_from(">f", data, offset - byte_inicio)[0]
        return float(valor) if math.isfinite(valor) else None

    fincas = {
        str(finca_id): {
            nombre: leer_real(offset)
            for nombre, offset in offsets.items()
        }
        for finca_id, offsets in OFFSETS_SENSORES_FINCAS.items()
    }
    nivel_deposito = leer_real(OFFSET_NIVEL_DEPOSITO)
    temperatura_exterior = leer_real(OFFSET_TEMPERATURA_EXTERIOR)
    viento = leer_real(OFFSET_ANEMOMETRO_DB12)
    radiacion = leer_real(OFFSET_RADIACION_DB12)

    estados_valvulas = {}
    for finca_idx, (byte_offset, bit_offset) in OFFSETS_ESTADO_VALVULAS.items():
        estados_valvulas[finca_idx + 1] = get_bool(
            data,
            byte_offset - byte_inicio,
            bit_offset,
        )

    return {
        "valvulas": estados_valvulas,
        "motor": get_bool(data, byte_motor - byte_inicio, bit_motor),
        "manual": get_bool(data, byte_estado - byte_inicio, bit_manual),
        "automatico": get_bool(data, byte_estado - byte_inicio, bit_automatico),
        "emergencia_activa": get_bool(
            data,
            byte_emergencia - byte_inicio,
            bit_emergencia,
        ),
        "temperatura_exterior": temperatura_exterior,
        "viento": viento,
        "radiacion": radiacion,
        "nivel_deposito": nivel_deposito,
        "fincas": fincas,
    }


def leer_estados_dashboard_plc() -> dict:
    """Lee estados y sensores exteriores directamente del DB12."""
    with cliente_plc() as cliente:
        return _leer_estados_dashboard_con_cliente(cliente)


def enviar_orden_motor(encender: bool) -> dict:
    """Invierte Motor.Orden_Encender (152.0) en cada clic y lee el DB12."""
    if type(encender) is not bool:
        raise ValueError("El estado solicitado del motor no es válido.")

    # Marcha y paro se solicitan invirtiendo el mismo bit de orden,
    # igual que las órdenes de las válvulas. El estado real se confirma
    # por separado leyendo Motor.Encendido (152.2).
    byte_orden, bit_orden = OFFSET_MOTOR_ORDEN_ENCENDER
    with PLC_LOCK:
        cliente = snap7.client.Client()
        try:
            cliente.connect(PLC_IP, RACK, SLOT)
            if not cliente.get_connected():
                raise ConnectionError(
                    f"No se pudo conectar al PLC ({PLC_IP}) para controlar el motor."
                )

            data = cliente.read_area(AREA_DB, DB_NUMBER, byte_orden, 1)
            set_bool(data, 0, bit_orden, not get_bool(data, 0, bit_orden))
            cliente.write_area(AREA_DB, DB_NUMBER, byte_orden, data)
            return _leer_estados_dashboard_con_cliente(cliente)
        finally:
            if cliente.get_connected():
                cliente.disconnect()


def esperar_estado_bit(
    byte_offset: int,
    bit_offset: int,
    esperado: bool,
) -> bool:
    """Espera a que un estado Bool del DB12 alcance el valor solicitado."""
    limite = time.monotonic() + TIMEOUT_CONFIRMACION_ACTUADOR

    with PLC_LOCK:
        cliente = snap7.client.Client()
        try:
            cliente.connect(PLC_IP, RACK, SLOT)
            if not cliente.get_connected():
                raise ConnectionError(
                    f"No se pudo conectar al PLC ({PLC_IP}) para confirmar el estado."
                )

            while True:
                data = cliente.read_area(AREA_DB, DB_NUMBER, byte_offset, 1)
                if get_bool(data, 0, bit_offset) == bool(esperado):
                    return esperado
                if time.monotonic() >= limite:
                    raise TimeoutError(
                        "El PLC no confirmó el cambio de estado en "
                        f"{TIMEOUT_CONFIRMACION_ACTUADOR:g} segundos."
                    )
                time.sleep(INTERVALO_LECTURA_ACTUADOR)
        finally:
            if cliente.get_connected():
                cliente.disconnect()


def seleccionar_modo_operacion(modo: str) -> tuple[bool, bool]:
    """Solicita un modo y espera su confirmación en los bits de estado del DB12."""
    if modo not in ("manual", "automatico"):
        raise ValueError("El modo debe ser 'manual' o 'automatico'.")

    byte_peticion_manual, bit_peticion_manual = OFFSET_PETICION_MANUAL
    byte_peticion_auto, bit_peticion_auto = OFFSET_PETICION_AUTOMATICO
    byte_estado_manual, bit_estado_manual = OFFSET_MODO_MANUAL
    byte_estado_auto, bit_estado_auto = OFFSET_MODO_AUTOMATICO
    bytes_modo = {
        byte_peticion_manual,
        byte_peticion_auto,
        byte_estado_manual,
        byte_estado_auto,
    }
    if len(bytes_modo) != 1:
        raise ValueError(
            "Los bits de petición y estado deben estar en el mismo byte del DB12."
        )

    nombre_modo = "manual" if modo == "manual" else "automático"

    with PLC_LOCK:
        cliente = snap7.client.Client()
        try:
            cliente.connect(PLC_IP, RACK, SLOT)
            if not cliente.get_connected():
                raise ConnectionError(
                    f"No se pudo conectar al PLC ({PLC_IP}) para solicitar modo {nombre_modo}."
                )

            data = cliente.read_area(
                AREA_DB,
                DB_NUMBER,
                byte_peticion_manual,
                1,
            )
            manual_activo = get_bool(data, 0, bit_estado_manual)
            automatico_activo = get_bool(data, 0, bit_estado_auto)

            # Si ya está activo, la pulsación es idempotente. Limpia cualquier
            # petición antigua, pero no cambia los bits verdes de estado.
            modo_ya_activo = (
                modo == "manual"
                and manual_activo
                and not automatico_activo
            ) or (
                modo == "automatico"
                and automatico_activo
                and not manual_activo
            )
            if modo_ya_activo:
                peticion_pendiente = (
                    get_bool(data, 0, bit_peticion_manual)
                    or get_bool(data, 0, bit_peticion_auto)
                )
                if peticion_pendiente:
                    set_bool(data, 0, bit_peticion_manual, False)
                    set_bool(data, 0, bit_peticion_auto, False)
                    cliente.write_area(AREA_DB, DB_NUMBER, byte_peticion_manual, data)
                return manual_activo, automatico_activo

            # Los bits amarillos son órdenes. Solo se activa la petición elegida.
            set_bool(data, 0, bit_peticion_manual, modo == "manual")
            set_bool(data, 0, bit_peticion_auto, modo == "automatico")
            cliente.write_area(AREA_DB, DB_NUMBER, byte_peticion_manual, data)

            limite = time.monotonic() + TIMEOUT_CONFIRMACION_MODO
            while time.monotonic() < limite:
                data = cliente.read_area(
                    AREA_DB,
                    DB_NUMBER,
                    byte_estado_manual,
                    1,
                )
                manual_activo = get_bool(data, 0, bit_estado_manual)
                automatico_activo = get_bool(data, 0, bit_estado_auto)

                if modo == "manual" and manual_activo and not automatico_activo:
                    return manual_activo, automatico_activo
                if modo == "automatico" and automatico_activo and not manual_activo:
                    return manual_activo, automatico_activo

                time.sleep(INTERVALO_LECTURA_MODO)

            raise TimeoutError(
                f"El PLC no confirmó el modo {nombre_modo} en "
                f"{TIMEOUT_CONFIRMACION_MODO:g} segundos."
            )
        finally:
            if cliente.get_connected():
                try:
                    data = cliente.read_area(AREA_DB, DB_NUMBER, byte_peticion_manual, 1)
                    peticion_pendiente = (
                        get_bool(data, 0, bit_peticion_manual)
                        or get_bool(data, 0, bit_peticion_auto)
                    )
                    if peticion_pendiente:
                        set_bool(data, 0, bit_peticion_manual, False)
                        set_bool(data, 0, bit_peticion_auto, False)
                        cliente.write_area(AREA_DB, DB_NUMBER, byte_peticion_manual, data)
                finally:
                    cliente.disconnect()


def toggle_emergencia_permiso() -> bool:
  return invertir_bit_db(*OFFSET_EMERGENCIA_PERMISO, DB_NUMBER)


def toggle_hmi_guardar() -> bool:
  return invertir_bit_db(*OFFSET_HMI_GUARDAR, DB_NUMBER)


def toggle_hmi_cancelar() -> bool:
  return invertir_bit_db(*OFFSET_HMI_CANCELAR, DB_NUMBER)


def toggle_hmi_valores_predeterminados() -> bool:
  return invertir_bit_db(*OFFSET_HMI_VALORES_PREDETERMINADOS, DB_NUMBER)


def _conectar_plc_configuracion():
  cliente = snap7.client.Client()
  cliente.connect(PLC_IP, RACK, SLOT)
  if not cliente.get_connected():
    raise ConnectionError(
        f"No se pudo conectar al PLC ({PLC_IP}) para acceder a la configuración."
    )
  return cliente


def leer_configuracion_db12() -> dict:
  """Lee los valores editables de Datos_Configuracion en DB12."""
  with PLC_LOCK:
    cliente = None
    try:
      cliente = _conectar_plc_configuracion()
      data = cliente.read_area(
          AREA_DB,
          DB_NUMBER,
          CONFIG_DB_START,
          CONFIG_DB_LENGTH,
      )
      valores = {}
      for campo, offset in OFFSETS_CONFIG_REAL.items():
        valor = struct.unpack_from(">f", data, offset - CONFIG_DB_START)[0]
        if not math.isfinite(valor):
          raise ValueError(f"El valor de {campo} leído del PLC no es válido.")
        valores[campo] = float(valor)
      for campo, offset in OFFSETS_CONFIG_INT.items():
        valores[campo] = struct.unpack_from(">h", data, offset - CONFIG_DB_START)[0]
      return valores
    finally:
      if cliente is not None and cliente.get_connected():
        cliente.disconnect()


def guardar_configuracion_db12(valores: dict) -> dict:
  """Escribe los parámetros y genera un pulso en HMI_Configuracion.Guardar."""
  buffer = bytearray(CONFIG_DB_LENGTH)
  for campo, offset in OFFSETS_CONFIG_REAL.items():
    valor = float(valores[campo])
    if not math.isfinite(valor):
      raise ValueError(f"El valor de {campo} debe ser finito.")
    struct.pack_into(">f", buffer, offset - CONFIG_DB_START, valor)
  for campo, offset in OFFSETS_CONFIG_INT.items():
    struct.pack_into(">h", buffer, offset - CONFIG_DB_START, int(valores[campo]))

  with PLC_LOCK:
    cliente = None
    try:
      cliente = _conectar_plc_configuracion()
      cliente.write_area(
          AREA_DB,
          DB_NUMBER,
          CONFIG_DB_START,
          buffer,
      )

      byte_guardar, bit_guardar = OFFSET_HMI_GUARDAR
      estado = cliente.read_area(AREA_DB, DB_NUMBER, byte_guardar, 1)
      if get_bool(estado, 0, bit_guardar):
        set_bool(estado, 0, bit_guardar, False)
        cliente.write_area(AREA_DB, DB_NUMBER, byte_guardar, estado)

      estado = cliente.read_area(AREA_DB, DB_NUMBER, byte_guardar, 1)
      set_bool(estado, 0, bit_guardar, True)
      cliente.write_area(AREA_DB, DB_NUMBER, byte_guardar, estado)
      time.sleep(0.1)
      estado = cliente.read_area(AREA_DB, DB_NUMBER, byte_guardar, 1)
      set_bool(estado, 0, bit_guardar, False)
      cliente.write_area(AREA_DB, DB_NUMBER, byte_guardar, estado)
    finally:
      if cliente is not None and cliente.get_connected():
        cliente.disconnect()
  return valores
