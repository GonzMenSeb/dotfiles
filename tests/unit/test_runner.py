import os
import tempfile
import unittest

from tests.unit.helpers import held_lock, run_install


class Runner(unittest.TestCase):
    def test_reports_changed_and_ok(self):
        r = run_install("--system", steps={"system/10-a.sh": 'step_main(){ changed "a"; ok "b"; }'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.rstrip().endswith("ichor: system changed=1 ok=1"), r.stdout)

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
