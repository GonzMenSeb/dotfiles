import hashlib
import io
import json
import os
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO

LOGGING = '#!/bin/sh\necho "$(basename "$0") $*" >> "$FAKES/calls"\n'
SIX = ("qwen", "cline", "devin", "kilo", "aider", "droid")
SWITCH = 'herdr-app do layout.switch {"name":"ichor"}'


def add(tar, name, data, mode=0o644):
    data = data.encode() if isinstance(data, str) else data
    info = tarfile.TarInfo(name)
    info.size, info.mode = len(data), mode
    tar.addfile(info, io.BytesIO(data))


def without_hc(path):
    return ":".join(p for p in path.split(":") if not (Path(p) / "hc").exists())


class HerdrSteps(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="ichor-herdr-steps-"))
        self.home, self.fakes, self.cache = root / "home", root / "fakes", root / "cache"
        self.downloads = root / "downloads"
        for directory in (self.home, self.fakes, self.cache, self.downloads):
            directory.mkdir()
        (self.fakes / "rpm").write_text(LOGGING)
        (self.fakes / "pgrep").write_text('#!/bin/sh\n[ -e "$FAKES/running" ]\n')
        for tool in ("dbus-send", "update-desktop-database"):
            (self.fakes / tool).write_text(LOGGING)
        for tool in self.fakes.iterdir():
            tool.chmod(0o755)
        self.config = self.home / ".config" / "herdr-app"
        self.state = self.home / ".local" / "state" / "ichor"
        self.build_pin("one")

    def archive(self, name, files):
        path = self.downloads / name
        with tarfile.open(path, "w:gz") as tar:
            for member, (data, mode) in files.items():
                add(tar, member, data, mode)
        return path

    def build_pin(self, marker, mods=("ichor-side", "ichor-tabs")):
        app = self.archive("herdr-app.tar.gz", {
            "herdr-app/herdr-app": (LOGGING, 0o755),
            "herdr-app/herdr-app.svg": ("<svg/>", 0o644),
        })
        core = self.archive("herdr-core.tar.gz", {"herdr-core": ("#!/bin/sh\necho core\n", 0o755)})
        top = f"herdr-ichor-{marker}"
        files = {
            f"{top}/layouts/ichor.json": (json.dumps({"id": "ichor", "marker": marker}), 0o644),
            f"{top}/layouts/ichor.svg": (f"<svg>{marker}</svg>", 0o644),
            f"{top}/themes/ichor.json": (json.dumps({"background": "#0b0a0c"}), 0o644),
            f"{top}/programs.ichor.json": (json.dumps({"programs": {name: {"name": name} for name in SIX}}), 0o644),
        }
        for mod in mods:
            files[f"{top}/mods/{mod}/mod.json"] = (json.dumps({"name": mod}), 0o644)
            files[f"{top}/mods/{mod}/fonts/Mona.otf"] = (marker, 0o644)
        ichor = self.archive(f"ichor-{marker}.tar.gz", files)
        rows = [("herdr-app", "0.1.21", app), ("herdr-core", "0.1.23", core), ("herdr-ichor-source", marker, ichor)]
        (self.downloads / "downloads.tsv").write_text("".join(
            f"{name}\t{version}\tfile://{path}\t{hashlib.sha256(path.read_bytes()).hexdigest()}\n" for name, version, path in rows))

    def run_part(self, part, check=True):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/{part}/70-herdr.sh"; set -euo pipefail; '
                  'ICHOR_TALLY=$(mktemp); step_main; echo "changed=$(tally changed)"')
        env = {**os.environ, "HOME": str(self.home), "PATH": f"{self.fakes}:{without_hc(os.environ['PATH'])}",
               "FAKES": str(self.fakes), "ICHOR_REPO": str(REPO), "ICHOR_CACHE": str(self.cache),
               "ICHOR_DOWNLOADS_LOCK": str(self.downloads / "downloads.tsv"),
               "XDG_CONFIG_HOME": str(self.home / ".config"), "XDG_DATA_HOME": str(self.home / ".local" / "share"),
               "XDG_STATE_HOME": str(self.home / ".local" / "state")}
        env.pop("HERDR_APP_HOME", None)
        result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)
        if check:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def calls(self):
        path = self.fakes / "calls"
        return path.read_text().splitlines() if path.exists() else []

    def snapshot(self):
        return {str(p): os.lstat(p).st_mtime_ns for p in self.home.rglob("*") if not p.is_dir()}

    def seed(self, relative, text):
        path = self.config / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def json_of(self, relative):
        return json.loads((self.config / relative).read_text())


class FirstRun(HerdrSteps):
    def test_first_run_places_every_piece(self):
        self.run_part("system")
        data, bin_ = self.home / ".local" / "share", self.home / ".local" / "bin"
        self.assertTrue((data / "herdr-app" / "herdr-app").is_file())
        self.assertTrue((data / "herdr-app" / "herdr-app.svg").is_file())
        self.assertEqual(os.readlink(bin_ / "herdr-app"), str(data / "herdr-app" / "herdr-app"))
        self.assertTrue(os.access(bin_ / "herdr-core", os.X_OK))
        self.assertEqual(os.readlink(bin_ / "hc"), "herdr-core")
        entry = (data / "applications" / "herdr-app.desktop").read_text()
        self.assertIn(f"Exec={bin_}/herdr-app\n", entry)
        self.assertEqual((data / "icons/hicolor/scalable/apps/herdr-app.svg").read_text(), "<svg/>")
        for relative in ("layouts/ichor.json", "layouts/ichor.svg", "themes/ichor.json",
                         "mods/ichor-side/mod.json", "mods/ichor-side/fonts/Mona.otf", "mods/ichor-tabs/mod.json"):
            self.assertTrue((self.config / relative).is_file(), relative)
        self.assertEqual(set(self.json_of("programs.json")["programs"]), set(SIX))
        self.assertEqual(self.json_of("settings.json"), {"updates": "off"})
        self.assertEqual(self.json_of("shared.json"), {"layout": "ichor"})
        self.assertEqual((self.state / "herdr.wanted").read_bytes(), (self.state / "herdr.applied").read_bytes())
        self.assertTrue(any(call.startswith("update-desktop-database") for call in self.calls()))
        self.assertIn("rpm -q git", self.calls())

    def test_second_run_changes_nothing(self):
        self.run_part("system")
        before = self.snapshot()
        second = self.run_part("system")
        self.assertIn("changed=0", second.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_another_hc_on_the_path_is_left_alone(self):
        (self.fakes / "hc").write_text(LOGGING)
        (self.fakes / "hc").chmod(0o755)
        self.run_part("system")
        self.assertFalse((self.home / ".local" / "bin" / "hc").exists())


class PersonalFiles(HerdrSteps):
    def test_the_persons_keys_survive(self):
        self.seed("settings.json", '{"zoom": 2}')
        self.seed("programs.json", json.dumps({"programs": {"mytool": {"name": "My Tool"}}}))
        self.seed("shared.json", '{"frame.welcomed": "x"}')
        self.run_part("system")
        self.assertEqual(self.json_of("settings.json"), {"zoom": 2, "updates": "off"})
        self.assertEqual(set(self.json_of("programs.json")["programs"]), {"mytool", *SIX})
        self.assertEqual(self.json_of("shared.json"), {"frame.welcomed": "x", "layout": "ichor"})

    def test_invalid_settings_json_is_left_alone_with_a_warning(self):
        path = self.seed("settings.json", '{"zoom": ')
        result = self.run_part("system")
        self.assertEqual(path.read_text(), '{"zoom": ')
        self.assertIn("settings.json", result.stderr)
        self.assertIn("updates", result.stderr)
        self.assertEqual(self.json_of("shared.json"), {"layout": "ichor"})

    def test_unrelated_layouts_and_state_are_untouched(self):
        state = self.seed("layouts/.state/x.json", '{"w": 1}')
        main = self.seed("layouts/main.json", '{"id": "main"}')
        self.run_part("system")
        self.assertEqual((state.read_text(), main.read_text()), ('{"w": 1}', '{"id": "main"}'))


class Stamp(HerdrSteps):
    def test_a_changed_layout_is_not_fought_while_the_stamp_holds(self):
        self.run_part("system")
        layout = self.config / "layouts" / "ichor.json"
        layout.write_text('{"resized": true}')
        self.run_part("system")
        self.assertEqual(layout.read_text(), '{"resized": true}')

    def test_a_deleted_layout_is_restored(self):
        self.run_part("system")
        (self.config / "layouts" / "ichor.json").unlink()
        self.run_part("system")
        self.assertEqual(self.json_of("layouts/ichor.json")["marker"], "one")

    def test_a_deleted_mod_is_restored(self):
        self.run_part("system")
        tabs = self.config / "mods" / "ichor-tabs"
        for leftover in sorted(tabs.rglob("*"), reverse=True):
            leftover.unlink() if leftover.is_file() else leftover.rmdir()
        tabs.rmdir()
        self.run_part("system")
        self.assertTrue((self.config / "mods" / "ichor-tabs" / "mod.json").is_file())

    def test_a_new_pin_replaces_ichor_files_and_drops_stale_mods(self):
        self.run_part("system")
        self.seed("mods/ichor-old/mod.json", "{}")
        self.seed("mods/my-own/mod.json", "{}")
        self.build_pin("two", mods=("ichor-side",))
        self.run_part("system")
        self.assertEqual(self.json_of("layouts/ichor.json")["marker"], "two")
        self.assertEqual((self.config / "mods/ichor-side/fonts/Mona.otf").read_text(), "two")
        self.assertFalse((self.config / "mods" / "ichor-old").exists())
        self.assertFalse((self.config / "mods" / "ichor-tabs").exists())
        self.assertTrue((self.config / "mods" / "my-own" / "mod.json").is_file())


class Session(HerdrSteps):
    def test_running_herdr_gets_a_live_switch_not_a_shared_edit(self):
        (self.fakes / "running").write_text("")
        self.run_part("system")
        self.assertNotIn("layout", self.json_of("shared.json") if (self.config / "shared.json").exists() else {})
        self.run_part("session")
        self.assertEqual([c for c in self.calls() if c.startswith("herdr-app do")], [SWITCH])
        self.assertTrue(any(c.startswith("dbus-send") and "iconChanged" in c for c in self.calls()))
        second = self.run_part("session")
        self.assertIn("changed=0", second.stdout)
        self.assertEqual([c for c in self.calls() if c.startswith("herdr-app do")], [SWITCH])

    def test_a_lost_applied_stamp_rearms_the_live_switch(self):
        (self.fakes / "running").write_text("")
        self.run_part("system")
        self.run_part("session")
        (self.state / "herdr.applied").unlink()
        self.run_part("system")
        self.run_part("session")
        self.assertEqual([c for c in self.calls() if c.startswith("herdr-app do")], [SWITCH, SWITCH])

    def test_a_stopped_herdr_is_only_recorded(self):
        self.run_part("system")
        self.run_part("session")
        self.assertEqual([c for c in self.calls() if c.startswith("herdr-app do")], [])
        self.assertEqual((self.state / "herdr.wanted").read_bytes(), (self.state / "herdr.live").read_bytes())

    def test_a_new_pin_switches_a_running_herdr_again(self):
        (self.fakes / "running").write_text("")
        self.run_part("system")
        self.run_part("session")
        self.build_pin("two")
        self.run_part("system")
        self.run_part("session")
        self.assertEqual([c for c in self.calls() if c.startswith("herdr-app do")], [SWITCH, SWITCH])

    def test_session_without_an_install_does_nothing(self):
        result = self.run_part("session")
        self.assertIn("changed=0", result.stdout)
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
