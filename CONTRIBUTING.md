# CONTRIBUTING.md
# Contributing

Thanks for helping. Driftbox stays deliberately small: standard library on the server, plain
HTML/CSS/JS on the client, one dependency (`segno`, for the QR code).

```bash
git clone https://github.com/q31r/driftbox && cd driftbox
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e .
python run.py
```

- Keep new features dependency-free unless there is a strong reason.
- UI changes: check the narrow (phone) layout and both themes.
- Network detection bugs: include the output of `ifconfig`, `ip -4 -o addr` or `ipconfig`
  (remove anything private) and say whether a VPN or hotspot was active.