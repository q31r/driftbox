#!/usr/bin/env python3
"""Build Driftbox desktop apps for the OS you are on.

Detects Windows / macOS / Linux, installs build deps if needed, generates the
Windows icon when missing, then runs PyInstaller with the right flags.

  python build_desktop.py
  python build_desktop.py --clean
  python build_desktop.py --skip-install
  python build_desktop.py --icon path/to/icon.ico

Put this file in the repo root (not scripts/). Run it from anywhere; it finds
the repo via this file's location.

PyInstaller does not cross-compile: build each OS on that OS.
"""
from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MIN_PY = (3, 9)
ENTRY = ROOT / "run.py"
WEB = ROOT / "driftbox" / "web"
ICON_WIN = ROOT / "packaging" / "windows" / "icon.ico"
MAKE_ICON = ROOT / "scripts" / "make_icon.py"


# ── style ────────────────────────────────────────────────────────────────────
def _use_color() -> bool:
    return sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _use_color() else text


def banner(text: str) -> None:
    print()
    print(_c("1;36", "─" * 56))
    print(_c("1;36", f"  {text}"))
    print(_c("1;36", "─" * 56))


def step(n: int, total: int, msg: str) -> None:
    print(_c("1;36", f"\n[{n}/{total}]") + f" {msg}")


def ok(msg: str) -> None:
    print(_c("1;32", "  ✓") + f" {msg}")


def warn(msg: str) -> None:
    print(_c("1;33", "  !") + f" {msg}")


def fail(msg: str, code: int = 1) -> None:
    print(_c("1;31", "  ✗") + f" {msg}", file=sys.stderr)
    raise SystemExit(code)


def info(msg: str) -> None:
    print(f"    {msg}")


# ── helpers ──────────────────────────────────────────────────────────────────
def run(cmd: list[str], *, cwd: Path | None = None, env: dict | None = None) -> None:
    display = " ".join(str(c) for c in cmd)
    if len(display) > 120:
        display = display[:117] + "..."
    info(f"$ {display}")
    try:
        subprocess.run(
            cmd,
            cwd=str(cwd or ROOT),
            env=env,
            check=True,
        )
    except FileNotFoundError:
        fail(f"Command not found: {cmd[0]}")
    except subprocess.CalledProcessError as exc:
        fail(f"Command failed (exit {exc.returncode}): {cmd[0]}")


def pip_install(*packages: str) -> None:
    run([sys.executable, "-m", "pip", "install", "--upgrade", *packages])


def system() -> str:
    s = platform.system()
    if s == "Darwin":
        return "macos"
    if s == "Windows":
        return "windows"
    if s == "Linux":
        return "linux"
    fail(f"Unsupported OS: {s}")


# ── checks ───────────────────────────────────────────────────────────────────
def check_python() -> None:
    if sys.version_info < MIN_PY:
        fail(f"Python {MIN_PY[0]}.{MIN_PY[1]}+ required (you have {platform.python_version()})")
    if getattr(sys, "frozen", False):
        fail("Run this with a normal Python interpreter, not a frozen binary")
    ok(f"Python {platform.python_version()} ({sys.executable})")


def check_repo() -> None:
    missing = [p for p in (ENTRY, WEB, ROOT / "driftbox") if not p.exists()]
    if missing:
        fail(
            "Repo layout incomplete. Expected run.py, driftbox/, driftbox/web/ next to this script.\n"
            f"    Missing: {', '.join(str(p.relative_to(ROOT)) for p in missing)}"
        )
    if not (WEB / "index.html").is_file():
        fail("driftbox/web/index.html is missing")
    ok(f"Repo root: {ROOT}")


def check_tk(os_name: str) -> None:
    try:
        import tkinter  # noqa: F401
        ok("tkinter available")
    except ImportError:
        if os_name == "linux":
            warn("tkinter missing — install before running the app:")
            info("Debian/Ubuntu:  sudo apt install python3-tk")
            info("Fedora:         sudo dnf install python3-tkinter")
        elif os_name == "macos":
            warn("tkinter missing — use python.org or Homebrew python with Tk")
        else:
            warn("tkinter missing — reinstall Python from python.org with Tcl/Tk")


# ── install ──────────────────────────────────────────────────────────────────
def ensure_packages(skip: bool) -> None:
    if skip:
        warn("Skipping dependency install (--skip-install)")
        return

    need: list[str] = []
    for mod, pkg in (
        ("PyInstaller", "pyinstaller"),
        ("segno", "segno"),
        ("PIL", "pillow"),
    ):
        try:
            __import__(mod)
            ok(f"{pkg} already installed")
        except ImportError:
            need.append(pkg)

    try:
        import driftbox  # noqa: F401
        ok("driftbox importable")
    except ImportError:
        need.append("-e")

    if need or True:
        print("    Installing / refreshing packages...")
        run([sys.executable, "-m", "pip", "install", "-e", str(ROOT)])
        extras = [p for p in need if p != "-e"]
        if extras:
            pip_install(*extras)
        for mod, pkg in (("PyInstaller", "pyinstaller"), ("segno", "segno"), ("PIL", "pillow")):
            try:
                __import__(mod)
            except ImportError:
                fail(f"Still cannot import {mod} after install — check pip / venv")
        ok("Build dependencies ready")


# ── icon ─────────────────────────────────────────────────────────────────────
def ensure_windows_icon(custom: Path | None) -> Path | None:
    if custom:
        if not custom.is_file():
            fail(f"Icon not found: {custom}")
        ok(f"Using icon: {custom}")
        return custom

    if ICON_WIN.is_file():
        ok(f"Icon present: {ICON_WIN.relative_to(ROOT)}")
        return ICON_WIN

    if MAKE_ICON.is_file():
        info("Generating packaging/windows/icon.ico ...")
        try:
            run([sys.executable, str(MAKE_ICON)])
        except SystemExit:
            warn("make_icon.py failed — building without a custom icon")
            return None
        if ICON_WIN.is_file():
            ok(f"Icon generated: {ICON_WIN.relative_to(ROOT)}")
            return ICON_WIN
        warn("Icon script ran but icon.ico missing — continuing without icon")
        return None

    warn("No icon.ico and no scripts/make_icon.py — building without icon")
    return None


# ── clean ────────────────────────────────────────────────────────────────────
def clean_artifacts() -> None:
    for name in ("build", "dist"):
        path = ROOT / name
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
            ok(f"Removed {name}/")
    for spec in ROOT.glob("*.spec"):
        spec.unlink(missing_ok=True)
        ok(f"Removed {spec.name}")


# ── pyinstaller ──────────────────────────────────────────────────────────────
def pyinstaller_cmd(os_name: str, icon: Path | None) -> list[str]:
    sep = ";" if os_name == "windows" else ":"
    name = "Driftbox" if os_name != "linux" else "driftbox"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--name", name,
        "--paths", str(ROOT),
        "--hidden-import", "driftbox.gui",
        "--add-data", f"{WEB}{sep}driftbox/web",
        "--collect-all", "segno",
    ]

    if os_name == "windows":
        cmd += ["--windowed", "--onefile"]
        if icon:
            cmd += ["--icon", str(icon)]
            # So tkinter can load the same .ico for the window / taskbar
            cmd += ["--add-data", f"{icon}{sep}packaging/windows"]
    elif os_name == "macos":
        cmd += ["--windowed", "--onedir"]
        if icon and icon.suffix.lower() == ".icns":
            cmd += ["--icon", str(icon)]
    else:
        cmd += ["--onefile"]

    cmd.append(str(ENTRY))
    return cmd


def output_path(os_name: str) -> Path:
    if os_name == "windows":
        return ROOT / "dist" / "Driftbox.exe"
    if os_name == "macos":
        return ROOT / "dist" / "Driftbox.app"
    return ROOT / "dist" / "driftbox"


# ── main ─────────────────────────────────────────────────────────────────────
def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Build Driftbox desktop binary for this OS",
    )
    parser.add_argument("--clean", action="store_true", help="Remove build/, dist/, *.spec first")
    parser.add_argument("--skip-install", action="store_true", help="Do not pip install deps")
    parser.add_argument("--icon", type=Path, default=None, help="Path to .ico (Windows) or .icns (macOS)")
    args = parser.parse_args(argv)

    os_name = system()
    total = 6
    t0 = time.time()

    banner(f"Driftbox desktop build · {os_name} · {platform.machine()}")

    step(1, total, "Check Python")
    check_python()

    step(2, total, "Check repository layout")
    check_repo()
    check_tk(os_name)

    step(3, total, "Dependencies")
    ensure_packages(args.skip_install)

    step(4, total, "Prepare")
    if args.clean:
        clean_artifacts()
    else:
        info("Tip: pass --clean to wipe previous build/ and dist/")
    icon = None
    if os_name == "windows":
        icon = ensure_windows_icon(args.icon.resolve() if args.icon else None)
    elif args.icon:
        icon = args.icon.resolve()
        if not icon.is_file():
            fail(f"Icon not found: {icon}")
        ok(f"Using icon: {icon}")

    step(5, total, "PyInstaller")
    run(pyinstaller_cmd(os_name, icon))

    step(6, total, "Verify output")
    out = output_path(os_name)
    if not out.exists():
        candidates = list((ROOT / "dist").glob("**/*")) if (ROOT / "dist").exists() else []
        fail(
            f"Expected output missing: {out}\n"
            f"    dist contains: {[str(c.relative_to(ROOT)) for c in candidates[:20]]}"
        )

    size = None
    if out.is_file():
        size = out.stat().st_size
    elif out.is_dir():
        size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())

    ok(f"Built {out.relative_to(ROOT)}" + (f"  ({size / 1048576:.1f} MB)" if size else ""))
    elapsed = time.time() - t0
    banner(f"Done in {elapsed:.1f}s")

    if os_name == "windows":
        info(r"Run:  dist\Driftbox.exe")
    elif os_name == "macos":
        info("Run:  open dist/Driftbox.app")
        info("Optional: codesign & notarize for distribution outside your Mac")
    else:
        info("Run:  ./dist/driftbox")
        info("Optional menu entry: packaging/linux/driftbox.desktop → ~/.local/share/applications/")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        fail("Interrupted", code=130)