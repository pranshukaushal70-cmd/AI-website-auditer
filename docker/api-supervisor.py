"""Keep the loopback API and its permission-restricted Unix socket relay together."""

from __future__ import annotations

import os
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path


SOCKET = Path("/run/brand/api.sock")
STOPPING = False


def _stop(_signal: int, _frame: object) -> None:
    global STOPPING
    STOPPING = True


def main() -> int:
    if os.geteuid() != 10001:
        raise RuntimeError("API supervisor must run as the unprivileged brand user")
    if SOCKET.exists() or SOCKET.is_symlink():
        if not stat.S_ISSOCK(SOCKET.lstat().st_mode):
            raise RuntimeError("Refusing to replace a non-socket at the API relay path")
        SOCKET.unlink()  # A stale socket cannot accept connections after its owner exits.
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    processes = [
        subprocess.Popen(["socat", f"UNIX-LISTEN:{SOCKET},fork,mode=660", "TCP:127.0.0.1:8001"]),
        subprocess.Popen([sys.executable, "-m", "brand_platform", "--port", "8001", "--trusted-socket-proxy"]),
    ]
    try:
        while not STOPPING:
            if any(process.poll() is not None for process in processes):
                return 1
            time.sleep(0.2)
        return 0
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
        if SOCKET.exists() and stat.S_ISSOCK(SOCKET.lstat().st_mode):
            SOCKET.unlink()


if __name__ == "__main__":
    raise SystemExit(main())
