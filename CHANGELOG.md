# Changelog

## 1.3.0

- Desktop control panel (`--gui` / `Driftbox.pyw` / frozen builds): native window with QR, address, activity log
- Change storage folder from the panel; preference saved in `~/.driftbox/config.json`
- Root `build_desktop.py`: detect OS, install build deps, optional icon, run PyInstaller, verify output
- Windows icon generator (`scripts/make_icon.py`) matching the web favicon → `packaging/windows/icon.ico`
- Frozen path helpers so PyInstaller bundles still find `web/` and fonts
- Packaging notes (`docs/build_desktop.md`) and Linux `.desktop` entry
- CI: drop macOS runners; keep Python 3.9 on `ubuntu-24.04`
- Default storage for frozen apps: `~/Driftbox` (overridable via GUI or `-d`)
- Version and packaging metadata aligned at 1.3.0

## 1.2.0

- Atomic streaming uploads (no more loading whole files into RAM)
- PIN with progressive backoff and per-IP rate limit
- Range requests, ETag / 304, HEAD support
- Safer Origin checks and sandboxed previews
- Multi-address QR list and smarter LAN ranking
- Offline font fallback and CI smoke tests

## 1.1.0

- First public release with the glass UI and one-command start

## 1.0.0

- Initial private version