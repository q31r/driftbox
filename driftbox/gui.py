# driftbox/gui.py
"""Native control panel (tkinter). Used by --gui and by frozen desktop builds."""
from __future__ import annotations

import os
import sys
import threading
import time
import tkinter as tk
import webbrowser
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox

from . import APP_NAME, __version__
from .config import Settings, save_storage_dir
from .fonts import ensure_font
from .server import create_server


# ── palette (glass / web dark theme) ─────────────────────────────────────────
BG = "#080d14"
SURFACE = "#0e1620"
SURFACE2 = "#121b28"
INK = "#e9eff7"
INK2 = "#9aa7b8"
INK3 = "#6b7788"
ACCENT = "#6ee7d3"
EDGE = "#243044"
DANGER = "#ff6b6b"
QR_FG = "#0a1018"
QR_BG = "#ffffff"


def _bundle_icon() -> Path | None:
    """Locate packaging/windows/icon.ico for window + taskbar."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)
        candidates += [
            base / "packaging" / "windows" / "icon.ico",
            base / "icon.ico",
        ]
    here = Path(__file__).resolve().parent
    candidates += [
        here.parent / "packaging" / "windows" / "icon.ico",
        here / "icon.ico",
    ]
    for p in candidates:
        if p.is_file():
            return p
    return None


def _windows_app_id() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("q31r.Driftbox.1")
    except Exception:
        pass


def _open_url(url: str) -> None:
    """Open a URL without flashing a console window on Windows."""
    if sys.platform == "win32":
        try:
            os.startfile(url)  # type: ignore[attr-defined]
            return
        except OSError:
            pass
        try:
            import subprocess
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen(
                ["cmd", "/c", "start", "", url],
                creationflags=flags,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except OSError:
            pass
    try:
        webbrowser.open(url)
    except Exception:
        pass


def _short_path(path: Path, limit: int = 42) -> str:
    s = str(path)
    if len(s) <= limit:
        return s
    return "…" + s[-(limit - 1) :]


class ControlPanel:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.httpd = None
        self._log_q: list[str] = []
        self._running = False
        self._status_base = "Starting…"
        self._icon_path = _bundle_icon()
        self._restarting = False

        _windows_app_id()

        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.configure(bg=BG)
        self.root.minsize(360, 580)
        self.root.geometry("380x620")
        self.root.protocol("WM_DELETE_WINDOW", self._quit)

        if self._icon_path is not None:
            try:
                self.root.iconbitmap(default=str(self._icon_path))
            except Exception:
                pass
            try:
                self.root.iconbitmap(str(self._icon_path))
            except Exception:
                pass

        family = self._pick_font()
        self.font = tkfont.Font(family=family, size=10)
        self.font_sm = tkfont.Font(family=family, size=9)
        self.font_lg = tkfont.Font(family=family, size=15, weight="bold")
        mono = "Consolas" if sys.platform == "win32" else ("Menlo" if sys.platform == "darwin" else "DejaVu Sans Mono")
        self.font_mono = tkfont.Font(family=mono, size=8)

        self._build()
        self.root.after(10, self._start_server_async)

    def _pick_font(self) -> str:
        available = set(tkfont.families())
        for name in ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Inter", "Ubuntu", "Cantarell", "Arial"):
            if name in available:
                return name
        return "TkDefaultFont"

    def _build(self) -> None:
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True, padx=16, pady=14)

        head = tk.Frame(outer, bg=BG)
        head.pack(fill="x", pady=(0, 10))

        title_row = tk.Frame(head, bg=BG)
        title_row.pack(fill="x")
        tk.Label(title_row, text=APP_NAME, font=self.font_lg, fg=INK, bg=BG).pack(side="left")
        tk.Label(title_row, text=f"v{__version__}", font=self.font_sm, fg=INK3, bg=BG).pack(
            side="left", padx=(8, 0), pady=(3, 0)
        )

        tk.Label(
            head,
            text="Local network · no cloud · no accounts",
            font=self.font_sm,
            fg=INK3,
            bg=BG,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        card = tk.Frame(outer, bg=SURFACE, highlightbackground=EDGE, highlightthickness=1, bd=0)
        card.pack(fill="x", pady=(0, 10))

        inner = tk.Frame(card, bg=SURFACE)
        inner.pack(fill="x", padx=14, pady=14)

        qr_pad = tk.Frame(inner, bg=QR_BG, highlightthickness=0)
        qr_pad.pack(pady=(0, 10))
        self.qr_canvas = tk.Canvas(qr_pad, width=148, height=148, bg=QR_BG, highlightthickness=0, bd=0)
        self.qr_canvas.pack(padx=8, pady=8)
        self.qr_canvas.create_text(74, 74, text="…", fill=INK3, font=self.font_sm)

        self.url_var = tk.StringVar(value="Starting…")
        url_row = tk.Frame(inner, bg=SURFACE2, highlightbackground=EDGE, highlightthickness=1, bd=0)
        url_row.pack(fill="x")
        tk.Label(
            url_row, textvariable=self.url_var, font=self.font_sm, fg=INK, bg=SURFACE2, anchor="w"
        ).pack(side="left", fill="x", expand=True, padx=(10, 4), pady=7)
        self._btn(url_row, "Copy", self._copy_url, small=True).pack(side="right", padx=(0, 5), pady=4)

        # storage path
        store = tk.Frame(outer, bg=SURFACE, highlightbackground=EDGE, highlightthickness=1, bd=0)
        store.pack(fill="x", pady=(0, 10))
        store_inner = tk.Frame(store, bg=SURFACE)
        store_inner.pack(fill="x", padx=12, pady=10)

        tk.Label(store_inner, text="Storage", font=self.font_sm, fg=INK3, bg=SURFACE).pack(anchor="w")
        path_row = tk.Frame(store_inner, bg=SURFACE)
        path_row.pack(fill="x", pady=(4, 0))
        self.storage_var = tk.StringVar(value=_short_path(self.settings.storage_dir))
        tk.Label(
            path_row,
            textvariable=self.storage_var,
            font=self.font_sm,
            fg=INK2,
            bg=SURFACE,
            anchor="w",
        ).pack(side="left", fill="x", expand=True)
        self._btn(path_row, "Change…", self._change_storage, small=True).pack(side="right")

        actions = tk.Frame(outer, bg=BG)
        actions.pack(fill="x", pady=(0, 8))
        self._btn(actions, "Open in browser", self._open_browser, primary=True).pack(side="left")
        self._btn(actions, "Stop", self._quit, danger=True).pack(side="right")

        self.status_var = tk.StringVar(value=self._status_base)
        tk.Label(outer, textvariable=self.status_var, font=self.font_sm, fg=INK3, bg=BG, anchor="w").pack(
            fill="x", pady=(0, 4)
        )

        log_wrap = tk.Frame(outer, bg=SURFACE, highlightbackground=EDGE, highlightthickness=1, bd=0)
        log_wrap.pack(fill="both", expand=True)

        tk.Label(log_wrap, text="Activity", font=self.font_sm, fg=INK3, bg=SURFACE, anchor="w").pack(
            fill="x", padx=10, pady=(6, 0)
        )

        log_inner = tk.Frame(log_wrap, bg=SURFACE)
        log_inner.pack(fill="both", expand=True, padx=6, pady=6)

        self.log = tk.Text(
            log_inner,
            height=5,
            font=self.font_mono,
            bg=SURFACE2,
            fg=INK2,
            insertbackground=INK,
            relief="flat",
            wrap="word",
            state="disabled",
            highlightthickness=0,
            borderwidth=0,
            padx=6,
            pady=4,
        )
        scroll = tk.Scrollbar(log_inner, command=self.log.yview, troughcolor=SURFACE, bg=EDGE, width=8)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.log.tag_configure("dim", foreground=INK3)
        self.log.tag_configure("ok", foreground=ACCENT)
        self.log.tag_configure("err", foreground=DANGER)

    def _btn(self, parent, text: str, command, primary: bool = False, danger: bool = False, small: bool = False):
        """Pill-style button via Canvas so corners look rounded."""
        if primary:
            bg, fg, active = ACCENT, "#04201c", "#9af0e0"
        elif danger:
            bg, fg, active = SURFACE2, DANGER, SURFACE
        else:
            bg, fg, active = SURFACE2, INK, SURFACE

        pad_x = 14 if not small else 10
        pad_y = 7 if not small else 5
        f = self.font_sm if small else self.font

        tmp = tk.Label(parent, text=text, font=f)
        tmp.update_idletasks()
        tw = tmp.winfo_reqwidth()
        th = tmp.winfo_reqheight()
        tmp.destroy()

        w = tw + pad_x * 2
        h = th + pad_y * 2
        r = max(h // 2, 1)

        canvas = tk.Canvas(parent, width=w, height=h, bg=parent.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")

        def draw(fill: str) -> None:
            canvas.delete("all")
            canvas.create_oval(0, 0, h, h, fill=fill, outline=fill)
            canvas.create_oval(w - h, 0, w, h, fill=fill, outline=fill)
            canvas.create_rectangle(r, 0, w - r, h, fill=fill, outline=fill)
            canvas.create_text(w // 2, h // 2, text=text, fill=fg, font=f)

        draw(bg)
        canvas.bind("<Button-1>", lambda _e: command())
        canvas.bind("<Enter>", lambda _e: draw(active))
        canvas.bind("<Leave>", lambda _e: draw(bg))
        return canvas

    def _stop_httpd(self) -> None:
        httpd = self.httpd
        self.httpd = None
        self._running = False
        if httpd is None:
            return

        def stop() -> None:
            try:
                httpd.shutdown()
            except Exception:
                pass
            try:
                httpd.server_close()
            except Exception:
                pass

        threading.Thread(target=stop, daemon=True).start()

    def _start_server_async(self) -> None:
        def worker() -> None:
            try:
                httpd = create_server(self.settings)
                httpd.on_log = self._on_log
            except SystemExit as exc:
                self.root.after(0, lambda: self._server_failed(str(exc)))
                return
            except Exception as exc:
                self.root.after(0, lambda: self._server_failed(repr(exc)))
                return

            self.httpd = httpd
            if not os.environ.get("DRIFTBOX_OFFLINE"):
                threading.Thread(target=ensure_font, daemon=True).start()
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            self._running = True
            self._restarting = False
            self.root.after(0, self._on_server_ready)

        threading.Thread(target=worker, daemon=True).start()
        self.root.after(120, self._drain_logs)

    def _server_failed(self, message: str) -> None:
        self._restarting = False
        self.status_var.set(message)
        self._append_log(message, "err")

    def _on_server_ready(self) -> None:
        self._refresh_info()
        if self._running:
            self.root.after(200, self._drain_logs)

    def _on_log(self, ip: str, message: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        self._log_q.append(f"{stamp}  {ip:<15}  {message}")

    def _drain_logs(self) -> None:
        while self._log_q:
            self._append_log(self._log_q.pop(0))
        if self._running:
            self.root.after(200, self._drain_logs)

    def _append_log(self, line: str, tag: str | None = None) -> None:
        self.log.configure(state="normal")
        if tag:
            self.log.insert("end", line + "\n", tag)
        elif "error" in line.lower() or "fail" in line.lower():
            self.log.insert("end", line + "\n", "err")
        elif "uploaded" in line.lower() or "download" in line.lower() or "deleted" in line.lower():
            self.log.insert("end", line + "\n", "ok")
        else:
            self.log.insert("end", line + "\n", "dim")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _refresh_info(self) -> None:
        if not self.httpd:
            return
        local, network = self.httpd.addresses()
        url = self.httpd.public_url()
        display = url.replace("http://", "").replace("https://", "")
        self.url_var.set(display)
        self.storage_var.set(_short_path(self.settings.storage_dir))
        self.root.after(0, lambda u=url: self._draw_qr(u))

        if network:
            pin = "PIN protected" if self.settings.pin else "Open on this network"
            self._status_base = f"Sharing  ·  {pin}"
        else:
            self._status_base = f"Local only  ·  {local.replace('http://', '')}"
        self.status_var.set(self._status_base)

        self._append_log(f"Ready  {url}", "ok")
        self._append_log(f"Storage  {self.settings.storage_dir}", "dim")

    def _draw_qr(self, text: str) -> None:
        self.qr_canvas.delete("all")
        try:
            from .network import _matrix
            m = _matrix(text, 1)
        except Exception:
            m = None
        if not m:
            self.qr_canvas.create_text(
                74, 74,
                text="pip install segno\nfor QR code",
                fill=INK3,
                font=self.font_sm,
                justify="center",
            )
            return

        n = len(m)
        size = 148
        cell = size / n
        self.qr_canvas.configure(width=size, height=size)
        for y, row in enumerate(m):
            for x, v in enumerate(row):
                if v:
                    self.qr_canvas.create_rectangle(
                        x * cell, y * cell, (x + 1) * cell, (y + 1) * cell,
                        fill=QR_FG, outline=QR_FG,
                    )

    def _change_storage(self) -> None:
        if self._restarting:
            return
        initial = str(self.settings.storage_dir)
        chosen = filedialog.askdirectory(
            parent=self.root,
            title="Choose storage folder",
            initialdir=initial if Path(initial).is_dir() else str(Path.home()),
            mustexist=False,
        )
        if not chosen:
            return
        new_path = Path(chosen).expanduser().resolve()
        if new_path == self.settings.storage_dir.resolve():
            return
        try:
            new_path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"Cannot use that folder:\n{exc}", parent=self.root)
            return

        self._restarting = True
        self.status_var.set("Switching storage…")
        self._append_log(f"Storage → {new_path}", "dim")
        # Settings is a frozen dataclass — replace, do not mutate
        self.settings = replace(self.settings, storage_dir=new_path)
        self.storage_var.set(_short_path(new_path))
        save_storage_dir(new_path)

        def stop_then_start() -> None:
            httpd = self.httpd
            self.httpd = None
            self._running = False
            if httpd is not None:
                def stop() -> None:
                    try:
                        httpd.shutdown()
                    except Exception:
                        pass
                    try:
                        httpd.server_close()
                    except Exception:
                        pass
                    self.root.after(150, self._start_server_async)
                threading.Thread(target=stop, daemon=True).start()
            else:
                self.root.after(50, self._start_server_async)

        self.root.after(0, stop_then_start)

    def _copy_url(self) -> None:
        if not self.httpd:
            return
        url = self.httpd.public_url()

        def do_copy() -> None:
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(url)
                self.status_var.set("Address copied")
                self.root.after(1200, lambda: self.status_var.set(self._status_base))
            except tk.TclError:
                self.status_var.set("Could not copy")
                self.root.after(1200, lambda: self.status_var.set(self._status_base))

        self.root.after(0, do_copy)

    def _open_browser(self) -> None:
        if not self.httpd:
            return
        port = self.httpd.server_address[1]
        url = f"http://127.0.0.1:{port}"
        self.root.after(0, lambda: _open_url(url))

    def _quit(self) -> None:
        self._running = False
        self._stop_httpd()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def run(settings: Settings) -> None:
    if sys.platform == "win32":
        try:
            import ctypes
            hwnd = ctypes.windll.kernel32.GetConsoleWindow()
            if hwnd and (getattr(sys, "frozen", False) or not sys.stdout.isatty()):
                ctypes.windll.user32.ShowWindow(hwnd, 0)
        except Exception:
            pass

    ControlPanel(settings).run()