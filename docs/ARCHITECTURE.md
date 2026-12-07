# Architecture

Driftbox is a single-process LAN file share: a small HTTP server, a static web UI, optional terminal output, and an optional tkinter control panel.

## Layout

```
driftbox/
  __main__.py      # CLI entry: terminal serve() or gui.run()
  config.py        # argparse Settings + ~/.driftbox/config.json
  server.py        # ThreadingHTTPServer + request handler
  storage.py       # Files on disk, .part uploads, listing
  network.py       # LAN IP ranking, QR helpers
  gui.py           # Desktop control panel
  fonts.py         # Optional font download for the web UI
  web/             # index.html, app.js, style.css
run.py             # Thin launcher
build_desktop.py   # PyInstaller helper (repo root)
```

## Runtime modes

| Entry | Behavior |
| --- | --- |
| `python run.py` / `driftbox` | Terminal: print URLs + QR, `serve()` |
| `python run.py --gui` / `Driftbox.pyw` | Tk panel; server on a background thread |
| Frozen `.exe` / `.app` / binary | Same as GUI by default |

CLI flags (`-p`, `-d`, `--pin`, …) apply in all modes. Storage preference from the panel is stored in `~/.driftbox/config.json` unless `-d` is passed.

## Request path

1. **Bind** — Preferred port, then a few neighbors if busy.
2. **Addresses** — `network.lan_candidates()` ranks private IPv4 (Wi‑Fi/Ethernet up, VPN/Docker down).
3. **HTTP** — Custom handler on `ThreadingHTTPServer`:
   - Static UI from `web/` (path resolved via `_bundle_dir()` when frozen)
   - Upload stream to `*.part` then atomic rename
   - Download with Range / ETag where applicable
   - Optional PIN gate (cookie, constant-time compare, rate limit)
4. **Storage** — Plain files under `settings.storage_dir` (default `./storage` from source, `~/Driftbox` when frozen).

## Web UI

Vanilla HTML/CSS/JS. No framework. Talks to the same origin API (list, upload, download, delete, preview). Previews are sandboxed in the browser.

## Desktop panel

`gui.py` starts the server asynchronously, shows QR + public URL, Copy / Open in browser, **Change…** storage (restart server with `dataclasses.replace` on frozen `Settings`), and an activity log fed by `httpd.on_log`.

## Packaging

`build_desktop.py` runs PyInstaller on the current OS only (`--windowed --onefile` on Windows, etc.), bundles `driftbox/web` and the Windows icon. See [build_desktop.md](build_desktop.md).

## Design constraints

- Standard library first; `segno` and `pillow` are optional (QR / icon build).
- No database, no accounts, no cloud.
- Terminal and GUI paths must both keep working.