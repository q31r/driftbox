# Troubleshooting

Quick fixes for the most common Driftbox issues.

## Other devices cannot open the page

1. **Same network** — Phone and PC must share the same Wi‑Fi (or Ethernet). Guest / “client isolation” networks block device-to-device traffic.
2. **VPN** — Disconnect VPN or pass the real Wi‑Fi IP: `python run.py --ip 192.168.1.20`.
3. **Firewall** — Allow inbound TCP on the port Driftbox prints (default `8000`).
4. **Wrong address** — Prefer the address labeled for Wi‑Fi/Ethernet in the terminal or panel, not `127.0.0.1` on another device.
5. **Corporate / school Wi‑Fi** — Often blocks peers. A phone hotspot is a reliable test.

## QR code missing

Install optional QR support:

```bash
pip install segno
```

Without `segno`, URLs still work; only the QR graphic is skipped.

## Port already in use

Driftbox tries the preferred port and a few next ones. Pick another:

```bash
python run.py -p 9000
```

## PIN problems

- Set with `--pin 4821` or env `DRIFTBOX_PIN`.
- Clear site cookies for the Driftbox origin if the browser keeps an old session.
- Too many wrong tries trigger a short backoff; wait and retry.

## Desktop panel (`--gui` / `.exe`)

| Symptom | What to try |
| --- | --- |
| Window does not open on Linux | Install Tk: `sudo apt install python3-tk` (Debian/Ubuntu) or `sudo dnf install python3-tkinter` (Fedora) |
| Console flashes on Windows | Use a current build; LAN lookup and “Open in browser” avoid visible consoles |
| Storage path did not stick | Change it with **Change…** in the panel (saved under `~/.driftbox/config.json`), or pass `-d` |
| Taskbar icon looks wrong | Rebuild with `python build_desktop.py --clean` so `packaging/windows/icon.ico` is bundled |

## Uploads fail or stop

- Check free disk space in the storage folder.
- Large files need a stable LAN; avoid VPN while transferring.
- Default max upload is 4096 MB per file (`--max-size` to change).
- On the web UI, use **Choose files** (all file types) or drag-and-drop.

## Where are my files?

| How you run | Default folder |
| --- | --- |
| From source (`python run.py`) | `storage/` next to the repo |
| Frozen app (`.exe` / `.app`) | `~/Driftbox` (e.g. `C:\Users\You\Driftbox`) |

Override with `-d path` or the panel **Change…** button. Preference (without `-d`) is stored in:

- Windows: `%USERPROFILE%\.driftbox\config.json`
- macOS / Linux: `~/.driftbox/config.json`

## Build / PyInstaller

- Build **on** the OS you target (`python build_desktop.py`). No cross-compile.
- Close a running `Driftbox.exe` before rebuilding on Windows (`Access is denied` otherwise).
- Details: [build_desktop.md](build_desktop.md).

## Still stuck?

Open an issue with:

- OS and how you started Driftbox (terminal, `--gui`, or `.exe`)
- Exact error text or a short description
- Whether other devices are on the same Wi‑Fi and whether a VPN is on