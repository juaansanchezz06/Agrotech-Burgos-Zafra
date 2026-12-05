import os
import threading
import snap7
from snap7.util import get_bool, set_bool, set_int

PLC_IP = os.getenv("AGROTECH_PLC_IP", "192.168.0.1")
RACK = int(os.getenv("AGROTECH_PLC_RACK", "0"))
SLOT = int(os.getenv("AGROTECH_PLC_SLOT", "1"))
AREA_DB = 0x84
DB_NUMBER = int(os.getenv("AGROTECH_PLC_DB", "12"))
PLC_LOCK = threading.Lock()

# Offsets amarillos en DB12 (byte, bit) para acciones Bool por inversión
OFFSETS_VALVULA_ORDEN_ABRIR = {
    0: (28, 0),  # Valvula P1 Orden_Abrir -> 28.0
    1: (58, 0),  # Valvula P2 Orden_Abrir -> 58.0
    2: (88, 0),  # Valvula P3 Orden_Abrir -> 88.0
}

OFFSET_MOTOR_ORDEN_ENCENDER = (152, 0)      # Motor Orden_Encender -> 152.0
OFFSET_PETICION_MANUAL = (154, 0)           # Estado Peticion_Manual -> 154.0
OFFSET_PETICION_AUTOMATICO = (154, 2)       # Estado Peticion_Automatico -> 154.2
OFFSET_EMERGENCIA_PERMISO = (156, 1)        # Emergencia Permiso -> 156.1

OFFSET_HMI_GUARDAR = (176, 0)               # HMI_Configuracion Guardar -> 176.0
OFFSET_HMI_CANCELAR = (176, 1)              # HMI_Configuracion Cancelar -> 176.1
OFFSET_HMI_VALORES_PREDETERMINADOS = (176, 2)  # HMI_Configuracion Valores_Prederterminados -> 176.2

# Offsets Int de Datos_Configuracion en DB12
OFFSETS_DATOS_CONFIG_INT = {
    "nivel_minimo_deposito": 178,   # 178.0
    "viento_maximo": 180,           # 180.0
    "temperatura_minima": 182,      # 182.0
    "humedad_minima_riego": 184,    # 184.0
    "luz_maxima": 186,              # 186.0
    "horario_hora": 188,            # 188.0
    "horario_minuto": 190,          # 190.0
}


def invertir_bit_db(
    byte_offset: int,
    bit_offset: int,
    db_number: int = DB_NUMBER,
) -> bool:
  """Lee 'byte_offset.bit_offset', invierte su valor Bool y lo escribe preservando el byte."""
  with PLC_LOCK:
    cliente = snap7.client.Client()
    try:
      cliente.connect(PLC_IP, RACK, SLOT)
      if not cliente.get_connected():
        raise ConnectionError(
            f"No se pudo conectar al PLC ({PLC_IP}) para invertir DB{db_number} offset {byte_offset}.{bit_offset}."
        )
      data = cliente.read_area(AREA_DB, db_number, byte_offset, 1)
      actual = get_bool(data, 0, bit_offset)
      nuevo = not bool(actual)
      set_bool(data, 0, bit_offset, nuevo)
      cliente.write_area(AREA_DB, db_number, byte_offset, data)
      return nuevo
    finally:
      if cliente.get_connected():
        cliente.disconnect()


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


def toggle_valvula_finca_amarilla(finca_idx: int) -> bool:
  """Invierte Orden_Abrir en Finca 0 (28.0), Finca 1 (58.0) o Finca 2 (88.0)."""
  if finca_idx not in OFFSETS_VALVULA_ORDEN_ABRIR:
    raise ValueError("finca_idx debe ser 0, 1 o 2.")
  b, bit = OFFSETS_VALVULA_ORDEN_ABRIR[finca_idx]
  return invertir_bit_db(b, bit, DB_NUMBER)


def toggle_motor_encender() -> bool:
  return invertir_bit_db(*OFFSET_MOTOR_ORDEN_ENCENDER, DB_NUMBER)


def toggle_peticion_manual() -> bool:
  return invertir_bit_db(*OFFSET_PETICION_MANUAL, DB_NUMBER)


def toggle_peticion_automatico() -> bool:
  return invertir_bit_db(*OFFSET_PETICION_AUTOMATICO, DB_NUMBER)


def toggle_emergencia_permiso() -> bool:
  return invertir_bit_db(*OFFSET_EMERGENCIA_PERMISO, DB_NUMBER)


def toggle_hmi_guardar() -> bool:
  return invertir_bit_db(*OFFSET_HMI_GUARDAR, DB_NUMBER)


def toggle_hmi_cancelar() -> bool:
  return invertir_bit_db(*OFFSET_HMI_CANCELAR, DB_NUMBER)


def toggle_hmi_valores_predeterminados() -> bool:
  return invertir_bit_db(*OFFSET_HMI_VALORES_PREDETERMINADOS, DB_NUMBER)


def escribir_dato_configuracion(campo: str, valor: int) -> int:
  if campo not in OFFSETS_DATOS_CONFIG_INT:
    raise ValueError(f"Campo de configuración no válido: {campo}")
  return escribir_int_db(OFFSETS_DATOS_CONFIG_INT[campo], int(valor), DB_NUMBER)