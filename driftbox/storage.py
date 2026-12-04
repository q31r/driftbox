# driftbox/storage.py
from __future__ import annotations

import mimetypes
import os
import re
import shutil
import threading
import time
import unicodedata
import uuid
from pathlib import Path
from typing import BinaryIO

CHUNK = 1024 * 1024

for _ext, _mime in {
    ".heic": "image/heic",
    ".avif": "image/avif",
    ".webp": "image/webp",
    ".mkv": "video/x-matroska",
    ".m4a": "audio/mp4",
}.items():
    mimetypes.add_type(_mime, _ext)

TEXT_EXT = {
    ".txt", ".md", ".json", ".csv", ".log", ".py", ".js", ".ts", ".html", ".css", ".xml",
    ".yml", ".yaml", ".ini", ".toml", ".sh", ".sql", ".c", ".cpp", ".java", ".go", ".rs",
}
DOC_EXT = {
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp", ".rtf", ".epub",
}
ARCHIVE_EXT = {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"}
PREVIEWABLE = {"image", "video", "audio", "pdf", "text"}

_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def kind_of(name: str) -> str:
    ext = Path(name).suffix.lower()
    if ext in TEXT_EXT:
        return "text"
    mime = mimetypes.guess_type(name)[0] or ""
    if mime.split("/")[0] in {"image", "video", "audio"}:
        return mime.split("/")[0]
    if mime == "application/pdf":
        return "pdf"
    if ext in ARCHIVE_EXT:
        return "archive"
    return "document" if ext in DOC_EXT else "other"


def content_type(name: str) -> str:
    if kind_of(name) == "text":
        return "text/plain; charset=utf-8"
    return mimetypes.guess_type(name)[0] or "application/octet-stream"


def safe_name(raw: str) -> str:
    name = unicodedata.normalize("NFC", raw.replace("\\", "/").split("/")[-1])
    name = _UNSAFE.sub("_", name).strip(" .")
    stem, ext = os.path.splitext(name)
    if not stem or stem.upper() in _RESERVED:
        stem = f"_{stem}" if stem else "file"
    return stem[: 150 - len(ext)] + ext


class Storage:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._cleanup_orphans()

    def _cleanup_orphans(self) -> None:
        cutoff = time.time() - 2 * 3600
        try:
            for entry in os.scandir(self.root):
                if entry.name.startswith(".") and entry.name.endswith(".part") and entry.is_file():
                    try:
                        if entry.stat().st_mtime < cutoff:
                            os.unlink(entry.path)
                    except OSError:
                        pass
        except OSError:
            pass

    def resolve(self, name: str) -> Path | None:
        if not name or name.startswith(".") or any(c in name for c in "/\\\x00"):
            return None
        path = self.root / name
        return path if path.is_file() else None

    def save_stream(self, raw_name: str, stream: BinaryIO, length: int) -> str:
        name = safe_name(raw_name)
        tmp = self.root / f".{uuid.uuid4().hex}.part"
        try:
            with open(tmp, "wb") as out:
                left = length
                while left > 0:
                    chunk = stream.read(min(CHUNK, left))
                    if not chunk:
                        raise ConnectionError("Upload interrupted")
                    out.write(chunk)
                    left -= len(chunk)
            with self._lock:
                final = self._unique(name)
                tmp.replace(final)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        return final.name

    def _unique(self, name: str) -> Path:
        stem, ext = os.path.splitext(name)
        candidate, n = self.root / name, 1
        while candidate.exists():
            candidate = self.root / f"{stem} ({n}){ext}"
            n += 1
        return candidate

    def delete(self, name: str) -> bool:
        path = self.resolve(name)
        if not path:
            return False
        path.unlink()
        return True

    def list(self) -> list[dict]:
        items = []
        for entry in os.scandir(self.root):
            if entry.name.startswith(".") or not entry.is_file():
                continue
            st = entry.stat()
            items.append({
                "name": entry.name,
                "size": st.st_size,
                "modified": st.st_mtime,
                "kind": kind_of(entry.name),
            })
        return sorted(items, key=lambda i: i["modified"], reverse=True)

    def stats(self, items: list[dict] | None = None) -> dict:
        items = self.list() if items is None else items
        return {
            "count": len(items),
            "bytes": sum(i["size"] for i in items),
            "free": shutil.disk_usage(self.root).free,
        }