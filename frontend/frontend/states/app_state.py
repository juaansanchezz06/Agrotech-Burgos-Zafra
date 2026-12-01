import os
import time
import math
import httpx
import reflex as rx
from datetime import date, datetime, timedelta
from urllib.parse import quote
import csv
import io
import re

# ==================================================
# CONFIGURACION DE FASTAPI
# ==================================================

API_URL = os.getenv(
    "AGROTECH_API_URL",
    "http://127.0.0.1:8000/api",
).rstrip("/")

REQUEST_TIMEOUT = 10.0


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

    emergencia_fecha: str = ""

    rearme_fecha: str = ""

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

        return self._formatear_valor(

            self.finca_actual
            .get("sensors", {})
            .get("humedad", {})
            .get("value")

        )


    @rx.var
    def temperatura_actual(self) -> str:

        return self._formatear_valor(

            self.finca_actual
            .get("sensors", {})
            .get("temperatura", {})
            .get("value")

        )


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

        return self._formatear_valor(

            self.sistema
            .get("altura", {})
            .get("value")

        )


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

        self._actualizacion_en_curso = False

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

        self.modo_automatico = True

        self.valvula_general = False

        self.valvulas_fincas = {}

        self.pantalla = "principal"

        self.finca_seleccionada = 0

        self.emergencia_activa = False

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

            async with httpx.AsyncClient(
                timeout=REQUEST_TIMEOUT,
                follow_redirects=False,
                trust_env=False,
            ) as client:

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

            async with httpx.AsyncClient(
                timeout=REQUEST_TIMEOUT,
                follow_redirects=False,
                trust_env=False,
            ) as client:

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

            self.fincas = data.get(
                "fincas",
                [],
            )

            self.sistema = data.get(
                "sistema",
                {},
            )

            self.alertas = data.get(
                "alertas",
                [],
            )

            control = data.get(
                "control",
                {},
            )

            self.emergencia_activa = bool(
                control.get(
                    "emergencia_activa",
                    False,
                )
            )

            self.emergencia_fecha = str(
                control.get("emergencia_fecha")
                or ""
            )

            self.rearme_fecha = str(
                control.get("rearme_fecha")
                or ""
            )


            self.simulado = True

            self.en_marcha = bool(
                control.get("en_marcha", False)
            )

            self.modo_automatico = bool(
                control.get("modo_automatico", True)
            )

            self.valvula_general = bool(
                control.get("valvula_general", False)
            )

            self.valvulas_fincas = {

                str(key): bool(value)

                for key, value in control.get(
                    "valvulas_fincas",
                    {},
                ).items()

            }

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

        if self.autenticado:

            await self._actualizar_mediciones()

            if not self.autenticado:
                return

            await self._cargar_estado_servicio_alarmas()

            if (
                self.autenticado
                and self.pantalla == "alarmas"
                and not self.reconociendo_alarma
            ):

                await self._cargar_alarmas_persistentes()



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

        return (
            self.finca_actual
            .get("sensors", {})
            .get("humedad", {})
        )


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

        value = (
            self.sistema
            .get("altura", {})
            .get("value")
        )

        return (
            isinstance(value, (int, float))
            and math.isfinite(value)
            and 0 <= value <= 100
        )


    @rx.var
    def deposito_porcentaje(self) -> str:

        if not self.deposito_tiene_datos:

            return "0%"

        value = (
            self.sistema
            .get("altura", {})
            .get("value")
        )

        return f"{value}%"


    @rx.var
    def deposito_ultima_medicion(self) -> str:

        return str(
            self.sistema
            .get("altura", {})
            .get("last_update")
            or "Sin mediciones"
        )


    @rx.var
    def flujo_general_simulado(self) -> bool:

        return (
            self.conectado
            and self.en_marcha
            and self.valvula_general
            and any(self.valvulas_fincas.values())
        )

    # ==============================================
    # CONTROL SCADA SIMULADO
    # ==============================================

    async def _enviar_control(self, payload: dict):

        self.error_control = ""

        if not self._sesion_valida():
            return

        if not self.autenticado or self.rol != "admin":

            self.error_control = (
                "No tienes permisos para controlar el sistema."
            )

            return

        if not self.conectado:

            self.error_control = (
                "No hay conexión con el servidor."
            )

            return

        try:

            async with httpx.AsyncClient(
                timeout=REQUEST_TIMEOUT,
                follow_redirects=False,
                trust_env=False,
            ) as client:

                response = await client.post(

                    f"{API_URL}/dashboard/control",

                    headers=self._headers(),

                    json=payload,
                )

            if response.status_code == 401:

                self._limpiar_sesion()

                self.error_login = (
                    "Tu sesión ha caducado. "
                    "Vuelve a iniciar sesión."
                )

                return

            if response.status_code == 403:

                self.error_control = (
                    "No tienes permisos para esta operación."
                )

                return

            if response.status_code != 200:

                self.error_control = (
                    "El servidor ha rechazado la orden."
                )

                await self._cargar_dashboard()
                
                if self.autenticado:

                    await self._cargar_estado_servicio_alarmas()

                return

            # Consultar el estado confirmado por el servidor.

            await self._cargar_dashboard()

            if not self.conectado:

                self.error_control = (
                    "Orden enviada, pero no se ha podido "
                    "verificar el estado resultante."
                )

        except (
            httpx.HTTPError,
            ValueError,
            TypeError,
        ):

            self.conectado = False

            self.error_control = (
                "Error de comunicación. "
                "No se puede confirmar el resultado de la orden."
            )


    # ==============================================
    # MARCHA
    # ==============================================

    @rx.event
    async def activar_marcha(self):

        await self._enviar_control({

            "en_marcha": True,

        })


    # ==============================================
    # PARO
    # ==============================================

    @rx.event
    async def activar_paro(self):

        await self._enviar_control({

            "en_marcha": False,

        })


    # ==============================================
    # MODO MANUAL
    # ==============================================

    @rx.event
    async def activar_manual(self):

        await self._enviar_control({

            "modo_automatico": False,

        })


    # ==============================================
    # MODO AUTOMATICO
    # ==============================================

    @rx.event
    async def activar_automatico(self):

        await self._enviar_control({

            "modo_automatico": True,

        })

    # ==============================================
    # PERMISOS DE CONTROL DE VALVULAS
    # ==============================================

    @rx.var
    def puede_controlar_general(self) -> bool:

        return (
            self.es_admin
            and self.conectado
            and self.en_marcha
            and not self.modo_automatico
            and not self.emergencia_activa
        )



    @rx.var
    def puede_controlar_fincas(self) -> bool:

        return (
            self.puede_controlar_general
            and self.valvula_general
        )


    # ==============================================
    # CONTROL DE VALVULA GENERAL
    # ==============================================

    @rx.event
    async def controlar_valvula_general(
        self,
        abierta: bool,
    ):

        if not self.puede_controlar_general:

            self.error_control = (
                "El sistema debe estar en marcha "
                "y en modo manual."
            )

            return

        await self._enviar_control({

            "valvula_general": abierta,

        })


    # ==============================================
    # CONTROL DE VALVULAS DE FINCAS
    # ==============================================

    @rx.event
    async def controlar_valvula_finca(
        self,
        finca_id: int,
        abierta: bool,
    ):

        if not self.puede_controlar_fincas:

            self.error_control = (
                "El sistema debe estar en marcha, "
                "en modo manual y con la válvula "
                "general abierta."
            )

            return

        ids_permitidos = {
            finca.get("id")
            for finca in self.fincas
        }

        if finca_id not in ids_permitidos:

            self.error_control = (
                "No tienes acceso a esta finca."
            )

            return

        await self._enviar_control({

            "parcel_id": finca_id,

            "valvula_abierta": abierta,

        })

    # ==============================================
    # ACTIVACION DE EMERGENCIA SIMULADA
    # ==============================================

    @rx.event
    async def activar_emergencia(self):

        await self._enviar_control({

            "emergencia": True,

        })


    # ==============================================
    # REARME DEL SISTEMA SIMULADO
    # ==============================================

    @rx.event
    async def rearmar_sistema(self):

        if not self.emergencia_activa:

            return

        await self._enviar_control({

            "rearme": True,

        })

    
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

            async with httpx.AsyncClient(
                timeout=REQUEST_TIMEOUT,
                follow_redirects=False,
                trust_env=False,
            ) as client:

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
    def ir_umbrales(self):

        if not self._sesion_valida():
            return

        if not self.es_admin:
            return

        self.pantalla = "umbrales"

        self.mensaje_umbrales_globales = ""

        self.error_umbrales_globales = ""

        self.cargar_umbrales_globales_desde_dashboard()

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

            async with httpx.AsyncClient(
                timeout=REQUEST_TIMEOUT,
                follow_redirects=False,
                trust_env=False,
            ) as client:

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

    async def _cargar_alarmas_persistentes(self):

        if not self._sesion_valida():
            return

        if self.cargando_alarmas:
            return

        self.cargando_alarmas = True

        self.error_alarmas = ""

        try:

            async with httpx.AsyncClient(
                timeout=REQUEST_TIMEOUT,
                follow_redirects=False,
                trust_env=False,
            ) as client:

                respuesta_activas = await client.get(
                    f"{API_URL}/alarms",
                    headers=self._headers(),
                    params={
                        "estado": "activas",
                        "limit": 500,
                    },
                )

                respuesta_resueltas = await client.get(
                    f"{API_URL}/alarms",
                    headers=self._headers(),
                    params={
                        "estado": "resueltas",
                        "limit": 100,
                    },
                )

            if (
                respuesta_activas.status_code == 401
                or respuesta_resueltas.status_code == 401
            ):

                self._limpiar_sesion()

                self.error_login = (
                    "Tu sesión ha caducado."
                )

                return

            if (
                respuesta_activas.status_code != 200
                or respuesta_resueltas.status_code != 200
            ):

                self.alarmas_consultadas = False

                self.error_alarmas = (
                    "No se han podido recuperar "
                    "las alarmas almacenadas."
                )

                return

            activas = respuesta_activas.json()

            resueltas = respuesta_resueltas.json()

            if (
                not isinstance(activas, list)
                or not isinstance(resueltas, list)
            ):

                raise ValueError(
                    "Respuesta de alarmas incorrecta"
                )

            self.alarmas_activas = activas

            self.alarmas_resueltas = resueltas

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

            async with httpx.AsyncClient(
                timeout=REQUEST_TIMEOUT,
                follow_redirects=False,
                trust_env=False,
            ) as client:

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

            async with httpx.AsyncClient(
                timeout=REQUEST_TIMEOUT,
                follow_redirects=False,
                trust_env=False,
            ) as client:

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
    # ==========================================================
    # ESTADO GENERAL NUEVO PARA LA PANTALLA PRINCIPAL / UMBRALES
    # ==========================================================

    hora_actual: str = datetime.now().strftime("%H:%M:%S")

    temp_min_global: str = ""
    temp_max_global: str = ""
    hum_min_global: str = ""
    hum_max_global: str = ""

    mensaje_umbrales_globales: str = ""
    error_umbrales_globales: str = ""
    cargando_umbrales_globales: bool = False

    vista_actual: str = "principal"
    finca_actual_id: int = 1

    # ----------------------------------------------------------
    # HELPERS
    # ----------------------------------------------------------

    def _api_base_url(self) -> str:
        return (
            os.getenv("BACKEND_API_URL")
            or os.getenv("API_URL")
            or "http://127.0.0.1:8000"
        )

    def _auth_headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        token = getattr(self, "token", "")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _parcel_is_system(self, finca: dict) -> bool:
        nombre = str(finca.get("name", "")).strip().upper()
        return nombre in {"EXTERIOR", "EXTERIOR_PARCELAS", "SISTEMA"}

    def _sensor_value(self, sensor: dict, default="--"):
        if not sensor:
            return default
        value = sensor.get("value", None)
        if value is None:
            return default
        try:
            if float(value).is_integer():
                return str(int(float(value)))
            return f"{float(value):.1f}".replace(".", ",")
        except Exception:
            return str(value)

    def _sensor_unit(self, sensor: dict, default=""):
        if not sensor:
            return default
        return str(sensor.get("unit", default) or default)

    def _control_map(self) -> dict:
        control = getattr(self, "control", {}) or {}
        return dict(control.get("valvulas_fincas") or {})

    def _update_local_finca_valve(self, finca_id: int, abierta: bool):
        fincas_actuales = list(getattr(self, "fincas", []) or [])
        nuevas = []
        for finca in fincas_actuales:
            if int(finca.get("id", 0)) == int(finca_id):
                finca_nueva = dict(finca)
                finca_nueva["valvula_abierta"] = abierta
                nuevas.append(finca_nueva)
            else:
                nuevas.append(finca)
        self.fincas = nuevas

    def _post_control_to_backend(self):
        payload = {
            "simulado": True,
            "en_marcha": bool((self.control or {}).get("en_marcha", False)),
            "modo_automatico": bool((self.control or {}).get("modo_automatico", True)),
            "valvula_general": bool((self.control or {}).get("valvula_general", False)),
            "valvulas_fincas": dict((self.control or {}).get("valvulas_fincas", {})),
            "emergencia_activa": bool((self.control or {}).get("emergencia_activa", False)),
        }

        try:
            response = httpx.post(
                f"{self._api_base_url()}/api/dashboard/control",
                json=payload,
                headers=self._auth_headers(),
                timeout=20.0,
            )
            if response.status_code not in (200, 201):
                # No lanzamos excepción fuerte para no romper la UI.
                pass
        except Exception:
            pass

    def _patch_threshold(self, sensor_id: str, low_value, high_value):
        body = {
            "threshold_low": low_value,
            "threshold_high": high_value,
        }

        response = httpx.patch(
            f"{self._api_base_url()}/api/sensors/{sensor_id}/thresholds",
            json=body,
            headers=self._auth_headers(),
            timeout=20.0,
        )
        response.raise_for_status()

    def _safe_float_or_none(self, value):
        if value is None:
            return None
        texto = str(value).strip().replace(",", ".")
        if texto == "":
            return None
        return float(texto)

    def _ids_sensores_tipo_fincas(self, tipo: str) -> list[str]:
        ids = []
        for finca in list(getattr(self, "fincas", []) or []):
            if self._parcel_is_system(finca):
                continue
            sensores = finca.get("sensors", {}) or {}
            sensor = sensores.get(tipo) or {}
            sensor_id = sensor.get("id")
            if sensor_id:
                ids.append(str(sensor_id))
        return ids

    # ----------------------------------------------------------
    # VISTA / NAVEGACIÓN
    # ----------------------------------------------------------

    @rx.event
    def cambiar_vista(self, vista: str, finca_id: int | None = None):
        self.vista_actual = vista
        if finca_id is not None:
            self.finca_actual_id = int(finca_id)
        self.hora_actual = datetime.now().strftime("%H:%M:%S")

    # ----------------------------------------------------------
    # HORA
    # ----------------------------------------------------------

    @rx.event
    def actualizar_hora(self):
        self.hora_actual = datetime.now().strftime("%H:%M:%S")

    # ----------------------------------------------------------
    # VARS DERIVADAS PARA LA UI
    # ----------------------------------------------------------

    @rx.var
    def fincas_principales(self) -> list[dict]:
        salida = []

        control_map = self._control_map()

        for finca in list(getattr(self, "fincas", []) or []):
            if self._parcel_is_system(finca):
                continue

            finca_id = int(finca.get("id", 0))
            sensores = finca.get("sensors", {}) or {}
            sensor_temp = sensores.get("temperatura") or {}
            sensor_hum = sensores.get("humedad") or {}

            abierta_backend = bool(finca.get("valvula_abierta", False))
            abierta_control = bool(
                control_map.get(str(finca_id), control_map.get(finca_id, False))
            )
            abierta = abierta_backend or abierta_control

            salida.append(
                {
                    "id": finca_id,
                    "display_name": f"Finca {finca_id}",
                    "valvula_abierta": abierta,
                    "temperatura_valor": self._sensor_value(sensor_temp),
                    "temperatura_unit": self._sensor_unit(sensor_temp, "°C"),
                    "humedad_valor": self._sensor_value(sensor_hum),
                    "humedad_unit": self._sensor_unit(sensor_hum, "% HR"),
                }
            )

        return salida

    @rx.var
    def anemometro_valor(self) -> str:
        for finca in list(getattr(self, "fincas", []) or []):
            if self._parcel_is_system(finca):
                sensor = (finca.get("sensors", {}) or {}).get("viento") or {}
                return self._sensor_value(sensor)
        return "--"

    @rx.var
    def radiacion_valor(self) -> str:
        for finca in list(getattr(self, "fincas", []) or []):
            if self._parcel_is_system(finca):
                sensor = (finca.get("sensors", {}) or {}).get("luz") or {}
                return self._sensor_value(sensor)
        return "--"

    @rx.var
    def valvula_general_abierta(self) -> bool:
        control_map = self._control_map()
        return any(bool(v) for v in control_map.values())

    @rx.var
    def emergencia_activa(self) -> bool:
        return bool((getattr(self, "control", {}) or {}).get("emergencia_activa", False))

    @rx.var
    def en_marcha(self) -> bool:
        control = getattr(self, "control", {}) or {}
        return bool(control.get("en_marcha", False))

    @rx.var
    def modo_automatico(self) -> bool:
        control = getattr(self, "control", {}) or {}
        return bool(control.get("modo_automatico", True))

    @rx.var
    def estado_principal(self) -> str:
        return "EN MARCHA" if self.en_marcha else "PARADO"

    # ----------------------------------------------------------
    # CONTROL SCADA PRINCIPAL
    # ----------------------------------------------------------

    @rx.event
    def toggle_valvula_finca(self, finca_id: int):
        control = dict(getattr(self, "control", {}) or {})
        mapa = dict(control.get("valvulas_fincas") or {})

        clave = str(int(finca_id))
        actual = bool(mapa.get(clave, False))
        nuevo = not actual

        # IMPORTANTE:
        # ahora la finca se puede activar aunque la válvula general esté cerrada.
        mapa[clave] = nuevo

        alguna_abierta = any(bool(v) for v in mapa.values())

        control["valvulas_fincas"] = mapa
        control["valvula_general"] = alguna_abierta
        control["en_marcha"] = alguna_abierta

        self.control = control
        self._update_local_finca_valve(finca_id=int(finca_id), abierta=nuevo)
        self.hora_actual = datetime.now().strftime("%H:%M:%S")

        self._post_control_to_backend()

    @rx.event
    def toggle_emergencia(self):
        control = dict(getattr(self, "control", {}) or {})
        activa = bool(control.get("emergencia_activa", False))

        if not activa:
            # Activar emergencia: cerrar todo.
            control["emergencia_activa"] = True
            control["en_marcha"] = False
            control["valvula_general"] = False

            mapa = dict(control.get("valvulas_fincas") or {})
            for key in list(mapa.keys()):
                mapa[key] = False
            control["valvulas_fincas"] = mapa

            self.control = control

            fincas_actuales = list(getattr(self, "fincas", []) or [])
            nuevas = []
            for finca in fincas_actuales:
                finca_nueva = dict(finca)
                finca_nueva["valvula_abierta"] = False
                nuevas.append(finca_nueva)
            self.fincas = nuevas

        else:
            # El mismo botón hace de rearme.
            control["emergencia_activa"] = False
            self.control = control

        self.hora_actual = datetime.now().strftime("%H:%M:%S")
        self._post_control_to_backend()

    @rx.event
    def activar_marcha(self):
        control = dict(getattr(self, "control", {}) or {})
        control["en_marcha"] = True
        self.control = control
        self.hora_actual = datetime.now().strftime("%H:%M:%S")
        self._post_control_to_backend()

    @rx.event
    def activar_paro(self):
        control = dict(getattr(self, "control", {}) or {})
        control["en_marcha"] = False
        control["valvula_general"] = False

        mapa = dict(control.get("valvulas_fincas") or {})
        for key in list(mapa.keys()):
            mapa[key] = False
        control["valvulas_fincas"] = mapa
        self.control = control

        fincas_actuales = list(getattr(self, "fincas", []) or [])
        nuevas = []
        for finca in fincas_actuales:
            finca_nueva = dict(finca)
            finca_nueva["valvula_abierta"] = False
            nuevas.append(finca_nueva)
        self.fincas = nuevas

        self.hora_actual = datetime.now().strftime("%H:%M:%S")
        self._post_control_to_backend()

    @rx.event
    def activar_modo_manual(self):
        control = dict(getattr(self, "control", {}) or {})
        control["modo_automatico"] = False
        self.control = control
        self.hora_actual = datetime.now().strftime("%H:%M:%S")
        self._post_control_to_backend()

    @rx.event
    def activar_modo_automatico(self):
        control = dict(getattr(self, "control", {}) or {})
        control["modo_automatico"] = True
        self.control = control
        self.hora_actual = datetime.now().strftime("%H:%M:%S")
        self._post_control_to_backend()

    # ----------------------------------------------------------
    # INPUTS UMBRALES GLOBALES
    # ----------------------------------------------------------

    @rx.event
    def set_temp_min_global(self, value: str):
        self.temp_min_global = value

    @rx.event
    def set_temp_max_global(self, value: str):
        self.temp_max_global = value

    @rx.event
    def set_hum_min_global(self, value: str):
        self.hum_min_global = value

    @rx.event
    def set_hum_max_global(self, value: str):
        self.hum_max_global = value

    # ----------------------------------------------------------
    # CARGAR UMBRALES GLOBALES DESDE DASHBOARD
    # ----------------------------------------------------------

    @rx.event
    def cargar_umbrales_globales_desde_dashboard(self):
        try:
            fincas = list(getattr(self, "fincas", []) or [])
            for finca in fincas:
                if self._parcel_is_system(finca):
                    continue

                sensores = finca.get("sensors", {}) or {}
                temp = sensores.get("temperatura") or {}
                hum = sensores.get("humedad") or {}

                t_low = temp.get("threshold_low", None)
                t_high = temp.get("threshold_high", None)
                h_low = hum.get("threshold_low", None)
                h_high = hum.get("threshold_high", None)

                self.temp_min_global = "" if t_low is None else str(t_low).replace(".", ",")
                self.temp_max_global = "" if t_high is None else str(t_high).replace(".", ",")
                self.hum_min_global = "" if h_low is None else str(h_low).replace(".", ",")
                self.hum_max_global = "" if h_high is None else str(h_high).replace(".", ",")
                break
        except Exception:
            pass

    # ----------------------------------------------------------
    # GUARDAR UMBRALES GLOBALES
    # ----------------------------------------------------------

    @rx.event
    def guardar_umbrales_globales(self):
        self.cargando_umbrales_globales = True
        self.mensaje_umbrales_globales = ""
        self.error_umbrales_globales = ""

        try:
            t_low = self._safe_float_or_none(self.temp_min_global)
            t_high = self._safe_float_or_none(self.temp_max_global)
            h_low = self._safe_float_or_none(self.hum_min_global)
            h_high = self._safe_float_or_none(self.hum_max_global)

            if t_low is not None and t_high is not None and t_low > t_high:
                raise ValueError("El mínimo de temperatura no puede ser mayor que el máximo.")

            if h_low is not None and h_high is not None and h_low > h_high:
                raise ValueError("El mínimo de humedad no puede ser mayor que el máximo.")

            # Aplicar a las 3 fincas
            temp_ids = self._ids_sensores_tipo_fincas("temperatura")
            hum_ids = self._ids_sensores_tipo_fincas("humedad")

            for sensor_id in temp_ids:
                self._patch_threshold(sensor_id, t_low, t_high)

            for sensor_id in hum_ids:
                self._patch_threshold(sensor_id, h_low, h_high)

            self.mensaje_umbrales_globales = (
                "Umbrales globales guardados correctamente para las 3 fincas."
            )

        except Exception as error:
            self.error_umbrales_globales = str(error)

        finally:
            self.cargando_umbrales_globales = False
            self.hora_actual = datetime.now().strftime("%H:%M:%S")