"""Start backend (FastAPI) and frontend (Vite) dev servers; Ctrl+C stops both."""

from pathlib import Path
import os
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def build_commands() -> list[tuple[list[str], Path]]:
    """Return (command, cwd) pairs for backend and frontend dev servers."""
    npm = shutil.which("npm") or "npm"
    return [
        ([sys.executable, "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000"], ROOT / "backend"),
        ([npm, "run", "dev"], ROOT / "frontend"),
    ]


def stop_all(procs: list[subprocess.Popen]) -> None:
    """Terminate all started server process trees."""
    for p in procs:
        if p.poll() is not None:
            continue
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(p.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            p.terminate()


def main() -> int:
    """Launch both dev servers and stop them cleanly on exit or Ctrl+C."""
    print("Starting backend (http://127.0.0.1:8000/docs) and frontend (http://localhost:5173)...")
    print("Press Ctrl+C to stop both servers.")
    procs = [subprocess.Popen(cmd, cwd=cwd) for cmd, cwd in build_commands()]
    try:
        while all(p.poll() is None for p in procs):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        stop_all(procs)
    return next((p.returncode for p in procs if p.returncode), 0)


if __name__ == "__main__":
    if "--check" in sys.argv:
        cmds = build_commands()
        assert len(cmds) == 2 and cmds[0][1].name == "backend" and cmds[1][1].name == "frontend"
        print("dev.py self-check passed")
    else:
        raise SystemExit(main())
