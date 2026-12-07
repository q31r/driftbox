# Driftbox

[![CI](https://github.com/q31r/driftbox/actions/workflows/ci.yml/badge.svg)](https://github.com/q31r/driftbox/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-1.3.0-brightgreen.svg)](CHANGELOG.md)

Share files across your local network from a clean web page — or a small desktop window. No accounts, no cloud, no setup.

<p align="center">
  <img src="docs/screenshots/desktop-dark.png" alt="Driftbox on desktop (dark)" width="720">
</p>

<p align="center">
  <img src="docs/screenshots/desktop-light.png" alt="Driftbox on desktop (light)" width="340">
  &nbsp;
  <img src="docs/screenshots/mobile-dark.png" alt="Driftbox on phone" width="200">
</p>

## Why

AirDrop is great until someone is on Android, Windows, or the wrong Apple ID. Driftbox is a single Python process that:

- serves a glass-style page on your LAN
- streams uploads of any size (photos, video, documents)
- shows a QR code so phones can join in one scan
- optionally protects access with a PIN
- can open as a native control panel (no terminal) on Windows, macOS, and Linux

Everything stays on your machines. Stop the process and it is gone.

## Install

```bash
git clone https://github.com/q31r/driftbox.git
cd driftbox
pip install -e .
```

Optional QR codes in the terminal and the desktop panel:

```bash
pip install segno
```

## Use

**Terminal** (default):

```bash
python run.py
# or:  driftbox
# or:  python -m driftbox
```

You get a local URL, network URLs, and a QR code. Open the page on this computer or scan from a phone on the same Wi‑Fi.

**Desktop control panel** (no terminal window):

```bash
python run.py --gui
```

On Windows you can also double-click `Driftbox.pyw`.

In the panel you can copy the address, open the page in a browser, change the **storage folder**, and stop the server. The chosen folder is remembered in `~/.driftbox/config.json`.

**Frozen app** (`.exe` / `.app` / Linux binary):

```bash
python build_desktop.py
```

See [docs/build_desktop.md](docs/build_desktop.md) for flags, icons, and manual PyInstaller commands.

| Flag | Meaning |
| --- | --- |
| `-p 9000` | preferred port (tries the next few if busy) |
| `-d ~/Shared` | storage folder |
| `--pin 4821` | require a PIN (or set `DRIFTBOX_PIN`) |
| `--max-size 2048` | max single upload in MB (default 4096) |
| `--ip 192.168.1.20` | force the address shown to others |
| `--gui` | open the native control panel |
| `--no-browser` | do not open a browser tab on start |
| `-V` | print version |

## Tips

- Same Wi‑Fi (or Ethernet) for every device. Guest networks and client isolation block device-to-device traffic.
- VPNs often hide your real LAN address; disconnect or pass `--ip` with your Wi‑Fi IP.
- Corporate or school networks may block peer connections; a phone hotspot usually works.
- Files land under `storage/` by default from source, or `~/Driftbox` for frozen apps — change anytime with `-d` or the panel’s **Change…** button.

## How it works

1. Binds a small HTTP server on your machine.
2. Ranks local interfaces (prefers real Wi‑Fi/Ethernet, deprioritizes VPN/Docker/tunnels).
3. Serves a static UI from `driftbox/web/` and streams uploads to disk via temporary `.part` files.
4. Optional PIN uses an HttpOnly cookie and constant-time comparison.

No database, no accounts, no external services at runtime (font download is optional and skipped offline).

## Platform notes

| | |
| --- | --- |
| **Windows** | Python 3.9+, or double-click `Driftbox.pyw` / a built `.exe` |
| **macOS** | Python 3.9+ from python.org or Homebrew; build `.app` with `python build_desktop.py` |
| **Linux** | Python 3.9+; install `python3-tk` if you use `--gui` from source |
| **iOS / Android** | Only the web page in the browser — scan the QR |

## Privacy

- Traffic stays on your LAN (or localhost).
- No analytics, no telemetry, no accounts.
- PIN is optional; without it, anyone on the network who can reach the port can upload and download.
- Previews are sandboxed in the browser; downloads are the original bytes.

## License

[MIT](LICENSE)