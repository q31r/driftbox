# driftbox/network.py
from __future__ import annotations

import ipaddress
import os
import re
import socket
import subprocess
from functools import lru_cache
from typing import NamedTuple

try:
    import segno
except ImportError:
    segno = None

_REJECT = [ipaddress.ip_network(n) for n in (
    "0.0.0.0/8", "127.0.0.0/8", "169.254.0.0/16", "198.18.0.0/15", "224.0.0.0/4", "240.0.0.0/4")]
_RANGE_SCORE = [
    (ipaddress.ip_network("192.168.0.0/16"), 30),
    (ipaddress.ip_network("172.16.0.0/12"), 25),
    (ipaddress.ip_network("10.0.0.0/8"), 20),
    (ipaddress.ip_network("100.64.0.0/10"), 2),
]
_VIRTUAL = re.compile(
    r"utun|\btun\d|\btap|ppp|\bwg\d|wireguard|wintun|tailscale|zerotier|docker|veth|\bbr-|virbr|vmnet|vbox|"
    r"vethernet|hyper-v|virtual|loopback|awdl|llw|anpi|clash|\bmeta\b|vpn|nord|proton|warp|bluetooth|\bgif|\bstf",
    re.I,
)
_REAL = re.compile(r"wi-?fi|wlan|wireless|\bwl\w+|\ben\d|\beth|ethernet|\blan\b", re.I)
_IP4 = r"(\d{1,3}(?:\.\d{1,3}){3})"

# Hide console windows when subprocess is used from a windowed app (Windows).
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _score(ip: str, iface: str | None) -> int | None:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return None
    if any(addr in net for net in _REJECT):
        return None
    score = next((s for net, s in _RANGE_SCORE if addr in net), 0)
    if iface:
        score += -50 if _VIRTUAL.search(iface) else 10 if _REAL.search(iface) else 0
    return score


def parse_ip_addr(text: str) -> list[tuple[str, str]]:
    return [(m[1], m[0]) for m in re.findall(rf"^\d+:\s+(\S+)\s+inet\s+{_IP4}/", text, re.M)]


def parse_ifconfig(text: str) -> list[tuple[str, str]]:
    pairs, iface = [], ""
    for line in text.splitlines():
        header = re.match(r"^(\S+?):?\s+(?:flags=|Link encap)", line)
        if header:
            iface = header.group(1)
            continue
        inet = re.match(rf"^\s+inet\s+(?:addr:)?{_IP4}", line)
        if inet and iface:
            pairs.append((inet.group(1), iface))
    return pairs


def parse_ipconfig(text: str) -> list[tuple[str, str]]:
    pairs, adapter = [], ""
    for line in text.splitlines():
        if line and not line[0].isspace() and line.rstrip().endswith(":"):
            adapter = line.rstrip()[:-1]
        m = re.search(rf"IPv4.*?:\s*{_IP4}", line)
        if m and adapter:
            pairs.append((m.group(1), adapter))
    return pairs


def _run(*cmd: str) -> str:
    try:
        kwargs: dict = dict(capture_output=True, timeout=4, check=False)
        if os.name == "nt" and _CREATE_NO_WINDOW:
            kwargs["creationflags"] = _CREATE_NO_WINDOW
        out = subprocess.run(cmd, **kwargs).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.decode(errors="replace")


def _interface_addresses() -> list[tuple[str, str | None]]:
    if os.name == "nt":
        pairs = parse_ipconfig(_run("ipconfig"))
    else:
        pairs = parse_ip_addr(_run("ip", "-4", "-o", "addr", "show")) or parse_ifconfig(_run("ifconfig"))
    found: list[tuple[str, str | None]] = list(pairs)
    try:
        found += [(i[4][0], None) for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass
    if not found:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("10.255.255.255", 1))
            found.append((probe.getsockname()[0], None))
        except OSError:
            pass
        finally:
            probe.close()
    return found


class Candidate(NamedTuple):
    ip: str
    name: str


def rank_candidates(pairs: list[tuple[str, str | None]]) -> list[Candidate]:
    best: dict[str, tuple[int, str]] = {}
    for ip, iface in pairs:
        score = _score(ip, iface)
        if score is not None and score > best.get(ip, (-999, ""))[0]:
            best[ip] = (score, iface or "")
    return [Candidate(ip, name) for ip, (_, name) in sorted(best.items(), key=lambda kv: -kv[1][0])]


def rank_addresses(pairs: list[tuple[str, str | None]]) -> list[str]:
    return [c.ip for c in rank_candidates(pairs)]


def lan_candidates() -> list[Candidate]:
    return rank_candidates(_interface_addresses())


def lan_ips() -> list[str]:
    return [c.ip for c in lan_candidates()]


def _matrix(text: str, border: int) -> list[list[int]] | None:
    if segno is None:
        return None
    rows = [list(r) for r in segno.make_qr(text, error="m").matrix]
    width = len(rows[0]) + 2 * border
    blank = [0] * width
    return [blank] * border + [[0] * border + r + [0] * border for r in rows] + [blank] * border


@lru_cache(maxsize=16)
def qr_svg(text: str) -> str | None:
    m = _matrix(text, 1)
    if m is None:
        return None
    path = "".join(f"M{x} {y}h1v1h-1z" for y, row in enumerate(m) for x, v in enumerate(row) if v)
    n = len(m)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" '
        f'shape-rendering="crispEdges"><path fill="#0a1018" d="{path}"/></svg>'
    )


def qr_terminal(text: str, indent: str = "  ") -> str | None:
    m = _matrix(text, 2)
    if m is None:
        return None
    if len(m) % 2:
        m.append([0] * len(m[0]))
    glyph = {(0, 0): " ", (1, 0): "\u2580", (0, 1): "\u2584", (1, 1): "\u2588"}
    return "\n".join(
        f"{indent}\x1b[47;30m{''.join(glyph[p] for p in zip(m[y], m[y + 1]))}\x1b[0m"
        for y in range(0, len(m), 2)
    )