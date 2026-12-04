# driftbox/__main__.py
from __future__ import annotations

from .config import load_settings
from .server import serve


def main(argv: list[str] | None = None) -> None:
    settings = load_settings(argv)
    if settings.gui:
        from .gui import run
        return run(settings)
    serve(settings)


if __name__ == "__main__":
    main()