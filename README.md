
# II Reto Agrotech 

## Proyecto: Sistema Inteligente de Riego y Monitorización

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Reflex](https://img.shields.io/badge/Reflex-0.4.0+-green.svg)](https://reflex.dev/)
[![PLC Siemens](https://img.shields.io/badge/PLC-Siemens%20S7-009999.svg)](https://new.siemens.com)
[![II Reto Agrotech 2026](https://img.shields.io/badge/Reto-Agrotech%202026-orange.svg)](https://agrotechstartup.com)

> **Equipo POKER 5** · II Reto Agrotech 2026

## Descripción

Este proyecto es una solución integral de monitorización y control automatizado para explotaciones agrícolas. El sistema integra sensores distribuidos en múltiples parcelas, monitoreados y controlados mediante un **PLC industrial Siemens**, con una aplicación web adaptable que permite visualizar datos en tiempo real y controlar actuadores de riego.

Desarrollado como parte del **II Reto Agrotech 2026**, este proyecto demuestra la integración entre:

-  **Tecnologías de Operación (OT)**: PLC Siemens programado con **TIA Portal V20**
-  **Tecnologías de Información (IT)**: Aplicación web en **Python + Reflex**
-  **Comunicación industrial**: Protocolo **S7** mediante `python-snap7`

El proyecto utiliza **sensores y actuadores reales** que transmiten los datos en tiempo real conectados directamente a un **PLC industrial**, a diferencia de otras propuestas basadas exclusivamente en simulaciones de software. 

Las sondas de temperatura, los sensores de humedad del suelo, el anemómetro, el transmisor de radiación y el sensor de nivel del depósito proporcionan mediciones físicas reales del entorno agrícola, mientras que la bomba de agua y las electroválvulas de riego ejecutan acciones físicas sobre el terreno. 

Toda la adquisición de datos y el control de actuadores se gestionan a través del PLC, que aplica lógica industrial con protecciones y enclavamientos de seguridad antes de enviar la información a la aplicación web. 

Esta integración entre el mundo físico y el digital y la comunicación bidireccional en tiempo real entre el mundo físico y la interfaz web convierte al proyecto en una solución completa, validada y lista para su uso en una **solución técnicamente viable y directamente desplegable** en una explotación agrícola real, no en un prototipo teórico.

---

##  Características Principales

### Monitorización en Tiempo Real
- **Temperatura**: 4 sensores PT100 (1 en cada parcela + 1 ambiente exterior)
- **Humedad del suelo**: 3 sensores (1 por finca)
- **Condiciones ambientales**: Anemómetro (velocidad del viento) y transmisor de radiación (energía total de la radiación solar)
- **Control de recursos**: Sensor de nivel para depósito de agua

### Control de Actuadores
- Bomba de agua principal con protección contra funcionamiento en seco
- 3 electroválvulas todo/nada para control individual (1 por parcela)
- Control manual desde la interfaz web y HMI
- Lógica de automatización inteligente (riego automático basado en umbrales)

### Sistema de Alertas
- Alertas automáticas cuando los valores superan umbrales configurables
- Protección de equipos (Ej: la bomba no se activa si el nivel es < 20%)
- Historial de alertas consultable

### Interfaz Adaptable
- Dashboard optimizado para móvil, tableta y escritorio
- Visualización de datos históricos con gráficos
- Control bidireccional de actuadores

---

## Arquitectura del Sistema

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        CAPA DE CAMPO (Hardware)                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   SENSORES                              ACTUADORES                      │
│   ├─ PT100 x4 (temperatura)             ├─ Bomba de agua (relé)         │
│   ├─ Humedad suelo x3                   ├─ Electroválvula P1 (relé)     │
│   ├─ Anemómetro (viento)                ├─ Electroválvula P2 (relé)     │
│   ├─ Transmisor radiación               └─ Electroválvula P3 (relé)     │
│   └─ Nivel depósito                                                     │
│                                                                         │
└────────────────────────────────┬────────────────────────────────────────┘
                                 │  Señales de 4-20mA / 0-10V/ digitales
                                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    CAPA DE CONTROL - PLC Industrial                     │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │   PLC Siemens · TIA Portal V20                                  │   │
│   │   ├─ Módulos I/O analógicos y digitales                         │   │
│   │   ├─ Lógica de automatización (protecciones, enclavamientos)    │   │
│   │   └─ Módulo Ethernet (protocolo S7)                             │   │
│   └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└────────────────────────────────┬────────────────────────────────────────┘
                                 │  Protocolo S7 / TCP-IP (python-snap7)
                                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    CAPA DE APLICACIÓN (Software IT)                     │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│   ┌──────────────────┐    ┌──────────────────┐    ┌─────────────────┐   │
│   │  python-snap7    │───▶│  API REST       │───▶│  Aplicación Web │   │
│   │  (comunicación   │    │  FastAPI         │    │  Reflex         │   │
│   │   con PLC)       │    │                  │    │  (Dashboard)    │   │
│   └──────────────────┘    └────────┬─────────┘    └─────────────────┘   │
│                                    │                                    │
└────────────────────────────────────┼────────────────────────────────────┘
                                     │  SQL
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    CAPA DE DATOS (Persistencia)                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│                      ┌──────────────────────┐                           │
│                      │    PostgreSQL        │                           │
│                      └──────────────────────┘                           │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```
### Flujo de datos (diagrama de secuencia)

```mermaid
sequenceDiagram
    participant PLC as PLC Siemens
    participant API as API Reflex/FastAPI
    participant BD as PostgreSQL
    participant WEB as Dashboard Web

    Note over PLC,WEB: Flujo de lectura de sensores
    PLC->>PLC: Lee sensores (cada 5s)
    PLC->>API: Envía datos vía S7 / python-snap7
    API->>BD: Persiste en sensor_data
    BD-->>API: Confirmación
    API->>WEB: Actualiza UI en tiempo real

    Note over PLC,WEB: Flujo de control de actuadores
    WEB->>API: Usuario activa válvula
    API->>API: Valida reglas (Ej: nivel depósito > 20%)
    API->>BD: Registra comando
    API->>PLC: Envía orden vía S7
    PLC->>PLC: Activa relé
    PLC-->>API: Confirma ejecución
    API->>WEB: Actualiza estado
```

##  Hardware y Software Utilizado

### Sensores

| Sensor | Cantidad | Función | Unidad |
|--------|----------|---------|--------|
| PT100 | 4 | Temperatura (3 fincas + ambiente) | °C |
| Sensor de Humedad | 3 | Humedad del suelo | % |
| Anemómetro | 1 | Velocidad del viento | m/s |
| Transmisor de radiación | 1 | Energía total de radiación solar | W/m² |
| Sensor de Nivel | 1 | Nivel del depósito de agua | % |

### Actuadores

| Actuador | Cantidad | Control | Función |
|----------|----------|---------|---------|
| Bomba de agua | 1 | Relé | Suministro principal |
| Electroválvula | 3 | Relé | Control de riego por parcela |



### Software y herramientas

| Componente | Tecnología | Versión |
|------------|------------|---------|
| Lenguaje | Python | 3.11+ |
| Framework web | Reflex | 0.11.0 |
| API REST | FastAPI | - |
| Servidor ASGI | Uvicorn | - |
| ORM | SQLAlchemy | - |
| Base de datos | PostgreSQL (Aiven) | - |
| Controlador PostgreSQL | pg8000 | - |
| Autenticación | JWT / bcrypt | - |
| Comunicación PLC | python-snap7 | - |
| Programación PLC | TIA Portal | V20 |
| Control de versiones | Git / GitHub | - |
| Licencia | GPL v3 | - |

---

## Herramientas de Desarrollo

- **Python 3.11** o superior, compatible con las dependencias.
- **pip** para la gestión de paquetes.
- **Git y GitHub** para el control de versiones.
- **Visual Studio Code** como entorno de desarrollo recomendado.
- **DBeaver** para la administración de PostgreSQL.
- **TIA Portal V20** para la programación del PLC.
- **PLC Siemens** con comunicación Ethernet y protocolo S7.
- Conexión a Internet y navegador web actualizado.

> [!NOTE]
> No es necesario instalar PostgreSQL localmente, ya que la base de datos se encuentra alojada en Aiven. Tampoco es necesario disponer de un PLC físico para ejecutar el SCADA en modo simulado.

---

## Instalación

### 1. Clonar el repositorio

```bash
git clone https://github.com/juaansanchezz06/Agrotech-Burgos-Zafra.git
cd Agrotech-Burgos-Zafra
```

Si se trabaja con la rama de desarrollo del software:

```bash
git switch frontend
```

### 2. Crear entorno virtual

**Windows (PowerShell):**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
```

El archivo `requirements.txt` contiene las dependencias necesarias para el frontend, el backend, la conexión con PostgreSQL, la autenticación y el servicio de alarmas.

### 4. Configurar la base de datos

El proyecto utiliza PostgreSQL alojado en Aiven mediante una conexión segura SSL/TLS.

Para establecer la conexión:

1. Obtener el archivo `.env` autorizado del proyecto.
2. Guardarlo en la raíz del repositorio.
3. Obtener el certificado CA de Aiven (`ca.pem`).
4. Adaptar la ruta del certificado al equipo utilizado.
5. Comprobar la conexión, opcionalmente mediante DBeaver.

La configuración incluye las credenciales de PostgreSQL, las claves de autenticación y los parámetros de conexión.

> [!IMPORTANT]
> Los archivos de configuración privada no se incluyen en GitHub. Deben solicitarse a los administradores del proyecto.
>
> Si se utiliza una base de datos independiente, será necesario importar previamente el esquema SQL actualizado.

### 5. Configurar la comunicación con el PLC

Ejemplo de parámetros para la comunicación mediante S7:

```python
PLC_IP = "192.168.0.4"
PLC_RACK = 0
PLC_SLOT = 1
```

Estos parámetros deberán adaptarse a la configuración del PLC utilizado.

La integración física con el PLC está pendiente de validación conjunta. Este paso no es necesario para ejecutar el SCADA simulado.

---

## Ejecución

### Iniciar la aplicación web

Desde la raíz del proyecto, con el entorno virtual activado:

```bash
python arrancar_proyecto.py
```

El script inicia automáticamente:

- **FastAPI:** servidor y lógica del backend.
- **Alarm Worker:** servicio independiente de alarmas.
- **Reflex:** interfaz gráfica de usuario.

Una vez iniciado el sistema, acceder a:

| Servicio | Dirección |
|----------|-----------|
| Aplicación web | http://localhost:3000 |
| FastAPI | http://127.0.0.1:8000 |
| Documentación de la API | http://127.0.0.1:8000/docs |
| Estado de FastAPI | http://127.0.0.1:8000/health |

El backend interno de Reflex utiliza el puerto `8001`.

Para acceder a la aplicación será necesario disponer de un usuario registrado en PostgreSQL.

Para detener todos los servicios, pulsar `Ctrl + C` en la terminal.

> [!NOTE]
> Coordinar la ejecución del servicio de alarmas cuando varios integrantes del equipo utilicen la misma base de datos.

---

## Estructura del Proyecto

```text
Agrotech-Burgos-Zafra/
├── backend/
│   ├── routers/
│   │   └── data_router.py
│   ├── services/
│   │   ├── scada_service.py
│   │   ├── alarm_service.py
│   │   ├── alarm_worker.py
│   │   └── service_status.py
│   ├── auth.py
│   ├── database.py
│   ├── main.py
│   ├── models.py
│   └── schemas.py
├── frontend/
│   ├── assets/
│   │   ├── fonts/
│   │   └── images/
│   ├── frontend/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── states/
│   │   │   └── app_state.py
│   │   ├── colores.py
│   │   └── frontend.py
│   ├── requirements.txt
│   └── rxconfig.py
├── docs/
├── arrancar_proyecto.py
├── requirements.txt
├── .gitignore
├── README.md
└── LICENSE
```

- **backend/**: API REST, autenticación, conexión con PostgreSQL y lógica del sistema.
- **frontend/**: interfaz gráfica, componentes y gestión del estado.
- **services/**: control SCADA, auditoría y gestión de alarmas.
- **arrancar_proyecto.py**: inicio y cierre centralizado de los servicios.
- **requirements.txt**: dependencias necesarias para ejecutar el proyecto.

---

## Lógica de Automatización

### Automatización industrial

El sistema contempla las siguientes reglas para optimizar el riego:

- **Protección de bomba:** impedir su activación si el nivel del depósito es inferior al 20 %.
- **Riego automático:** activar el riego si la humedad del suelo baja del 30 % y el depósito tiene más del 30 %.
- **Alertas:** detección de valores críticos mediante umbrales configurables.

### Funcionalidades del software

- **Monitorización:** consulta automática de las mediciones de PostgreSQL cada 5 segundos.
- **SCADA:** representación gráfica del circuito hidráulico, nivel del depósito, válvulas y flujo de agua.
- **Control:** marcha, paro, modo manual, modo automático y control individual de las válvulas.
- **Emergencia:** parada del sistema, cierre de válvulas y bloqueo de órdenes hasta realizar el rearme.
- **Umbrales globales:** configuración conjunta de los límites de temperatura y humedad de las tres fincas, permitiendo límites opcionales.
- **Alarmas persistentes:** generación, reconocimiento, resolución automática e histórico de alarmas.
- **Históricos:** consulta de mediciones por sensor y fechas, gráficos, estadísticas y exportación CSV.
- **Usuarios:** autenticación mediante JWT y permisos diferenciados entre administradores y usuarios normales.
- **Seguridad:** conexión SSL/TLS, contraseñas almacenadas mediante hash, validación de datos y auditoría de acciones.
- **Interfaz:** diseño responsive, indicadores gráficos de humedad, animaciones y supervisión del estado de conexión.

> [!IMPORTANT]
> El control SCADA del software funciona actualmente en modo simulado, almacenando su estado en PostgreSQL. La integración física con el PLC deberá validarse antes de utilizar el sistema sobre una instalación real.

---

## Documentación Adicional

>  [!WARNING]
> **Sección en construcción** — Puede contener información incompleta o estar pendiente de completar.


- [Arquitectura del Sistema](docs/arquitectura.md)
- [Esquemas eléctricos](docs/esquemas_electricos.md)
- [Manual de Usuario](docs/manual_usuario.md)
- [Manual de Técnico](docs/manual_tecnico.md)

---

## Licencia

Este proyecto está licenciado bajo la **GNU General Public License v3.0** - ver el archivo [LICENSE](LICENSE) para más detalles.

---

## Equipo

### **POKER 5**

**II Reto Agrotech 2026**

Desarrollado con ❤️ usando Python, Reflex y TIA Portal V20.

---

**Nota**: Este proyecto es parte del II Reto Agrotech 2026.

Fecha de entrega: **8 de diciembre de 2026**

Presentación final: **16 de diciembre de 2026**
