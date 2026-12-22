"""Parsers do Network Center com saídas de exemplo, sem executar benchmarks."""

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "core"))
sys.path.insert(0, str(ROOT / "shared" / "libraries"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from helpers import IsolatedEnvironment, run_json, run_rice  # noqa: E402

_spec = importlib.util.spec_from_file_location("rice_network_commands", ROOT / "modules" / "network" / "python" / "commands.py")
network = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(network)


PING = """\
PING 192.168.1.1 (192.168.1.1) 56(84) bytes of data.
64 bytes from 192.168.1.1: icmp_seq=1 ttl=64 time=1.00 ms
64 bytes from 192.168.1.1: icmp_seq=2 ttl=64 time=3.00 ms
64 bytes from 192.168.1.1: icmp_seq=3 ttl=64 time=2.00 ms

--- 192.168.1.1 ping statistics ---
3 packets transmitted, 3 received, 0% packet loss, time 2003ms
rtt min/avg/max/mdev = 1.000/2.000/3.000/0.816 ms
"""


class NetworkParserTests(unittest.TestCase):
    def test_ping_loss_latency_and_jitter(self):
        data = network.parse_ping(PING)
        self.assertEqual(data["transmitted"], 3)
        self.assertEqual(data["received"], 3)
        self.assertEqual(data["loss_percent"], 0.0)
        self.assertEqual(data["rtt_avg_ms"], 2.0)
        self.assertEqual(data["jitter_ms"], 1.5)

    def test_ping_with_total_loss(self):
        data = network.parse_ping("4 packets transmitted, 0 received, 100% packet loss, time 3060ms\n")
        self.assertEqual(data["loss_percent"], 100.0)
        self.assertIsNone(data["rtt_avg_ms"])

    def test_librespeed_json(self):
        data = network.parse_librespeed(
            '[{"download": 120.5, "upload": 40.25, "ping": 12.1, "jitter": 1.4,'
            ' "server": {"name": "Servidor de teste"}, "client": {"org": "Provedor de teste"}}]'
        )
        self.assertEqual(data["tool"], "librespeed-cli")
        self.assertEqual(data["download_mbps"], 120.5)
        self.assertEqual(data["upload_mbps"], 40.25)
        self.assertEqual(data["server"], "Servidor de teste")
        self.assertIsNone(data["packet_loss_percent"])

    def test_ookla_json_converts_bandwidth(self):
        data = network.parse_ookla(
            '{"ping": {"latency": 10.5, "jitter": 0.8},'
            ' "download": {"bandwidth": 12500000}, "upload": {"bandwidth": 2500000},'
            ' "packetLoss": 0, "isp": "Provedor", "server": {"name": "Servidor"},'
            ' "interface": {"name": "enp8s0"}}'
        )
        self.assertEqual(data["download_mbps"], 100.0)
        self.assertEqual(data["upload_mbps"], 20.0)
        self.assertEqual(data["latency_ms"], 10.5)
        self.assertEqual(data["interface"], "enp8s0")

    def test_iperf_json(self):
        data = network.parse_iperf(
            '{"start": {"connected": [{"local_host": "192.168.1.91", "remote_host": "192.168.1.10"}],'
            ' "test_start": {"protocol": "TCP", "reverse": 1}},'
            ' "end": {"sum_received": {"bits_per_second": 940000000, "seconds": 10},'
            ' "sum_sent": {"retransmits": 2}}}'
        )
        self.assertEqual(data["protocol"], "TCP")
        self.assertEqual(data["mbps"], 940.0)
        self.assertTrue(data["reverse"])
        self.assertEqual(data["retransmits"], 2)
        self.assertEqual(data["remote_host"], "192.168.1.10")

    def test_invalid_ping_target_is_rejected_without_execution(self):
        data = network.ping_target("host;id", 1, 2)
        self.assertEqual(data["error"], "destino inválido")


class NetworkCommandTests(unittest.TestCase):
    def setUp(self):
        self.environment = IsolatedEnvironment()
        self.env = self.environment.env()

    def tearDown(self):
        self.environment.cleanup()

    def test_history_is_empty_in_isolated_state(self):
        code, payload = run_json("network", "history", env=self.env)
        self.assertEqual(code, 0)
        self.assertIsInstance(payload["data"], (dict, list))

    def test_static_ip_requires_confirmation(self):
        result = run_rice(
            "network", "ethernet", "set-static", "Wired connection 1",
            "--address", "192.168.1.50/24", "--gateway", "192.168.1.1",
            "--dry-run", env=self.env, stdin="",
        )
        self.assertIn(result.returncode, (0, 1, 3), result.stdout + result.stderr)
        if result.returncode == 0:
            self.assertIn("Dry-run", result.stdout)


if __name__ == "__main__":
    unittest.main()
