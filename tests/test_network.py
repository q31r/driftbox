# tests/test_network.py
import unittest
from unittest import mock

from driftbox import fonts, network

MAC = """lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 16384
\tinet 127.0.0.1 netmask 0xff000000
en0: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
\tinet 172.20.10.2 netmask 0xfffffff0 broadcast 172.20.10.15
utun4: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 9000
\tinet 198.18.0.1 --> 198.18.0.1 netmask 0xffff0000
"""
LINUX = """1: lo    inet 127.0.0.1/8 scope host lo
2: wlp3s0    inet 172.20.10.2/28 brd 172.20.10.15 scope global dynamic wlp3s0
3: docker0    inet 172.17.0.1/16 brd 172.17.255.255 scope global docker0
4: tun0    inet 10.8.0.2/24 scope global tun0
"""
WINDOWS = """Windows IP Configuration

Ethernet adapter vEthernet (WSL):

   IPv4 Address. . . . . . . . . . . : 172.28.48.1

Unknown adapter Meta:

   IPv4 Address. . . . . . . . . . . : 198.18.0.1

Wireless LAN adapter Wi-Fi:

   IPv4 Address. . . . . . . . . . . : 172.20.10.2(Preferred)
"""


class LanDiscoveryTests(unittest.TestCase):

    def test_macos_vpn_tunnel_is_ignored(self):
        self.assertEqual(network.rank_addresses(network.parse_ifconfig(MAC))[0], "172.20.10.2")

    def test_linux_docker_and_tun_rank_below_wifi(self):
        self.assertEqual(network.rank_addresses(network.parse_ip_addr(LINUX))[0], "172.20.10.2")

    def test_windows_adapters(self):
        ranked = network.rank_addresses(network.parse_ipconfig(WINDOWS))
        self.assertEqual(ranked[0], "172.20.10.2")
        self.assertNotIn("198.18.0.1", ranked)

    def test_never_returns_loopback_or_link_local(self):
        self.assertEqual(network.rank_addresses([("127.0.0.1", "lo"), ("169.254.3.4", "en0")]), [])

    def test_home_router_beats_tunnel_range(self):
        pairs = [("100.100.1.1", "tailscale0"), ("192.168.1.20", "eth0")]
        self.assertEqual(network.rank_addresses(pairs)[0], "192.168.1.20")

    def test_candidates_carry_adapter_names(self):
        self.assertEqual(network.rank_candidates([("192.168.1.9", "en0")]), [network.Candidate("192.168.1.9", "en0")])


class FakeSegno:
    class _Code:
        matrix = tuple(bytearray(r) for r in ([1, 0, 1], [0, 1, 0], [1, 1, 1]))

    @staticmethod
    def make_qr(text, error="m"):
        return FakeSegno._Code()


class QrTests(unittest.TestCase):
    def test_missing_segno_disables_qr_gracefully(self):
        with mock.patch.object(network, "segno", None):
            network.qr_svg.cache_clear()
            self.assertIsNone(network.qr_svg("x"))
            self.assertIsNone(network.qr_terminal("x"))

    def test_svg_and_terminal_shapes(self):
        with mock.patch.object(network, "segno", FakeSegno):
            network.qr_svg.cache_clear()
            self.assertIn('viewBox="0 0 5 5"', network.qr_svg("x"))
            lines = network.qr_terminal("x").splitlines()
            self.assertEqual(len(lines), 4)
        network.qr_svg.cache_clear()


class FontTests(unittest.TestCase):
    def test_picks_latin_subset(self):
        css = ("/* latin-ext */\n@font-face { src: url(https://fonts.gstatic.com/ext.woff2) format('woff2'); }\n"
               "/* latin */\n@font-face { font-weight: 200 800; src: url(https://fonts.gstatic.com/lat.woff2) format('woff2'); }")
        self.assertEqual(fonts.parse_latin_url(css), "https://fonts.gstatic.com/lat.woff2")
        self.assertIsNone(fonts.parse_latin_url("nothing here"))


if __name__ == "__main__":
    unittest.main()