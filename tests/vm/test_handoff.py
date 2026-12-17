import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.vm import vm
from tests.vm.bench import INSTALL, first_install

SSH_PORT = 2222
SSH_ARGS = "-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
SUDOERS_DROP_IN = "/etc/sudoers.d/90-ichor-install"


def recap(output):
    line = re.search(r"^127\.0\.0\.1\s+:(.*)$", output, re.M)
    return {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", line.group(1))} if line else {}


class Handoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        cls.addClassCleanup(cls.restore_bench_units)
        folder = Path(scratch.name) / "handoff"
        folder.mkdir()
        subprocess.run(["git", "clone", "--bare", "--single-branch", f"file://{vm.REPO}", str(folder / "ichor.git")], check=True, capture_output=True)
        vm.push(folder, "handoff")
        user = vm.ssh("id -un").stdout.strip()
        home = vm.ssh("echo $HOME").stdout.strip()
        cls.inventory = Path(scratch.name) / "inventory"
        cls.inventory.write_text(
            f"127.0.0.1 ansible_port={SSH_PORT} ansible_user={user} "
            f"ansible_ssh_private_key_file={vm.STATE / 'id_ed25519'} ansible_ssh_common_args='{SSH_ARGS}'\n")
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=vm.REPO, check=True, capture_output=True, text=True).stdout.strip()
        cls.variables = [f"ichor_repo={home}/handoff/ichor.git", f"ichor_version={head}", f"ichor_dir={home}/ichor-handoff"]

    @classmethod
    def restore_bench_units(cls):
        vm.ssh(INSTALL, check=False)
        vm.ssh("rm -rf ~/ichor-handoff ~/handoff", check=False)

    @classmethod
    def play(cls):
        extra = [argument for variable in cls.variables for argument in ("-e", variable)]
        result = subprocess.run(["ansible-playbook", "-i", str(cls.inventory), "site.yml", *extra], cwd=vm.PC_SETUP / "ansible",
                                capture_output=True, text=True, env={**os.environ, "ANSIBLE_NOCOLOR": "1"})
        return result

    def test_1_first_play_applies(self):
        result = self.play()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertGreaterEqual(recap(result.stdout).get("changed", 0), 1, result.stdout)
        self.assertIn("ichor: system changed=", result.stdout)

    def test_2_second_play_changes_nothing(self):
        result = self.play()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        counts = recap(result.stdout)
        self.assertEqual((counts.get("changed"), counts.get("failed")), (0, 0), result.stdout)

    def test_3_sudo_drop_in_is_gone(self):
        self.assertEqual(vm.ssh(f"sudo test ! -e {SUDOERS_DROP_IN}", check=False).returncode, 0)

    def test_4_units_point_at_the_clone(self):
        unit = vm.ssh("grep '^ExecStart=' ~/.config/systemd/user/ichor-session.service").stdout
        self.assertIn("ichor-handoff/install", unit)


if __name__ == "__main__":
    unittest.main()
