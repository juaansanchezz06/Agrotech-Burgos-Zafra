import os
import sys
import time
import signal
import socket
import subprocess

from pathlib import Path
from urllib.request import urlopen


# ==================================================
# CONFIGURACION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

FRONTEND_DIR = BASE_DIR / "frontend"

PYTHON = sys.executable

HOST = "127.0.0.1"

API_PORT = 8000
REFLEX_BACKEND_PORT = 8001
FRONTEND_PORT = 3000

HEALTH_URL = f"http://{HOST}:{API_PORT}/health"

FRONTEND_URL = f"http://{HOST}:{FRONTEND_PORT}"

STARTUP_TIMEOUT = 60

FRONTEND_STARTUP_TIMEOUT = 180

SHUTDOWN_TIMEOUT = 10

SUPERVISION_INTERVAL = 1


# ==================================================
# COMPROBACIONES PREVIAS
# ==================================================

def check_project():

    required_files = [

        BASE_DIR / "backend" / "main.py",

        BASE_DIR / "backend" / "services"
        / "alarm_service.py",

        BASE_DIR / "backend" / "services"
        / "alarm_worker.py",

        BASE_DIR / ".env",

        FRONTEND_DIR / "rxconfig.py",
    ]

    for file in required_files:

        if not file.is_file():

            raise RuntimeError(
                f"No se encuentra: {file}"
            )


def check_port(port):

    with socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM,
    ) as sock:

        try:

            sock.bind((HOST, port))

        except OSError:

            raise RuntimeError(

                f"El puerto {port} no está disponible. "

                "Comprueba si ya existe un "
                "servidor ejecutándose."

            ) from None


# ==================================================
# INICIO DE PROCESOS
# ==================================================

def start_process(command, directory):

    options = {

        "cwd": str(directory),

        "shell": False,
    }

    if os.name == "nt":

        options["creationflags"] = (
            subprocess.CREATE_NEW_PROCESS_GROUP
        )

    else:

        options["start_new_session"] = True

    return subprocess.Popen(
        command,
        **options,
    )


# ==================================================
# COMPROBAR ESTADO DE LOS PROCESOS
# ==================================================

def check_process(process, name):

    if process is None:

        raise RuntimeError(
            f"El proceso {name} no se ha iniciado."
        )

    return_code = process.poll()

    if return_code is not None:

        raise RuntimeError(

            f"El proceso {name} se ha detenido. "

            f"Código de salida: {return_code}"
        )


# ==================================================
# COMPROBAR DISPONIBILIDAD HTTP
# ==================================================

def wait_for_http(
    url,
    processes,
    timeout,
    name,
):

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        for process, process_name in processes:

            check_process(
                process,
                process_name,
            )

        try:

            with urlopen(
                url,
                timeout=2,
            ) as response:

                if response.status == 200:
                    return

        except OSError:

            pass

        time.sleep(1)

    raise RuntimeError(

        f"{name} no ha respondido dentro "

        "del tiempo de espera establecido."
    )


# ==================================================
# COMPROBAR DISPONIBILIDAD DE FASTAPI
# ==================================================

def wait_for_backend(process):

    wait_for_http(

        url=HEALTH_URL,

        processes=[
            (process, "FastAPI"),
        ],

        timeout=STARTUP_TIMEOUT,

        name="FastAPI",
    )


# ==================================================
# COMPROBAR DISPONIBILIDAD DE REFLEX
# ==================================================

def wait_for_frontend(
    frontend_process,
    backend_process,
    alarm_process,
    plc_process=None,
):

    processes = [
        (frontend_process, "Reflex"),
        (backend_process, "FastAPI"),
        (alarm_process, "Alarm Worker"),
    ]

    if plc_process is not None:
        processes.append((plc_process, "PLC Worker"))

    wait_for_http(

        url=FRONTEND_URL,

        processes=processes,

        timeout=FRONTEND_STARTUP_TIMEOUT,

        name="Reflex",
    )


# ==================================================
# DETENER PROCESOS EN WINDOWS
# ==================================================

def stop_windows_process(process):

    if process.poll() is not None:
        return

    try:

        process.send_signal(
            signal.CTRL_BREAK_EVENT
        )

        process.wait(
            timeout=SHUTDOWN_TIMEOUT
        )

    except (
        OSError,
        subprocess.TimeoutExpired,
    ):

        subprocess.run(

            [
                "taskkill",

                "/PID",

                str(process.pid),

                "/T",

                "/F",
            ],

            stdout=subprocess.DEVNULL,

            stderr=subprocess.DEVNULL,

            check=False,
        )

        try:

            process.wait(timeout=5)

        except subprocess.TimeoutExpired:

            process.kill()

            process.wait(timeout=5)


# ==================================================
# DETENER PROCESOS EN LINUX / MACOS
# ==================================================

def stop_unix_process(process):

    try:

        os.killpg(
            process.pid,
            signal.SIGTERM,
        )

        process.wait(
            timeout=SHUTDOWN_TIMEOUT
        )

    except ProcessLookupError:

        pass

    except subprocess.TimeoutExpired:

        try:

            os.killpg(
                process.pid,
                signal.SIGKILL,
            )

            process.wait(timeout=5)

        except ProcessLookupError:

            pass


# ==================================================
# DETENER PROCESOS
# ==================================================

def stop_process(process, name):

    if process is None:
        return

    print(f"Deteniendo {name}...")

    try:

        if os.name == "nt":

            stop_windows_process(process)

        else:

            stop_unix_process(process)

        print(f"{name}: proceso principal detenido.")

    except Exception as error:

        print(

            f"AVISO: No se ha podido confirmar "
            f"el cierre de {name}: {error}"
        )


# ==================================================
# COMPROBAR PUERTOS AL FINALIZAR
# ==================================================

def check_shutdown_ports():

    print("\nComprobando puertos...")

    for port in (

        API_PORT,

        REFLEX_BACKEND_PORT,

        FRONTEND_PORT,
    ):

        try:

            check_port(port)

            print(
                f"Puerto {port}: disponible."
            )

        except RuntimeError:

            print(

                f"AVISO: Puerto {port} "
                "todavía no disponible."
            )


# ==================================================
# ARRANQUE PRINCIPAL
# ==================================================

def main():

    backend_process = None

    frontend_process = None

    alarm_process = None

    plc_process = None

    exit_code = 0

    print("=" * 60)

    print("AGROTECH - POKER 5")

    print("Sistema de monitorización agrícola")

    print("=" * 60)

    print(f"Python: {PYTHON}")

    print("Entorno: desarrollo local")

    print("Servicios: FastAPI, Reflex y Alarm Worker")

    print("Pulsa Ctrl + C para detener los servicios.")

    try:

        # ------------------------------------------
        # COMPROBACIONES PREVIAS
        # ------------------------------------------

        print("\n[1/6] Comprobando proyecto...")

        check_project()

        for port in (

            API_PORT,

            REFLEX_BACKEND_PORT,

            FRONTEND_PORT,
        ):

            check_port(port)

        print("Archivos y puertos comprobados.")

        # ------------------------------------------
        # ARRANCAR FASTAPI
        # ------------------------------------------

        print("\n[2/6] Iniciando FastAPI...")

        backend_process = start_process(

            [
                PYTHON,

                "-m",

                "uvicorn",

                "backend.main:app",

                "--host",

                HOST,

                "--port",

                str(API_PORT),
            ],

            BASE_DIR,
        )

        # ------------------------------------------
        # COMPROBAR FASTAPI
        # ------------------------------------------

        print(
            "\n[3/6] Comprobando disponibilidad "
            "de FastAPI..."
        )

        wait_for_backend(
            backend_process
        )

        print("FastAPI disponible.")

        # ------------------------------------------
        # ARRANCAR SERVICIO DE ALARMAS
        # ------------------------------------------

        print(
            "\n[4/6] Iniciando servicio de alarmas..."
        )

        alarm_process = start_process(

            [
                PYTHON,

                "-m",

                "backend.services.alarm_worker",
            ],

            BASE_DIR,
        )

        # Comprobar que no finaliza inmediatamente.

        time.sleep(2)

        check_process(
            alarm_process,
            "Alarm Worker",
        )

        print("Proceso Alarm Worker iniciado.")

        # ------------------------------------------
        # ARRANCAR ADQUISICION REAL DEL PLC
        # ------------------------------------------

        print(
            "\nIniciando PLC Worker real "
            "192.168.1.1:102..."
        )

        plc_process = start_process(
            [
                PYTHON,
                "-m",
                "backend.services.plc_worker",
                "--real",
            ],
            BASE_DIR,
        )

        time.sleep(2)

        check_process(
            plc_process,
            "PLC Worker",
        )

        print("Proceso PLC Worker iniciado.")

        # ------------------------------------------
        # ARRANCAR REFLEX
        # ------------------------------------------

        print("\n[5/6] Iniciando Reflex...")

        frontend_process = start_process(

            [
                PYTHON,

                "-m",

                "reflex",

                "run",

                "--env",

                "dev",

                "--backend-host",

                HOST,

                "--backend-port",

                str(REFLEX_BACKEND_PORT),

                "--frontend-port",

                str(FRONTEND_PORT),
            ],

            FRONTEND_DIR,
        )

        # ------------------------------------------
        # COMPROBAR DISPONIBILIDAD DE REFLEX
        # ------------------------------------------

        print(
            "\n[6/6] Comprobando disponibilidad "
            "del frontend..."
        )

        wait_for_frontend(

            frontend_process,

            backend_process,

            alarm_process,

            plc_process,
        )

        # ------------------------------------------
        # INFORMACION DEL SISTEMA
        # ------------------------------------------

        print("\n" + "=" * 60)

        print("AGROTECH - SERVICIOS INICIADOS")

        print("=" * 60)

        print(
            f"Frontend: {FRONTEND_URL}"
        )

        print(
            f"FastAPI:  http://{HOST}:{API_PORT}/docs"
        )

        print(
            f"Reflex:   http://{HOST}:{REFLEX_BACKEND_PORT}"
        )

        print("\nProcesos en ejecución:")

        print(
            f"FastAPI PID:      {backend_process.pid}"
        )

        print(
            f"Reflex PID:       {frontend_process.pid}"
        )

        print(
            f"Alarm Worker PID: {alarm_process.pid}"
        )

        print(
            f"PLC Worker PID:   {plc_process.pid}"
        )

        print(
            "\nServicio de alarmas: "
            "proceso en ejecución."
        )

        print(
            "Evaluación de sensores cada 5 segundos."
        )

        print(
            "\nPulsa Ctrl + C para cerrar Agrotech."
        )

        print("=" * 60)

        # ------------------------------------------
        # SUPERVISION DE PROCESOS
        # ------------------------------------------

        while True:

            check_process(

                backend_process,

                "FastAPI",
            )

            check_process(

                frontend_process,

                "Reflex",
            )

            check_process(

                alarm_process,

                "Alarm Worker",
            )

            check_process(

                plc_process,

                "PLC Worker",
            )

            time.sleep(
                SUPERVISION_INTERVAL
            )

    except KeyboardInterrupt:

        print("\nCerrando Agrotech...")

    except Exception as error:

        print(f"\nERROR: {error}")

        exit_code = 1

    finally:

        print("\nDeteniendo servicios...")

        # Detener primero la interfaz.

        stop_process(

            frontend_process,

            "Reflex",
        )

        # Detener el servicio de alarmas.

        stop_process(

            alarm_process,

            "Alarm Worker",
        )

        # Detener el PLC Worker.

        stop_process(

            plc_process,

            "PLC Worker",
        )

        # Finalmente detener FastAPI.

        stop_process(

            backend_process,

            "FastAPI",
        )

        check_shutdown_ports()

        print("\nProceso de cierre finalizado.")

    return exit_code


if __name__ == "__main__":

    sys.exit(main())
