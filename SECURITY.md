# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| 1.3.x | Yes |
| 1.2.x | Best effort |
| < 1.2 | No |

## What Driftbox is

Driftbox is a **local network** file-sharing tool. It is not a cloud service:

- No accounts, no telemetry, no remote backend
- Traffic stays on your LAN (or localhost)
- Optional PIN protects the web UI with an HttpOnly cookie

Anyone who can reach the listening port on your network can upload and download **unless** a PIN is set. Treat an open Driftbox instance like an open shared folder on that Wi‑Fi.

## Reporting a vulnerability

Please **do not** open a public issue for security-sensitive reports.

1. Email or contact the maintainer via GitHub ([q31r](https://github.com/q31r)) with a private message if available.
2. Include: Driftbox version, OS, how you run it (terminal / GUI / frozen), and steps to reproduce.
3. Allow a reasonable time for a fix before public disclosure.

## Hardening tips for users

- Use `--pin` (or `DRIFTBOX_PIN`) on untrusted networks.
- Prefer a private Wi‑Fi; avoid guest networks with client isolation *or* open public hotspots.
- Stop the process when you are done sharing.
- Keep the storage folder on a volume you control; the desktop panel can change the path.