# Contributing

Small, focused changes are easiest to review.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
pip install segno           # optional, for QR codes
```

## Checks before a PR

```bash
python -m compileall -q driftbox
python -m unittest discover -s tests -v
python run.py --no-browser  # smoke the terminal UI
python run.py --gui         # smoke the control panel (needs a display)
```

Optional desktop binary (on the OS you care about):

```bash
python build_desktop.py --clean
```

## Style

- Prefer the standard library. New dependencies need a clear reason.
- Match the tone of nearby code: short functions, few comments, type hints where they help.
- Keep the web UI vanilla (no framework). CSS stays in `style.css`.
- Terminal mode (`serve`) and GUI mode (`gui.run`) should both keep working.
- Do not put project build tooling under `scripts/` — that folder is personal / gitignored. Root helpers like `build_desktop.py` are fine.
- User preferences that should survive restarts belong in `~/.driftbox/` (see `config.py`), not in the repo.

## Commit messages

Present tense, under ~72 characters when possible:

- `fix LAN ranking on Windows adapters`
- `add progressive PIN backoff`
- `document desktop packaging`

## Scope

Bug fixes and small UX improvements are welcome. Large redesigns: open an issue first.