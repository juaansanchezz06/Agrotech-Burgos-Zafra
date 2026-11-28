import os
import subprocess
import sys
import time
from pathlib import Path

# Rutas base detectadas automáticamente según el sistema operativo
BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"

def get_venv_executable(name: str) -> str:
    """Devuelve la ruta al ejecutable dentro de .venv en Windows o Linux/macOS."""
    if os.name == "nt":  # Windows
        exe = BASE_DIR / ".venv" / "Scripts" / f"{name}.exe"
    else:  # Linux / macOS
        exe = BASE_DIR / ".venv" / "bin" / name

    # Si existe en .venv lo usa; si no, recurre al del entorno activo
    return str(exe) if exe.exists() else name

def main():
    uvicorn_bin = get_venv_executable("uvicorn")
    reflex_bin = get_venv_executable("reflex")

    print("===================================================")
    print("  Iniciando Agrotech (Backend FastAPI + Frontend Reflex)")
    print("  Pulsa Ctrl + C en esta terminal para detener ambos")
    print("===================================================\n")

    backend_proc = None
    frontend_proc = None

    try:
        # 1. Lanzar Backend (FastAPI) desde la raíz
        backend_proc = subprocess.Popen(
            [uvicorn_bin, "backend.main:app", "--reload"],
            cwd=str(BASE_DIR)
        )

        # Breve pausa para que la API levante antes que el frontend
        time.sleep(2)

        # 2. Lanzar Frontend (Reflex) entrando en la carpeta frontend/
        frontend_proc = subprocess.Popen(
            [reflex_bin, "run"],
            cwd=str(FRONTEND_DIR)
        )

        # Mantener el script vivo vigilando ambos procesos
        backend_proc.wait()
        frontend_proc.wait()

    except KeyboardInterrupt:
        print("\nDeteniendo servidores de Agrotech...")
        for proc in (frontend_proc, backend_proc):
            if proc and proc.poll() is None:
                proc.terminate()
        print("Servidores detenidos correctamente.")
        sys.exit(0)

if __name__ == "__main__":
    main()