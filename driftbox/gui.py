# driftbox/gui.py
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from . import APP_NAME
from .config import Settings
from .fonts import ensure_font
from .server import create_server

PROFILE_DIR = Path.home() / ".driftbox" / "window"


def _candidates() -> list[str]:
    if os.environ.get("DRIFTBOX_BROWSER"):
        return [os.environ["DRIFTBOX_BROWSER"]]
    if sys.platform == "win32":
        roots = [os.environ.get(v, "") for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
        tails = [
            "Microsoft/Edge/Application/msedge.exe",
            "Google/Chrome/Application/chrome.exe",
            "BraveSoftware/Brave-Browser/Application/brave.exe",
            "Chromium/Application/chrome.exe",
        ]
        return [str(Path(r) / t) for t in tails for r in roots if r]
    if sys.platform == "darwin":
        apps = ["Google Chrome", "Microsoft Edge", "Brave Browser", "Chromium"]
        return [f"{base}/Applications/{a}.app/Contents/MacOS/{a}" for a in apps for base in ("", str(Path.home()))]
    names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"]
    return [p for p in (shutil.which(n) for n in names) if p]


def find_browser() -> str | None:
    return next((c for c in _candidates() if c and Path(c).is_file()), None)


def _notify(message: str) -> None:
    if sys.stderr:
        print(message, file=sys.stderr)
    try:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, message, APP_NAME, 0x10)
        elif sys.platform == "darwin":
            subprocess.run(
                ["osascript", "-e", f'display dialog "{message}" with title "{APP_NAME}" buttons {{"OK"}}'],
                check=False,
            )
    except Exception:
        pass


def run(settings: Settings) -> None:
    try:
        httpd = create_server(settings)
    except SystemExit as exc:
        _notify(str(exc))
        raise

    if not os.environ.get("DRIFTBOX_OFFLINE"):
        threading.Thread(target=ensure_font, daemon=True).start()

    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://localhost:{httpd.server_address[1]}"

    exe = find_browser()
    if not exe:
        httpd.shutdown()
        httpd.server_close()
        _notify(
            "Driftbox needs Microsoft Edge, Google Chrome, Brave or Chromium to open its window. "
            "Install one of them, or run Driftbox without --gui."
        )
        raise SystemExit(1)

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([
        exe,
        f"--app={url}",
        f"--user-data-dir={PROFILE_DIR}",
        "--window-size=1180,880",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-mode",
    ])
    try:
        proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
    finally:
        httpd.shutdown()
        httpd.server_close()