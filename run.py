"""
Unified Full-Stack Launcher for Smart Resource & Timetable Optimizer (SRTO).

Runs:
  1. Database user seeding (idempotent)
  2. FastAPI + Computational Intelligence Engine on http://127.0.0.1:8000
  3. Next.js Web UI on http://localhost:3000

Usage:
    python run.py
"""
import os
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"


def get_backend_python() -> str:
    win_venv = BACKEND_DIR / "venv" / "Scripts" / "python.exe"
    unix_venv = BACKEND_DIR / "venv" / "bin" / "python"
    if win_venv.exists():
        return str(win_venv)
    if unix_venv.exists():
        return str(unix_venv)
    return sys.executable


def main() -> None:
    py = get_backend_python()
    print(f"[SRTO] Using Python: {py}")

    # Ensure demo users exist in local SQLite DB
    print("[SRTO] Seeding database (if needed)...")
    subprocess.run([py, "seed_users.py"], cwd=str(BACKEND_DIR), check=False)

    procs = []
    try:
        print("[SRTO] Starting FastAPI + Computational Intelligence Engine on http://127.0.0.1:8000 ...")
        backend_proc = subprocess.Popen(
            [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=str(BACKEND_DIR),
        )
        procs.append(backend_proc)

        next_bin = ROOT / "node_modules" / "next" / "dist" / "bin" / "next"
        if next_bin.exists():
            print("[SRTO] Starting Web UI on http://localhost:3000 ...")
            frontend_proc = subprocess.Popen(
                ["node", str(next_bin), "dev", "--turbopack"],
                cwd=str(ROOT),
            )
            procs.append(frontend_proc)
        else:
            print("[SRTO] node_modules not found; run 'npm install' to enable the Web UI.")

        print("[SRTO] Full-stack app is running. Press Ctrl+C to stop.")
        for p in procs:
            p.wait()
    except KeyboardInterrupt:
        print("\n[SRTO] Shutting down...")
    finally:
        for p in procs:
            if p.poll() is None:
                p.send_signal(signal.SIGTERM if os.name != "nt" else signal.CTRL_BREAK_EVENT)
                p.terminate()


if __name__ == "__main__":
    main()
