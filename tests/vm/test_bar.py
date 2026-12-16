import json
import unittest

from generate import bar as layout
from generate.chart import load_surface
from generate.reconcile import DUMP_SCRIPT
from tests.vm import pointer, vm
from tests.vm.bench import first_install

BAR = load_surface("bar")
TRAY = load_surface("tray")
AUTOHIDE = "autohide"
KWINRC = "kreadconfig6 --file kwinrc --group {} --key {}"


class Bench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()

    def test_two_outputs_side_by_side_first_is_primary(self):
        found = {output["name"]: output for output in vm.outputs()}
        self.assertEqual(found["Virtual-1"], {"name": "Virtual-1", "x": 0, "y": 0, "width": 1920, "height": 1080, "primary": True})
        self.assertEqual(found["Virtual-2"], {"name": "Virtual-2", "x": 1920, "y": 0, "width": 1920, "height": 1080, "primary": False})

    def test_pointer_lands_where_asked(self):
        pointer.move(960, 540)
        self.assertEqual(pointer.position(), (960, 540))


def kinds(panel):
    return [widget["type"] for widget in sorted(panel["widgets"], key=lambda widget: widget["index"]) if widget["type"] != layout.SPACER]


class Bar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        state = json.loads(vm.plasma_eval(DUMP_SCRIPT))
        cls.screens = {screen["index"]: (screen["x"], screen["y"]) for screen in state["screens"]}
        cls.panels = state["panels"]
        cls.outputs = vm.outputs()

    def test_one_top_autohide_bar_of_the_chart_height_on_every_output(self):
        self.assertEqual(len(self.panels), len(self.outputs))
        self.assertEqual({self.screens.get(panel["screen"]) for panel in self.panels}, {(output["x"], output["y"]) for output in self.outputs})
        for panel in self.panels:
            self.assertEqual((panel["location"], panel["hiding"]), ("top", AUTOHIDE), panel["id"])
            self.assertEqual(panel["height"], BAR["bar.height"], panel["id"])
            self.assertEqual(panel["height"], TRAY["tray.bar.height"], panel["id"])

    def test_primary_bar_has_the_full_set_and_the_others_pager_and_clock(self):
        callout = [name.strip() for name in BAR["bar.tray.callout"].split(",")]
        self.assertEqual(len(callout), BAR["bar.tray.count"])
        self.assertEqual(len(callout), TRAY["tray.bar.tray_icon_count"])
        primary = next(output for output in self.outputs if output["primary"])
        for panel in self.panels:
            found = kinds(panel)
            if self.screens.get(panel["screen"]) == (primary["x"], primary["y"]):
                self.assertIn(found[0], layout.LAUNCHERS)
                self.assertEqual(found[1:], [layout.PAGER, layout.CLOCK, layout.VITALS, layout.TRAY, *(layout.WRAPPERS[name] for name in callout)])
            else:
                self.assertEqual(found, [layout.PAGER, layout.CLOCK], panel["id"])

    def test_one_pager_dot_per_virtual_desktop(self):
        wanted = BAR["bar.pager.desktops"]
        self.assertEqual(int(vm.kwin_eval("workspace.desktops.length")), wanted)
        self.assertEqual(vm.in_session(KWINRC.format("Desktops", "Number")), str(wanted))

    def test_bar_glass_blur_is_the_charts_strength_and_noise(self):
        self.assertEqual(vm.in_session(KWINRC.format("Effect-better-blur-dx", "BlurStrength")), str(BAR["bar.blur.strength"]))
        self.assertEqual(vm.in_session(KWINRC.format("Effect-better-blur-dx", "NoiseStrength")), str(BAR["bar.blur.noise"]))


if __name__ == "__main__":
    unittest.main()
