import os
import time
import math

import httpx
import reflex as rx
from datetime import date, datetime, timedelta
from urllib.parse import quote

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

            self.ultima_actualizacion = time.strftime(
                "%H:%M:%S"
            )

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

        await self._actualizar_mediciones()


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

        ubicaciones = self.ubicaciones_umbrales

        self.ubicacion_umbrales = (
            ubicaciones[0]
            if ubicaciones
            else ""
        )

        sensores = self.sensores_umbrales

        self.sensor_umbrales = (
            sensores[0]
            if sensores
            else ""
        )

        self._cargar_umbrales_sensor()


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
    def ir_alarmas(self):

        if not self._sesion_valida():
            return

        self.pantalla = "alarmas"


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
