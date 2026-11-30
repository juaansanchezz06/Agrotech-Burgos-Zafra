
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

STARTUP_TIMEOUT = 60


# ==================================================
# COMPROBACIONES PREVIAS
# ==================================================

def check_project():

    required_files = [
        BASE_DIR / "backend" / "main.py",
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
                "Comprueba si ya existe un servidor ejecutándose."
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
# COMPROBAR DISPONIBILIDAD DE FASTAPI
# ==================================================

def wait_for_backend(process):

    deadline = time.monotonic() + STARTUP_TIMEOUT

    while time.monotonic() < deadline:

        if process.poll() is not None:

            raise RuntimeError(
                "FastAPI se ha detenido durante el arranque."
            )

        try:

            with urlopen(
                HEALTH_URL,
                timeout=2,
            ) as response:

                if response.status == 200:
                    return

        except OSError:
            pass

        time.sleep(1)

    raise RuntimeError(
        "FastAPI no ha respondido dentro "
        "del tiempo de espera establecido."
    )


# ==================================================
# DETENER PROCESOS
# ==================================================

def stop_process(process, name):

    if process is None:
        return

    print(f"Deteniendo {name}...")

    if os.name == "nt":

        if process.poll() is None:

            try:

                process.send_signal(
                    signal.CTRL_BREAK_EVENT
                )

                process.wait(timeout=10)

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

    else:

        try:

            os.killpg(
                process.pid,
                signal.SIGTERM,
            )

            process.wait(timeout=10)

        except ProcessLookupError:
            pass

        except subprocess.TimeoutExpired:

            try:

                os.killpg(
                    process.pid,
                    signal.SIGKILL,
                )

            except ProcessLookupError:
                pass


# ==================================================
# ARRANQUE PRINCIPAL
# ==================================================

def main():

    backend_process = None
    frontend_process = None

    exit_code = 0

    print("=" * 60)
    print("AGROTECH - POKER 5")
    print("Sistema de monitorización agrícola")
    print("=" * 60)

    print(f"Python: {PYTHON}")
    print("Entorno: desarrollo local")
    print("Pulsa Ctrl + C para detener los servicios.")

    try:

        check_project()

        for port in (
            API_PORT,
            REFLEX_BACKEND_PORT,
            FRONTEND_PORT,
        ):

            check_port(port)

        # ------------------------------------------
        # ARRANCAR FASTAPI
        # ------------------------------------------

        print("\n[1/3] Iniciando FastAPI...")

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

        print("[2/3] Comprobando disponibilidad...")

        wait_for_backend(
            backend_process
        )

        print("FastAPI disponible.")

        # ------------------------------------------
        # ARRANCAR REFLEX
        # ------------------------------------------

        print("[3/3] Iniciando Reflex...")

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

        print("\nDirecciones de la aplicación:")

        print(
            f"Frontend: http://{HOST}:{FRONTEND_PORT}"
        )

        print(
            f"FastAPI:  http://{HOST}:{API_PORT}/docs"
        )

        print(
            f"Reflex:   http://{HOST}:{REFLEX_BACKEND_PORT}"
        )

        # ------------------------------------------
        # SUPERVISION DE PROCESOS
        # ------------------------------------------

        while True:

            if backend_process.poll() is not None:

                raise RuntimeError(
                    "El proceso FastAPI se ha detenido."
                )

            if frontend_process.poll() is not None:

                raise RuntimeError(
                    "El proceso Reflex se ha detenido."
                )

            time.sleep(1)

    except KeyboardInterrupt:

        print("\nCerrando Agrotech...")

    except Exception as error:

        print(f"\nERROR: {error}")

        exit_code = 1

    finally:

        stop_process(
            frontend_process,
            "Reflex",
        )

        stop_process(
            backend_process,
            "FastAPI",
        )

        print("Proceso de cierre finalizado.")

    return exit_code


if __name__ == "__main__":

    sys.exit(main())
