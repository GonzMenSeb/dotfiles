import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from tests.vm import vm

REPO = Path(__file__).resolve().parents[2]


class Claim(unittest.TestCase):
    def setUp(self):
        self.lock = Path(tempfile.mkdtemp()) / "heavy.lock"

    def test_a_free_lock_is_claimed_once_per_process(self):
        vm.claim(self.lock)
        vm.claim(self.lock)

    def test_a_run_holding_the_lock_refuses_a_second_vm_user(self):
        holder = subprocess.Popen(["flock", str(self.lock), "sleep", "30"])
        self.addCleanup(holder.kill)
        while not self.lock.exists():
            time.sleep(0.05)
        time.sleep(0.2)
        with self.assertRaisesRegex(RuntimeError, "another run is using the VM"):
            vm.claim(self.lock)

    def test_a_child_of_the_lock_holder_may_use_the_vm(self):
        child = subprocess.run(
            ["flock", str(self.lock), sys.executable, "-c", f"from tests.vm import vm; vm.claim({str(self.lock)!r})"],
            cwd=REPO, capture_output=True, text=True, timeout=30)
        self.assertEqual(child.returncode, 0, child.stderr)


if __name__ == "__main__":
    unittest.main()
