# II Reto Agrotech

## Sistema de riego y monitorización

[![Licencia: GPL v3](https://img.shields.io/badge/Licencia-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-blue.svg)](https://www.python.org/downloads/)
[![Reflex 0.11](https://img.shields.io/badge/Reflex-0.11-green.svg)](https://reflex.dev/)
[![PLC Siemens S7](https://img.shields.io/badge/PLC-Siemens%20S7-009999.svg)](https://www.siemens.com/)
[![II Reto Agrotech 2026](https://img.shields.io/badge/Reto-Agrotech%202026-orange.svg)](https://agrotechstartup.com)

> **Equipo POKER 5** · II Reto Agrotech 2026

## Descripción

Este proyecto es una solución integral de monitorización y control automatizado para explotaciones agrícolas. El sistema integra sensores distribuidos en múltiples parcelas, monitoreados y controlados mediante un **PLC industrial Siemens**, con una aplicación web adaptable que permite visualizar datos en tiempo real y controlar actuadores de riego. La configuración de umbrales se realiza desde la aplicación o desde el HMI.

Para ejecutar el proyecto se necesita un PLC Siemens real o un simulador de PLC compatible, como **PLCSIM Advanced**, configurado para comunicarse con la aplicación.

El proyecto forma parte del **II Reto Agrotech 2026** y reúne software, documentación eléctrica, programación PLC y manuales de sensores y operación.

## Funcionalidades

- Lectura de sensores de temperatura, humedad, viento, radiación y nivel del depósito.
- Panel de estado para tres fincas, con actualización periódica.
- Históricos de mediciones, gráficos, estadísticas y exportación CSV.
- Alarmas persistentes con reconocimiento e histórico.
- Autenticación mediante JWT y permisos diferenciados en la API.
- Configuración de umbrales desde la aplicación web o desde el HMI.
- Controles de motor, modos, válvulas y emergencia a través de la interfaz.
- Worker PLC que persiste lecturas en PostgreSQL.

## Arquitectura actual

| Componente | Ruta | Función |
|---|---|---|
| Interfaz web | `frontend/frontend/` | Aplicación Reflex, páginas, componentes y estado de sesión. |
| Cliente PLC de la interfaz | `frontend/frontend/plc_client.py` | Lecturas y operaciones S7 sobre el DB12. |
| API | `backend/` | FastAPI, autenticación, datos, umbrales, alarmas y control de riego. |
| Worker de alarmas | `backend/services/alarm_worker.py` | Evalúa sensores y sincroniza alarmas. |
| Worker PLC | `backend/services/plc_worker.py` | Lee el PLC y persiste mediciones en PostgreSQL. |
| Base de datos | PostgreSQL | Usuarios, parcelas, sensores, lecturas, alarmas y estado del sistema. |
| Arrancador | `arrancar_proyecto.py` | Inicia y supervisa FastAPI, workers y Reflex. |

## Requisitos

La guía de ejecución incluida en el repositorio está orientada a **Windows 10/11 con CMD** y especifica:

- Git.
- Python **3.12**.
- Node.js **22.22.0 o posterior** y npm, necesarios para Reflex.
- Acceso a PostgreSQL con el esquema y los datos iniciales preparados.
- Acceso a un PLC Siemens real o a un simulador compatible, con comunicación S7, IP, rack, slot y DB12 configurados.

La aplicación requiere credenciales de PostgreSQL, una clave privada JWT y un certificado CA válido para la conexión SSL. No se incluyen credenciales de base de datos en el repositorio.

## Instalación y ejecución en Windows

Los pasos siguientes reflejan [la guía de instalación y ejecución](GUIA_EJECUCION.txt). Abre **CMD** y ejecuta los comandos desde la carpeta que elijas para el proyecto.

### 1. Instalar herramientas

```bat
winget install -e --id Git.Git
winget install -e --id Python.Python.3.12
winget install -e --id OpenJS.NodeJS.22
```

Cierra y vuelve a abrir CMD, y comprueba las instalaciones:

```bat
git --version
py -3.12 --version
node --version
npm --version
```

### 2. Descargar el proyecto

```bat
cd /d "%USERPROFILE%\Documents"
git clone https://github.com/juaansanchezz06/Agrotech-Burgos-Zafra.git
cd Agrotech-Burgos-Zafra
```

Estos comandos descargan la rama predeterminada del repositorio. La carpeta resultante será `%USERPROFILE%\Documents\Agrotech-Burgos-Zafra`. Si eliges otra ubicación, usa esa ruta en los pasos siguientes.

### 3. Crear el entorno e instalar dependencias

```bat
py -3.12 -m venv venv
venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
```

Mantén el entorno virtual activado mientras ejecutas la aplicación.

### 4. Configurar conexiones

Crea el archivo local de configuración y edítalo:

```bat
copy .env.example .env
notepad .env
```

Configura los valores reales de:

- `DATABASE_URL`: URL y credenciales de PostgreSQL.
- `DB_SSL_ROOT_CERT`: ruta al certificado CA. El valor de plantilla apunta a `certs/ca.pem`, que existe en el repositorio; confirma que corresponda a tu proveedor de base de datos.
- `SECRET_KEY`: sustituye el valor de ejemplo por una clave aleatoria privada de al menos 32 caracteres.
- `PLC_IP`, `PLC_RACK` y `PLC_SLOT`: conexión al PLC.
- `AGROTECH_PLC_IP`, `AGROTECH_PLC_RACK`, `AGROTECH_PLC_SLOT` y `AGROTECH_PLC_DB`: conexión S7 que utiliza el cliente de la interfaz; el DB predeterminado es el 12.
- `PLC_ENABLED` y `PLC_PERSIST_ENABLED`: habilitan el worker PLC y su persistencia.

La plantilla también contiene `PLC_WRITE_ENABLED`. El cliente S7 de la interfaz realiza operaciones de escritura y no consulta esa variable como bloqueo; no la uses como mecanismo para impedir órdenes al PLC.

### 5. Preparar PostgreSQL y el PLC

Antes de arrancar:

- Confirma que PostgreSQL acepta conexiones y que dispone del esquema, sensores y usuario necesarios. El arrancador no crea la base, las tablas ni los usuarios.
- Comprueba que la IP, rack, slot y DB12 corresponden al PLC accesible desde este ordenador.
- Verifica que el puerto S7 102 esté permitido en la red.

Si usas una base nueva, consulta el procedimiento actualizado para importar el esquema y preparar los datos iniciales. El repositorio no incluye una migración automática para crear la base de datos.

### 6. Arrancar y detener

Desde la raíz `Agrotech-Burgos-Zafra`, con el entorno virtual activado:

```bat
python arrancar_proyecto.py
```

El arrancador inicia FastAPI, el worker de alarmas, el worker PLC con `--real` y Reflex. El worker PLC lee el PLC y persiste las mediciones en PostgreSQL. Cuando aparezca el mensaje de que los servicios están disponibles, abre:

Como alternativa independiente, puedes iniciar el envío de datos con `scripts/Mandar_Datos.py` desde la raíz del proyecto:

```bat
python scripts\Mandar_Datos.py
```

Antes de ejecutarlo, configura dentro del propio archivo la IP del PLC y las credenciales de PostgreSQL; este script no lee esos valores de `.env`. Usa un solo lector de datos para evitar duplicar mediciones con el worker PLC que inicia el arrancador.

- Aplicación: <http://127.0.0.1:3000>
- API: <http://127.0.0.1:8000>
- Documentación de la API en desarrollo: <http://127.0.0.1:8000/docs>

Detén los servicios con `Ctrl+C` en la misma ventana de CMD. Para salir del entorno virtual:

```bat
deactivate
```

Para iniciar el proyecto en ocasiones posteriores, vuelve a la carpeta del repositorio y ejecuta:

```bat
cd /d "%USERPROFILE%\Documents\Agrotech-Burgos-Zafra"
venv\Scripts\activate.bat
python arrancar_proyecto.py
```

Para actualizar desde la rama predeterminada, detén primero la aplicación y ejecuta `git pull` desde la carpeta del repositorio. Si cambió `requirements.txt`, repite `python -m pip install -r requirements.txt`.

## Estructura del repositorio

```text
Agrotech-Burgos-Zafra/
├── backend/                  # API, modelos, autenticación y servicios
├── certs/                    # Certificado CA de PostgreSQL
├── DOCUMENTOS/               # Memoria, planos, PLC y manuales
│   ├── DOCUMENTO N1/        # Memoria y anexos
│   ├── DOCUMENTO N2/        # Pliego de condiciones
│   ├── DOCUMENTO N3/        # Planos y manuales
│   ├── DOCUMENTO N4/        # Programación del PLC
│   ├── DOCUMENTO N5/        # Programación web
│   └── OTROS/
├── frontend/                 # Aplicación Reflex y recursos web
├── scripts/                  # Utilidades auxiliares independientes
│   └── Mandar_Datos.py
├── tests/                    # Scripts de verificación del flujo PLC
├── .env.example              # Plantilla de configuración local
├── arrancar_proyecto.py      # Arranque y supervisión de procesos
├── GUIA_EJECUCION.txt        # Guía ampliada para Windows CMD
├── Programa_PLC.rar          # Archivo del programa PLC
├── requirements.txt          # Dependencias Python
├── LICENSE                   # Licencia GPL v3
└── README.md
```

Los archivos de `tests/` son scripts de verificación del flujo PLC, no pruebas de pytest; ejecútalos como módulos desde la raíz del repositorio (por ejemplo, `python -m tests.test_plc_commands`). Los que usan PostgreSQL requieren la configuración y las tablas de prueba correspondientes. `scripts/Mandar_Datos.py` es una utilidad independiente y no forma parte del arranque normal de la aplicación.

## Documentación del proyecto

Los enlaces apuntan a los archivos que están dentro de `DOCUMENTOS/` en este repositorio.

| Documento | Contenido |
|---|---|
| [Documento N1: Memoria y anexos](DOCUMENTOS/DOCUMENTO%20N1/Documento%20N1%20Memoria%20y%20Anexos%20a%20la%20Memoria.pdf) | Memoria del proyecto y anexos. |
| [Bitácora](DOCUMENTOS/DOCUMENTO%20N1/BITACORA.pdf) | Seguimiento del trabajo. |
| [Documento N2: Pliego de condiciones](DOCUMENTOS/DOCUMENTO%20N2/Documento%20N2%20Pliego%20de%20condiciones.pdf) | Requisitos y condiciones del proyecto. |
| [Documento N3: Esquemas eléctricos](DOCUMENTOS/DOCUMENTO%20N3/Documento%20N3%20Esquemas%20Electricos%20.pdf) | Esquemas de la instalación. |
| [Documento N4: Programación PLC](DOCUMENTOS/DOCUMENTO%20N4/Documento%20N4%20Programaci%C3%B3n%20PLC.pdf) | Documentación de programación del PLC. |
| [Código PLC en PDF](DOCUMENTOS/DOCUMENTO%20N4/Codigo_PLC.pdf) | Listado del programa PLC. |
| [Manual de uso del HMI](DOCUMENTOS/DOCUMENTO%20N4/Manual%20de%20uso%20del%20HMI.pdf) | Instrucciones del panel HMI. |
| [Enlace con DB](DOCUMENTOS/DOCUMENTO%20N4/Enlace%20con%20DB.pdf) | Mapa de conexión con el bloque de datos. |
| [Visualización y mapeo ET200](DOCUMENTOS/DOCUMENTO%20N4/Visualizacion_Logica_Mapeo_ET200.pdf) | Visualización lógica y mapeo. |
| [Manual de la aplicación web](DOCUMENTOS/DOCUMENTO%20N5/Manual_web_AgroTech.pdf) | Uso de la interfaz web. |
| [Manuales Siemens](DOCUMENTOS/DOCUMENTO%20N3/Manuales_SIEMENS.md) | Referencias a documentación de Siemens. |
| [Guía de simulación PLC/ET200/PLCSIM](DOCUMENTOS/OTROS/Guia_Simulacion_PLC_ET200_TIA_Portal_PLCSIM.pdf) | Guía para simulación con herramientas Siemens. |
| [Guía de normalizado y escalado](DOCUMENTOS/OTROS/Gu%C3%ADa%20de%20Normalizado%20y%20Escalado%20de%20Se%C3%B1ales.pdf) | Normalizado y escalado de señales. |
| [Guía de instalación y ejecución](GUIA_EJECUCION.txt) | Instalación, configuración y puesta en marcha en Windows. |

En `DOCUMENTOS/DOCUMENTO N3/` también están los manuales del PT100, anemómetro, sensor de humedad, transmisor de radiación y sensor ultrasónico.

## Lógica de riego y operación

La lógica de automatización industrial descrita para el proyecto contempla protecciones de bomba, riego por humedad y condiciones ambientales configurables en el PLC. El mapa de datos, la programación y la configuración correspondiente se documentan en los manuales y documentos de PLC enlazados arriba.

El software permite consultar mediciones, alarmas e históricos, y ofrece controles desde la interfaz. El arrancador inicia comunicación real con el PLC; comprueba cuidadosamente la configuración y las condiciones de la instalación antes de operar sobre hardware.

## Licencia

El proyecto está bajo la licencia **GNU GPL v3**. Consulta [LICENSE](LICENSE) para ver sus términos.

## Equipo

### POKER 5

**II Reto Agrotech 2026**

Desarrollado con Python, Reflex, FastAPI, PostgreSQL y TIA Portal V20.

Fecha de entrega: **8 de diciembre de 2026**

Presentación final: **16 de diciembre de 2026**
