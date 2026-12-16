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
