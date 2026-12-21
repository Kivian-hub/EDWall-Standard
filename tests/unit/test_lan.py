"""LAN access is scoped to the chosen interface as well as the subnet."""
from ipaddress import IPv4Interface
from types import SimpleNamespace
from unittest.mock import patch
import soma_server
import unittest

from src.server.http import LanServer


class LanTests(unittest.TestCase):
    def test_lan_is_not_language_abbreviation(self):
        with patch("sys.argv", ["EDWall-Standard-Server", "--language", "en", "missing-data-for-lan-test",
                                "serve", "--lan", "192.168.5.16/24", "8743", "cert", "key"]):
            with self.assertRaisesRegex(ValueError, "Server installation"):
                soma_server.main()

    def test_interface_and_peer(self):
        server = SimpleNamespace(interface=IPv4Interface("192.168.5.16/24"))

        def accepts(local, peer):
            channel = SimpleNamespace(getsockname=lambda: (local, 8743))
            return LanServer.verify_request(server, channel, (peer, 4096))

        self.assertTrue(accepts("192.168.5.16", "192.168.5.17"))
        self.assertTrue(accepts("127.0.0.1", "127.0.0.1"))
        self.assertFalse(accepts("192.168.5.16", "192.168.6.17"))
        self.assertFalse(accepts("192.168.6.16", "192.168.5.17"))
        self.assertFalse(accepts("127.0.0.1", "192.168.5.17"))

    def test_invalid_binding_rejected_before_loading_secrets(self):
        for cidr, port in [("192.168.1.2/15", 8743), ("10.0.0.0/24", 8743),
                           ("192.168.1.3/24", 80), ("8.8.8.8/24", 8743)]:
            with self.assertRaises(ValueError):
                LanServer(cidr, port, None, None)
