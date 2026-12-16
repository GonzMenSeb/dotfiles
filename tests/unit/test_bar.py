import inspect
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from generate import bar, icontheme
from generate.chart import load_surface
from tests.unit.helpers import REPO
from tests.unit.test_icontheme import ICONS, theme

SPEC = load_surface("bar")
LAUNCHER = "org.ichor.launcher"
PRIMARY_PLUGINS = [bar.SPACER, LAUNCHER, bar.PAGER, bar.SPACER, bar.CLOCK, bar.SPACER, bar.VITALS, bar.TRAY,
                   "org.ichor.network", "org.ichor.volume", "org.ichor.power", "org.ichor.notifications", bar.SPACER]


def pager_width():
    dots = SPEC["bar.pager.desktops"]
    return SPEC["bar.pager.active.width"] + (dots - 1) * (SPEC["bar.pager.dot.size"] + SPEC["bar.pager.gap"])


def content_width(slot, launcher_width):
    if slot.plugin == bar.SPACER:
        return slot.config["length"]
    return {bar.TRAY: bar.EMPTY_TRAY_WIDTH, bar.PAGER: pager_width(),
            bar.VITALS: SPEC["bar.vitals.icon.size"] + SPEC["bar.right.gap"] + SPEC["bar.separator.width"],
            **{plugin: SPEC["bar.tray.icon.size"] for plugin in bar.WRAPPERS.values()}}.get(slot.plugin, launcher_width)


def glyph_boxes(slot, start, end):
    glyph = {plugin: SPEC[f"bar.tray.icon.{word}"] for word, plugin in bar.WRAPPERS.items()}
    first = start + slot.gap
    if slot.plugin == bar.PAGER:
        return {"pager": (first, end)}
    if slot.plugin == bar.VITALS:
        return {SPEC["bar.vitals.icon.name"]: (first, first + SPEC["bar.vitals.icon.size"]),
                "separator": (end - SPEC["bar.separator.width"], end)}
    return {glyph[slot.plugin]: (first, end)} if slot.plugin in glyph else {}


def lay_out(layout, width, launcher_width):
    """Plasma's panel: PANEL_INSET at both ends, PANEL_SPACING between applets, expanding spacers in the middle."""
    expanding = [index for index, slot in enumerate(layout) if slot.config.get("expanding")]
    boxes, x = {}, bar.PANEL_INSET
    for slot in layout[:expanding[0]]:
        end = x + slot.gap + content_width(slot, launcher_width)
        boxes |= glyph_boxes(slot, x, end)
        x = end + bar.PANEL_SPACING
    x = width - bar.PANEL_INSET
    for slot in reversed(layout[expanding[-1] + 1:]):
        start = x - slot.gap - content_width(slot, launcher_width)
        boxes |= glyph_boxes(slot, start, x)
        x = start - bar.PANEL_SPACING
    return boxes


def without_clock(boxes):
    return {key: box for key, box in boxes.items() if key != "clock"}


class Layout(unittest.TestCase):
    def test_primary_slots_follow_the_chart_order(self):
        layout = bar.slots(True, LAUNCHER)
        self.assertEqual([slot.plugin for slot in layout], PRIMARY_PLUGINS)
        self.assertEqual([slot.gap for slot in layout], [0, 0, 8, 0, 0, 0, 0, 0, 2, 10, 10, 10, 0])
        self.assertEqual([slot.config for slot in layout if slot.plugin == bar.SPACER],
                         [{"expanding": False, "length": 2}, {"expanding": True}, {"expanding": True}, {"expanding": False, "length": 2}])

    def test_secondary_shows_pager_and_clock_only(self):
        layout = bar.slots(False, LAUNCHER)
        self.assertEqual([slot.plugin for slot in layout], [bar.SPACER, bar.PAGER, bar.SPACER, bar.CLOCK, bar.SPACER, bar.SPACER])
        self.assertEqual([slot.gap for slot in layout], [0] * 6)

    def test_visible_gaps_are_the_chart_gaps(self):
        primary = bar.chart_boxes(1920, True, 17)
        self.assertEqual(primary["bell"], (1894, 1910))
        self.assertEqual((primary["separator"], primary["pulse"]), ((1789, 1790), (1759, 1775)))
        self.assertEqual(lay_out(bar.slots(True, LAUNCHER), 1920, 17), without_clock(primary))
        self.assertEqual(lay_out(bar.slots(False, LAUNCHER), 1920, 17), without_clock(bar.chart_boxes(1920, False, 17)))

    def test_clock_box_is_centred(self):
        self.assertEqual(bar.chart_boxes(2560, True, 17)["clock"], (1280, 1280))

    def test_tray_hosts_no_plasmoids(self):
        config = bar.tray_config()
        self.assertEqual(config, {"extraItems": [], "shownItems": ["microphone"], "hiddenItems": [], "showAllItems": False})
        listed = [item for key in ("extraItems", "shownItems", "hiddenItems") for item in config[key]]
        self.assertFalse(set(listed) & set(bar.WRAPPERS.values()))

    def test_panel_is_a_30px_top_autohide_translucent_bar(self):
        self.assertEqual(bar.panel_properties(), {"location": "top", "height": 30, "hiding": "autohide", "floating": False,
                                                  "floatingApplets": True, "opacity": "translucent", "lengthMode": "fill"})

    def test_ichor_plasmoids_get_their_leading_gap_in_general(self):
        general = {slot.plugin: slot.general() for slot in bar.slots(True, LAUNCHER)}
        self.assertEqual(general[bar.PAGER], {"leadingGap": 8})
        self.assertEqual(general["org.ichor.volume"], {"leadingGap": 10})
        self.assertEqual(general[LAUNCHER], {})
        self.assertEqual(general[bar.TRAY], {})

    def test_desired_uses_the_first_known_launcher_and_the_slices(self):
        state = {"screens": [{"index": 0}, {"index": 1}], "known": [bar.LAUNCHERS[1], "org.kde.plasma.panelspacer"]}
        screens = bar.desired(state, {"0": "/state/ichor/wallpaper/a.png"})["screens"]
        self.assertEqual([entry["plugin"] for entry in screens[0]["slots"]][1], bar.LAUNCHERS[1])
        self.assertEqual(screens[0]["wallpaper"], "file:///state/ichor/wallpaper/a.png")
        self.assertEqual((screens[1]["wallpaper"], screens[1]["tray"]), (None, {}))
        self.assertEqual(screens[0]["tray"], bar.tray_config())
        json.dumps(screens)


class Settings(unittest.TestCase):
    def test_settings_rows(self):
        self.assertEqual([(s.file, s.group, s.key, s.value) for s in bar.settings()], [
            ("kwinrc", "Desktops", "Number", "4"),
            ("kwinrc", "Desktops", "Rows", "1"),
            ("kdeglobals", "KDE", "AnimationDurationFactor", "0.75"),
            ("kwinrc", "Plugins", "ichor-screensEnabled", "true"),
        ])

    def test_desktops_flag_prints_the_count_and_the_rows(self):
        result = subprocess.run([sys.executable, "-m", "generate.bar", "--desktops"], cwd=REPO, capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "4 1\n")

    def test_animation_factor_is_one_step_faster(self):
        steps = list(bar.ANIMATION_STEPS)
        self.assertEqual(bar.animation_factor(), 0.75)
        self.assertEqual(steps.index(bar.animation_factor()), steps.index(bar.ANIMATION_DEFAULT) + 1)


def constants():
    found = re.findall(r"^var (\w+) = (.*);$", bar.qml_constants(), re.M)
    return {name: json.loads(value) for name, value in found}


def numbers(value):
    if isinstance(value, dict):
        return [number for item in value.values() for number in numbers(item)]
    return [value] if isinstance(value, (int, float)) and not isinstance(value, bool) else []


def spec_numbers():
    found = set()
    for value in SPEC.values():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            found.add(abs(value))
        elif isinstance(value, str):
            found |= {float(n) for n in re.findall(r"\d+(?:\.\d+)?", value)}
    return found


class Constants(unittest.TestCase):
    def test_qml_constants_are_a_pragma_library(self):
        self.assertTrue(bar.qml_constants().startswith(".pragma library\n"))

    def test_qml_constants_come_from_the_spec(self):
        derived = {number * bar.POINTS_PER_PIXEL for number in spec_numbers()} | {SPEC["bar.vitals.card.offset.top"] - SPEC["bar.height"]}
        stray = [n for n in numbers(constants()) if abs(n) not in spec_numbers() | derived]
        self.assertEqual(stray, [])
        self.assertEqual(constants()["clock"]["pointSize"], 9.375)
        self.assertEqual(constants()["vitals"]["cardMargin"], 8)

    def test_qml_colours_are_the_spec_colours_in_qt_notation(self):
        found = constants()
        self.assertEqual(found["pager"]["activeColour"], SPEC["bar.pager.active.colour.art"])
        self.assertEqual(found["badge"]["ringColour"], "#121014")
        self.assertEqual(found["hot"]["colour"], "#12f2ebe9")
        self.assertEqual(found["separator"]["colour"], "#1ff2ebe9")

    def test_thresholds_are_per_element(self):
        vitals = constants()["vitals"]
        self.assertEqual((vitals["warmFrom"], vitals["hotFrom"]), (50, 85))
        self.assertEqual((vitals["threadWarmFrom"], vitals["threadHotFrom"]), (50, 85))
        self.assertEqual((vitals["meterWarmFrom"], vitals["meterHotFrom"]), (58, 85))

    def test_no_derived_value_is_used(self):
        derived = json.loads((REPO / "spec" / "surfaces" / "bar.json").read_text())["derived"]
        source = inspect.getsource(bar)
        self.assertEqual([item["key"] for item in derived if f'"{item["key"]}"' in source], [])
        used = set(re.findall(r'"(bar\.[\w.-]+)"', source)) | {f"bar.tray.icon.{word}" for word in bar.WRAPPERS}
        self.assertEqual(sorted(used - set(SPEC)), [])


class TrayIcons(unittest.TestCase):
    def test_every_tray_icon_is_shipped_by_the_icon_theme(self):
        root = Path(tempfile.mkdtemp())
        theme(root, "Papirus-Dark", "hicolor", {"22x22/apps": 22})
        theme(root, "hicolor", "", {"48x48/apps": 48})
        out = Path(tempfile.mkdtemp()) / "Ichor"
        icontheme.build(out, ICONS, "Papirus-Dark", [root])
        names = [name for icons in bar.TRAY_ICONS.values() for name in icons.values()]
        missing = [name for name in names if not (out / "symbolic" / f"{name.removesuffix('-symbolic')}.svg").exists()]
        self.assertEqual(missing, [])

    def test_wrappers_have_icons_in_the_chart_order(self):
        self.assertEqual(list(bar.TRAY_ICONS), list(bar.WRAPPERS))

    def test_the_vm_states_name_the_wired_and_ac_icons(self):
        self.assertEqual(bar.TRAY_ICONS["network"]["wired"], "network-wired-activated-symbolic")
        self.assertEqual(bar.TRAY_ICONS["power"]["ac"], "battery-ac-adapter-symbolic")


if __name__ == "__main__":
    unittest.main()
