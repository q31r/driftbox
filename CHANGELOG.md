# CHANGELOG.md
# Changelog

## 1.2.0 – 2026-12-04

- Desktop window mode now downloads the interface font correctly.
- PIN protection is stronger: progressive delay and temporary lockout after repeated failures.
- Basic Origin checking on upload and delete requests.
- Uploads can be cancelled while in progress.
- Leftover temporary `.part` files are cleaned up automatically.
- HEAD requests are supported for files and static assets.
- Unit tests run in CI on every push and pull request.
- Repository links updated.

## 1.1.0

- Desktop window mode (`--gui`, or double-click `Driftbox.pyw`): the interface opens in its own app-style window and
  closing it stops sharing. When several network addresses exist, the page lets you switch between them.
- Uploads are stored and served byte for byte, for every file type and size.
- Plus Jakarta Sans as the interface font. It is downloaded once on first run and then served locally,
  so Driftbox keeps working offline. Without it, the UI falls back to system fonts.
- One "Choose files" button for every device. Its file filter lists HEIC explicitly, which is meant to make iOS hand over the original file.
- Network address detection ranks every adapter instead of trusting the default route, so a VPN
  tunnel (for example `198.18.0.1`) no longer replaces the real Wi-Fi or hotspot address.
- When the page is opened through a real LAN address, that address is used for the QR code and links.
- CI, `pyproject.toml`, `python -m driftbox`, `--version`.

## 1.0.0

- First release: drag-and-drop uploads, previews, QR code, optional PIN, light and dark themes.