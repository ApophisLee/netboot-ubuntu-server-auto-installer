import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None


@unittest.skipUnless(yaml, "requires python3-yaml from the Ubuntu installer")
class InstallerDnsTests(unittest.TestCase):
    def test_late_command_only_changes_dns_on_dhcp_links(self):
        template = Path(__file__).resolve().parents[1] / "user-data"
        commands = yaml.safe_load(template.read_text())["autoinstall"]["late-commands"]
        target = "/target/etc/netplan/00-installer-config.yaml"
        command = next(
            cmd for cmd in commands if isinstance(cmd, list) and cmd[-1] == target
        )

        dns = {"addresses": ["192.0.2.53"], "search": ["install.example"]}
        dhcp = {
            "dhcp4": True,
            "dhcp-identifier": "mac",
            "critical": True,
            "dhcp4-overrides": {"use-dns": False, "route-metric": 200},
            "ra-overrides": {"use-domains": False},
            "nameservers": dns,
        }
        dhcp6 = {"dhcp6": True, "nameservers": dns}
        static = {"addresses": ["198.51.100.9/24"], "nameservers": dns}
        ethernets = {"enp1s0": dhcp, "eth1": dhcp6, "enp3s0": static}
        initial = {"network": {"version": 2, "ethernets": ethernets}}
        expected = copy.deepcopy(initial)
        links = expected["network"]["ethernets"]
        for name in ("enp1s0", "eth1"):
            del links[name]["nameservers"]
            links[name].setdefault("ra-overrides", {})["use-dns"] = False
        del links["enp1s0"]["dhcp4-overrides"]["use-dns"]

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "00-installer-config.yaml"
            path.write_text(yaml.safe_dump(initial))
            path.chmod(0o600)
            for _ in range(2):
                subprocess.run([sys.executable, *command[1:-1], str(path)], check=True)
                self.assertEqual(yaml.safe_load(path.read_text()), expected)
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
