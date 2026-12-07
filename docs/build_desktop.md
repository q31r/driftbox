# Build desktop apps (Windows / macOS / Linux)

PyInstaller does **not** cross-compile. Build each OS **on that OS**.

## Quick build (recommended)

From the **repo root**:

```bash
python build_desktop.py
```

Useful flags:

```bash
python build_desktop.py --clean          # wipe build/, dist/, *.spec first
python build_desktop.py --skip-install   # do not pip install deps
python build_desktop.py --icon path/to/icon.ico   # Windows .ico or macOS .icns
```

What the script does:

1. Detects Windows / macOS / Linux  
2. Checks Python 3.9+ and repo layout  
3. Installs the project (`pip install -e .`) plus `pyinstaller`, `segno`, and `pillow` if needed  
4. On Windows, generates `packaging/windows/icon.ico` via `scripts/make_icon.py` when missing  
5. Runs PyInstaller with the correct flags for that OS  
6. Verifies the output under `dist/`

| OS | Output |
| --- | --- |
| Windows | `dist/Driftbox.exe` |
| macOS | `dist/Driftbox.app` |
| Linux | `dist/driftbox` |

`build_desktop.py` lives in the **repo root** (not under `scripts/`).

## Prerequisites (if you build by hand)

```bash
pip install -e .
pip install pyinstaller segno pillow
```

On Linux, Tk may be required when running from source:

```bash
# Debian / Ubuntu
sudo apt install python3-tk
# Fedora
sudo dnf install python3-tkinter
```

## Windows icon

Favicon-matched `.ico` (teal tile + wave):

```bash
pip install pillow
python scripts/make_icon.py
```

Writes `packaging/windows/icon.ico`. `build_desktop.py` calls this automatically when the file is missing.

## Manual PyInstaller commands

Only if you prefer not to use `build_desktop.py`.

### Windows → `Driftbox.exe`

```bat
pyinstaller --noconfirm --clean --windowed --onefile ^
  --name Driftbox ^
  --paths . ^
  --hidden-import driftbox.gui ^
  --add-data "driftbox/web;driftbox/web" ^
  --add-data "packaging/windows/icon.ico;packaging/windows" ^
  --collect-all segno ^
  --icon packaging\windows\icon.ico ^
  run.py
```

- Output: `dist\Driftbox.exe`  
- Double-click opens the control panel (no console)  
- Storage defaults to `%USERPROFILE%\Driftbox` (changeable in the panel)

### macOS → `Driftbox.app`

```bash
pyinstaller --noconfirm --clean --windowed --onedir \
  --name Driftbox \
  --paths . \
  --hidden-import driftbox.gui \
  --add-data "driftbox/web:driftbox/web" \
  --collect-all segno \
  run.py
```

- Output: `dist/Driftbox.app`  
- For wider distribution: `codesign` and notarize with an Apple Developer ID  

Optional: `--icon path/to/icon.icns`

### Linux → binary

```bash
pyinstaller --noconfirm --clean --onefile \
  --name driftbox \
  --paths . \
  --hidden-import driftbox.gui \
  --add-data "driftbox/web:driftbox/web" \
  --collect-all segno \
  run.py
```

- Output: `dist/driftbox`  
- Run: `./dist/driftbox`  
- Menu entry: copy `packaging/linux/driftbox.desktop` to `~/.local/share/applications/` and put the binary on your `PATH` (e.g. `~/.local/bin/`)

## What stays the same

| How you start | Result |
| --- | --- |
| `python run.py` / `driftbox` / `python -m driftbox` | Terminal mode (QR and logs in the terminal) |
| `python run.py --gui` / double-click `Driftbox.pyw` | Control panel window |
| Frozen `.exe` / `.app` / Linux binary | Control panel window (automatic) |

CLI flags still work in GUI and frozen builds: `--pin`, `-p`, `-d`, `--ip`, `--max-size`, `--no-browser`, etc.

The panel can change the storage folder at runtime; the choice is stored in `~/.driftbox/config.json`.

## Notes

- `--add-data` uses `;` on Windows and `:` on macOS/Linux.  
- Web assets must be inside the bundle (`--add-data` + `_bundle_dir()` in `server.py` / `fonts.py`).  
- Stale builds: `python build_desktop.py --clean` or delete `build/`, `dist/`, and `*.spec` yourself. 