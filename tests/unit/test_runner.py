import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO, held_lock, run_install


class Runner(unittest.TestCase):
    def test_reports_changed_and_ok(self):
        r = run_install("--system", steps={"system/10-a.sh": 'step_main(){ changed "a"; ok "b"; }'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout.rstrip(), r"ichor: system changed=1 ok=1 in \d+\.\ds$")

    def test_runs_steps_in_name_order(self):
        r = run_install("--system", steps={
            "system/20-b.sh": 'step_main(){ ok "second"; }',
            "system/10-a.sh": 'step_main(){ ok "first"; }',
        })
        self.assertLess(r.stdout.index("first"), r.stdout.index("second"))

    def test_failing_step_stops_with_4(self):
        r = run_install("--system", steps={
            "system/10-a.sh": 'step_main(){ false; ok "after false"; }',
            "system/20-b.sh": 'step_main(){ ok "never"; }',
        })
        self.assertEqual(r.returncode, 4)
        self.assertNotIn("after false", r.stdout)
        self.assertNotIn("never", r.stdout)
        self.assertIn("10-a.sh", r.stderr)

    def test_second_concurrent_run_exits_5(self):
        runtime_dir = tempfile.mkdtemp()
        with held_lock(runtime_dir):
            r = run_install("--system", runtime_dir=runtime_dir,
                            steps={"system/10-a.sh": 'step_main(){ changed "a"; }'})
        self.assertEqual(r.returncode, 5)
        self.assertNotIn("changed=1", r.stdout)


if __name__ == "__main__":
    unittest.main()


class LockHygiene(unittest.TestCase):
    def test_process_started_by_a_step_does_not_keep_the_lock(self):
        runtime_dir = tempfile.mkdtemp()
        first = run_install("--system", runtime_dir=runtime_dir,
                            steps={"system/10-a.sh": 'step_main(){ (sleep 20 >/dev/null 2>&1 &); ok "started a helper"; }'})
        self.assertEqual(first.returncode, 0, first.stderr)
        second = run_install("--system", runtime_dir=runtime_dir, steps={"system/10-a.sh": 'step_main(){ ok "again"; }'})
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)

    def test_lock_without_runtime_dir_is_the_login_units_lock(self):
        login_runtime = f"/run/user/{os.getuid()}"
        if not os.path.isdir(login_runtime):
            self.skipTest("no login runtime dir on this host")
        with held_lock(login_runtime):
            r = run_install("--system", env={"XDG_RUNTIME_DIR": ""}, steps={"system/10-a.sh": 'step_main(){ ok "x"; }'})
        self.assertEqual(r.returncode, 5, r.stdout + r.stderr)


FAKE_PYTHON = '''#!/bin/sh
case "$1" in -c) exit 0 ;; esac
printf '%s\\n' "$ICHOR_VM_BASELINE" "$@" >{log}
'''


class VmFull(unittest.TestCase):
    def run_runner(self, env=None):
        work = Path(tempfile.mkdtemp(prefix="ichor-runner-"))
        fakes = work / "bin"
        fakes.mkdir()
        log = work / "python.log"
        for name in ("python3.14", "python3.13", "python3.12", "python3.11", "python3"):
            fake = fakes / name
            fake.write_text(FAKE_PYTHON.format(log=log))
            fake.chmod(0o755)
        runtime = work / "runtime"
        runtime.mkdir()
        environment = {k: v for k, v in os.environ.items() if k not in ("ICHOR_VM_BASELINE", "ICHOR_VM_REUSE")}
        environment.update({"PATH": f"{fakes}:{os.environ['PATH']}", "XDG_RUNTIME_DIR": str(runtime), **(env or {})})
        result = subprocess.run([str(REPO / "tests" / "run"), "--vm-full"], env=environment, capture_output=True, text=True, timeout=60)
        return result, log

    def test_vm_full_refuses_reuse(self):
        result, log = self.run_runner({"ICHOR_VM_REUSE": "1"})
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("tests/run: the gate starts from reset; unset ICHOR_VM_REUSE", result.stderr)
        self.assertFalse(log.exists())

    def test_vm_full_sets_the_baseline_flag(self):
        result, log = self.run_runner()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(log.read_text().split(), ["1", "-m", "tests.gate"])


class Gate(unittest.TestCase):
    SKIPS = "import unittest\n\n\nclass Sample(unittest.TestCase):\n    def test_skips(self):\n        self.skipTest(\"no pending upgrade to hold\")\n"
    FAILS = "import unittest\n\n\nclass Sample(unittest.TestCase):\n    def test_fails(self):\n        self.fail(\"broken\")\n"
    ROW = "vmlike.test_sample.Sample.test_*\tno pending upgrade\tknown difference\n"
    LIMITED = ("import unittest\n\nfrom tests.vm.limits import platform_limit\n\n\nclass Sample(unittest.TestCase):\n"
               "    @platform_limit(\"the platform cannot draw it\")\n    def test_limited(self):\n        self.fail(\"cannot\")\n")
    LIMITED_ROW = "vmlike.test_sample.Sample.test_limited\texpected failure: the platform cannot draw it\tknown difference\n"

    def run_gate(self, tests, rows=""):
        work = Path(tempfile.mkdtemp(prefix="ichor-gate-"))
        package = work / "vmlike"
        package.mkdir()
        (package / "__init__.py").write_text("")
        (package / "test_sample.py").write_text(tests)
        (package / "skips.allowed").write_text(rows)
        return subprocess.run([sys.executable, "-m", "tests.gate", "--start", str(package), "--top", str(work),
                               "--allowed", str(package / "skips.allowed")],
                              cwd=REPO, capture_output=True, text=True, timeout=60)

    def test_unlisted_skip_fails_the_gate(self):
        result = self.run_gate(self.SKIPS)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("gate: unlisted skip vmlike.test_sample.Sample.test_skips: no pending upgrade to hold", result.stdout)

    def test_listed_skip_passes(self):
        result = self.run_gate(self.SKIPS, self.ROW)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("unlisted skip", result.stdout)

    def test_a_listed_row_does_not_cover_another_reason(self):
        result = self.run_gate(self.SKIPS.replace("no pending upgrade to hold", "something else"), self.ROW)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_unlisted_platform_limit_fails_the_gate(self):
        result = self.run_gate(self.LIMITED)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("gate: unlisted skip vmlike.test_sample.Sample.test_limited: expected failure: the platform cannot draw it", result.stdout)

    def test_listed_platform_limit_passes(self):
        result = self.run_gate(self.LIMITED, self.LIMITED_ROW)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_platform_limit_that_now_works_fails_the_gate(self):
        result = self.run_gate(self.LIMITED.replace('self.fail("cannot")', "pass"), self.LIMITED_ROW)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_failure_fails_the_gate(self):
        result = self.run_gate(self.FAILS, self.ROW)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("1 failed", result.stdout)

    def test_every_allowed_skip_names_a_checklist_or_a_known_difference(self):
        rows = [line.split("\t") for line in (REPO / "tests" / "vm" / "skips.allowed").read_text().splitlines() if line.strip()]
        self.assertTrue(rows)
        for row in rows:
            with self.subTest(row=row[0]):
                self.assertEqual(len(row), 3, row)
                self.assertTrue(row[2] == "known difference" or (REPO / row[2]).is_file(), row)
