import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.unit import fake_flatpak
from tests.unit.helpers import REPO

REF = "com.spotify.Client"


def pins():
    rows = [line.split("\t") for line in (REPO / "lock" / "flatpaks.tsv").read_text().splitlines()]
    return {ref: (branch, version, commit) for ref, branch, version, commit in rows}


class FlatpakLibrary(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="ichor-flatpak-"))
        self.fakes = root / "fakes"
        self.fakes.mkdir()
        (self.fakes / "user").mkdir()
        fake_flatpak.install(self.fakes)
        self.pin = pins()[REF][2]

    def run_lib(self, body, check=True):
        script = (f'set -euo pipefail; source "{REPO}/lib/common.sh"; source "{REPO}/lib/flatpak.sh"; '
                  f'ICHOR_TALLY=$(mktemp); {body}; echo "changed=$(tally changed)"')
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes),
               "FLATPAK_USER_DIR": str(self.fakes / "user"), "ICHOR_REPO": str(REPO)}
        result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)
        if check:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def calls(self):
        path = self.fakes / "calls"
        return path.read_text().splitlines() if path.exists() else []

    def mutating(self, calls):
        return [c for c in calls if c.startswith(("flatpak install", "flatpak update", "flatpak remote-add"))
                or (c.startswith("flatpak mask") and REF in c)]


class EnsureAtPin(FlatpakLibrary):
    def test_installs_then_pins_then_masks(self):
        result = self.run_lib(f"ensure_flatpak_at_pin {REF}")
        self.assertEqual(self.mutating(self.calls()), [
            f"flatpak install --user -y --noninteractive flathub {REF}//stable",
            f"flatpak update --user -y --noninteractive --commit={self.pin} {REF}",
            f"flatpak mask --user {REF}",
        ])
        self.assertEqual(fake_flatpak.commit(self.fakes), self.pin)
        self.assertEqual(fake_flatpak.masks(self.fakes), [REF])
        self.assertNotIn("changed=0", result.stdout)

    def test_second_run_calls_no_install_update_or_mask(self):
        self.run_lib(f"ensure_flatpak_at_pin {REF}")
        seen = len(self.calls())
        second = self.run_lib(f"ensure_flatpak_at_pin {REF}")
        self.assertEqual(self.mutating(self.calls()[seen:]), [])
        self.assertIn("changed=0", second.stdout)

    def test_every_call_is_the_user_installation(self):
        self.run_lib(f"ensure_flathub_remote; ensure_flatpak_at_pin {REF}; ensure_flatpak_at_pin {REF}")
        self.assertTrue(self.calls())
        for call in self.calls():
            self.assertIn(" --user", call)

    def test_commit_drift_is_rolled_back_to_the_pin(self):
        self.run_lib(f"ensure_flatpak_at_pin {REF}")
        seen = len(self.calls())
        (self.fakes / "flatpak-state" / "commit").write_text("1" * 64 + "\n")
        self.run_lib(f"ensure_flatpak_at_pin {REF}")
        self.assertEqual(self.mutating(self.calls()[seen:]), [
            f"flatpak mask --user --remove {REF}",
            f"flatpak update --user -y --noninteractive --commit={self.pin} {REF}",
            f"flatpak mask --user {REF}",
        ])
        self.assertEqual(fake_flatpak.commit(self.fakes), self.pin)
        self.assertEqual(fake_flatpak.masks(self.fakes), [REF])

    def test_a_pruned_commit_stops_before_the_mask(self):
        (self.fakes / "pruned").write_text("")
        result = self.run_lib(f"ensure_flatpak_at_pin {REF}", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("./upgrade", result.stderr)
        self.assertIn(REF, result.stderr)
        self.assertEqual([c for c in self.calls() if c.startswith("flatpak mask") and REF in c], [])

    def test_unknown_ref_is_an_error(self):
        result = self.run_lib("ensure_flatpak_at_pin org.example.Unknown", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("org.example.Unknown", result.stderr)
        self.assertEqual(self.calls(), [])


class Remote(FlatpakLibrary):
    def test_remote_is_added_once(self):
        first = self.run_lib("ensure_flathub_remote")
        second = self.run_lib("ensure_flathub_remote")
        self.assertEqual([c for c in self.calls() if c.startswith("flatpak remote-add")],
                         ["flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo"])
        self.assertIn("changed=1", first.stdout)
        self.assertIn("changed=0", second.stdout)


class Pin(FlatpakLibrary):
    def test_fields_come_from_the_lock(self):
        branch, version, commit = pins()[REF]
        for field, wanted in (("branch", branch), ("version", version), ("commit", commit)):
            self.assertEqual(self.run_lib(f"flatpak_pin {REF} {field}").stdout.splitlines()[0], wanted)

    def test_an_unknown_field_is_an_error(self):
        result = self.run_lib(f"flatpak_pin {REF} colour", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("colour", result.stderr)


if __name__ == "__main__":
    unittest.main()
