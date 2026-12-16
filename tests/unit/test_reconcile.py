import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from generate import bar, reconcile
from generate.reconcile import config_text, plan, render
from tests.unit.helpers import REPO

LAUNCHER = "org.ichor.launcher"
KNOWN = sorted({LAUNCHER, bar.SPACER, bar.TRAY, bar.PAGER, bar.CLOCK, bar.VITALS, *bar.WRAPPERS.values(),
                "org.kde.plasma.kickoff", "org.kde.plasma.taskmanager"})
SLICES = {"0": "/state/ichor/wallpaper/a.png", "1": "/state/ichor/wallpaper/b.png"}
IMAGES = {index: f"file://{path}" for index, path in SLICES.items()}


def desired_for(screens=2, known=KNOWN):
    return bar.desired({"screens": [{"index": index} for index in range(screens)], "known": known}, SLICES)


def live_panel(panel_id, screen, wanted, first_widget, known):
    widgets = []
    for index, slot in enumerate(slot for slot in wanted["slots"] if slot["plugin"] in known):
        config = {**slot["config"], **(wanted["tray"] if slot["plugin"] == bar.TRAY else {})}
        widgets.append({"id": first_widget + index, "type": slot["plugin"], "index": index, "geometry": None,
                        "general": {key: config_text(value) for key, value in config.items()}})
    return {"id": panel_id, "screen": screen, **wanted["panel"], "widgets": widgets}


def steady_state(screens=2, known=KNOWN):
    desired = desired_for(screens, known)
    return {
        "screens": [{"index": index, "x": 1920 * index, "y": 0, "width": 1920, "height": 1080} for index in range(screens)],
        "desktops": [{"id": 100 + index, "screen": index, "wallpaperPlugin": "org.kde.image", "image": IMAGES[str(index)]}
                     for index in range(screens)],
        "panels": [live_panel(10 + index, index, wanted, 100 * (index + 1), known) for index, wanted in enumerate(desired["screens"])],
        "known": known,
    }, desired


def operations(ops, kind):
    return [op for op in ops if op["op"] == kind]


class Plan(unittest.TestCase):
    def test_steady_state_plans_nothing(self):
        state, desired = steady_state()
        self.assertEqual(plan(state, desired), ([], []))

    def test_fresh_fedora_layout_becomes_the_chart(self):
        state = {
            "screens": [{"index": 0, "x": 0, "y": 0, "width": 1920, "height": 1080},
                        {"index": 1, "x": 1920, "y": 0, "width": 1920, "height": 1080}],
            "desktops": [{"id": 1, "screen": 0, "wallpaperPlugin": "org.kde.image", "image": "file:///usr/share/wallpapers/x.jpg"},
                         {"id": 2, "screen": 1, "wallpaperPlugin": "org.kde.image", "image": "file:///usr/share/wallpapers/x.jpg"}],
            "panels": [{"id": 3, "screen": 0, "location": "bottom", "height": 44, "hiding": "none", "floating": True,
                        "floatingApplets": False, "opacity": "adaptive", "lengthMode": "fill",
                        "widgets": [{"id": 4, "type": "org.kde.plasma.kickoff", "index": 0, "geometry": None, "general": {}},
                                    {"id": 5, "type": "org.kde.plasma.taskmanager", "index": 1, "geometry": None, "general": {}}]}],
            "known": KNOWN,
        }
        ops, missing = plan(state, desired_for())
        self.assertEqual(missing, [])
        self.assertEqual(operations(ops, "remove_panel"), [{"op": "remove_panel", "panel": 3}])
        self.assertEqual([(op["panel"], op["screen"], op["away"]) for op in operations(ops, "create_panel")],
                         [("new0", 0, 1), ("new1", 1, 0)])
        for ref, index in (("new0", 0), ("new1", 1)):
            props = {op["prop"]: op["value"] for op in operations(ops, "set_panel") if op["panel"] == ref}
            self.assertEqual(props, bar.panel_properties())
            rebuild = next(op for op in operations(ops, "rebuild_widgets") if op["panel"] == ref)
            self.assertEqual((rebuild["remove"], [slot["plugin"] for slot in rebuild["slots"]]),
                             ([], [slot["plugin"] for slot in desired_for()["screens"][index]["slots"]]))
        self.assertEqual([(op["desktop_id"], op["image"]) for op in operations(ops, "set_wallpaper")], [(1, IMAGES["0"]), (2, IMAGES["1"])])

    def test_plan_rebuilds_a_panel_whose_widgets_differ(self):
        state, desired = steady_state()
        state["panels"][1]["widgets"].append({"id": 900, "type": "org.kde.plasma.taskmanager", "index": 6, "geometry": None, "general": {}})
        ops, _ = plan(state, desired)
        self.assertEqual(len(ops), 1)
        self.assertEqual((ops[0]["op"], ops[0]["panel"]), ("rebuild_widgets", 11))
        self.assertEqual(ops[0]["remove"], [widget["id"] for widget in state["panels"][1]["widgets"]])
        self.assertEqual([slot["plugin"] for slot in ops[0]["slots"]], [slot["plugin"] for slot in desired["screens"][1]["slots"]])

    def test_plan_removes_panels_that_are_not_ichor(self):
        state, desired = steady_state()
        extra = copy.deepcopy(state["panels"][0])
        extra["id"] = 50
        bottom = {**copy.deepcopy(state["panels"][1]), "id": 51, "location": "bottom"}
        state["panels"] += [extra, bottom]
        ops, _ = plan(state, desired)
        self.assertEqual(ops, [{"op": "remove_panel", "panel": 50}, {"op": "remove_panel", "panel": 51}])

    def test_a_panel_with_matching_widgets_wins_over_a_user_panel(self):
        state, desired = steady_state()
        user = {**copy.deepcopy(state["panels"][0]), "id": 5, "widgets": []}
        state["panels"].insert(0, user)
        ops, _ = plan(state, desired)
        self.assertEqual(ops, [{"op": "remove_panel", "panel": 5}])

    def test_only_differing_properties_are_set(self):
        state, desired = steady_state()
        state["panels"][0].update(height=44, hiding="none")
        ops, _ = plan(state, desired)
        self.assertEqual(ops, [{"op": "set_panel", "panel": 10, "prop": "height", "value": 30},
                               {"op": "set_panel", "panel": 10, "prop": "hiding", "value": "autohide"}])

    def test_tray_extra_items_are_reset_when_a_plasmoid_crept_in(self):
        state, desired = steady_state()
        tray = next(widget for widget in state["panels"][0]["widgets"] if widget["type"] == bar.TRAY)
        tray["general"]["extraItems"] = "org.kde.plasma.volume,org.kde.plasma.notifications"
        ops, _ = plan(state, desired)
        self.assertEqual(ops, [{"op": "write_config", "panel": 10, "widget": tray["id"], "widget_type": bar.TRAY,
                                "group": "General", "key": "extraItems", "value": []}])

    def test_config_is_compared_as_kconfig_text(self):
        self.assertEqual([config_text(value) for value in (True, False, 2, [], ["a", "b"], "x")],
                         ["true", "false", "2", "", "a,b", "x"])
        state, desired = steady_state()
        spacer = next(widget for widget in state["panels"][0]["widgets"] if widget["type"] == bar.SPACER)
        spacer["general"]["length"] = "3"
        ops, _ = plan(state, desired)
        self.assertEqual([(op["widget"], op["key"], op["value"]) for op in ops], [(spacer["id"], "length", 2)])

    def test_new_panel_on_screen_zero_is_moved_off_and_back(self):
        state, desired = steady_state()
        del state["panels"][0]
        ops, _ = plan(state, desired)
        self.assertEqual(operations(ops, "create_panel"), [{"op": "create_panel", "panel": "new0", "screen": 0, "away": 1}])
        js = render(ops)
        self.assertLess(js.index("panelnew0.screen = 1;"), js.index("panelnew0.screen = 0;"))

    def test_single_screen_panel_is_not_moved_off(self):
        state, desired = steady_state(1)
        state["panels"] = []
        ops, _ = plan(state, desired)
        self.assertEqual(operations(ops, "create_panel"), [{"op": "create_panel", "panel": "new0", "screen": 0, "away": None}])
        self.assertEqual(render(ops).count(".screen ="), 1)

    def test_wallpaper_set_for_every_activity_on_the_screen(self):
        state, desired = steady_state()
        state["desktops"] += [{"id": 200, "screen": 0, "wallpaperPlugin": "org.kde.image", "image": "file:///other.png"},
                              {"id": 201, "screen": 1, "wallpaperPlugin": "org.kde.color", "image": ""}]
        ops, _ = plan(state, desired)
        self.assertEqual(ops, [{"op": "set_wallpaper", "desktop_id": 200, "image": IMAGES["0"]},
                               {"op": "set_wallpaper", "desktop_id": 201, "image": IMAGES["1"]}])

    def test_parked_panel_of_a_missing_screen_is_removed(self):
        state, desired = steady_state(1)
        parked = {**copy.deepcopy(state["panels"][0]), "id": 77, "screen": -1}
        state["panels"].append(parked)
        ops, _ = plan(state, desired)
        self.assertEqual(ops, [{"op": "remove_panel", "panel": 77}])

    def test_unknown_plugins_are_left_out_and_reported(self):
        known = [plugin for plugin in KNOWN if plugin != bar.PAGER]
        state, desired = steady_state(known=known)
        self.assertEqual(plan(state, desired), ([], [bar.PAGER]))
        state["known"] = KNOWN
        self.assertEqual(plan(state, desired)[1], [])
        self.assertEqual([op["op"] for op in plan(state, desired)[0]], ["rebuild_widgets"] * 2)


class Render(unittest.TestCase):
    def fresh_ops(self):
        state, desired = steady_state()
        state["panels"], state["desktops"][0]["image"] = [], "file:///old.png"
        return plan(state, desired)[0]

    def test_render_is_straight_line(self):
        js = render(self.fresh_ops())
        self.assertNotRegex(js, r"\b(if|for|while|function|else|switch)\b|=>")

    def test_render_prints_one_json_line(self):
        ops = self.fresh_ops()
        lines = render(ops).splitlines()
        self.assertEqual([line for line in lines if "print(" in line], [f"print(JSON.stringify({{applied: {len(ops)}}}));"])
        self.assertTrue(lines[-1].startswith("print("))

    def test_render_declares_each_handle_once_and_writes_every_config(self):
        js = render(self.fresh_ops())
        declarations = re.findall(r"^var (\w+) =", js, re.M)
        self.assertEqual(len(declarations), len(set(declarations)))
        self.assertIn('panelnew0_w7.writeConfig("extraItems", []);', js)
        self.assertIn('panelnew0_w2.writeConfig("leadingGap", 8);', js)
        self.assertIn('desktop100.writeConfig("Image", "file:///state/ichor/wallpaper/a.png");', js)

    def test_render_removes_by_id_and_addresses_existing_widgets_by_id(self):
        state, desired = steady_state()
        state["panels"][0]["widgets"].append({"id": 900, "type": "org.kde.plasma.taskmanager", "index": 99, "geometry": None, "general": {}})
        state["panels"][1]["widgets"][0]["general"]["length"] = "9"
        js = render(plan(state, desired)[0])
        self.assertIn("panel10.widgetById(900).remove();", js)
        self.assertIn("var widget200 = panel11.widgetById(200);", js)
        self.assertIn('widget200.writeConfig("length", 2);', js)

    def test_render_of_an_empty_plan_still_reports_zero(self):
        self.assertEqual(render([]), "print(JSON.stringify({applied: 0}));\n")


class Cli(unittest.TestCase):
    def run_cli(self, state, desired):
        work = Path(tempfile.mkdtemp())
        (work / "state.json").write_text(json.dumps(state))
        (work / "desired.json").write_text(json.dumps(desired))
        return subprocess.run([sys.executable, "-m", "generate.reconcile", "--state", work / "state.json", "--desired", work / "desired.json"],
                              cwd=REPO, capture_output=True, text=True)

    def test_empty_plan_prints_nothing(self):
        result = self.run_cli(*steady_state())
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_missing_plugins_are_reported_on_stderr(self):
        state, desired = steady_state()
        state["known"] = [plugin for plugin in KNOWN if plugin != bar.CLOCK]
        result = self.run_cli(state, desired)
        self.assertIn(f"missing plasmoids: {bar.CLOCK}", result.stderr)

    def test_the_whole_chain_from_bar_to_js(self):
        work = Path(tempfile.mkdtemp())
        state, _ = steady_state()
        state["panels"] = []
        (work / "state.json").write_text(json.dumps(state))
        (work / "slices.json").write_text(json.dumps(SLICES))
        built = subprocess.run([sys.executable, "-m", "generate.bar", "--desired", work / "state.json", work / "slices.json"],
                               cwd=REPO, capture_output=True, text=True, check=True)
        (work / "desired.json").write_text(built.stdout)
        result = subprocess.run([sys.executable, "-m", "generate.reconcile", "--state", work / "state.json", "--desired", work / "desired.json"],
                                cwd=REPO, capture_output=True, text=True, check=True)
        self.assertIn("new Panel", result.stdout)


class Readiness(unittest.TestCase):
    def ready(self, state):
        work = Path(tempfile.mkdtemp())
        (work / "state.json").write_text(json.dumps(state))
        return subprocess.run([sys.executable, "-m", "generate.reconcile", "--ready", work / "state.json"], cwd=REPO).returncode

    def test_every_screen_with_a_desktop_is_ready(self):
        self.assertEqual(self.ready(steady_state()[0]), 0)

    def test_a_screen_without_a_desktop_is_not_ready(self):
        state, _ = steady_state()
        state["desktops"] = state["desktops"][:1]
        self.assertEqual(self.ready(state), 1)

    def test_no_screens_is_not_ready(self):
        state, _ = steady_state()
        state["screens"] = []
        self.assertEqual(self.ready(state), 1)


class DumpScript(unittest.TestCase):
    def test_dump_prints_once_and_every_planned_field(self):
        self.assertEqual(reconcile.DUMP_SCRIPT.count("print("), 1)
        for field in ("screens", "desktops", "panels", "known", "wallpaperPlugin", "image", "floatingApplets", "lengthMode",
                      "general", "geometry", "index", "lastScreen"):
            self.assertIn(field, reconcile.DUMP_SCRIPT)

    def test_dump_does_not_read_view_properties_of_a_panel_whose_screen_is_gone(self):
        self.assertIn("var seen = Math.max(panel.screen, 0) < screenCount;", reconcile.DUMP_SCRIPT)
        self.assertEqual(reconcile.DUMP_SCRIPT.count("seen ?"), 6)

    def test_dump_flag_prints_the_script(self):
        result = subprocess.run([sys.executable, "-m", "generate.reconcile", "--dump"], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(result.stdout, reconcile.DUMP_SCRIPT)


if __name__ == "__main__":
    unittest.main()
