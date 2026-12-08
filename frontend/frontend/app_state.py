import os
import time
import math
import asyncio
import httpx
import reflex as rx
from datetime import date, datetime, timedelta
from urllib.parse import quote
import csv
import io
import re
from .services.http_client import get_http_client
from .plc_client import (
    leer_configuracion_db12,
    guardar_configuracion_db12 as guardar_configuracion_plc,
    toggle_emergencia_permiso,
    toggle_hmi_cancelar,
    toggle_hmi_guardar,
    toggle_hmi_valores_predeterminados,
    enviar_orden_motor,
    seleccionar_modo_operacion,
    leer_estados_dashboard_plc,
    esperar_estado_bit,
    OFFSETS_ESTADO_VALVULAS,
    TIMEOUT_CONFIRMACION_ACTUADOR,
    abrir_valvula_finca_amarilla,
)

# ==================================================
# CONFIGURACION DE FASTAPI
# ==================================================

API_URL = os.getenv(
    "AGROTECH_API_URL",
    "http://127.0.0.1:8000/api",
).rstrip("/")

REQUEST_TIMEOUT = 10.0

MONITOR_INTERVAL = 10.0
ALARM_HISTORY_INTERVAL = 30.0


# ==================================================
# ESTADO PRINCIPAL DE LA APLICACION
# ==================================================

class AppState(rx.State):

    # ----------------------------------------------
    # VARIABLES PRIVADAS DEL SERVIDOR
    # ----------------------------------------------

    _token: str = ""

    _session_deadline: float = 0.0

    _last_request: float = 0.0

    _actualizacion_en_curso: bool = False

    _actualizacion_plc_en_curso: bool = False

    motor_estado_pendiente: bool | None = None

    _motor_solicitud_deadline: float = 0.0

    _last_monitor_request: float = 0.0

    _last_alarm_history_request: float = 0.0


    # ----------------------------------------------
    # AUTENTICACION
    # ----------------------------------------------

    autenticado: bool = False

    usuario: str = ""

    rol: str = ""

    error_login: str = ""

    cargando: bool = False


    # ----------------------------------------------
    # NAVEGACION
    # ----------------------------------------------

    pantalla: str = "principal"

    finca_seleccionada: int = 0


    # ----------------------------------------------
    # ESTADO DE COMUNICACIONES
    # ----------------------------------------------

    conectado: bool = False

    error_conexion: str = ""

    ultima_actualizacion: str = ""


    # ----------------------------------------------
    # DATOS AGRICOLAS
    # ----------------------------------------------

    fincas: list[dict] = []

    sistema: dict = {}

    alertas: list[dict] = []


    # ----------------------------------------------
    # ESTADO SCADA SIMULADO
    # ----------------------------------------------

    simulado: bool = True

    en_marcha: bool = False

    modo_automatico: bool = True

    valvula_general: bool = False

    valvulas_fincas: dict[str, bool] = {}

    error_control: str = ""

    emergencia_activa: bool = False

    temperatura_exterior_plc: str = "—"
    viento_plc: str = "—"
    radiacion_plc: str = "—"
    lecturas_fincas_plc: dict[str, dict[str, float | None]] = {}
    nivel_deposito_plc: float | None = None

    emergencia_fecha: str = ""

    rearme_fecha: str = ""

    modo_manual: bool = False

    # ==============================================
    # ALARMAS PERSISTENTES
    # ==============================================

    alarmas_activas: list[dict] = []

    alarmas_resueltas: list[dict] = []

    vista_alarmas: str = "activas"

    error_alarmas: str = ""

    mensaje_alarmas: str = ""

    cargando_alarmas: bool = False

    reconociendo_alarma: bool = False

    alarmas_consultadas: bool = False


    # ==============================================
    # PROPIEDADES CALCULADAS
    # ==============================================

    @rx.var
    def es_admin(self) -> bool:

        return (
            bool(self._token)
            and self.autenticado
            and self.rol == "admin"
        )


    @rx.var
    def estado_conexion(self) -> str:

        if self.conectado:

            return "CONECTADO"

        return "DESCONECTADO"


    
    @rx.var
    def estado_sistema(self) -> str:

        if not self.conectado:

            return "SIN CONEXIÓN"

        if self.emergencia_activa:

            return "EMERGENCIA ACTIVA"

        if not self.es_admin:

            return "MODO CONSULTA"

        if self.en_marcha:

            return "EN MARCHA"

        return "PARADO"



    @rx.var
    def finca_actual(self) -> dict:

        for finca in self.fincas:

            if finca.get("id") == self.finca_seleccionada:

                return finca

        return {}


    
    @rx.var
    def nombre_finca_actual(self) -> str:

        finca_id = self.finca_actual.get("id")

        if finca_id is None:
            return "FINCA"

        return f"FINCA {finca_id}"



    @rx.var
    def humedad_actual(self) -> str:
        return self._formatear_valor(self._sensor_humedad().get("value"))


    @rx.var
    def temperatura_actual(self) -> str:
        finca_id = str(self.finca_actual.get("id", ""))
        valor = self.lecturas_fincas_plc.get(finca_id, {}).get("temperatura")
        return self._formatear_valor(valor)


    @rx.var
    def temperatura_exterior(self) -> str:

        return self._formatear_valor(

            self.sistema
            .get("temperatura", {})
            .get("value")

        )


    @rx.var
    def velocidad_viento(self) -> str:

        return self._formatear_valor(

            self.sistema
            .get("viento", {})
            .get("value")

        )


    @rx.var
    def radiacion_solar(self) -> str:

        return self._formatear_valor(

            self.sistema
            .get("luz", {})
            .get("value")

        )


    @rx.var
    def nivel_deposito(self) -> str:
        return self._formatear_valor(self.nivel_deposito_plc)


    @rx.var
    def valvula_finca_actual(self) -> bool:

        return bool(
            self.finca_actual.get(
                "valvula_abierta",
                False,
            )
        )


    # ==============================================
    # FUNCIONES PRIVADAS
    # ==============================================

    def _valor_a_bool(self, valor) -> bool:
        if isinstance(valor, bool):
            return valor
        if isinstance(valor, (int, float)):
            return math.isfinite(valor) and valor != 0
        if isinstance(valor, str):
            limpio = valor.strip().lower()
            if limpio in ("true", "1", "abierta", "on", "encendido", "activada"):
                return True
            if limpio in ("false", "0", "cerrado", "cerrada", "off", "apagado", "desactivada"):
                return False
        return False

    def _extraer_estado_sensor_pg(self, data: dict, sensor_id: str) -> bool | None:
        for finca in data.get("fincas", []):
            sensores = finca.get("sensors") or {}
            if isinstance(sensores, dict):
                for s_item in sensores.values():
                    if isinstance(s_item, dict) and str(s_item.get("id") or "") == sensor_id:
                        return self._valor_a_bool(s_item.get("value"))
            elif isinstance(sensores, list):
                for s_item in sensores:
                    if isinstance(s_item, dict) and str(s_item.get("id") or "") == sensor_id:
                        return self._valor_a_bool(s_item.get("value"))

        sistema = data.get("sistema") or {}
        if isinstance(sistema, dict):
            for s_item in sistema.values():
                if isinstance(s_item, dict) and str(s_item.get("id") or "") == sensor_id:
                    return self._valor_a_bool(s_item.get("value"))
        elif isinstance(sistema, list):
            for s_item in sistema:
                if isinstance(s_item, dict) and str(s_item.get("id") or "") == sensor_id:
                    return self._valor_a_bool(s_item.get("value"))

        return None

    def _formatear_valor(self, value) -> str:

        if value is None:

            return "—"

        if not isinstance(value, (int, float)):

            return "—"

        if not math.isfinite(value):

            return "—"

        return f"{value:g}".replace(".", ",")


    def _headers(self) -> dict:

        return {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
        }


    def _limpiar_sesion(self):

        self._token = ""

        self._session_deadline = 0.0

        self._last_request = 0.0

        self._last_monitor_request = 0.0

        self._last_alarm_history_request = 0.0

        self._actualizacion_en_curso = False

        self._actualizacion_plc_en_curso = False

        self.motor_estado_pendiente = None

        self._motor_solicitud_deadline = 0.0

        self.autenticado = False

        self.usuario = ""

        self.rol = ""

        self.fincas = []

        self.sistema = {}

        self.alertas = []

        self.conectado = False

        self.ultima_actualizacion = ""

        self.error_conexion = ""

        self.error_control = ""

        self.en_marcha = False

        self.modo_manual = False

        self.modo_automatico = True

        self.valvula_general = False

        self.valvulas_fincas = {}

        self.pantalla = "principal"

        self.finca_seleccionada = 0

        self.emergencia_activa = False

        self.temperatura_exterior_plc = "—"
        self.viento_plc = "—"
        self.radiacion_plc = "—"
        self.lecturas_fincas_plc = {}
        self.nivel_deposito_plc = None

        self.emergencia_fecha = ""

        self.rearme_fecha = ""
        
        self._limpiar_historico()

        self.ubicacion_historico = ""

        self.sensor_historico = ""

        self.fecha_desde = ""

        self.fecha_hasta = ""

        self.cargando_historico = False

        self.ubicacion_umbrales = ""
        
        self.sensor_umbrales = ""
        
        self.umbral_inferior = ""
        
        self.umbral_superior = ""
        
        self.mensaje_umbrales = ""
        
        self.error_umbrales = ""
        
        self.guardando_umbrales = False

        self.alarmas_activas = []
        
        self.alarmas_resueltas = []
        
        self.vista_alarmas = "activas"
        
        self.error_alarmas = ""
        
        self.mensaje_alarmas = ""
        
        self.cargando_alarmas = False
        
        self.reconociendo_alarma = False
        
        self.alarmas_consultadas = False

        self.servicio_alarmas = {}

        self.servicio_alarmas_consultado = False

        self.hora_actual = ""
        self.temp_min_global = ""
        self.temp_max_global = ""
        self.hum_min_global = ""
        self.hum_max_global = ""
        self.mensaje_umbrales_globales = ""
        self.error_umbrales_globales = ""
        self.cargando_umbrales_globales = False


    def _sesion_valida(self) -> bool:

        if not self._token:

            self._limpiar_sesion()

            return False

        if time.monotonic() >= self._session_deadline:

            self._limpiar_sesion()

            self.error_login = (
                "Tu sesión ha caducado. "
                "Vuelve a iniciar sesión."
            )

            return False

        return True


    # ==============================================
    # INICIO DE SESION
    # ==============================================

    @rx.event
    async def iniciar_sesion(self, form_data: dict):

        username = form_data.get(
            "username",
            "",
        )

        password = form_data.get(
            "password",
            "",
        )

        self._limpiar_sesion()

        self.error_login = ""

        if not isinstance(username, str):

            self.error_login = "Usuario no válido."

            return

        if not isinstance(password, str):

            self.error_login = "Contraseña no válida."

            return

        if (
            not username
            or len(username) > 128
            or not password
            or len(password.encode("utf-8")) > 72
        ):

            self.error_login = (
                "Comprueba el usuario y la contraseña."
            )

            return

        self.cargando = True

        yield

        try:

            async with get_http_client() as client:

                response = await client.post(

                    f"{API_URL}/auth/login",

                    data={
                        "username": username,
                        "password": password,
                    },

                )

            if response.status_code == 401:

                self.error_login = (
                    "Usuario o contraseña incorrectos."
                )

                return

            if response.status_code == 429:

                self.error_login = (
                    "Demasiados intentos. "
                    "Inténtalo más tarde."
                )

                return

            if response.status_code != 200:

                self.error_login = (
                    "No ha sido posible iniciar sesión."
                )

                return

            data = response.json()

            token = data.get(
                "access_token",
                "",
            )

            if not isinstance(token, str) or not token:

                self.error_login = (
                    "Respuesta de autenticación no válida."
                )

                return

            self._token = token

            # Tiempo máximo local de sesión: 30 minutos.
            # FastAPI sigue siendo quien valida el JWT.

            self._session_deadline = (
                time.monotonic() + 1800
            )

            self.usuario = str(
                data.get("username", username)
            )

            self.rol = str(
                data.get("role", "")
            )

            self.autenticado = True

            self.pantalla = "principal"

            await self._cargar_dashboard()

        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
        ):

            self._limpiar_sesion()

            self.error_login = (
                "No se puede conectar con el servidor."
            )

        finally:

            self.cargando = False


    # ==============================================
    # CIERRE DE SESION
    # ==============================================

    @rx.event
    def cerrar_sesion(self):

        self._limpiar_sesion()

        self.error_login = ""


    # ==============================================
    # CARGAR DATOS DEL DASHBOARD
    # ==============================================

    async def _cargar_dashboard(self):

        if not self._sesion_valida():

            return

        try:

            async with get_http_client() as client:

                response = await client.get(

                    f"{API_URL}/dashboard",

                    headers=self._headers(),

                )

            if response.status_code == 401:

                self._limpiar_sesion()

                self.error_login = (
                    "Tu sesión ha caducado. "
                    "Vuelve a iniciar sesión."
                )

                return

            if response.status_code != 200:

                self.conectado = False

                self.error_conexion = (
                    "No se han podido recuperar los datos."
                )

                return

            data = response.json()

            control = data.get("control") or {}

            try:
                estados_plc = await asyncio.to_thread(
                    leer_estados_dashboard_plc
                )
            except Exception:
                estados_plc = None

            mapa_valvulas_pg = {
                "1": "ESTADO_VALVULA_P1",
                "2": "ESTADO_VALVULA_P2",
                "3": "ESTADO_VALVULA_P3",
            }
            valvulas_pg: dict[str, bool] = {}

            fincas_procesadas = []
            for finca in data.get("fincas", []):
                finca_copia = dict(finca)
                finca_id_str = str(finca_copia.get("id", ""))
                sensor_valvula_id = mapa_valvulas_pg.get(finca_id_str)
                estado_plc = (
                    estados_plc.get("valvulas", {}).get(int(finca_id_str))
                    if estados_plc is not None and finca_id_str.isdigit()
                    else None
                )
                estado_valvula = estado_plc
                if estado_valvula is None:
                    estado_valvula = (
                        self._extraer_estado_sensor_pg(data, sensor_valvula_id)
                        if sensor_valvula_id
                        else None
                    )
                if estado_valvula is None:
                    # Sin estado confirmado por PLC o PostgreSQL, se muestra cerrada.
                    estado_valvula = False
                finca_copia["valvula_abierta"] = estado_valvula
                if finca_id_str:
                    valvulas_pg[finca_id_str] = estado_valvula
                fincas_procesadas.append(finca_copia)

            for key_finca, sensor_id in mapa_valvulas_pg.items():
                if key_finca not in valvulas_pg:
                    estado_plc = (
                        estados_plc.get("valvulas", {}).get(int(key_finca))
                        if estados_plc is not None
                        else None
                    )
                    st = (
                        estado_plc
                        if estado_plc is not None
                        else self._extraer_estado_sensor_pg(data, sensor_id)
                    )
                    valvulas_pg[key_finca] = bool(st) if st is not None else False

            self.fincas = fincas_procesadas
            self.sistema = data.get("sistema", {})
            self.alertas = data.get("alertas", [])
            self.valvulas_fincas = valvulas_pg

            estado_motor_pg = self._extraer_estado_sensor_pg(data, "ESTADO_MOTOR_AGUA")
            estado_motor_plc = estados_plc.get("motor") if estados_plc is not None else None
            self.en_marcha = estado_motor_plc if estado_motor_plc is not None else (
                estado_motor_pg
                if estado_motor_pg is not None
                else self._valor_a_bool(control.get("en_marcha", False))
            )
            self.valvula_general = self.en_marcha

            estado_manual_pg = self._extraer_estado_sensor_pg(data, "ESTADO_SISTEMA_MANUAL")
            estado_auto_pg = self._extraer_estado_sensor_pg(data, "ESTADO_SISTEMA_AUTOMATICO")
            if estados_plc is not None:
                self.modo_manual = estados_plc["manual"]
                self.modo_automatico = estados_plc["automatico"]
            else:
                self.modo_manual = estado_manual_pg if estado_manual_pg is not None else False
                self.modo_automatico = (
                    estado_auto_pg
                    if estado_auto_pg is not None
                    else self._valor_a_bool(control.get("modo_automatico", False))
                )
            self.simulado = False

            self.ultima_actualizacion = time.strftime("%H:%M:%S")

            self.hora_actual = datetime.now().strftime("%H:%M:%S")

            self.conectado = True

            self.error_conexion = ""

        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
            AttributeError,
        ):

            self.conectado = False

            self.error_conexion = (
                "Se ha perdido la conexión con FastAPI."
            )



    # ==============================================
    # ACTUALIZAR MEDICIONES
    # ==============================================

    async def _actualizar_mediciones(self):

        # Comprobar que la sesion sigue activa.

        if not self.autenticado:
            return

        if not self._sesion_valida():
            return

        # Evitar actualizaciones simultaneas.

        if self._actualizacion_en_curso:
            return

        now = time.monotonic()

        # Evitar peticiones demasiado frecuentes.

        if now - self._last_request < 2:
            return

        self._last_request = now

        self._actualizacion_en_curso = True

        try:

            await self._cargar_dashboard()

        finally:

            self._actualizacion_en_curso = False


    # ==============================================
    # ACTUALIZACION MANUAL
    # ==============================================

    @rx.event
    async def actualizar_datos(self):

        await self._actualizar_mediciones()


    # ==============================================
    # ACTUALIZACION AUTOMATICA
    # ==============================================

    

    @rx.event
    async def actualizacion_automatica(
        self,
        _marca_temporal: str,
    ):

        if not self.autenticado:
            return

        # Actualizar sensores y estado SCADA.
        await self._actualizar_mediciones()

        if not self.autenticado:
            return

        # Si se pierde la conexion, invalidar el monitor.
        if not self.conectado:

            self.servicio_alarmas = {}

            self.servicio_alarmas_consultado = False

            self._last_monitor_request = 0.0

            return

        ahora = time.monotonic()

        # Consultar el monitor cada 10 segundos.
        if (
            not self.servicio_alarmas_consultado
            or ahora - self._last_monitor_request
            >= MONITOR_INTERVAL
        ):

            self._last_monitor_request = ahora

            await self._cargar_estado_servicio_alarmas()

        if not self.autenticado:
            return

        # Actualizar alarmas solo en su pantalla.
        if (
            self.pantalla == "alarmas"
            and not self.reconociendo_alarma
        ):

            await self._cargar_alarmas_persistentes(
                forzar_historico=False
            )


    @rx.event
    async def actualizacion_directa_plc(
        self,
        _marca_temporal: str,
    ):

        if not self._sesion_valida():
            return

        if self._actualizacion_plc_en_curso:
            return

        self._actualizacion_plc_en_curso = True

        try:
            estados = await asyncio.to_thread(
                leer_estados_dashboard_plc
            )
            self._aplicar_estados_actuadores_plc(estados)
            if (
                self.motor_estado_pendiente is not None
                and time.monotonic() >= self._motor_solicitud_deadline
            ):
                accion = (
                    "encendido"
                    if self.motor_estado_pendiente
                    else "apagado"
                )
                self.motor_estado_pendiente = None
                self._motor_solicitud_deadline = 0.0
                self.error_control = (
                    f"El PLC no confirmó el {accion} del motor en "
                    f"{TIMEOUT_CONFIRMACION_ACTUADOR:g} segundos."
                )
        except Exception:
            # La actualización de mediciones y la lectura del PLC tienen
            # temporizadores separados; mantener la última lectura si falla.
            return
        finally:
            self._actualizacion_plc_en_curso = False



    # ==============================================
    # NAVEGACION ENTRE PANTALLAS
    # ==============================================

    @rx.event
    def ir_principal(self):

        if not self._sesion_valida():

            return

        self.pantalla = "principal"


    @rx.event
    def seleccionar_finca(self, finca_id: int):

        if not self._sesion_valida():

            return

        ids_permitidos = {

            finca.get("id")

            for finca in self.fincas

        }

        if finca_id not in ids_permitidos:

            return

        self.finca_seleccionada = finca_id

        self.pantalla = "finca"


    # ==============================================
    # INDICADORES DE HUMEDAD
    # ==============================================

    def _sensor_humedad(self) -> dict:
        sensor = (
            self.finca_actual
            .get("sensors", {})
            .get("humedad", {})
        )
        finca_id = str(self.finca_actual.get("id", ""))
        valor = self.lecturas_fincas_plc.get(finca_id, {}).get("humedad")
        return {**sensor, "value": valor}


    @rx.var
    def humedad_tiene_datos(self) -> bool:

        value = self._sensor_humedad().get("value")

        return (
            isinstance(value, (int, float))
            and math.isfinite(value)
            and 0 <= value <= 100
        )


    @rx.var
    def humedad_posicion(self) -> str:

        if not self.humedad_tiene_datos:
            return "0%"

        value = self._sensor_humedad().get("value")

        return f"{value}%"


    @rx.var
    def humedad_tiene_umbrales(self) -> bool:

        sensor = self._sensor_humedad()

        low = sensor.get("threshold_low")
        high = sensor.get("threshold_high")

        return (
            isinstance(low, (int, float))
            and isinstance(high, (int, float))
            and math.isfinite(low)
            and math.isfinite(high)
            and 0 <= low < high <= 100
        )


    @rx.var
    def humedad_inicio_optimo(self) -> str:

        if not self.humedad_tiene_umbrales:
            return "0%"

        low = self._sensor_humedad().get(
            "threshold_low"
        )

        return f"{low}%"


    @rx.var
    def humedad_ancho_optimo(self) -> str:

        if not self.humedad_tiene_umbrales:
            return "0%"

        sensor = self._sensor_humedad()

        low = sensor.get("threshold_low")
        high = sensor.get("threshold_high")

        return f"{high - low}%"


    @rx.var
    def humedad_fin_optimo(self) -> str:

        if not self.humedad_tiene_umbrales:
            return "0%"

        high = self._sensor_humedad().get(
            "threshold_high"
        )

        return f"{high}%"


    @rx.var
    def humedad_limite_bajo(self) -> str:

        return self._formatear_valor(
            self._sensor_humedad().get("threshold_low")
        )


    @rx.var
    def humedad_limite_alto(self) -> str:

        return self._formatear_valor(
            self._sensor_humedad().get("threshold_high")
        )


    @rx.var
    def humedad_estado(self) -> str:

        if not self.conectado:
            return "SIN CONEXIÓN"

        if not self.humedad_tiene_datos:
            return "SIN DATOS"

        if not self.humedad_tiene_umbrales:
            return "SIN UMBRALES"

        sensor = self._sensor_humedad()

        value = sensor.get("value")
        low = sensor.get("threshold_low")
        high = sensor.get("threshold_high")

        if value < low:
            return "BAJA"

        if value > high:
            return "ALTA"

        return "ÓPTIMA"


    @rx.var
    def humedad_color(self) -> str:

        colores = {
            "BAJA": "#F5B642",
            "ÓPTIMA": "#3DDC84",
            "ALTA": "#7DD3FC",
            "SIN DATOS": "#9DBBB8",
            "SIN UMBRALES": "#9DBBB8",
            "SIN CONEXIÓN": "#F5B642",
        }

        return colores.get(
            self.humedad_estado,
            "#9DBBB8",
        )


    @rx.var
    def humedad_ultima_medicion(self) -> str:

        return str(
            self._sensor_humedad().get("last_update")
            or "Sin mediciones"
        )


    @rx.var
    def temperatura_ultima_medicion(self) -> str:

        return str(
            self.finca_actual
            .get("sensors", {})
            .get("temperatura", {})
            .get("last_update")
            or "Sin mediciones"
        )


    # ==============================================
    # INDICADORES DEL DEPOSITO
    # ==============================================

    @rx.var
    def deposito_tiene_datos(self) -> bool:
        value = self.nivel_deposito_plc

        return (
            isinstance(value, (int, float))
            and math.isfinite(value)
            and 0 <= value <= 100
        )


    @rx.var
    def deposito_porcentaje(self) -> str:

        if not self.deposito_tiene_datos:

            return "0%"

        value = self.nivel_deposito_plc

        return f"{value}%"


    @rx.var
    def deposito_ultima_medicion(self) -> str:
        return self.ultima_actualizacion or "Sin mediciones"


    @rx.var
    def flujo_general_simulado(self) -> bool:

        return (
            self.conectado
            and self.en_marcha
            and self.valvula_general
            and any(self.valvulas_fincas.values())
        )

    # ==============================================
    # CONTROL PLC DB12 (INVERSION DE BITS AMARILLOS)
    # ==============================================

    def _aplicar_estados_actuadores_plc(self, estados: dict):

        valvulas = {
            str(finca_id): bool(estado)
            for finca_id, estado in estados["valvulas"].items()
        }
        self.valvulas_fincas = valvulas
        self.fincas = [
            {
                **finca,
                "valvula_abierta": valvulas.get(
                    str(finca.get("id", "")),
                    False,
                ),
            }
            for finca in self.fincas
        ]
        self.en_marcha = bool(estados["motor"])
        self.valvula_general = self.en_marcha
        self.modo_manual = bool(estados["manual"])
        self.modo_automatico = bool(estados["automatico"])
        self.emergencia_activa = bool(estados["emergencia_activa"])
        self.temperatura_exterior_plc = self._formatear_valor(
            estados.get("temperatura_exterior")
        )
        self.viento_plc = self._formatear_valor(estados.get("viento"))
        self.radiacion_plc = self._formatear_valor(estados.get("radiacion"))
        self.lecturas_fincas_plc = estados.get("fincas", {})
        self.nivel_deposito_plc = estados.get("nivel_deposito")
        if self.motor_estado_pendiente is not None and (
            self.en_marcha == self.motor_estado_pendiente
        ):
            self.motor_estado_pendiente = None
            self._motor_solicitud_deadline = 0.0
        self.ultima_actualizacion = time.strftime("%H:%M:%S")

    async def _controlar_motor(self, encender: bool):

        self.error_control = ""
        if not self._sesion_valida():
            return

        self.motor_estado_pendiente = bool(encender)
        self._motor_solicitud_deadline = (
            time.monotonic() + TIMEOUT_CONFIRMACION_ACTUADOR
        )
        try:
            estados = await asyncio.to_thread(
                enviar_orden_motor,
                bool(encender),
            )
            self._aplicar_estados_actuadores_plc(estados)
        except Exception as exc:
            self.motor_estado_pendiente = None
            self._motor_solicitud_deadline = 0.0
            self.error_control = f"Error controlando el motor (DB12): {exc}"
            try:
                estados = await asyncio.to_thread(leer_estados_dashboard_plc)
                self._aplicar_estados_actuadores_plc(estados)
            except Exception:
                pass

    def _resolver_indice_finca_db12(self, finca_id: int) -> int:
        finca_num = int(finca_id)
        if finca_num == 1:
            return 0  # offset 28.0
        if finca_num == 2:
            return 1  # offset 58.0
        if finca_num == 3:
            return 2  # offset 88.0
        if finca_num == 0:
            return 0
        raise ValueError(f"Finca no soportada en DB12: {finca_id}")

    async def _ejecutar_en_plc(
        self,
        func,
        *args,
        confirmar_estado: tuple[int, int, bool] | None = None,
        refrescar_desde_plc: bool = False,
    ):

        self.error_control = ""

        if not self._sesion_valida():
            return

        try:

            nuevo_estado = await asyncio.to_thread(func, *args)

            if confirmar_estado is not None:
                await asyncio.to_thread(
                    esperar_estado_bit,
                    *confirmar_estado,
                )
                estados = await asyncio.to_thread(
                    leer_estados_dashboard_plc
                )
                self._aplicar_estados_actuadores_plc(estados)
            elif refrescar_desde_plc:
                estados = await asyncio.to_thread(
                    leer_estados_dashboard_plc
                )
                self._aplicar_estados_actuadores_plc(estados)
            elif self.conectado:
                await self._cargar_dashboard()

            return nuevo_estado

        except Exception as exc:

            self.error_control = (
                f"Error comunicando con PLC (DB12): {exc}"
            )

            if self.conectado and not refrescar_desde_plc:
                await self._cargar_dashboard()

            return None


    # ==============================================
    # MARCHA / PARO (OFFSET AMARILLO 152.0)
    # ==============================================

    @rx.event
    async def activar_marcha(self):

        await self._controlar_motor(True)


    @rx.event
    async def activar_paro(self):

        await self._controlar_motor(False)


    # ==============================================
    # PETICIONES 154.0 / 154.2 Y ESTADOS 154.1 / 154.3
    # ==============================================

    async def _solicitar_modo_plc(self, modo: str):

        self.error_control = ""

        if not self._sesion_valida():
            return

        try:
            manual_activo, automatico_activo = await asyncio.to_thread(
                seleccionar_modo_operacion,
                modo,
            )
            self.modo_manual = manual_activo
            self.modo_automatico = automatico_activo
            self.ultima_actualizacion = time.strftime("%H:%M:%S")

        except Exception as exc:
            nombre_modo = "manual" if modo == "manual" else "automático"
            self.error_control = (
                f"No se ha podido confirmar el modo {nombre_modo}: {exc}"
            )

    @rx.event
    async def activar_manual(self):

        await self._solicitar_modo_plc("manual")


    @rx.event
    async def activar_automatico(self):

        await self._solicitar_modo_plc("automatico")

    # ==============================================
    # PERMISOS DE CONTROL DE VALVULAS
    # ==============================================

    @rx.var
    def puede_controlar_general(self) -> bool:

        return (
            self.es_admin
            and self.conectado
            and self.modo_manual
            and not self.emergencia_activa
        )



    @rx.var
    def puede_controlar_fincas(self) -> bool:

        return (
            self.puede_controlar_general
            and self.motor_estado_pendiente is None
        )
    # ==============================================
    # CONTROL DE VALVULA GENERAL
    # ==============================================

    @rx.event
    async def controlar_valvula_general(
        self,
        abierta: bool,
    ):

        await self._controlar_motor(bool(abierta))


    # ==============================================
    # CONTROL DE VALVULAS DE FINCAS (28.0 / 58.0 / 88.0)
    # ==============================================

    @rx.event
    async def controlar_valvula_finca(
        self,
        finca_id: int,
        abierta: bool | None = None,
    ):
        await self._controlar_valvula_finca(finca_id, abierta)

    async def _controlar_valvula_finca(
        self,
        finca_id: int,
        abierta: bool | None = None,
    ):

        try:
            finca_idx = self._resolver_indice_finca_db12(finca_id)
        except ValueError as exc:
            self.error_control = str(exc)
            return

        # El botón dispara Orden_Abrir; el estado se confirma en el bit Abierta.
        byte_estado, bit_estado = OFFSETS_ESTADO_VALVULAS[finca_idx]
        await self._ejecutar_en_plc(
            abrir_valvula_finca_amarilla,
            finca_idx,
            confirmar_estado=(byte_estado, bit_estado, True),
        )

    # ==============================================
    # EMERGENCIA Y REARME (OFFSET AMARILLO 156.1)
    # ==============================================

    @rx.event
    async def activar_emergencia(self):

        await self._ejecutar_en_plc(
            toggle_emergencia_permiso,
            refrescar_desde_plc=True,
        )


    @rx.event
    async def rearmar_sistema(self):

        await self._ejecutar_en_plc(
            toggle_emergencia_permiso,
            refrescar_desde_plc=True,
        )


    # ==============================================
    # CONTROLES HMI Y CONFIGURACION DB12 (176.x / 178..190)
    # ==============================================

    @rx.event
    async def pulsar_hmi_guardar(self):

        await self._ejecutar_en_plc(toggle_hmi_guardar)


    @rx.event
    async def pulsar_hmi_cancelar(self):

        await self._ejecutar_en_plc(toggle_hmi_cancelar)


    @rx.event
    async def pulsar_hmi_valores_predeterminados(self):

        await self._ejecutar_en_plc(toggle_hmi_valores_predeterminados)


    @rx.event
    async def guardar_configuracion_db12(self):
        if not self._sesion_valida() or not self.es_admin:
            return
        if not self.configuracion_umbrales_modificada:
            return
        if self.guardando_configuracion_plc:
            return

        self.mensaje_configuracion_plc = ""
        self.error_configuracion_plc = ""

        try:
            limites = {
                "nivel_minimo_deposito": (
                    self._convertir_umbral(self.editor_nivel_deposito),
                    0,
                    100,
                ),
                "humedad_minima_riego": (
                    self._convertir_umbral(self.editor_humedad_minima),
                    0,
                    100,
                ),
                "viento_maximo": (
                    self._convertir_umbral(self.editor_viento_maximo),
                    0,
                    30,
                ),
                "luz_maxima": (
                    self._convertir_umbral(self.editor_luz_maxima),
                    0,
                    1800,
                ),
                "temperatura_minima": (
                    self._convertir_umbral(self.editor_temperatura_minima),
                    0,
                    100,
                ),
            }
            valores = {}
            for campo, (valor, minimo, maximo) in limites.items():
                if valor is None or not minimo <= valor <= maximo:
                    raise ValueError(
                        f"{campo.replace('_', ' ').capitalize()} debe estar "
                        f"entre {minimo} y {maximo}."
                    )
                valores[campo] = float(valor)

            try:
                hora = int(self.editor_hora_arranque)
                minuto = int(self.editor_minuto_arranque)
            except (TypeError, ValueError):
                raise ValueError("La hora debe usar valores enteros.") from None

            if not 0 <= hora <= 23:
                raise ValueError("La hora debe estar entre 00 y 23.")
            if not 0 <= minuto <= 59:
                raise ValueError("El minuto debe estar entre 00 y 59.")
            valores["horario_hora"] = hora
            valores["horario_minuto"] = minuto

            self.guardando_configuracion_plc = True
            await asyncio.to_thread(guardar_configuracion_plc, valores)
            self._aplicar_configuracion_plc(valores)
            self.mensaje_configuracion_plc = (
                "Configuración guardada en el PLC."
            )
        except Exception as exc:
            self.error_configuracion_plc = str(exc)
        finally:
            self.guardando_configuracion_plc = False

    
    # ==============================================
    # HISTORICOS DE SENSORES
    # ==============================================

    ubicacion_historico: str = ""

    sensor_historico: str = ""

    fecha_desde: str = ""

    fecha_hasta: str = ""

    datos_historico: list[dict] = []

    unidad_historico: str = ""

    error_historico: str = ""

    aviso_historico: str = ""

    cargando_historico: bool = False

    historico_consultado: bool = False

    historico_umbral_bajo: float = 0.0

    historico_umbral_alto: float = 0.0

    historico_tiene_umbral_bajo: bool = False

    historico_tiene_umbral_alto: bool = False

    # ==============================================
    # CONFIGURACION DE UMBRALES
    # ==============================================

    ubicacion_umbrales: str = ""

    sensor_umbrales: str = ""

    umbral_inferior: str = ""

    umbral_superior: str = ""

    mensaje_umbrales: str = ""

    error_umbrales: str = ""

    guardando_umbrales: bool = False

    # ==============================================
    # UBICACIONES DISPONIBLES
    # ==============================================

    @rx.var
    def ubicaciones_historico(self) -> list[str]:

        ubicaciones = [
            f"FINCA {finca['id']}"
            for finca in self.fincas
        ]

        if self.sistema:
            ubicaciones.append("EXTERIOR")

        return ubicaciones


    # ==============================================
    # SENSORES DE LA UBICACION SELECCIONADA
    # ==============================================

    def _sensores_disponibles_historico(self):

        if self.ubicacion_historico == "EXTERIOR":

            return self.sistema

        for finca in self.fincas:

            if (
                f"FINCA {finca['id']}"
                == self.ubicacion_historico
            ):

                return finca.get("sensors", {})

        return {}


    @rx.var
    def sensores_historico(self) -> list[str]:

        sensores = (
            self._sensores_disponibles_historico()
        )

        nombres = {
            "humedad": "Humedad del suelo",
            "temperatura": "Temperatura",
            "viento": "Velocidad del viento",
            "luz": "Radiación solar",
            "altura": "Nivel del depósito",
        }

        return [
            nombres.get(tipo, tipo)
            for tipo in sensores
        ]


    # ==============================================
    # LIMPIAR RESULTADOS
    # ==============================================

    
    def _limpiar_historico(self):

        self.datos_historico = []

        self.unidad_historico = ""

        self.error_historico = ""

        self.aviso_historico = ""

        self.historico_consultado = False

        self.historico_umbral_bajo = 0.0

        self.historico_umbral_alto = 0.0

        self.historico_tiene_umbral_bajo = False

        self.historico_tiene_umbral_alto = False


    # ==============================================
    # ABRIR PANTALLA DE HISTORICOS
    # ==============================================

    @rx.event
    def ir_historicos(self):

        if not self._sesion_valida():
            return

        self.pantalla = "historicos"

        self._limpiar_historico()

        ubicaciones = self.ubicaciones_historico

        self.ubicacion_historico = (
            ubicaciones[0]
            if ubicaciones
            else ""
        )

        sensores = self.sensores_historico

        self.sensor_historico = (
            sensores[0]
            if sensores
            else ""
        )

        self.fecha_hasta = (
            date.today().isoformat()
        )

        self.fecha_desde = (
            date.today() - timedelta(days=7)
        ).isoformat()


    # ==============================================
    # CAMBIAR FILTROS
    # ==============================================

    @rx.event
    def cambiar_ubicacion_historico(
        self,
        ubicacion: str,
    ):

        if ubicacion not in self.ubicaciones_historico:
            return

        self._limpiar_historico()

        self.ubicacion_historico = ubicacion

        sensores = self.sensores_historico

        self.sensor_historico = (
            sensores[0]
            if sensores
            else ""
        )


    @rx.event
    def cambiar_sensor_historico(
        self,
        sensor: str,
    ):

        if sensor not in self.sensores_historico:
            return

        self._limpiar_historico()

        self.sensor_historico = sensor


    @rx.event
    def cambiar_fecha_desde(self, valor: str):

        self._limpiar_historico()

        self.fecha_desde = valor


    @rx.event
    def cambiar_fecha_hasta(self, valor: str):

        self._limpiar_historico()

        self.fecha_hasta = valor


    # ==============================================
    # CONSULTAR HISTORICO
    # ==============================================

    @rx.event
    async def consultar_historico(self):

        if not self._sesion_valida():
            return

        if self.cargando_historico:
            return

        self._limpiar_historico()

        if not self.conectado:

            self.error_historico = (
                "No hay conexión con el servidor."
            )

            return

        try:

            inicio = date.fromisoformat(
                self.fecha_desde
            )

            fin = date.fromisoformat(
                self.fecha_hasta
            )

            if inicio > fin:

                self.error_historico = (
                    "La fecha inicial no puede ser "
                    "posterior a la fecha final."
                )

                return

        except ValueError:

            self.error_historico = (
                "Introduce un intervalo de fechas válido."
            )

            return

        tipos = {
            "Humedad del suelo": "humedad",
            "Temperatura": "temperatura",
            "Velocidad del viento": "viento",
            "Radiación solar": "luz",
            "Nivel del depósito": "altura",
        }

        tipo = tipos.get(
            self.sensor_historico,
            self.sensor_historico,
        )

        sensores = (
            self._sensores_disponibles_historico()
        )

        sensor = sensores.get(tipo)

        if not sensor or not sensor.get("id"):

            self.error_historico = (
                "No se ha seleccionado un sensor válido."
            )

            return

        sensor_id = quote(
            str(sensor["id"]),
            safe="",
        )

        self.unidad_historico = str(
            sensor.get("unit") or ""
        )


        bajo = sensor.get("threshold_low")

        alto = sensor.get("threshold_high")

        if (
            isinstance(bajo, (int, float))
            and math.isfinite(bajo)
        ):

            self.historico_umbral_bajo = float(bajo)

            self.historico_tiene_umbral_bajo = True

        if (
            isinstance(alto, (int, float))
            and math.isfinite(alto)
        ):

            self.historico_umbral_alto = float(alto)

            self.historico_tiene_umbral_alto = True


        self.cargando_historico = True

        yield

        try:

            async with get_http_client() as client:

                response = await client.get(

                    f"{API_URL}/sensors/{sensor_id}/data",

                    headers=self._headers(),

                    params={
                        "from":
                            f"{inicio.isoformat()} 00:00:00",

                        "to":
                            f"{fin.isoformat()} 23:59:59",

                        "limit": 500,
                    },
                )

            if response.status_code == 401:

                self._limpiar_sesion()

                self.error_login = (
                    "Tu sesión ha caducado."
                )

                return

            if response.status_code == 403:

                self.error_historico = (
                    "No tienes acceso a este sensor."
                )

                return

            if response.status_code != 200:

                self.error_historico = (
                    "No se ha podido consultar el histórico."
                )

                return

            registros = response.json()

            if not isinstance(registros, list):
                raise ValueError("Respuesta no válida")

            
            datos = []

            fecha_inicial = None

            for registro in registros:

                valor = registro.get("value")

                timestamp = registro.get("timestamp")

                if (
                    not isinstance(valor, (int, float))
                    or not math.isfinite(valor)
                    or not timestamp
                ):

                    continue

                try:

                    fecha = datetime.fromisoformat(

                        str(timestamp)
                        .replace("Z", "+00:00")
                    )

                    # Mantener la referencia horaria
                    # de las mediciones almacenadas.

                    if fecha.tzinfo is not None:

                        from datetime import timezone

                        fecha = (
                            fecha.astimezone(timezone.utc)
                            .replace(tzinfo=None)
                        )

                except (ValueError, TypeError):

                    continue

                if fecha_inicial is None:

                    fecha_inicial = fecha

                minutos = (

                    fecha - fecha_inicial

                ).total_seconds() / 60

                datos.append({

                    "fecha": str(timestamp),

                    "valor": float(valor),

                    "minutos": round(minutos, 6),
                })

            self.datos_historico = datos
            
            self.historico_consultado = True

            if len(registros) >= 500:

                self.aviso_historico = (
                    "Se muestran hasta las 500 mediciones "
                    "más recientes del intervalo. "
                    "Reduce las fechas para consultar "
                    "un periodo con mayor detalle."
                )

        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
            AttributeError,
        ):

            self.error_historico = (
                "Error al recuperar las mediciones."
            )

        finally:

            self.cargando_historico = False


    # ==============================================
    # ESTADISTICAS
    # ==============================================

    @rx.var
    def historico_total(self) -> int:

        return len(self.datos_historico)


    @rx.var
    def historico_minimo(self) -> str:

        if not self.datos_historico:
            return "—"

        valor = min(
            r["valor"]
            for r in self.datos_historico
        )

        return f"{valor:.2f}".replace(".", ",")


    @rx.var
    def historico_maximo(self) -> str:

        if not self.datos_historico:
            return "—"

        valor = max(
            r["valor"]
            for r in self.datos_historico
        )

        return f"{valor:.2f}".replace(".", ",")


    @rx.var
    def historico_media(self) -> str:

        if not self.datos_historico:
            return "—"

        valor = (
            sum(
                r["valor"]
                for r in self.datos_historico
            )
            / len(self.datos_historico)
        )

        return f"{valor:.2f}".replace(".", ",")

    # ==============================================
    # ESCALA VERTICAL DE LOS HISTORICOS
    # ==============================================

    @rx.var
    def historico_es_porcentaje(self) -> bool:

        return self.unidad_historico.strip() == "%"


    @rx.var
    def historico_dominio_y(self) -> list:

        if self.historico_es_porcentaje:

            return [0, 100]

        return ["auto", "auto"]


    @rx.var
    def historico_fecha_inicial(self) -> str:

        if not self.datos_historico:

            return ""

        return str(
            self.datos_historico[0]["fecha"]
        )


    # ==============================================
    # UBICACIONES PARA CONFIGURAR UMBRALES
    # ==============================================

    @rx.var
    def ubicaciones_umbrales(self) -> list[str]:

        return self.ubicaciones_historico


    def _sensores_disponibles_umbrales(self):

        if self.ubicacion_umbrales == "EXTERIOR":

            return self.sistema

        for finca in self.fincas:

            if (
                f"FINCA {finca['id']}"
                == self.ubicacion_umbrales
            ):

                return finca.get("sensors", {})

        return {}


    @rx.var
    def sensores_umbrales(self) -> list[str]:

        nombres = {
            "humedad": "Humedad del suelo",
            "temperatura": "Temperatura",
            "viento": "Velocidad del viento",
            "luz": "Radiación solar",
            "altura": "Nivel del depósito",
        }

        return [
            nombres.get(tipo, tipo)
            for tipo in self._sensores_disponibles_umbrales()
        ]


    def _sensor_seleccionado_umbrales(self):

        tipos = {
            "Humedad del suelo": "humedad",
            "Temperatura": "temperatura",
            "Velocidad del viento": "viento",
            "Radiación solar": "luz",
            "Nivel del depósito": "altura",
        }

        tipo = tipos.get(
            self.sensor_umbrales,
            self.sensor_umbrales,
        )

        return self._sensores_disponibles_umbrales().get(
            tipo,
            {},
        )


    # ==============================================
    # INFORMACION DEL SENSOR
    # ==============================================

    @rx.var
    def unidad_umbrales(self) -> str:

        sensor = self._sensor_seleccionado_umbrales()

        return str(sensor.get("unit") or "")


    @rx.var
    def valor_actual_umbrales(self) -> str:

        sensor = self._sensor_seleccionado_umbrales()

        return self._formatear_valor(
            sensor.get("value")
        )


    @rx.var
    def fecha_actual_umbrales(self) -> str:

        sensor = self._sensor_seleccionado_umbrales()

        return str(
            sensor.get("last_update")
            or "Sin mediciones"
        )


    @rx.var
    def codigo_sensor_umbrales(self) -> str:

        sensor = self._sensor_seleccionado_umbrales()

        return str(sensor.get("id") or "")


    # ==============================================
    # CARGAR UMBRALES EXISTENTES
    # ==============================================

    def _cargar_umbrales_sensor(self):

        sensor = self._sensor_seleccionado_umbrales()

        bajo = sensor.get("threshold_low")

        alto = sensor.get("threshold_high")

        self.umbral_inferior = (
            str(bajo)
            if bajo is not None
            else ""
        )

        self.umbral_superior = (
            str(alto)
            if alto is not None
            else ""
        )

        self.error_umbrales = ""

        self.mensaje_umbrales = ""


    # ==============================================
    # ABRIR PANTALLA DE UMBRALES
    # ==============================================

    @rx.event
    async def ir_umbrales(self):

        if not self._sesion_valida():
            return

        if not self.es_admin:
            return

        self.pantalla = "umbrales"

        self.mensaje_umbrales_globales = ""

        self.error_umbrales_globales = ""

        self.error_configuracion_plc = ""
        self.mensaje_configuracion_plc = ""
        try:
            valores = await asyncio.to_thread(leer_configuracion_db12)
            self._aplicar_configuracion_plc(valores)
        except Exception as exc:
            self.error_configuracion_plc = (
                f"No se pudo leer la configuración del PLC: {exc}"
            )

    # ==============================================
    # CAMBIAR UBICACION Y SENSOR
    # ==============================================

    @rx.event
    def cambiar_ubicacion_umbrales(
        self,
        valor: str,
    ):

        if not self.es_admin:
            return

        if valor not in self.ubicaciones_umbrales:
            return

        self.ubicacion_umbrales = valor

        sensores = self.sensores_umbrales

        self.sensor_umbrales = (
            sensores[0]
            if sensores
            else ""
        )

        self._cargar_umbrales_sensor()


    @rx.event
    def cambiar_sensor_umbrales(
        self,
        valor: str,
    ):

        if not self.es_admin:
            return

        if valor not in self.sensores_umbrales:
            return

        self.sensor_umbrales = valor

        self._cargar_umbrales_sensor()


    @rx.event
    def cambiar_umbral_inferior(
        self,
        valor: str,
    ):

        self.umbral_inferior = valor

        self.mensaje_umbrales = ""

        self.error_umbrales = ""


    @rx.event
    def cambiar_umbral_superior(
        self,
        valor: str,
    ):

        self.umbral_superior = valor

        self.mensaje_umbrales = ""

        self.error_umbrales = ""


    # ==============================================
    # CONVERTIR Y VALIDAR UMBRALES
    # ==============================================

    def _convertir_umbral(self, valor: str):

        valor = valor.strip().replace(",", ".")

        if not valor:
            return None

        numero = float(valor)

        if not math.isfinite(numero):

            raise ValueError(
                "El umbral debe ser un número finito."
            )

        return numero


    # ==============================================
    # GUARDAR UMBRALES EN POSTGRESQL
    # ==============================================

    @rx.event
    async def guardar_umbrales(self):

        self.error_umbrales = ""

        self.mensaje_umbrales = ""

        if not self._sesion_valida():
            return

        if not self.es_admin:

            self.error_umbrales = (
                "No tienes permisos de administración."
            )

            return

        if not self.conectado:

            self.error_umbrales = (
                "No hay conexión con el servidor."
            )

            return

        if self.guardando_umbrales:
            return

        sensor = self._sensor_seleccionado_umbrales()

        if not sensor or not sensor.get("id"):

            self.error_umbrales = (
                "Selecciona un sensor válido."
            )

            return

        try:

            bajo = self._convertir_umbral(
                self.umbral_inferior
            )

            alto = self._convertir_umbral(
                self.umbral_superior
            )

        except ValueError:

            self.error_umbrales = (
                "Introduce valores numéricos válidos."
            )

            return

        if (
            bajo is not None
            and alto is not None
            and bajo >= alto
        ):

            self.error_umbrales = (
                "El umbral inferior debe ser "
                "menor que el superior."
            )

            return

        if self.unidad_umbrales.strip() == "%":

            for valor in (bajo, alto):

                if (
                    valor is not None
                    and not 0 <= valor <= 100
                ):

                    self.error_umbrales = (
                        "Los porcentajes deben "
                        "estar entre 0 y 100."
                    )

                    return

        sensor_id = quote(
            str(sensor["id"]),
            safe="",
        )

        self.guardando_umbrales = True

        yield

        try:

            async with get_http_client() as client:

                response = await client.patch(

                    f"{API_URL}/sensors/{sensor_id}/thresholds",

                    headers=self._headers(),

                    json={
                        "threshold_low": bajo,
                        "threshold_high": alto,
                    },
                )

            if response.status_code == 401:

                self._limpiar_sesion()

                self.error_login = (
                    "Tu sesión ha caducado."
                )

                return

            if response.status_code == 403:

                self.error_umbrales = (
                    "No tienes permisos para "
                    "modificar los umbrales."
                )

                return

            if response.status_code == 422:

                detalle = response.json().get("detail")

                self.error_umbrales = (
                    detalle
                    if isinstance(detalle, str)
                    else "Los umbrales no son válidos."
                )

                return

            if response.status_code != 200:

                self.error_umbrales = (
                    "No se han podido guardar "
                    "los umbrales."
                )

                return

            await self._cargar_dashboard()

            if not self.autenticado:
                return

            if not self.conectado:

                self.error_umbrales = (
                    "Los umbrales se han guardado, "
                    "pero no se ha podido actualizar "
                    "la pantalla."
                )

                return

            self._cargar_umbrales_sensor()

            self.mensaje_umbrales = (
                "Umbrales guardados correctamente."
            )

        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
            AttributeError,
        ):

            self.error_umbrales = (
                "Error de comunicación. "
                "No se ha podido confirmar "
                "el resultado de la operación."
            )

        finally:

            self.guardando_umbrales = False


    # ==============================================
    # CENTRO DE ALARMAS
    # ==============================================

    @rx.event
    async def ir_alarmas(self):

        if not self._sesion_valida():
            return

        self.pantalla = "alarmas"

        self.vista_alarmas = "activas"

        self.mensaje_alarmas = ""

        self.error_alarmas = ""

        self.alarmas_consultadas = False

        yield

        await self._cargar_alarmas_persistentes()


    # ==============================================
    # CONTADORES DE ALARMAS
    # ==============================================

    @rx.var
    def total_alarmas(self) -> int:

        return len(self.alertas)


    @rx.var
    def total_alarmas_altas(self) -> int:

        return sum(
            1
            for alerta in self.alertas
            if alerta.get("level") == "high"
        )


    @rx.var
    def total_alarmas_bajas(self) -> int:

        return sum(
            1
            for alerta in self.alertas
            if alerta.get("level") == "low"
        )


    @rx.var
    def texto_boton_alarmas(self) -> str:

        if not self.conectado:
            return "ALARMAS (?)"

        if self.total_alarmas > 0:

            return f"ALARMAS ({self.total_alarmas})"

        return "ALARMAS"


    # ==============================================
    # PREPARAR INFORMACION DE LAS ALARMAS
    # ==============================================

    @rx.var
    def alarmas_visualizacion(self) -> list[dict]:

        nombres = {
            "humedad": "HUMEDAD",
            "temperatura": "TEMPERATURA",
            "viento": "VELOCIDAD DEL VIENTO",
            "luz": "RADIACIÓN SOLAR",
            "altura": "NIVEL DEL DEPÓSITO",
        }

        resultado = []

        for alerta in self.alertas:

            tipo = str(
                alerta.get("type") or "SENSOR"
            )

            nombre = nombres.get(
                tipo,
                tipo.upper(),
            )

            alta = alerta.get("level") == "high"

            unidad = str(
                alerta.get("unit") or ""
            )

            valor = self._formatear_valor(
                alerta.get("value")
            )

            limite = self._formatear_valor(
                alerta.get("threshold")
            )

            desviacion = alerta.get("deviation")

            texto_desviacion = "—"

            if (
                isinstance(desviacion, (int, float))
                and math.isfinite(desviacion)
            ):

                texto_desviacion = (
                    f"{desviacion:+.2f}"
                    .replace(".", ",")
                )

                if unidad == "%":
                    texto_desviacion += " p.p."
                else:
                    texto_desviacion += f" {unidad}"

            resultado.append({

                "ubicacion": str(
                    alerta.get("ubicacion")
                    or alerta.get("parcel")
                    or "SIN UBICACIÓN"
                ),

                "sensor_id": str(
                    alerta.get("sensor_id") or ""
                ),

                "titulo": (
                    f"{nombre} - VALOR ALTO"
                    if alta
                    else f"{nombre} - VALOR BAJO"
                ),

                "alta": alta,

                "valor": f"{valor} {unidad}",

                "limite": f"{limite} {unidad}",

                "desviacion": texto_desviacion,

                "fecha": str(
                    alerta.get("timestamp")
                    or "Sin fecha disponible"
                ),
            })

        resultado.sort(
            key=lambda alarma: (
                not alarma["alta"],
                alarma["ubicacion"],
                alarma["sensor_id"],
            )
        )

        return resultado


    # ==============================================
    # CONSULTAR ALARMAS PERSISTENTES
    # ==============================================


    async def _cargar_alarmas_persistentes(
        self,
        forzar_historico: bool = True,
    ):

        if not self._sesion_valida():
            return

        if self.cargando_alarmas:
            return

        self.cargando_alarmas = True

        self.error_alarmas = ""

        consultar_historico = (
            forzar_historico
            or not self.alarmas_consultadas
            or time.monotonic()
            - self._last_alarm_history_request
            >= ALARM_HISTORY_INTERVAL
        )

        try:

            async with get_http_client() as client:

                # Consultar siempre las alarmas activas.

                respuesta_activas = await client.get(
                    f"{API_URL}/alarms",
                    headers=self._headers(),
                    params={
                        "estado": "activas",
                        "limit": 500,
                    },
                )

                if respuesta_activas.status_code == 401:

                    self._limpiar_sesion()

                    self.error_login = (
                        "Tu sesión ha caducado."
                    )

                    return

                if respuesta_activas.status_code != 200:

                    self.alarmas_consultadas = False

                    self.error_alarmas = (
                        "No se han podido recuperar "
                        "las alarmas activas."
                    )

                    return

                activas = respuesta_activas.json()

                if not isinstance(activas, list):

                    raise ValueError(
                        "Respuesta de alarmas incorrecta"
                    )

                self.alarmas_activas = activas

                # Consultar alarmas resueltas cada 30 segundos
                # o cuando se solicita una actualizacion manual.

                if consultar_historico:

                    respuesta_resueltas = await client.get(
                        f"{API_URL}/alarms",
                        headers=self._headers(),
                        params={
                            "estado": "resueltas",
                            "limit": 100,
                        },
                    )

                    if respuesta_resueltas.status_code == 401:

                        self._limpiar_sesion()

                        self.error_login = (
                            "Tu sesión ha caducado."
                        )

                        return

                    if respuesta_resueltas.status_code != 200:

                        self.alarmas_consultadas = False

                        self.error_alarmas = (
                            "No se ha podido recuperar "
                            "el histórico de alarmas."
                        )

                        return

                    resueltas = respuesta_resueltas.json()

                    if not isinstance(resueltas, list):

                        raise ValueError(
                            "Respuesta de histórico incorrecta"
                        )

                    self.alarmas_resueltas = resueltas

                    self._last_alarm_history_request = (
                        time.monotonic()
                    )

                self.alarmas_consultadas = True

        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
            AttributeError,
        ):

            self.alarmas_consultadas = False

            self.error_alarmas = (
                "Error de comunicación con "
                "el servicio de alarmas."
            )

        finally:

            self.cargando_alarmas = False

    # ==============================================
    # ACTUALIZACION MANUAL
    # ==============================================

    @rx.event
    async def actualizar_alarmas(self):

        await self._actualizar_mediciones()

        if not self.autenticado:
            return

        await self._cargar_estado_servicio_alarmas()

        if self.autenticado:

            await self._cargar_alarmas_persistentes()


    # ==============================================
    # CAMBIAR ENTRE ACTIVAS E HISTORICO
    # ==============================================

    @rx.event
    def mostrar_alarmas_activas(self):

        self.vista_alarmas = "activas"

        self.mensaje_alarmas = ""


    @rx.event
    def mostrar_alarmas_historico(self):

        self.vista_alarmas = "historico"

        self.mensaje_alarmas = ""


    # ==============================================
    # CONTADORES PERSISTENTES
    # ==============================================

    @rx.var
    def total_alarmas_persistentes(self) -> int:

        return len(self.alarmas_activas)


    @rx.var
    def total_alarmas_sin_reconocer(self) -> int:

        return sum(
            1
            for alarma in self.alarmas_activas
            if alarma.get("status") == "active"
        )


    @rx.var
    def total_alarmas_reconocidas(self) -> int:

        return sum(
            1
            for alarma in self.alarmas_activas
            if alarma.get("status") == "acknowledged"
        )


    @rx.var
    def total_alarmas_resueltas(self) -> int:

        return len(self.alarmas_resueltas)


    # ==============================================
    # FORMATEAR FECHAS
    # ==============================================

    def _fecha_alarma(self, valor):

        if not valor:
            return "—"

        return str(valor).replace("T", " ", 1)


    # ==============================================
    # CALCULAR DURACION DE UNA ALARMA
    # ==============================================

    def _duracion_alarma(self, alarma):

        inicio = alarma.get("opened_at")

        fin = alarma.get("resolved_at")

        if not inicio or not fin:
            return "—"

        try:

            fecha_inicio = datetime.fromisoformat(
                str(inicio).replace("Z", "+00:00")
            )

            fecha_fin = datetime.fromisoformat(
                str(fin).replace("Z", "+00:00")
            )

            segundos = max(
                0,
                int(
                    (
                        fecha_fin - fecha_inicio
                    ).total_seconds()
                ),
            )

            dias, segundos = divmod(
                segundos,
                86400,
            )

            horas, segundos = divmod(
                segundos,
                3600,
            )

            minutos, segundos = divmod(
                segundos,
                60,
            )

            partes = []

            if dias:
                partes.append(f"{dias} d")

            if horas:
                partes.append(f"{horas} h")

            if minutos:
                partes.append(f"{minutos} min")

            partes.append(f"{segundos} s")

            return " ".join(partes)

        except (ValueError, TypeError):

            return "—"


    # ==============================================
    # PREPARAR DATOS PARA LA INTERFAZ
    # ==============================================

    def _preparar_alarma_persistente(self, alarma):

        nombres = {
            "humedad": "HUMEDAD",
            "temperatura": "TEMPERATURA",
            "viento": "VELOCIDAD DEL VIENTO",
            "luz": "RADIACIÓN SOLAR",
            "altura": "NIVEL DEL DEPÓSITO",
        }

        motivos = {
            "VALUE_NORMALIZED": (
                "Medición dentro de los límites"
            ),
            "THRESHOLD_CHANGED": (
                "Modificación del umbral"
            ),
            "THRESHOLD_DISABLED": (
                "Umbral desactivado"
            ),
        }

        tipo = str(
            alarma.get("sensor_type")
            or "sensor"
        )

        nombre = nombres.get(
            tipo,
            tipo.upper(),
        )

        alta = alarma.get("level") == "high"

        estado = alarma.get("status")

        reconocida = bool(
            alarma.get("acknowledged_at")
        )

        resuelta = estado == "resolved"

        unidad = str(
            alarma.get("unit") or ""
        )

        parcela = alarma.get("parcel_id")

        nombre_parcela = str(
            alarma.get("parcel_name") or ""
        )

        if parcela == 4 or (
            nombre_parcela.upper() == "EXTERIOR"
        ):

            ubicacion = "EXTERIOR"

        elif parcela is not None:

            ubicacion = f"FINCA {parcela}"

        else:

            ubicacion = (
                nombre_parcela
                or "SIN UBICACIÓN"
            )

        valor_inicial = self._formatear_valor(
            alarma.get("initial_value")
        )

        ultimo_valor = self._formatear_valor(
            alarma.get("last_value")
        )

        umbral_inicial = self._formatear_valor(
            alarma.get("threshold")
        )

        ultimo_umbral = self._formatear_valor(
            alarma.get("last_threshold")
        )

        usuario = str(
            alarma.get("acknowledged_username")
            or "—"
        )

        return {

            "id": int(alarma["id"]),

            "ubicacion": ubicacion,

            "sensor_id": str(
                alarma.get("sensor_id") or ""
            ),

            "titulo": (
                f"{nombre} - VALOR ALTO"
                if alta
                else f"{nombre} - VALOR BAJO"
            ),

            "alta": alta,

            "reconocida": reconocida,

            "resuelta": resuelta,

            "estado": (
                "RESUELTA"
                if resuelta
                else (
                    "RECONOCIDA"
                    if reconocida
                    else "SIN RECONOCER"
                )
            ),

            "valor_inicial": (
                f"{valor_inicial} {unidad}"
            ),

            "ultimo_valor": (
                f"{ultimo_valor} {unidad}"
            ),

            "umbral_inicial": (
                f"{umbral_inicial} {unidad}"
            ),

            "ultimo_umbral": (
                f"{ultimo_umbral} {unidad}"
            ),

            "fecha_medicion": self._fecha_alarma(
                alarma.get(
                    "last_measurement_timestamp"
                )
            ),

            "fecha_apertura": self._fecha_alarma(
                alarma.get("opened_at")
            ),

            "fecha_reconocimiento": (
                self._fecha_alarma(
                    alarma.get("acknowledged_at")
                )
            ),

            "usuario_reconocimiento": usuario,

            "fecha_resolucion": (
                self._fecha_alarma(
                    alarma.get("resolved_at")
                )
            ),

            "motivo_resolucion": motivos.get(
                alarma.get("resolution_reason"),
                "—",
            ),

            "duracion": self._duracion_alarma(
                alarma
            ),
        }


    @rx.var
    def alarmas_activas_visualizacion(self) -> list[dict]:

        return [
            self._preparar_alarma_persistente(alarma)
            for alarma in self.alarmas_activas
        ]


    @rx.var
    def alarmas_historico_visualizacion(self) -> list[dict]:

        return [
            self._preparar_alarma_persistente(alarma)
            for alarma in self.alarmas_resueltas
        ]


    # ==============================================
    # RECONOCER ALARMA
    # ==============================================

    @rx.event
    async def reconocer_alarma(self, alarma_id: int):

        self.error_alarmas = ""

        self.mensaje_alarmas = ""

        if not self._sesion_valida():
            return

        if not self.es_admin:
            return

        if not self.conectado:
            return

        if self.reconociendo_alarma:
            return

        if not any(
            alarma.get("id") == alarma_id
            and alarma.get("status") == "active"
            for alarma in self.alarmas_activas
        ):

            self.error_alarmas = (
                "La alarma ya no está disponible "
                "para su reconocimiento."
            )

            return

        self.reconociendo_alarma = True

        yield

        try:

            async with get_http_client() as client:

                response = await client.post(

                    f"{API_URL}/alarms/"
                    f"{alarma_id}/acknowledge",

                    headers=self._headers(),
                )

            if response.status_code == 401:

                self._limpiar_sesion()

                self.error_login = (
                    "Tu sesión ha caducado."
                )

                return

            if response.status_code == 403:

                self.error_alarmas = (
                    "No tienes permisos para "
                    "reconocer alarmas."
                )

                return

            if response.status_code in (404, 409):

                await self._cargar_alarmas_persistentes()

                self.error_alarmas = (
                    "La alarma ya no está disponible "
                    "o ha sido resuelta."
                )

                return

            if response.status_code != 200:

                self.error_alarmas = (
                    "No se ha podido reconocer "
                    "la alarma."
                )

                return

            await self._cargar_alarmas_persistentes()

            if not self.autenticado:
                return

            if self.alarmas_consultadas:

                self.mensaje_alarmas = (
                    "Alarma reconocida correctamente."
                )

            else:

                self.error_alarmas = (
                    "El reconocimiento se ha guardado, "
                    "pero no se ha podido actualizar "
                    "el listado."
                )

        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
        ):

            self.error_alarmas = (
                "Error de comunicación. "
                "No se ha podido confirmar "
                "el reconocimiento."
            )

        finally:

            self.reconociendo_alarma = False

    # ==============================================
    # ESTADO DEL SERVICIO DE ALARMAS
    # ==============================================

    servicio_alarmas: dict = {}

    servicio_alarmas_consultado: bool = False


    # ==============================================
    # CONSULTAR ESTADO DEL SERVICIO DE ALARMAS
    # ==============================================

    async def _cargar_estado_servicio_alarmas(self):

        if not self._sesion_valida():
            return

        if not self.conectado:

            self.servicio_alarmas = {}

            self.servicio_alarmas_consultado = False

            return

        try:

            async with get_http_client() as client:

                response = await client.get(

                    f"{API_URL}/services/alarms/status",

                    headers=self._headers(),
                )

            if response.status_code == 401:

                self._limpiar_sesion()

                self.error_login = (
                    "Tu sesión ha caducado."
                )

                return

            if response.status_code != 200:

                self.servicio_alarmas = {}

                self.servicio_alarmas_consultado = False

                return

            resultado = response.json()

            if not isinstance(resultado, dict):

                raise ValueError(
                    "Respuesta de servicio incorrecta"
                )

            self.servicio_alarmas = resultado

            self.servicio_alarmas_consultado = True

        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
            AttributeError,
        ):

            self.servicio_alarmas = {}

            self.servicio_alarmas_consultado = False


    # ==============================================
    # ESTADO REAL DEL MONITOR
    # ==============================================

    @rx.var
    def estado_monitor_alarmas(self) -> str:

        if not self.conectado:
            return "unknown"

        if not self.servicio_alarmas_consultado:
            return "unknown"

        return str(
            self.servicio_alarmas.get(
                "estado_real",
                "unknown",
            )
        )


    @rx.var
    def monitor_alarmas_operativo(self) -> bool:

        return (
            self.estado_monitor_alarmas == "running"
            and self.servicio_alarmas.get(
                "operativo"
            ) is True
        )


    @rx.var
    def texto_monitor_alarmas(self) -> str:

        estados = {

            "running": "MONITOR OPERATIVO",

            "starting": "MONITOR INICIANDO",

            "error": "ERROR EN MONITOR",

            "offline": "MONITOR SIN RESPUESTA",

            "stopped": "MONITOR DETENIDO",

            "unknown": "MONITOR DESCONOCIDO",
        }

        return estados.get(

            self.estado_monitor_alarmas,

            "MONITOR DESCONOCIDO",
        )


    @rx.var
    def descripcion_monitor_alarmas(self) -> str:

        estados = {

            "running": (
                "El servicio está evaluando "
                "los sensores correctamente."
            ),

            "starting": (
                "Esperando la primera evaluación."
            ),

            "error": (
                "La última evaluación de los "
                "sensores ha fallado."
            ),

            "offline": (
                "No se recibe una señal reciente "
                "del servicio de alarmas."
            ),

            "stopped": (
                "El servicio de monitorización "
                "está detenido."
            ),

            "unknown": (
                "No se puede confirmar el estado "
                "del servicio de alarmas."
            ),
        }

        return estados.get(

            self.estado_monitor_alarmas,

            estados["unknown"],
        )


    @rx.var
    def monitor_ultimo_heartbeat(self) -> str:

        return self._fecha_alarma(

            self.servicio_alarmas.get(
                "last_heartbeat"
            )
        )


    @rx.var
    def monitor_ultimo_exito(self) -> str:

        return self._fecha_alarma(

            self.servicio_alarmas.get(
                "last_success"
            )
        )


    @rx.var
    def monitor_ciclos_correctos(self) -> int:

        return int(

            self.servicio_alarmas.get(
                "successful_cycles"
            ) or 0
        )


    @rx.var
    def monitor_ciclos_fallidos(self) -> int:

        return int(

            self.servicio_alarmas.get(
                "failed_cycles"
            ) or 0
        )


    @rx.var
    def monitor_errores_consecutivos(self) -> int:

        return int(

            self.servicio_alarmas.get(
                "consecutive_errors"
            ) or 0
        )


    # ==============================================
    # EXPORTACION DE HISTORICOS A CSV
    # ==============================================

    def _texto_csv_seguro(self, valor):





        texto = str(

            valor if valor is not None else ""
        )













        # Evitar que Excel interprete textos
        # procedentes de la base de datos
        # como formulas ejecutables.

        if texto.lstrip().startswith(
            ("=", "+", "-", "@")
        ) or texto.startswith(
            ("\t", "\r", "\n")
        ):

            return "'" + texto

        return texto


    @rx.event
    def descargar_historico_csv(self):

        # ==========================================
        # COMPROBAR SESION Y DATOS
        # ==========================================

        if not self._sesion_valida():
            return

        if not self.autenticado:
            return

        if self.cargando_historico:
            return

        if not self.historico_consultado:
            return

        if not self.datos_historico:

            self.error_historico = (
                "No existen mediciones para exportar."
            )

            return

        # ==========================================
        # LOCALIZAR EL SENSOR SELECCIONADO
        # ==========================================

        tipos = {

            "Humedad del suelo": "humedad",

            "Temperatura": "temperatura",

            "Velocidad del viento": "viento",

            "Radiación solar": "luz",

            "Nivel del depósito": "altura",
        }

        tipo = tipos.get(

            self.sensor_historico,

            self.sensor_historico,
        )

        sensores = (
            self._sensores_disponibles_historico()
        )

        sensor = sensores.get(
            tipo,
            {},
        )

        sensor_id = str(
            sensor.get("id") or ""
        )

        if not sensor_id:

            self.error_historico = (
                "No se ha podido identificar "
                "el sensor seleccionado."
            )

            return

        # ==========================================
        # GENERAR CSV EN MEMORIA
        # ==========================================

        salida = io.StringIO(newline="")

        escritor = csv.writer(

            salida,

            delimiter=";",

            lineterminator="\r\n",

            quoting=csv.QUOTE_MINIMAL,
        )

        # Cabecera del documento.

        escritor.writerow([

            "Ubicación",

            "Código del sensor",

            "Sensor",

            "Fecha y hora",

            "Valor",

            "Unidad",
        ])

        # ==========================================
        # ESCRIBIR LAS MEDICIONES
        # ==========================================

        for registro in self.datos_historico:

            valor = registro.get("valor")

            if (
                not isinstance(valor, (int, float))
                or not math.isfinite(valor)
            ):

                continue

            # Coma decimal para Excel en español.

            valor_csv = str(valor).replace(
                ".",
                ",",
            )

            escritor.writerow([

                self._texto_csv_seguro(
                    self.ubicacion_historico
                ),

                self._texto_csv_seguro(
                    sensor_id
                ),

                self._texto_csv_seguro(
                    self.sensor_historico
                ),

                self._texto_csv_seguro(
                    registro.get("fecha")
                ),

                valor_csv,

                self._texto_csv_seguro(
                    self.unidad_historico
                ),
            ])

        # ==========================================
        # CODIFICACION COMPATIBLE CON EXCEL
        # ==========================================

        contenido = salida.getvalue().encode(
            "utf-8-sig"
        )

        salida.close()

        # ==========================================
        # GENERAR NOMBRE DEL ARCHIVO
        # ==========================================

        identificador = re.sub(

            r"[^a-zA-Z0-9_-]",

            "_",

            sensor_id,
        )[:80]

        nombre = (

            f"AGROTECH_"

            f"{identificador}_"

            f"{self.fecha_desde}_"

            f"{self.fecha_hasta}.csv"
        )

        # ==========================================
        # DESCARGAR ARCHIVO
        # ==========================================

        return rx.download(

            data=contenido,

            filename=nombre,
        )


    # ==============================================
    # ADAPTADORES PARA EL NUEVO DISEÑO
    # ==============================================

    hora_actual: str = ""
    temp_min_global: str = ""
    temp_max_global: str = ""
    hum_min_global: str = ""
    hum_max_global: str = ""

    mensaje_umbrales_globales: str = ""
    error_umbrales_globales: str = ""
    cargando_umbrales_globales: bool = False

    # Valores de diseño editables en la pantalla de umbrales.
    # Se mantienen solo en el estado de la interfaz hasta definir offsets.
    editor_nivel_deposito: str = "00,0"
    editor_humedad_minima: str = "00,0"
    editor_viento_maximo: str = "00,0"
    editor_luz_maxima: str = "0000"
    editor_temperatura_minima: str = "00,0"
    editor_hora_arranque: str = "00"
    editor_minuto_arranque: str = "00"
    editor_nivel_deposito_original: str = "00,0"
    editor_humedad_minima_original: str = "00,0"
    editor_viento_maximo_original: str = "00,0"
    editor_luz_maxima_original: str = "0000"
    editor_temperatura_minima_original: str = "00,0"
    editor_hora_arranque_original: str = "00"
    editor_minuto_arranque_original: str = "00"
    guardando_configuracion_plc: bool = False
    mensaje_configuracion_plc: str = ""
    error_configuracion_plc: str = ""

    @rx.var
    def configuracion_umbrales_modificada(self) -> bool:
        return (
            self.editor_nivel_deposito != self.editor_nivel_deposito_original
            or self.editor_humedad_minima != self.editor_humedad_minima_original
            or self.editor_viento_maximo != self.editor_viento_maximo_original
            or self.editor_luz_maxima != self.editor_luz_maxima_original
            or self.editor_temperatura_minima != self.editor_temperatura_minima_original
            or self.editor_hora_arranque != self.editor_hora_arranque_original
            or self.editor_minuto_arranque != self.editor_minuto_arranque_original
        )

    def _aplicar_configuracion_plc(self, valores: dict):
        campos = {
            "nivel_deposito": ("nivel_minimo_deposito", True),
            "humedad_minima": ("humedad_minima_riego", True),
            "viento_maximo": ("viento_maximo", True),
            "luz_maxima": ("luz_maxima", False),
            "temperatura_minima": ("temperatura_minima", True),
            "hora_arranque": ("horario_hora", None),
            "minuto_arranque": ("horario_minuto", None),
        }
        for campo, (clave, decimal) in campos.items():
            valor = valores[clave]
            texto = (
                f"{float(valor):04.1f}".replace(".", ",")
                if decimal is True
                else f"{int(round(valor)):04d}"
                if decimal is False
                else f"{int(valor):02d}"
            )
            setattr(self, f"editor_{campo}", texto)
            setattr(self, f"editor_{campo}_original", texto)

    @rx.event
    def set_editor_nivel_deposito(self, value: str):
        self.editor_nivel_deposito = value
        self.error_configuracion_plc = ""
        self.mensaje_configuracion_plc = ""

    @rx.event
    def set_editor_humedad_minima(self, value: str):
        self.editor_humedad_minima = value
        self.error_configuracion_plc = ""
        self.mensaje_configuracion_plc = ""

    @rx.event
    def set_editor_viento_maximo(self, value: str):
        self.editor_viento_maximo = value
        self.error_configuracion_plc = ""
        self.mensaje_configuracion_plc = ""

    @rx.event
    def set_editor_luz_maxima(self, value: str):
        self.editor_luz_maxima = value
        self.error_configuracion_plc = ""
        self.mensaje_configuracion_plc = ""

    @rx.event
    def set_editor_temperatura_minima(self, value: str):
        self.editor_temperatura_minima = value
        self.error_configuracion_plc = ""
        self.mensaje_configuracion_plc = ""

    @rx.event
    def set_editor_hora_arranque(self, value: str):
        self.editor_hora_arranque = value
        self.error_configuracion_plc = ""
        self.mensaje_configuracion_plc = ""

    @rx.event
    def set_editor_minuto_arranque(self, value: str):
        self.editor_minuto_arranque = value
        self.error_configuracion_plc = ""
        self.mensaje_configuracion_plc = ""

    @rx.event
    def ajustar_valor_umbral_demo(self, campo: str, direccion: int):
        valores = {
            "deposito": ("editor_nivel_deposito", 0.1, 0, 100, 1),
            "humedad": ("editor_humedad_minima", 0.1, 0, 100, 1),
            "viento": ("editor_viento_maximo", 0.1, 0, 30, 1),
            "luz": ("editor_luz_maxima", 1, 0, 1800, 0),
            "temperatura": ("editor_temperatura_minima", 0.1, 0, 100, 1),
        }

        if campo in ("hora", "minuto"):
            atributo = (
                "editor_hora_arranque"
                if campo == "hora"
                else "editor_minuto_arranque"
            )
            limite = 24 if campo == "hora" else 60
            try:
                actual = int(getattr(self, atributo))
            except (TypeError, ValueError):
                actual = 0
            setattr(self, atributo, f"{(actual + direccion) % limite:02d}")
            return

        configuracion = valores.get(campo)
        if configuracion is None:
            return

        atributo, paso, minimo, maximo, decimales = configuracion
        try:
            actual = float(getattr(self, atributo).replace(",", "."))
        except (TypeError, ValueError):
            actual = 0.0

        nuevo = min(maximo, max(minimo, actual + direccion * paso))
        if decimales:
            texto = f"{nuevo:04.1f}".replace(".", ",")
        else:
            texto = f"{int(round(nuevo)):04d}"
        setattr(self, atributo, texto)
        self.error_configuracion_plc = ""
        self.mensaje_configuracion_plc = ""

    @rx.var
    def fincas_principales(self) -> list[dict]:
        resultado = []

        for finca in self.fincas:
            sensores = finca.get("sensors") or {}
            temperatura = sensores.get("temperatura") or {}
            humedad = sensores.get("humedad") or {}

            finca_id_int = int(finca["id"])
            abierta = bool(
                self.valvulas_fincas.get(
                    str(finca_id_int),
                    finca.get("valvula_abierta", False),
                )
            )

            resultado.append({
                "id": finca_id_int,
                "display_name": f"Finca {finca_id_int}",
                "valvula_abierta": abierta,
                "color_valvula": "#22C55E" if abierta else "#334155",
                "temperatura_valor": self._formatear_valor(temperatura.get("value")),
                "temperatura_unit": str(temperatura.get("unit") or "°C"),
                "humedad_valor": self._formatear_valor(humedad.get("value")),
                "humedad_unit": str(humedad.get("unit") or "%"),
            })

        return resultado

    @rx.var
    def anemometro_valor(self) -> str:
        return self.velocidad_viento

    @rx.var
    def radiacion_valor(self) -> str:
        return self.radiacion_solar

    @rx.var
    def valvula_general_abierta(self) -> bool:
        return self.valvula_general

    @rx.var
    def estado_principal(self) -> str:
        return self.estado_sistema

    @rx.event
    async def toggle_valvula_finca(self, finca_id: int):
        finca = next(
            (f for f in self.fincas if f.get("id") == finca_id),
            None,
        )

        if finca is None:
            self.error_control = "No tienes acceso a esta finca."
            return

        await self._controlar_valvula_finca(finca_id)

    @rx.event
    async def toggle_emergencia(self):
        await self._ejecutar_en_plc(toggle_emergencia_permiso)

    @rx.event
    async def activar_modo_manual(self):
        await self._solicitar_modo_plc("manual")

    @rx.event
    async def activar_modo_automatico(self):
        await self._solicitar_modo_plc("automatico")

    # ==============================================
    # FORMULARIO DE UMBRALES CONJUNTOS
    # ==============================================

    @rx.event
    def set_temp_min_global(self, value: str):
        if self.es_admin:
            self.temp_min_global = value
            self.mensaje_umbrales_globales = ""

    @rx.event
    def set_temp_max_global(self, value: str):
        if self.es_admin:
            self.temp_max_global = value
            self.mensaje_umbrales_globales = ""

    @rx.event
    def set_hum_min_global(self, value: str):
        if self.es_admin:
            self.hum_min_global = value
            self.mensaje_umbrales_globales = ""

    @rx.event
    def set_hum_max_global(self, value: str):
        if self.es_admin:
            self.hum_max_global = value
            self.mensaje_umbrales_globales = ""

    def _cargar_umbrales_globales_desde_dashboard(self):
        diferencias = False
        for tipo, prefijo in (("temperatura", "temp"), ("humedad", "hum")):
            sensores = [
                (finca.get("sensors") or {}).get(tipo) or {}
                for finca in self.fincas
            ]

            for campo, sufijo in (("threshold_low", "min"), ("threshold_high", "max")):
                valores = [sensor.get(campo) for sensor in sensores]
                texto = ""

                if valores and all(sensor.get("id") for sensor in sensores):
                    if all(valor == valores[0] for valor in valores):
                        if valores[0] is not None:
                            texto = self._formatear_valor(valores[0])
                    else:
                        diferencias = True

                setattr(self, f"{prefijo}_{sufijo}_global", texto)

        if diferencias:
            self.error_umbrales_globales = (
                "Los límites actuales difieren entre fincas. "
                "Los campos comunes se muestran únicamente cuando coinciden."
            )

    @rx.event
    def cargar_umbrales_globales_desde_dashboard(self):
        if self.es_admin:
            self._cargar_umbrales_globales_desde_dashboard()

    @rx.event
    async def guardar_umbrales_globales(self):

        if not self._sesion_valida():
            return

        if not self.es_admin:
            return

        if self.cargando_umbrales_globales:
            return

        self.mensaje_umbrales_globales = ""
        self.error_umbrales_globales = ""

        if not self.conectado:
            self.error_umbrales_globales = (
                "No hay conexión con el servidor."
            )
            return

        try:

            temp_min = self._convertir_umbral(
                self.temp_min_global
            )

            temp_max = self._convertir_umbral(
                self.temp_max_global
            )

            hum_min = self._convertir_umbral(
                self.hum_min_global
            )

            hum_max = self._convertir_umbral(
                self.hum_max_global
            )

            if (
                temp_min is not None
                and temp_max is not None
                and temp_min >= temp_max
            ):
                raise ValueError(
                    "El mínimo de temperatura debe "
                    "ser menor que el máximo."
                )

            if (
                hum_min is not None
                and hum_max is not None
                and hum_min >= hum_max
            ):
                raise ValueError(
                    "El mínimo de humedad debe "
                    "ser menor que el máximo."
                )

            for valor in (hum_min, hum_max):

                if valor is not None and not 0 <= valor <= 100:

                    raise ValueError(
                        "La humedad debe estar entre 0 y 100."
                    )

        except ValueError as error:

            self.error_umbrales_globales = str(error)

            return

        payload = {
            "temp_min": temp_min,
            "temp_max": temp_max,
            "hum_min": hum_min,
            "hum_max": hum_max,
        }

        self.cargando_umbrales_globales = True

        yield

        try:

            async with get_http_client() as client:

                response = await client.patch(
                    f"{API_URL}/thresholds/global",
                    headers=self._headers(),
                    json=payload,
                )

            if response.status_code == 401:

                self._limpiar_sesion()

                self.error_login = (
                    "Tu sesión ha caducado."
                )

                return

            if response.status_code == 403:

                self.error_umbrales_globales = (
                    "No tienes permisos de administración."
                )

                return

            if response.status_code != 200:

                detalle = response.json().get("detail")

                self.error_umbrales_globales = (
                    detalle
                    if isinstance(detalle, str)
                    else "No se han podido guardar los umbrales."
                )

                return

            await self._cargar_dashboard()

            if not self.autenticado:
                return

            if not self.conectado:

                self.error_umbrales_globales = (
                    "Umbrales guardados, pero no se ha "
                    "podido actualizar la pantalla."
                )

                return

            self.mensaje_umbrales_globales = (
                "Umbrales globales guardados "
                "correctamente para las 3 fincas."
            )

        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
            AttributeError,
        ):

            self.error_umbrales_globales = (
                "Error de comunicación. No se ha podido "
                "confirmar el resultado del guardado."
            )

        finally:

            self.cargando_umbrales_globales = False
