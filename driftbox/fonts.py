# driftbox/fonts.py
from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

CSS_URL = "https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@200..800&display=swap"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"


def _bundle_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "driftbox"
    return Path(__file__).resolve().parent


FONT_PATH = _bundle_dir() / "web" / "fonts" / "PlusJakartaSans.woff2"


def parse_latin_url(css: str) -> str | None:
    m = re.search(r"/\*\s*latin\s*\*/\s*@font-face\s*\{[^}]*?url\((https://[^)]+?\.woff2)\)", css, re.S)
    return m.group(1) if m else None


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=8) as res:
        return res.read()


def ensure_font(dest: Path = FONT_PATH) -> bool:
    if dest.exists():
        return True
    try:
        url = parse_latin_url(_get(CSS_URL).decode("utf-8", errors="ignore"))
        if not url:
            return False
        data = _get(url)
        if data[:4] != b"wOF2":
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".part")
        tmp.write_bytes(data)
        tmp.replace(dest)
        return True
    except Exception:
        return False


if __name__ == "__main__":
    print("Font ready." if ensure_font() else "Could not download the font (offline?). The UI uses system fonts.")