# driftbox/__main__.py
from __future__ import annotations

import sys

from .config import load_settings
from .server import serve


def main(argv: list[str] | None = None) -> None:
    settings = load_settings(argv)
    # Desktop builds (PyInstaller) and --gui open the control panel.
    # Terminal usage is unchanged: python run.py / driftbox / python -m driftbox
    frozen = getattr(sys, "frozen", False)
    if settings.gui or frozen:
        from .gui import run
        return run(settings)
    serve(settings)


if __name__ == "__main__":
    main()