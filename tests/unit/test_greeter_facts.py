import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO

SCRIPT = REPO / "systemd" / "ichor-greeter-facts"


class GreeterFacts(unittest.TestCase):
    def run_script(self, kernel, os_release):
        work = Path(tempfile.mkdtemp())
        fakes = work / "fakes"
        fakes.mkdir()
        (fakes / "uname").write_text(f"#!/bin/sh\necho {kernel}\n")
        (fakes / "uname").chmod(0o755)
        (work / "os-release").write_text(os_release)
        facts = work / "etc" / "ichor" / "greeter-facts.conf"
        env = {**os.environ, "PATH": f"{fakes}:{os.environ['PATH']}", "ICHOR_FACTS": str(facts),
               "ICHOR_OS_RELEASE": str(work / "os-release")}
        result = subprocess.run([str(SCRIPT)], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        return facts

    def test_facts_follow_uname_and_os_release(self):
        facts = self.run_script("6.17.7-300.fc45.x86_64", 'NAME="Fedora Linux"\nID=fedora\nVERSION_ID=45\n')
        self.assertEqual(facts.read_text(), "[General]\nos=fedora\nkernel=6.17\n")
        self.assertEqual(sorted(path.name for path in facts.parent.iterdir()), ["greeter-facts.conf"])

    def test_a_kernel_update_changes_the_next_boots_facts(self):
        self.assertIn("kernel=6.18\n", self.run_script("6.18.2-200.fc45.x86_64", "ID=fedora\n").read_text())

    def test_the_script_is_executable(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))


if __name__ == "__main__":
    unittest.main()
