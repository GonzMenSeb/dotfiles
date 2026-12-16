import copy
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from generate import panorama
from tests.unit.helpers import REPO, run_install
from tests.unit.test_reconcile import KNOWN, steady_state

BUSCTL = """#!{python}
import json, os, re, sys
fakes = os.environ["FAKES"]
args = sys.argv[1:]
log = open(os.path.join(fakes, "calls"), "a")


def stored(name, default):
    path = os.path.join(fakes, name)
    return json.load(open(path)) if os.path.exists(path) else default


def save(name, value):
    json.dump(value, open(os.path.join(fakes, name), "w"))


def reply(signature, data):
    print(json.dumps({{"type": signature, "data": data}}))


if "evaluateScript" in args:
    script = args[-1]
    if "knownWidgetTypes" in script:
        queue = stored("dumps.json", [])
        if not queue:
            sys.exit(1)
        dump = queue.pop(0) if len(queue) > 1 else queue[0]
        save("dumps.json", queue)
        log.write("dump\\n")
        reply("s", [dump])
    else:
        count = len(os.listdir(os.path.join(fakes, "applied")))
        open(os.path.join(fakes, "applied", f"{{count}}.js"), "w").write(script)
        log.write("apply\\n")
        reply("s", [json.dumps({{"applied": int(re.search(r"applied: (\\d+)", script).group(1))}})])
    sys.exit(0)

loaded = os.path.join(fakes, "loaded")
if "isScriptLoaded" in args:
    print("b true" if os.path.exists(loaded) else "b false")
    sys.exit(0)
if "unloadScript" in args:
    log.write("unload\\n")
    os.path.exists(loaded) and os.remove(loaded)
    sys.exit(0)
if "start" in args:
    log.write("start\\n")
    if not os.path.exists(os.path.join(fakes, "deaf")):
        open(loaded, "w").close()
    sys.exit(0)

desktops = stored("desktops.json", {{"ids": ["d0", "d1", "d2", "d3"], "rows": 1}})
if "get-property" in args:
    name = args[-1]
    if name == "desktops":
        reply("a(iss)", [[position, id, f"Desktop {{position + 1}}"] for position, id in enumerate(desktops["ids"])])
    elif name == "count":
        reply("u", len(desktops["ids"]))
    else:
        reply("u", desktops[name])
elif "createDesktop" in args:
    position = int(args[-2])
    log.write(f"createDesktop {{position}}\\n")
    desktops["ids"].insert(position, f"d{{position}}")
elif "removeDesktop" in args:
    log.write(f"removeDesktop {{args[-1]}}\\n")
    desktops["ids"].remove(args[-1])
elif "set-property" in args:
    log.write(f"set-property {{args[-3]}} {{args[-1]}}\\n")
    desktops[args[-3]] = int(args[-1])
save("desktops.json", desktops)
"""

SYSTEMCTL = """#!/bin/sh
echo "systemctl $*" >> "$FAKES/calls"
"""

KSCREEN_DOCTOR = """#!/bin/sh
cat "$FAKES/kscreen.json"
"""

RSVG_CONVERT = """#!/bin/sh
[ -e "$FAKES/fail-rsvg" ] && exit 1
while [ $# -gt 0 ]; do
  case $1 in -o) output=$2; shift 2 ;; *) input=$1; shift ;; esac
done
echo "${input##*/}" >> "$FAKES/renders"
cp "$input" "$output"
"""

OUTPUTS = [{"connected": True, "enabled": True, "pos": {"x": 1920 * index, "y": 0}, "scale": 1,
            "size": {"width": 1920, "height": 1080}} for index in range(2)]

RESTART = "systemctl --user restart plasma-plasmashell.service"


class SessionBar(unittest.TestCase):
    def setUp(self):
        self.fakes = Path(tempfile.mkdtemp())
        (self.fakes / "applied").mkdir()
        (self.fakes / "busctl").write_text(BUSCTL.format(python=sys.executable))
        (self.fakes / "systemctl").write_text(SYSTEMCTL)
        (self.fakes / "kscreen-doctor").write_text(KSCREEN_DOCTOR)
        (self.fakes / "rsvg-convert").write_text(RSVG_CONVERT)
        (self.fakes / "kscreen.json").write_text(json.dumps({"outputs": OUTPUTS}))
        for tool in self.fakes.iterdir():
            tool.chmod(0o755)
        (self.fakes / "python3").symlink_to(sys.executable)
        self.state = Path(tempfile.mkdtemp()) / "ichor"
        self.state.mkdir()
        self.slices = self.state / "wallpaper"
        screens = panorama.screens_of(steady_state()[0], {"outputs": OUTPUTS})
        cut = panorama.cut(screens, Path(tempfile.mkdtemp()))
        self.images = {index: (self.slices / Path(path).name).as_uri() for index, path in cut.items()}

    def dump(self, state):
        state = copy.deepcopy(state)
        for desktop in state["desktops"]:
            desktop["image"] = self.images[str(desktop["screen"])]
        return json.dumps(state)

    def steady(self):
        return self.dump(steady_state()[0])

    def with_panel(self, change):
        state, _ = steady_state()
        state["panels"][0].update(change)
        return self.dump(state)

    def half_loaded(self):
        state, _ = steady_state()
        state["desktops"] = state["desktops"][:1]
        return self.dump(state)

    def queue(self, *dumps):
        (self.fakes / "dumps.json").write_text(json.dumps(list(dumps)))

    def run_step(self, expect=0, **env):
        script = (f'source "{REPO}/lib/common.sh"; source "{REPO}/steps/session/40-bar.sh"; set -eu; '
                  'ICHOR_TALLY=$(mktemp); step_main')
        full = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes), "ICHOR_REPO": str(REPO),
                "XDG_STATE_HOME": str(self.state.parent), "PLASMASHELL_POLL": "0.02", **env}
        result = subprocess.run(["bash", "-c", script], env=full, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        return result

    def calls(self):
        path = self.fakes / "calls"
        return path.read_text().splitlines() if path.exists() else []

    def renders(self):
        path = self.fakes / "renders"
        return path.read_text().splitlines() if path.exists() else []

    def applied(self):
        return [path.read_text() for path in sorted((self.fakes / "applied").iterdir())]

    def desktops(self):
        return json.loads((self.fakes / "desktops.json").read_text())

    def stamp_script(self, wanted="new\n", applied=None, loaded=False):
        (self.state / "screens.wanted").write_text(wanted)
        if applied is not None:
            (self.state / "screens.applied").write_text(applied)
        if loaded:
            (self.fakes / "loaded").touch()

    def test_the_screens_script_is_started_when_kwin_does_not_have_it(self):
        self.queue(self.steady())
        self.stamp_script()
        result = self.run_step()
        self.assertEqual(self.calls()[0], "start")
        self.assertEqual((self.state / "screens.applied").read_text(), "new\n")
        self.assertIn("  changed  screens script loaded", result.stdout)

    def test_a_loaded_current_script_is_left_alone(self):
        self.queue(self.steady())
        self.stamp_script(applied="new\n", loaded=True)
        result = self.run_step()
        self.assertEqual(self.calls(), ["dump", "dump"])
        self.assertIn("  ok       screens script", result.stdout)

    def test_a_changed_script_is_unloaded_then_started_again(self):
        self.queue(self.steady())
        self.stamp_script(wanted="new\n", applied="old\n", loaded=True)
        self.run_step()
        self.assertEqual(self.calls()[:2], ["unload", "start"])
        self.assertEqual((self.state / "screens.applied").read_text(), "new\n")

    def test_a_script_kwin_will_not_load_stops_the_step(self):
        self.queue(self.steady())
        self.stamp_script()
        (self.fakes / "deaf").touch()
        result = self.run_step(expect=1)
        self.assertIn("KWin did not load the ichor-screens script", result.stderr)
        self.assertFalse((self.state / "screens.applied").exists())

    def test_waits_until_every_screen_has_a_desktop(self):
        self.queue(self.half_loaded(), self.half_loaded(), self.with_panel({"height": 44}), self.with_panel({"height": 44}), self.steady())
        self.run_step()
        self.assertEqual(self.calls()[:6], ["dump"] * 4 + ["apply", "dump"])
        self.assertEqual(len(self.applied()), 1)

    def test_second_run_applies_nothing_and_says_ok(self):
        self.queue(self.steady())
        result = self.run_step()
        self.assertIn("  ok       bar and wallpaper", result.stdout)
        self.assertEqual(self.applied(), [])
        self.assertEqual(self.calls(), ["dump", "dump"])

    def test_rerun_until_the_screens_stop_changing(self):
        self.queue(self.with_panel({"height": 44}), self.with_panel({"height": 44}), self.with_panel({"hiding": "none"}),
                   self.with_panel({"hiding": "none"}), self.steady())
        result = self.run_step()
        self.assertEqual(len(self.applied()), 2)
        self.assertIn("  changed  bar and wallpaper reconciled (2)", result.stdout)

    def test_gives_up_after_three_passes_with_an_error(self):
        self.queue(self.with_panel({"height": 44}))
        result = self.run_step(expect=1)
        self.assertEqual(len(self.applied()), 3)
        self.assertIn("still differs after 3 passes", result.stderr)

    def test_no_plasmashell_is_not_an_error(self):
        result = self.run_step(ICHOR_BAR_WAIT="1")
        self.assertIn("  ok       bar: no plasmashell yet", result.stdout)
        self.assertEqual(self.calls(), [])

    def test_restart_only_when_the_plasmoids_changed(self):
        self.queue(self.steady())
        (self.state / "bar.wanted").write_text("new\n")
        result = self.run_step()
        self.assertIn(RESTART, self.calls())
        self.assertIn("  changed  plasmoids loaded (plasmashell restarted)", result.stdout)
        self.assertEqual((self.state / "bar.applied").read_text(), "new\n")
        before = self.calls().count(RESTART)
        self.run_step()
        self.assertEqual(self.calls().count(RESTART), before)

    def test_no_restart_before_the_plasmoids_were_placed(self):
        self.queue(self.steady())
        self.run_step()
        self.assertNotIn(RESTART, self.calls())
        self.assertFalse((self.state / "bar.applied").exists())

    def test_a_missing_slice_is_rendered_once_and_its_svg_removed(self):
        self.queue(self.steady())
        self.run_step()
        names = sorted(Path(uri).name for uri in self.images.values())
        self.assertEqual(sorted(name.replace(".png", ".svg") for name in names), sorted(self.renders()))
        self.assertEqual(sorted(path.name for path in self.slices.glob("*.png")), names)
        self.assertEqual(list(self.slices.glob("*.svg")), [])
        self.run_step()
        self.assertEqual(len(self.renders()), 2)

    def test_slices_no_screen_uses_are_pruned_once_the_layout_holds(self):
        self.queue(self.steady())
        self.slices.mkdir()
        stale = self.slices / "strata-0123456789abcdef.png"
        stale.write_bytes(b"old")
        self.run_step()
        self.assertFalse(stale.exists())
        self.assertTrue((self.slices / panorama.PANORAMA.name).is_file())
        self.assertEqual(len(list(self.slices.glob("strata-*.png"))), 2)

    def test_slices_are_kept_while_the_layout_is_still_changing(self):
        self.queue(self.with_panel({"height": 44}))
        self.slices.mkdir()
        stale = self.slices / "strata-0123456789abcdef.png"
        stale.write_bytes(b"old")
        self.run_step(expect=1)
        self.assertTrue(stale.exists())

    def test_a_failed_cut_stops_the_step(self):
        self.queue(self.steady())
        (self.fakes / "kscreen.json").write_text("not json")
        result = self.run_step(expect=1)
        self.assertIn("could not cut the wallpaper slices", result.stderr)
        self.assertEqual(self.renders(), [])

    def test_a_failed_render_stops_the_step(self):
        self.queue(self.steady())
        (self.fakes / "fail-rsvg").touch()
        result = self.run_step(expect=1)
        self.assertIn("rsvg-convert could not render", result.stderr)
        self.assertEqual(self.applied(), [])

    def test_missing_plasmoids_are_reported_and_do_not_loop(self):
        state, _ = steady_state(known=[plugin for plugin in KNOWN if plugin != "org.ichor.clock"])
        self.queue(self.dump(state))
        result = self.run_step()
        self.assertIn("bar: missing plasmoids: org.ichor.clock", result.stdout)
        self.assertEqual(self.applied(), [])

    def test_desktops_are_brought_to_the_pagers_count_in_one_row(self):
        self.queue(self.steady())
        (self.fakes / "desktops.json").write_text(json.dumps({"ids": ["d0", "d1"], "rows": 2}))
        result = self.run_step()
        self.assertEqual(self.desktops(), {"ids": ["d0", "d1", "d2", "d3"], "rows": 1})
        self.assertIn("  changed  virtual desktops", result.stdout)
        self.assertEqual([call for call in self.calls() if call != "dump"],
                         ["createDesktop 2", "createDesktop 3", "set-property rows 1"])

    def test_surplus_desktops_are_removed_from_the_end(self):
        self.queue(self.steady())
        (self.fakes / "desktops.json").write_text(json.dumps({"ids": ["a", "b", "c", "d", "e", "f"], "rows": 1}))
        self.run_step()
        self.assertEqual(self.desktops()["ids"], ["a", "b", "c", "d"])
        self.assertEqual([call for call in self.calls() if call != "dump"], ["removeDesktop e", "removeDesktop f"])

    def test_matching_desktops_change_nothing(self):
        self.queue(self.steady())
        result = self.run_step()
        self.assertIn("  ok       virtual desktops", result.stdout)
        self.assertEqual(self.calls(), ["dump", "dump"])


class LockWait(unittest.TestCase):
    def hold(self, runtime, seconds):
        lock = Path(runtime) / "ichor-install.lock"
        holder = subprocess.Popen(["flock", "-x", str(lock), "sleep", str(seconds)])
        while subprocess.run(["flock", "-n", str(lock), "true"]).returncode == 0:
            time.sleep(0.05)
        return holder

    def run_session(self, **env):
        return run_install("--session", runtime_dir=self.runtime, steps={"session/10-a.sh": 'step_main(){ ok "ran"; }'}, env=env)

    def setUp(self):
        self.runtime = tempfile.mkdtemp()

    def test_lock_wait_is_honoured(self):
        holder = self.hold(self.runtime, 1)
        try:
            started = time.monotonic()
            result = self.run_session(ICHOR_LOCK_WAIT="5")
        finally:
            holder.wait()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertGreater(time.monotonic() - started, 0.5)

    def test_without_a_wait_a_held_lock_is_refused(self):
        holder = self.hold(self.runtime, 2)
        try:
            result = self.run_session()
        finally:
            holder.wait()
        self.assertEqual(result.returncode, 5)
        self.assertIn("another install is running", result.stderr)

    def test_the_wait_gives_up_at_its_limit(self):
        holder = self.hold(self.runtime, 3)
        try:
            result = self.run_session(ICHOR_LOCK_WAIT="1")
        finally:
            holder.wait()
        self.assertEqual(result.returncode, 5)


if __name__ == "__main__":
    unittest.main()
