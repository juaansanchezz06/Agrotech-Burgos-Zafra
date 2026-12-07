from datetime import datetime  # Obtiene la fecha y hora actuales para marcar cada lectura
import threading  # Evita que lecturas y escrituras al PLC choquen en el mismo socket
import time  # Controla los intervalos de espera y mide la duración de cada ciclo
import psycopg2  # Conecta Python con la base de datos PostgreSQL
import snap7  # Permite la comunicación por red (S7comm) con PLCs Siemens
from snap7.util import (  # Funciones para leer y escribir enteros, reales y bits en arrays de bytes
    get_bool,
    get_int,
    get_real,
    set_bool,
    set_int,
    set_real,
)

# ==============================================================================
# 1. AJUSTES DE CONEXIÓN CON EL PLC SIEMENS (S7-1500)
# ==============================================================================
PLC_IP = "PON_AQUI_LA_IP_DEL_PLC"  # Dirección IP del PLC en la red local
RACK = 0  # Bastidor (rack) donde está montado el PLC (habitualmente 0)
SLOT = 1  # Ranura (slot) de la CPU (confirmar según la configuración hardware en TIA Portal)
INTERVALO_SEGUNDOS = 5.0  # Frecuencia de muestreo y guardado en segundos

# Códigos de área del protocolo S7
AREA_PE = 0x81  # Entradas del proceso (%I / %IB / %IW)
AREA_DB = 0x84  # Bloques de datos (DB)

# DB12 ("Global_Data") en TIA Portal
COMANDOS_DB_NUMBER = 12
BYTE_MOTOR_COMANDOS = 152  # Motor.Orden_Encender = 152.0, Orden_Apagar = 152.1

# Lock global para sincronizar lecturas y escrituras al PLC desde hilos o Reflex
PLC_LOCK = threading.Lock()

# ==============================================================================
# 2. SENSORES (%IW) Y VARIABLES DE DB12
# ==============================================================================
VARIABLES_PE = [
    ("SENSOR_RADIACCION", 0, "int", 1.0),    # %IW0  - Exterior_Sensor_Radiacion
    ("SENSOR_HUMEDADP1", 130, "int", 1.0),   # %IW130 - IW1_P1_Valor_Sensor_Humedad
    ("SENSOR_HUMEDADP2", 132, "int", 1.0),   # %IW132 - IW3_P2_Valor_Sensor_Humedad
    ("SENSOR_HUMEDADP3", 134, "int", 1.0),   # %IW134 - IW5_P3_Valor_Sensor_Humedad
    ("PT100_P1", 136, "int", 1.0),           # %IW136 - IW7_P1_PT100
    ("PT100_P2", 138, "int", 1.0),           # %IW138 - IW9_P2_PT100
    ("PT100_P3", 140, "int", 1.0),           # %IW140 - IW11_P3_PT100
    ("PT100EXTERIOR", 142, "int", 1.0),      # %IW142 - IW13_Exterior_PT100
    ("SENSOR_ANEMOMETRO", 144, "int", 1.0),  # %IW144 - IW15_Exterior_Anemometro
]

# En DB12 ("Global_Data"), Ultrasonico.Valor_Actual está en offset 124.0 como Real (4 bytes)
ULTRASONICO_DB_NUMBER = 12
ULTRASONICO_BYTE_OFFSET = 124
ULTRASONICO_ESCALA = 1.0

# Estados Bool en DB12: (nombre_en_db, byte_offset, bit_offset)
ESTADOS_DB12 = [
    ("ESTADO_VALVULA_P1", 28, 2),            # Fincas[0].Valvula.Abierta (28.2)
    ("ESTADO_VALVULA_P2", 58, 2),            # Fincas[1].Valvula.Abierta (58.2)
    ("ESTADO_VALVULA_P3", 88, 2),            # Fincas[2].Valvula.Abierta (88.2)
    ("ESTADO_MOTOR_AGUA", 152, 2),           # Motor.Encendido (152.2)
    ("ESTADO_SISTEMA_MANUAL", 154, 1),       # Estado.Manual (154.1)
    ("ESTADO_SISTEMA_AUTOMATICO", 154, 3),   # Estado.Automatico (154.3)
    ("ESTADO_SETA", 156, 0),                 # Emergencia.Seta_Emergencia (156.0)
]

# ==============================================================================
# 3. AJUSTES DE CONEXIÓN CON POSTGRESQL (AIVEN)
# ==============================================================================
DB_CONFIG = {
    "dbname": "defaultdb",
    "user": "PON_AQUI_TU_USUARIO_POSTGRESQL",
    "password": "PON_AQUI_TU_PASSWORD_POSTGRESQL",
    "host": "PON_AQUI_TU_HOST_POSTGRESQL",
    "port": "12786",
    "sslmode": "require",
}


def extraer_valor(data: bytearray, offset: int, escala: float) -> float:
    """Extrae un entero de 2 bytes desde 'offset' dentro de 'data' y aplica 'escala'."""
    raw = get_int(data, offset)
    if escala == 0:
        raise ValueError("La escala no puede ser 0.")
    return float(raw) / escala


def extraer_real(data: bytearray, offset: int, escala: float) -> float:
    """Extrae un decimal Real de 4 bytes desde 'offset' dentro de 'data' y aplica 'escala'."""
    raw = get_real(data, offset)
    if escala == 0:
        raise ValueError("La escala no puede ser 0.")
    return float(raw) / escala


def asegurar_conexion_plc(client: snap7.client.Client) -> bool:
    """Verifica si el cliente Snap7 está conectado al PLC; si no, intenta conectar."""
    if client.get_connected():
        return True
    try:
        client.connect(PLC_IP, RACK, SLOT)
        return client.get_connected()
    except Exception as e:
        print(f"[PLC] Error al conectar: {e}")
        return False


def asegurar_conexion_db(conn):
    """Comprueba si la conexión a PostgreSQL está abierta; si está cerrada, crea una nueva."""
    if conn is None or conn.closed != 0:
        return psycopg2.connect(**DB_CONFIG)
    return conn


# ==============================================================================
# 4. FUNCIONES PARA ENVIAR ÓRDENES A DB12 DESDE LA WEB (REFLEX)
# ==============================================================================
def _escribir_bytes_db(db_number: int, byte_offset: int, payload: bytearray) -> None:
    """Abre una conexión puntual, escribe 'payload' en el DB indicado y cierra."""
    cliente_escritura = snap7.client.Client()
    try:
        cliente_escritura.connect(PLC_IP, RACK, SLOT)
        if not cliente_escritura.get_connected():
            raise ConnectionError("No se pudo establecer conexión con el PLC para escribir.")
        cliente_escritura.write_area(AREA_DB, db_number, byte_offset, payload)
    finally:
        if cliente_escritura.get_connected():
            cliente_escritura.disconnect()


def escribir_bool_db(byte_offset: int, bit_offset: int, valor: bool, db_number: int = COMANDOS_DB_NUMBER) -> None:
    """Escribe un bit (Bool) en 'byte_offset.bit_offset' de un DB sin pisar el resto del byte."""
    with PLC_LOCK:
        cliente_tmp = snap7.client.Client()
        try:
            cliente_tmp.connect(PLC_IP, RACK, SLOT)
            if not cliente_tmp.get_connected():
                raise ConnectionError("No se pudo conectar al PLC para leer/escribir Bool.")
            # Lee 1 byte actual para preservar los demás bits de ese byte
            data = cliente_tmp.read_area(AREA_DB, db_number, byte_offset, 1)
            set_bool(data, 0, bit_offset, bool(valor))
            cliente_tmp.write_area(AREA_DB, db_number, byte_offset, data)
        finally:
            if cliente_tmp.get_connected():
                cliente_tmp.disconnect()


def escribir_int_db(byte_offset: int, valor: int, db_number: int = COMANDOS_DB_NUMBER) -> None:
    """Escribe un entero de 16 bits (Int, 2 bytes) en 'byte_offset' del DB indicado."""
    with PLC_LOCK:
        data = bytearray(2)
        set_int(data, 0, int(valor))
        _escribir_bytes_db(db_number, byte_offset, data)


def escribir_real_db(byte_offset: int, valor: float, db_number: int = COMANDOS_DB_NUMBER) -> None:
    """Escribe un decimal de 32 bits (Real, 4 bytes) en 'byte_offset' del DB indicado."""
    with PLC_LOCK:
        data = bytearray(4)
        set_real(data, 0, float(valor))
        _escribir_bytes_db(db_number, byte_offset, data)


def controlar_valvula_finca(finca_idx: int, abrir: bool) -> None:
    """Envía orden de abrir o cerrar a la válvula de Fincas[0..2] en DB12."""
    # Offsets de válvula en DB12: Fincas[0]=28, Fincas[1]=58, Fincas[2]=88
    offsets_valvula = {
        0: 28,
        1: 58,
        2: 88,
    }
    if finca_idx not in offsets_valvula:
        raise ValueError("finca_idx debe ser 0, 1 o 2.")

    byte_valvula = offsets_valvula[finca_idx]
    if abrir:
        # Bit .0 = Orden_Abrir, Bit .1 = Orden_Cerrar
        escribir_bool_db(byte_offset=byte_valvula, bit_offset=0, valor=True, db_number=COMANDOS_DB_NUMBER)
        escribir_bool_db(byte_offset=byte_valvula, bit_offset=1, valor=False, db_number=COMANDOS_DB_NUMBER)
    else:
        escribir_bool_db(byte_offset=byte_valvula, bit_offset=1, valor=True, db_number=COMANDOS_DB_NUMBER)
        escribir_bool_db(byte_offset=byte_valvula, bit_offset=0, valor=False, db_number=COMANDOS_DB_NUMBER)


def controlar_motor(encender: bool) -> None:
    """Envía orden de encender o apagar al Motor en DB12 (byte 152)."""
    if encender:
        # Bit 152.0 = Orden_Encender, Bit 152.1 = Orden_Apagar
        escribir_bool_db(byte_offset=BYTE_MOTOR_COMANDOS, bit_offset=0, valor=True, db_number=COMANDOS_DB_NUMBER)
        escribir_bool_db(byte_offset=BYTE_MOTOR_COMANDOS, bit_offset=1, valor=False, db_number=COMANDOS_DB_NUMBER)
    else:
        escribir_bool_db(byte_offset=BYTE_MOTOR_COMANDOS, bit_offset=1, valor=True, db_number=COMANDOS_DB_NUMBER)
        escribir_bool_db(byte_offset=BYTE_MOTOR_COMANDOS, bit_offset=0, valor=False, db_number=COMANDOS_DB_NUMBER)


# ==============================================================================
# 5. BUCLE PRINCIPAL: LECTURA DEL PLC -> POSTGRESQL
# ==============================================================================
def bucle_sensores():
    """Bucle principal: lee entradas %IW, ultrasónico y estados de DB12 y guarda en PostgreSQL."""
    client = snap7.client.Client()
    conn = None

    query = """
        INSERT INTO sensor_data (sensor_id, timestamp, value)
        VALUES (%s, %s, %s)
    """

    inicio_bloque = min(v[1] for v in VARIABLES_PE)
    fin_bloque = max(v[1] + 2 for v in VARIABLES_PE)
    tamano_bloque = fin_bloque - inicio_bloque

    # Rango de DB12 necesario para leer Ultrasonico (124..127) y estados (28..156)
    inicio_db12 = min(
        [ULTRASONICO_BYTE_OFFSET] + [byte_off for _, byte_off, _ in ESTADOS_DB12]
    )
    fin_db12 = max(
        [ULTRASONICO_BYTE_OFFSET + 4] + [byte_off + 1 for _, byte_off, _ in ESTADOS_DB12]
    )
    tamano_db12 = fin_db12 - inicio_db12

    total_registros = len(VARIABLES_PE) + 1 + len(ESTADOS_DB12)
    print(
        f"Leyendo {len(VARIABLES_PE)} entradas %IW "
        f"(bytes {inicio_bloque}..{fin_bloque - 1}) + SENSOR_ULTRASONICO "
        f"(DB{ULTRASONICO_DB_NUMBER} offset {ULTRASONICO_BYTE_OFFSET}.0 Real) + "
        f"{len(ESTADOS_DB12)} estados DB12 (bytes {inicio_db12}..{fin_db12 - 1}) "
        f"cada {INTERVALO_SEGUNDOS} s..."
    )

    try:
        while True:
            t_ciclo = time.monotonic()

            try:
                with PLC_LOCK:
                    conectado = asegurar_conexion_plc(client)
                    data_pe = (
                        client.read_area(AREA_PE, 0, inicio_bloque, tamano_bloque)
                        if conectado
                        else None
                    )
                    data_db12 = (
                        client.read_area(
                            AREA_DB,
                            COMANDOS_DB_NUMBER,
                            inicio_db12,
                            tamano_db12,
                        )
                        if conectado
                        else None
                    )

                if conectado and data_pe is not None and data_db12 is not None:
                    timestamp_actual = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    registros = []

                    for sensor_id, offset, _tipo, escala in VARIABLES_PE:
                        offset_rel = offset - inicio_bloque
                        valor = extraer_valor(data_pe, offset_rel, escala)
                        registros.append((sensor_id, timestamp_actual, valor))

                    ultra_offset_rel = ULTRASONICO_BYTE_OFFSET - inicio_db12
                    valor_ultra = extraer_real(data_db12, ultra_offset_rel, ULTRASONICO_ESCALA)
                    registros.append(("SENSOR_ULTRASONICO", timestamp_actual, valor_ultra))

                    for estado_id, byte_off, bit_off in ESTADOS_DB12:
                        byte_rel = byte_off - inicio_db12
                        estado_bool = get_bool(data_db12, byte_rel, bit_off)
                        registros.append((estado_id, timestamp_actual, 1.0 if estado_bool else 0.0))

                    conn = asegurar_conexion_db(conn)
                    with conn.cursor() as cur:
                        cur.executemany(query, registros)
                    conn.commit()

                    print(
                        f"[{timestamp_actual}] Guardados {len(registros)}/{total_registros} registros "
                        f"(Ultrasonico={valor_ultra})."
                    )
                else:
                    print("[Ciclo omitido] Sin conexión con el PLC.")

            except Exception as e:
                print(f"[Error en ciclo] {e}")

                if conn is not None and conn.closed == 0:
                    try:
                        conn.rollback()
                        conn.close()
                    except Exception:
                        pass
                    conn = None

                with PLC_LOCK:
                    if client.get_connected():
                        try:
                            client.disconnect()
                        except Exception:
                            pass

            transcurrido = time.monotonic() - t_ciclo
            time.sleep(max(0.0, INTERVALO_SEGUNDOS - transcurrido))

    except KeyboardInterrupt:
        print("\nDetenido por el usuario.")

    finally:
        if conn is not None and conn.closed == 0:
            conn.close()
        with PLC_LOCK:
            if client.get_connected():
                client.disconnect()
        print("Conexiones cerradas.")


if __name__ == "__main__":
    bucle_sensores()
