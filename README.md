# README.md
<div align="center">

# Driftbox

**Share files across your local network from a clean, glass-style web page.**  
Open it on your computer, scan the QR code with your phone, and drop files both ways. No cloud, no accounts.

[![CI](https://github.com/q31r/driftbox/actions/workflows/ci.yml/badge.svg)](https://github.com/q31r/driftbox/actions)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

<img src="docs/screenshots/desktop-dark.png" alt="Driftbox on desktop, dark theme" width="860">

</div>

<p align="center">
  <img src="docs/screenshots/desktop-light.png" alt="Light theme" width="420">
  <img src="docs/screenshots/mobile-dark.png" alt="Phone layout" width="178">
</p>

## Quick start

```bash
git clone https://github.com/q31r/driftbox && cd driftbox
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
driftbox                           # or: python run.py
```

Your browser opens automatically. On another device on the same Wi-Fi, scan the QR code in the
terminal (or on the page) or type the **Network** address Driftbox prints.

## Features

- Drag files anywhere on the page, pick them, or paste images, files and text with Ctrl+V
- Several uploads at once, with live progress, speed, and the ability to cancel
- Files are streamed to disk, so memory stays flat even for multi-gigabyte videos
- Files keep their original name and format. Duplicates become `photo (1).png`
- Previews for images, video (with seeking), audio, PDF and text, with arrow-key navigation
- Search, type filters, copy link, two-step delete
- Write a note on your phone and read it on your computer
- QR code in the terminal and on the page, browser opens on start
- Dark and light themes, responsive layout, reduced-motion friendly
- Optional PIN with rate limiting, automatic port fallback, works offline
- Desktop window mode: double-click `Driftbox.pyw` (or run `driftbox --gui`). It opens the interface in an app-style window using Edge, Chrome, Brave or Chromium, and closing it stops sharing

## Options

| Flag | Meaning | Default |
| --- | --- | --- |
| `-p, --port` | Preferred port (the next free one is used if busy) | `8000` |
| `-d, --dir` | Folder for shared files | `./storage` |
| `--pin PIN` | Require a PIN (or set `DRIFTBOX_PIN`) | off |
| `--ip ADDRESS` | Force the address shown to other devices | auto |
| `--gui` | Open Driftbox in its own window instead of the terminal | off |
| `--max-size MB` | Largest single upload | `4096` |
| `--host` | Interface to bind | `0.0.0.0` |
| `--no-browser` | Do not open the browser on start | off |
| `-V, --version` | Print the version | |

## Troubleshooting

**The QR code or address points to the wrong network (VPN, Docker, hotspot).**  
Driftbox lists every network adapter and ranks them: real Wi-Fi and Ethernet addresses in private
ranges come first, while VPN tunnels, Docker, WSL and virtual adapters are pushed down or skipped.
Other candidates are printed on `Also` lines and offered as buttons on the page. If the choice is still wrong, force it with `--ip 192.168.1.20`.  
When you open Driftbox from another device, the address that device used is shown, since it is known to work.

**Does Driftbox change my files?**  
No. Whatever the browser sends is written to disk byte for byte, and served back the same way, for every file type
and size (checked with automated tests for HEIC, MOV, DNG, archives, empty files and multi-megabyte files). The only place a
format can change is *before* the upload, in the device's own file picker. If a phone still hands over a converted
photo, pick it through *Browse* (the Files app). Dragging a photo out of the macOS Photos app also exports a JPEG,
so drag the file from Finder instead.

**The page does not open from my phone.**  
Both devices must be on the same network. On Windows, allow Python through the firewall for
*Private networks* when prompted. Some guest Wi-Fi networks block device-to-device traffic.

**The font looks different.**  
Driftbox downloads Plus Jakarta Sans once on first run and serves it locally afterwards. Offline,
it uses your system font. Fetch it manually with `python -m driftbox.fonts`.

## Project layout

```
driftbox/
├── Driftbox.pyw        double-click launcher for the desktop window
├── run.py              entry point (also: python -m driftbox, or the `driftbox` command)
├── pyproject.toml
├── driftbox/
│   ├── config.py       settings and command-line flags
│   ├── server.py       routes, PIN auth, uploads, range downloads
│   ├── storage.py      safe names, atomic writes, file listing
│   ├── network.py      LAN address ranking and QR rendering
│   ├── fonts.py        one-time font download
│   ├── gui.py          desktop window mode (--gui)
│   └── web/            index.html, style.css, app.js
└── docs/screenshots/   images used in this README
```

## Security

Driftbox is built for a network you trust. Anyone who can reach the address can upload and delete
files unless you set a PIN. The PIN is sent over plain HTTP, so it keeps casual visitors out, not
attackers on the same network. Failed PIN attempts are rate-limited. Uploaded files are served with
a sandboxing header and are never executed. Do not expose the port to the internet.

## Contributing

Issues and pull requests are welcome, see [CONTRIBUTING.md](CONTRIBUTING.md). Released under the [MIT License](LICENSE).