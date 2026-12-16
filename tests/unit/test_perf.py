import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.unit.helpers import REPO
from tests.vm import bench, perf

HEADER = "target pageflip timestamp,pageflip timestamp,render start,render end,safety margin,refresh duration,vrr,tearing,predicted render time\n"
KWIN_CSV = HEADER + "\n".join([
    "9000,9100,1000000,2000000,500000,16666666,0,0,1500000",
    "16000000,16100000,10000000,11000000,500000,16666666,0,0,1500000",
    "32000000,32100000,26000000,29500000,500000,16666666,0,0,1500000",
    "48000000,48100000,0,0,500000,16666666,0,0,1500000",
    "64000000,64100000,60000000,62000000,500000,16666666,0,0,1500000",
    "80000000,80100000,76000000",
])


def stat(utime, stime):
    return f"4242 (plasma shell) S 1 4242 4242 0 -1 4194560 1000 0 0 0 {utime} {stime} 0 0 20 0 30 0 5000 1000000 25000 18446744073709551615"


def run_part(part, steps):
    work = Path(tempfile.mkdtemp(prefix="ichor-parts-"))
    for name, body in steps.items():
        step = work / part / name
        step.parent.mkdir(parents=True, exist_ok=True)
        step.write_text(body + "\n")
    script = f'source "{REPO}/lib/common.sh"; set -e; run_part {part}'
    return subprocess.run(["bash", "-c", script], env={**os.environ, "ICHOR_STEPS": str(work)}, capture_output=True, text=True)


class Frames(unittest.TestCase):
    def test_frame_times_from_kwin_csv(self):
        self.assertEqual(perf.frame_times(KWIN_CSV, 5_000_000), [1.0, 3.5, 2.0])

    def test_rows_before_the_workload_and_zero_spans_are_left_out(self):
        self.assertEqual(perf.frame_times(KWIN_CSV, 0), [1.0, 1.0, 3.5, 2.0])
        self.assertEqual(perf.frame_times(HEADER, 0), [])

    def test_p95(self):
        self.assertEqual(perf.p95(list(range(100, 0, -1))), 95)
        self.assertEqual(perf.p95([2.5]), 2.5)
        self.assertEqual(perf.p95([1, 2, 3, 4, 100]), 100)
        with self.assertRaises(ValueError):
            perf.p95([])

    def test_cpu_share(self):
        self.assertAlmostEqual(perf.cpu_share(stat(1000, 500), stat(1150, 550), 100, 30), 200 / 100 / 30)
        self.assertEqual(perf.cpu_share(stat(7, 7), stat(7, 7), 100, 30), 0)


class RunPart(unittest.TestCase):
    def test_run_part_prints_step_and_part_times(self):
        result = run_part("system", {"10-a.sh": 'step_main(){ sleep 0.3; changed a; }', "20-b.sh": "step_main(){ ok b; }"})
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[:3], ["ichor: system part", "10-a", "  changed  a"])
        took = re.fullmatch(r"  took     (\d+) ms", lines[3])
        self.assertTrue(took and 300 <= int(took.group(1)) < 5000, lines[3])
        self.assertEqual(lines[4:6], ["20-b", "  ok       b"])
        self.assertRegex(lines[6], r"  took     \d+ ms")
        summary = re.fullmatch(r"ichor: system changed=1 ok=1 in (\d+\.\d)s", lines[7])
        self.assertTrue(summary and 0.3 <= float(summary.group(1)) < 5, lines[7])

    def test_a_failing_step_still_reports_its_time(self):
        result = run_part("system", {"10-a.sh": "step_main(){ false; }"})
        self.assertEqual(result.returncode, 4)
        self.assertRegex(result.stdout, r"10-a\n  took     \d+ ms\n")

    def test_existing_summary_regexes_still_match(self):
        first = run_part("system", {"10-a.sh": "step_main(){ changed a; }"}).stdout
        second = run_part("system", {"10-a.sh": "step_main(){ ok a; }"}).stdout
        session = run_part("session", {"10-a.sh": "step_main(){ changed a; }"}).stdout
        self.assertRegex(first, r"ichor: system changed=(\d+)")
        self.assertRegex(second, r"ichor: system changed=0 ok=\d+")
        self.assertRegex(session, r"ichor: session changed=[1-9]")
        self.assertIn("ichor: session changed=0", run_part("session", {"10-a.sh": "step_main(){ ok a; }"}).stdout)
        for output in (first, second, session):
            self.assertRegex(output, r"(?m)^ichor: (system|session) changed=\d+ ok=\d+ in \d+\.\ds$")


class BaselineHooks(unittest.TestCase):
    def setUp(self):
        self.vm = mock.MagicMock()
        self.vm.running.return_value = False
        self.vm.ssh.return_value.stdout = "EXIT=0\n"
        self.perf = mock.MagicMock()
        self.perf.measure.return_value = {"frames_p95_ms": 4.0}
        patches = [mock.patch.object(bench, "vm", self.vm), mock.patch.object(bench, "perf", self.perf),
                   mock.patch.object(bench, "atexit"), mock.patch.object(bench, "_first", None),
                   mock.patch.object(bench, "_outputs", None), mock.patch.object(bench, "_halt_at_exit", False),
                   mock.patch.object(bench, "_hooked", False), mock.patch.object(bench, "BASELINE", None),
                   mock.patch.dict(os.environ, {}, clear=False)]
        for name in ("ICHOR_VM_REUSE", "ICHOR_VM_UPDATE", "ICHOR_VM_BASELINE"):
            os.environ.pop(name, None)
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def commands(self):
        return [call.args[0] for call in self.vm.ssh.call_args_list]

    def test_a_plain_fresh_install_neither_updates_nor_reboots(self):
        bench.first_install()
        self.vm.reboot.assert_not_called()
        self.perf.measure.assert_not_called()
        self.assertIsNone(bench.baseline())
        self.assertFalse([command for command in self.commands() if "dnf5 upgrade" in command])

    def test_update_upgrades_after_the_session_and_reboots_once(self):
        os.environ["ICHOR_VM_UPDATE"] = "stable"
        bench.first_install()
        self.assertIn("sudo dnf5 upgrade -y --refresh", self.commands())
        self.vm.reboot.assert_called_once()
        self.perf.measure.assert_not_called()

    def test_testing_adds_the_updates_testing_repo(self):
        os.environ["ICHOR_VM_UPDATE"] = "testing"
        bench.first_install()
        self.assertIn("sudo dnf5 upgrade -y --refresh --enablerepo=updates-testing", self.commands())

    def test_baseline_is_recorded_after_one_reboot_and_before_the_install(self):
        os.environ["ICHOR_VM_BASELINE"] = "1"
        os.environ["ICHOR_VM_UPDATE"] = "stable"
        order = mock.Mock()
        order.attach_mock(self.perf.install_dropin, "dropin")
        order.attach_mock(self.vm.reboot, "reboot")
        order.attach_mock(self.perf.measure, "measure")
        order.attach_mock(self.vm.push, "push")
        bench.first_install()
        self.assertEqual([call[0] for call in order.mock_calls], ["dropin", "reboot", "measure", "push"])
        self.assertEqual(bench.baseline(), {"frames_p95_ms": 4.0})

    def test_the_reuse_path_never_records_a_baseline(self):
        os.environ.update({"ICHOR_VM_REUSE": "1", "ICHOR_VM_BASELINE": "1", "ICHOR_VM_UPDATE": "stable"})
        self.vm.running.return_value = True
        self.vm.outputs.return_value = [{}, {}]
        bench.first_install()
        self.vm.reboot.assert_not_called()
        self.perf.measure.assert_not_called()
        self.assertIsNone(bench.baseline())


if __name__ == "__main__":
    unittest.main()
