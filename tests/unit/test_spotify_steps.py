import hashlib
import io
import os
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

from generate import spicetify
from tests.unit import fake_flatpak
from tests.unit.helpers import REPO

REF = "com.spotify.Client"
LOGGING = '#!/bin/sh\necho "$(basename "$0") $*" >> "$FAKES/calls"\n'
FAKE_SPICETIFY = r'''#!/bin/sh
echo "spicetify $*" >>"$FAKES/calls"
echo "proxy=$HTTPS_PROXY,$HTTP_PROXY stdin=$(readlink /proc/$$/fd/0)" >>"$FAKES/proxies"
[ "$1" = config ] && exit 0
case $2 in
  apply)
    [ -e "$FAKES/fail-apply" ] && { echo "apply went wrong" >&2; exit 1; }
    mkdir -p "$FAKE_DEPLOY/Apps/xpui"
    : >"$FAKE_DEPLOY/Apps/xpui/user.css"
    rm -f "$FAKE_DEPLOY/Apps/xpui.spa" ;;
  restore)
    rm -rf "$FAKE_DEPLOY/Apps/xpui"
    : >"$FAKE_DEPLOY/Apps/xpui.spa" ;;
esac
'''
MAP_MARK = '{"pinned": true}'


def add(tar, name, data, mode=0o644):
    data = data.encode() if isinstance(data, str) else data
    info = tarfile.TarInfo(name)
    info.size, info.mode = len(data), mode
    tar.addfile(info, io.BytesIO(data))


def pin_version():
    for line in (REPO / "lock" / "flatpaks.tsv").read_text().splitlines():
        ref, _, version, commit = line.split("\t")
        if ref == REF:
            return version, commit


class SpotifySteps(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="ichor-spotify-steps-"))
        self.home, self.fakes, self.cache, self.downloads = root / "home", root / "fakes", root / "cache", root / "downloads"
        for directory in (self.home, self.fakes, self.cache, self.downloads, root / "flatpak-user"):
            directory.mkdir()
        self.flatpak_user = root / "flatpak-user"
        (self.fakes / "rpm").write_text(LOGGING)
        (self.fakes / "pkill").write_text(LOGGING)
        (self.fakes / "spotify").write_text(LOGGING)
        for tool in self.fakes.iterdir():
            tool.chmod(0o755)
        fake_flatpak.install(self.fakes)
        self.state = self.home / ".local" / "state" / "ichor"
        self.deploy = (self.home / ".local/share/flatpak/app" / REF / "x86_64/stable/active/files/extra/share/spotify")
        self.prefs = self.home / ".var/app" / REF / "config/spotify/prefs"
        self.tool = self.home / ".local/share/ichor/spicetify"
        self.theme = self.home / ".config/spicetify/Themes/Ichor"
        self.build_pins()

    def build_pins(self):
        tarball = self.downloads / "spicetify.tar.gz"
        with tarfile.open(tarball, "w:gz") as tar:
            add(tar, "spicetify", FAKE_SPICETIFY, 0o755)
            add(tar, "css-map.json", '{"stock": true}')
            add(tar, "Themes/Default/color.ini", "[Default]\n")
        css_map = self.downloads / "css-map.json"
        css_map.write_text(MAP_MARK)
        self.tar_sha, self.map_sha = (hashlib.sha256(path.read_bytes()).hexdigest() for path in (tarball, css_map))
        (self.downloads / "downloads.tsv").write_text(
            f"spicetify\t2.46.7\tfile://{tarball}\t{self.tar_sha}\nspicetify-css-map\tpinned\tfile://{css_map}\t{self.map_sha}\n")

    def run_part(self, part, check=True):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/{part}/71-spotify.sh"; set -euo pipefail; '
                  'ICHOR_TALLY=$(mktemp); step_main; echo "changed=$(tally changed)"')
        env = {**os.environ, "HOME": str(self.home), "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes),
               "FLATPAK_USER_DIR": str(self.flatpak_user), "FAKE_DEPLOY": str(self.deploy), "ICHOR_REPO": str(REPO),
               "ICHOR_CACHE": str(self.cache), "ICHOR_DOWNLOADS_LOCK": str(self.downloads / "downloads.tsv"),
               "XDG_CONFIG_HOME": str(self.home / ".config"), "XDG_DATA_HOME": str(self.home / ".local" / "share"),
               "XDG_STATE_HOME": str(self.home / ".local" / "state")}
        result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)
        if check:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def calls(self, prefix=""):
        path = self.fakes / "calls"
        return [c for c in path.read_text().splitlines() if c.startswith(prefix)] if path.exists() else []

    def proxies(self):
        path = self.fakes / "proxies"
        return path.read_text().splitlines() if path.exists() else []

    def snapshot(self):
        return {str(p): os.lstat(p).st_mtime_ns for p in self.home.rglob("*") if not p.is_dir()}

    def stock_deploy(self):
        (self.deploy / "Apps").mkdir(parents=True, exist_ok=True)
        (self.deploy / "Apps" / "xpui.spa").write_text("")

    def config_call(self):
        pairs = spicetify.config(str(self.deploy), str(self.prefs))
        return "spicetify config " + " ".join(f"{key} {value}" for key, value in pairs)

    def themed(self):
        return (self.deploy / "Apps/xpui/user.css").exists() and not (self.deploy / "Apps/xpui.spa").exists()

    def rewrite_stamp(self, key, value):
        wanted = self.state / "spotify.wanted"
        wanted.write_text("".join(f"{k} {value if k == key else v}\n"
                                  for k, v in (line.split() for line in wanted.read_text().splitlines())))


class System(SpotifySteps):
    def test_system_step_stages_everything_and_writes_no_apply(self):
        self.run_part("system")
        self.assertEqual((self.tool / "css-map.json").read_text(), MAP_MARK)
        self.assertTrue((self.tool / "Themes/Default/color.ini").is_file())
        link = self.home / ".local/bin/spicetify"
        self.assertEqual(os.readlink(link), str(self.tool / "spicetify"))
        self.assertTrue(os.access(link, os.X_OK))
        self.assertEqual((self.theme / "color.ini").read_text(), spicetify.color_ini())
        self.assertEqual((self.theme / "user.css").read_text(), spicetify.user_css())
        version, commit = pin_version()
        self.assertEqual(self.prefs.read_text(), f'app.last-launched-version="{version}"\n')
        self.assertEqual(fake_flatpak.commit(self.fakes), commit)
        self.assertEqual(fake_flatpak.masks(self.fakes), [REF])
        wanted = dict(line.split() for line in (self.state / "spotify.wanted").read_text().splitlines())
        self.assertEqual(wanted, spicetify.stamp(commit, self.tar_sha, self.map_sha))
        self.assertFalse((self.state / "spotify.applied").exists())
        self.assertEqual(self.calls("spicetify"), [])

    def test_prefs_are_never_overwritten(self):
        self.prefs.parent.mkdir(parents=True)
        self.prefs.write_text('app.last-launched-version="9.9.9"\nui.hardware_acceleration=false\n')
        before = self.prefs.read_bytes()
        self.run_part("system")
        self.assertEqual(self.prefs.read_bytes(), before)

    def test_second_system_run_changes_nothing(self):
        self.run_part("system")
        before, seen = self.snapshot(), len(self.calls())
        second = self.run_part("system")
        self.assertIn("changed=0", second.stdout)
        self.assertEqual(self.snapshot(), before)
        later = self.calls()[seen:]
        self.assertEqual([c for c in later if c.startswith(("flatpak install", "flatpak update", "flatpak mask --user com"))], [])

    def test_a_new_css_map_pin_restages_the_tool_and_changes_the_tool_stamp(self):
        self.run_part("system")
        before = (self.state / "spotify.wanted").read_text()
        (self.downloads / "css-map.json").write_text('{"pinned": 2}')
        self.map_sha = hashlib.sha256((self.downloads / "css-map.json").read_bytes()).hexdigest()
        (self.downloads / "downloads.tsv").write_text(
            f"spicetify\t2.46.7\tfile://{self.downloads / 'spicetify.tar.gz'}\t{self.tar_sha}\n"
            f"spicetify-css-map\tpinned2\tfile://{self.downloads / 'css-map.json'}\t{self.map_sha}\n")
        self.run_part("system")
        self.assertEqual((self.tool / "css-map.json").read_text(), '{"pinned": 2}')
        self.assertNotEqual((self.state / "spotify.wanted").read_text(), before)


class Session(SpotifySteps):
    def applied_once(self):
        self.stock_deploy()
        self.run_part("system")
        return self.run_part("session")

    def test_session_step_applies_a_stock_deploy_with_dash_n_and_an_unreachable_proxy(self):
        result = self.applied_once()
        self.assertEqual(self.calls("spicetify"), [self.config_call(), "spicetify -n backup", "spicetify -n apply"])
        self.assertEqual(self.proxies(), ["proxy=http://127.0.0.1:9,http://127.0.0.1:9 stdin=/dev/null"] * 3)
        self.assertTrue(self.themed())
        self.assertEqual((self.state / "spotify.applied").read_bytes(), (self.state / "spotify.wanted").read_bytes())
        self.assertNotIn("changed=0", result.stdout)

    def test_session_step_does_nothing_when_the_stamps_agree_and_the_deploy_is_themed(self):
        self.applied_once()
        seen = len(self.calls("spicetify"))
        second = self.run_part("session")
        self.assertIn("changed=0", second.stdout)
        self.assertEqual(self.calls("spicetify")[seen:], [])

    def test_a_theme_change_runs_apply_only(self):
        self.applied_once()
        seen = len(self.calls("spicetify"))
        self.rewrite_stamp("theme", "f" * 64)
        self.run_part("session")
        self.assertEqual(self.calls("spicetify")[seen:], [self.config_call(), "spicetify -n apply"])

    def test_a_tool_change_runs_restore_backup_apply(self):
        self.applied_once()
        seen = len(self.calls("spicetify"))
        self.rewrite_stamp("tool", "f" * 64)
        self.run_part("session")
        self.assertEqual(self.calls("spicetify")[seen:], [self.config_call(), "spicetify -n restore", "spicetify -n backup", "spicetify -n apply"])
        self.assertTrue(self.themed())

    def test_a_redeployed_stock_deploy_is_applied_again_even_with_equal_stamps(self):
        self.applied_once()
        seen = len(self.calls("spicetify"))
        (self.deploy / "Apps/xpui/user.css").unlink()
        (self.deploy / "Apps/xpui").rmdir()
        (self.deploy / "Apps/xpui.spa").write_text("")
        self.run_part("session")
        self.assertEqual(self.calls("spicetify")[seen:], [self.config_call(), "spicetify -n backup", "spicetify -n apply"])
        self.assertTrue(self.themed())

    def test_failed_apply_leaves_applied_unwritten_and_exits_non_zero(self):
        self.stock_deploy()
        self.run_part("system")
        (self.fakes / "fail-apply").write_text("")
        result = self.run_part("session", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("apply went wrong", result.stderr)
        self.assertFalse((self.state / "spotify.applied").exists())

    def test_running_spotify_is_not_touched_but_the_person_is_told(self):
        (self.fakes / "running").write_text("")
        result = self.applied_once()
        self.assertIn("restart Spotify to see the theme", result.stdout)
        self.assertEqual(self.calls("pkill") + self.calls("spotify"), [])

    def test_the_notice_is_only_for_a_change(self):
        (self.fakes / "running").write_text("")
        self.applied_once()
        self.assertNotIn("restart Spotify", self.run_part("session").stdout)

    def test_session_step_without_the_system_part_does_nothing(self):
        result = self.run_part("session")
        self.assertIn("changed=0", result.stdout)
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
