import unittest

from tests.unit.helpers import FEDORA45, run_install


class Preflight(unittest.TestCase):
    def test_refuses_non_fedora_45(self):
        r = run_install("--preflight-only", os_release="ID=ubuntu\nVERSION_ID=22.04\n")
        self.assertEqual(r.returncode, 3)
        self.assertIn("Fedora 45", r.stderr)

    def test_refuses_untested_kwin(self):
        r = run_install("--preflight-only", kwin="6.8.5-1.fc45")
        self.assertEqual(r.returncode, 3)
        self.assertIn("6.8.5-1.fc45", r.stderr)
        self.assertIn("upgrade", r.stderr)

    def test_accepts_tested_kwin(self):
        r = run_install("--preflight-only", os_release=FEDORA45)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_refuses_root(self):
        r = run_install("--preflight-only", as_uid0=True)
        self.assertEqual(r.returncode, 3)
        self.assertIn("root", r.stderr)

    def test_rejects_unknown_arguments(self):
        self.assertEqual(run_install("--bogus").returncode, 2)


if __name__ == "__main__":
    unittest.main()
