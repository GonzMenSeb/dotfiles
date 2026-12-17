import hashlib
import os
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO
from tests.unit.test_display_manager import SYSTEMCTL

LOGGING = """#!/bin/sh
echo "$(basename "$0") $*" >> "$CALLS"
"""
RSVG = """#!/bin/sh
cat >/dev/null
while [ $# -gt 0 ]; do
  case $1 in -o) out=$2; shift 2 ;; *) shift ;; esac
done
printf 'png' > "$out"
"""


class LoginStep(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        fakes = self.root / "fakes"
        fakes.mkdir()
        tools = {"sudo": '#!/bin/sh\n[ "$1" = -n ] && shift\nexec "$@"\n', "rpm": "#!/bin/sh\nexit 0\n", "dnf": LOGGING,
                 "restorecon": LOGGING, "rsvg-convert": RSVG, "systemctl": SYSTEMCTL}
        for name, body in tools.items():
            (fakes / name).write_text(body)
            (fakes / name).chmod(0o755)
        (fakes / "python3").symlink_to(sys.executable)
        cursor = self.root / "cursor"
        (cursor / "Bibata-Modern-Classic" / "cursors").mkdir(parents=True)
        (cursor / "Bibata-Modern-Classic" / "cursors" / "left_ptr").write_text("cursor")
        archive = self.root / "bibata.tar.xz"
        with tarfile.open(archive, "w:xz") as bundle:
            bundle.add(cursor / "Bibata-Modern-Classic", arcname="Bibata-Modern-Classic")
        sha = hashlib.sha256(archive.read_bytes()).hexdigest()
        downloads = self.root / "downloads.tsv"
        downloads.write_text(f"bibata-modern-classic\tv2\t{archive.as_uri()}\t{sha}\n")
        self.calls, state, self.link = self.root / "calls", self.root / "state.json", self.root / "display-manager.service"
        state.write_text('{"enabled": ["plasmalogin.service"]}')
        self.link.symlink_to("/usr/lib/systemd/system/plasmalogin.service")
        self.paths = {name: self.root / name for name in ("themes", "units", "libexec", "etc-ichor", "icons", "dropins")}
        self.env = {**os.environ, "PATH": f"{fakes}:{os.environ['PATH']}", "ICHOR_REPO": str(REPO), "CALLS": str(self.calls),
                    "DM_STATE": str(state), "DM_CALLS": str(self.calls), "ICHOR_DM_LINK": str(self.link),
                    "ICHOR_DOWNLOADS_LOCK": str(downloads), "ICHOR_CACHE": str(self.root / "cache"),
                    "ICHOR_SDDM_THEMES": str(self.paths["themes"]), "ICHOR_SYSTEMD_UNITS": str(self.paths["units"]),
                    "ICHOR_LIBEXEC": str(self.paths["libexec"]), "ICHOR_FACTS": str(self.paths["etc-ichor"] / "greeter-facts.conf"),
                    "ICHOR_LOCAL_ICONS": str(self.paths["icons"]), "ICHOR_SDDM_DROPINS": str(self.paths["dropins"]),
                    "ICHOR_SDDM_CONF": str(self.root / "sddm.conf")}

    def run_step(self):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/system/45-login.sh"; set -eu; ICHOR_TALLY=$(mktemp); step_main')
        result = subprocess.run(["bash", "-c", script], env=self.env, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def calls_made(self):
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def test_first_run_places_everything_and_switches_for_the_next_boot(self):
        output = self.run_step()
        theme = self.paths["themes"] / "ichor"
        self.assertTrue((theme / "Main.qml").is_file())
        self.assertEqual((theme / "images" / "grain.png").read_text(), "png")
        self.assertTrue((theme / "theme.conf.user").is_symlink())
        self.assertIn("Current=ichor", (self.paths["dropins"] / "90-ichor.conf").read_text())
        self.assertIn("ExecStart=/usr/local/libexec/ichor-greeter-facts", (self.paths["units"] / "ichor-greeter-facts.service").read_text())
        script = self.paths["libexec"] / "ichor-greeter-facts"
        self.assertEqual(stat.S_IMODE(script.stat().st_mode), 0o755)
        self.assertEqual((self.paths["icons"] / "Bibata-Modern-Classic" / "cursors" / "left_ptr").read_text(), "cursor")
        calls = self.calls_made()
        for expected in ("systemctl daemon-reload", "systemctl enable ichor-greeter-facts.service",
                         "systemctl start ichor-greeter-facts.service", "systemctl disable plasmalogin.service",
                         "systemctl enable sddm.service"):
            self.assertIn(expected.removeprefix("systemctl "), calls)
        self.assertTrue(any(call.startswith("restorecon -R") and str(theme) in call for call in calls))
        self.assertIn("changed  display manager: SDDM from the next boot", output)

    def test_second_login_step_changes_nothing(self):
        self.run_step()
        before = len(self.calls_made())
        output = self.run_step()
        self.assertNotIn("changed", output)
        self.assertIn("ok       display manager: SDDM", output)
        later = self.calls_made()[before:]
        self.assertTrue(all(call.startswith(("is-enabled", "dnf")) for call in later), later)

    def test_a_changed_theme_is_synced_and_relabelled_again(self):
        self.run_step()
        (self.paths["themes"] / "ichor" / "Main.qml").write_text("drifted")
        before = len(self.calls_made())
        output = self.run_step()
        self.assertIn("changed  SDDM theme Ichor", output)
        self.assertTrue(any(call.startswith("restorecon -R") for call in self.calls_made()[before:]))
        self.assertNotIn("daemon-reload", self.calls_made()[before:])

    def test_a_rewritten_unit_reloads_enables_and_starts_it(self):
        self.run_step()
        (self.paths["units"] / "ichor-greeter-facts.service").write_text("[Unit]\n")
        before = len(self.calls_made())
        self.run_step()
        self.assertEqual([call for call in self.calls_made()[before:] if call.startswith(("daemon-reload", "enable", "start"))],
                         ["daemon-reload", "enable ichor-greeter-facts.service", "start ichor-greeter-facts.service"])

    def test_a_foreign_theme_choice_is_reported_and_left_alone(self):
        conf = self.root / "sddm.conf"
        conf.write_text("[Theme]\nCurrent=breeze\n")
        output = self.run_step()
        self.assertIn("selects the SDDM theme breeze", output)
        self.assertEqual(conf.read_text(), "[Theme]\nCurrent=breeze\n")


if __name__ == "__main__":
    unittest.main()
