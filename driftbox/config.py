# driftbox/config.py
from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from . import APP_NAME, __version__

FROZEN = getattr(sys, "frozen", False)
DEFAULT_STORAGE = Path.home() / "Driftbox" if FROZEN else Path(__file__).resolve().parent.parent / "storage"


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    storage_dir: Path
    max_upload_bytes: int
    pin: str | None
    open_browser: bool
    ip: str | None = None
    gui: bool = False


def load_settings(argv: list[str] | None = None) -> Settings:
    p = argparse.ArgumentParser(
        prog="driftbox",
        description="Share files across your local network from a clean web page.",
    )
    p.add_argument("-p", "--port", type=int, default=8000, help="preferred port (default: 8000)")
    p.add_argument("--host", default="0.0.0.0", help="interface to bind (default: 0.0.0.0)")
    p.add_argument("-d", "--dir", type=Path, default=DEFAULT_STORAGE, help="where files are stored")
    p.add_argument("--pin", default=os.environ.get("DRIFTBOX_PIN"), help="require a PIN (or set DRIFTBOX_PIN)")
    p.add_argument("--max-size", type=int, default=4096, metavar="MB", help="largest single upload in MB (default: 4096)")
    p.add_argument("--ip", help="force the address shown to other devices (skips auto-detection)")
    p.add_argument("--gui", action="store_true", help="open the desktop window instead of the terminal view")
    p.add_argument("--no-browser", action="store_true", help="do not open the browser on start")
    p.add_argument("-V", "--version", action="version", version=f"{APP_NAME} {__version__}")
    a = p.parse_args(argv)
    return Settings(
        host=a.host,
        port=a.port,
        storage_dir=a.dir.expanduser().resolve(),
        max_upload_bytes=a.max_size * 1024 * 1024,
        pin=a.pin or None,
        open_browser=not a.no_browser,
        ip=a.ip,
        gui=a.gui,
    )