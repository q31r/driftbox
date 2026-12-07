# Desktop control panel — checklist

Native tkinter control panel for `--gui` and frozen builds (`.exe` / `.app` / Linux binary). Terminal mode stays unchanged.

## Replace entirely

| Path | What it is |
| --- | --- |
| `driftbox/gui.py` | Control panel (QR, address, Copy, storage Change…, activity log) |
| `driftbox/__main__.py` | Opens GUI when `--gui` or when running as a frozen app |
| `Driftbox.pyw` | Windows double-click launcher (no console) |
| `driftbox/fonts.py` | Same as before + `_bundle_dir()` for PyInstaller |
| `driftbox/server.py` | Same as before + `_bundle_dir()` for `WEB_DIR` |
| `driftbox/config.py` | Settings + optional `~/.driftbox/config.json` for storage preference |
| `driftbox/network.py` | LAN ranking; Windows subprocess without console flash |

## Add

| Path | What it is |
| --- | --- |
| `build_desktop.py` | Root build script (detect OS, deps, icon, PyInstaller) |
| `docs/build_desktop.md` | Build docs (quick + manual commands) |
| `packaging/linux/driftbox.desktop` | Linux desktop menu entry |
| `packaging/windows/icon.ico` | Windows exe icon (from `scripts/make_icon.py`) |

`scripts/make_icon.py` may live under your private `scripts/` folder (gitignored). `build_desktop.py` calls it when the icon is missing.

## Optional

**README.md** — Desktop section points at `--gui`, `Driftbox.pyw`, `python build_desktop.py`, and storage **Change…**.

**.gitignore** should include:

```
build/
dist/
*.spec
scripts/
```

## Do not change

- Terminal flow: `serve()`, `python run.py`, `driftbox`, `python -m driftbox`
- Web UI under `driftbox/web/` (aside from file-input `accept` for all file types)
- Tests (aside from CI matrix: no macOS, Python 3.9 on ubuntu-24.04)

## Behaviour

| How you start | Result |
| --- | --- |
| `python run.py` / `driftbox` | Terminal (QR + logs in the terminal) |
| `python run.py --gui` / `Driftbox.pyw` | Control panel window |
| Frozen `.exe` / `.app` / Linux binary | Control panel window (automatic) |

Flags still work in GUI/frozen mode: `--pin`, `-p`, `-d`, `--ip`, `--max-size`, etc.

Storage can be changed from the panel; preference is saved to `~/.driftbox/config.json` and reused on the next launch (unless `-d` is passed).

## Quick test (no PyInstaller)

```bash
pip install -e .
python run.py --gui
```

Expect a dark window: title, QR, address + Copy, Storage + Change…, Open in browser, Stop, and an Activity log. Closing the window stops the server.

## Build

From the **repo root** (not `scripts/`):

```bash
python build_desktop.py
# or:  python build_desktop.py --clean
```

| OS | Output |
| --- | --- |
| Windows | `dist/Driftbox.exe` |
| macOS | `dist/Driftbox.app` |
| Linux | `dist/driftbox` |

Details: `docs/build_desktop.md`. PyInstaller is not cross-compiling — build each target on that OS.