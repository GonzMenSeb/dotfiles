import re
import unittest
import urllib.parse

from generate import ghostty
from generate.chart import load_surface

GC, GS = "ghostty.chrome.", "gh-splits."
SPEC = load_surface("ghostty") | load_surface("gh-splits")


def rules(text):
    return {selector: dict(re.findall(r"^  ([\w-]+): (.*);$", body, re.M))
            for selector, body in re.findall(r"^(\S[^\n]*) \{\n(.*?)^\}$", text, re.M | re.S)}


def squash(text):
    return re.sub(r"\s+", "", text)


def px(key):
    return f"{SPEC[key]}px"


class Frame(unittest.TestCase):
    def setUp(self):
        self.rules = rules(ghostty.css())

    def test_window_frame_is_the_charts_css(self):
        self.assertEqual(squash(self.rules["window.csd"]["box-shadow"]), squash(SPEC[GC + "win.shadow"]))
        self.assertEqual(self.rules["window.csd"]["outline"], "none")
        self.assertEqual(squash(self.rules["window.csd:backdrop"]["box-shadow"]), squash(SPEC[GC + "win.unfocused.shadow"]))
        self.assertEqual(self.rules["window.csd"]["--window-radius"], px(GC + "win.radius"))

    def test_header_is_34_px_crypt_with_the_chart_padding(self):
        header = self.rules["toolbarview > .top-bar headerbar"]
        self.assertEqual(header["min-height"], px(GC + "header.height"))
        self.assertEqual(header["padding"], SPEC[GC + "header.padding"])
        self.assertEqual(header["background"], SPEC[GC + "header.background.crypt"])
        self.assertEqual(self.rules["headerbar > windowhandle > box"]["min-height"], px(GC + "header.height"))
        title = self.rules["headerbar .title"]
        self.assertEqual(title["font"], f"{SPEC[GC + 'title.font-weight']} {px(GC + 'title.font-size')} {SPEC[GC + 'font.ui']}")
        self.assertEqual(self.rules["window:backdrop headerbar .title"]["color"], SPEC[GC + "title.unfocused.color.mute"])

    def test_rings(self):
        ring = self.rules["windowcontrols > button"]
        inner = f"{SPEC[GC + 'buttons.ring.size'] - 2 * SPEC[GC + 'buttons.ring.border']:g}px"
        self.assertEqual((ring["min-width"], ring["min-height"]), (inner,) * 2)
        self.assertEqual(ring["margin"], f"{(SPEC[GC + 'header.height'] - SPEC[GC + 'buttons.ring.size']) / 2:g}px 0")
        self.assertEqual(ring["border"], f"{px(GC + 'buttons.ring.border')} solid {SPEC[GC + 'buttons.ring.color.fog']}")
        self.assertEqual(self.rules["windowcontrols"]["border-spacing"], px(GC + "buttons.gap"))
        self.assertEqual(self.rules["window:backdrop windowcontrols > button"]["border-color"], SPEC[GC + "buttons.unfocused.ring.seam"])
        fills = {"minimize": "hover.background.smoke", "maximize": "hover.background.smoke", "close": "close-hover.background.blood"}
        for name, key in fills.items():
            hover = self.rules[f"windowcontrols > button.{name}:hover"]
            pressed = self.rules[f"windowcontrols > button.{name}:active"]
            self.assertEqual((hover["background-color"], hover["border-color"]), (SPEC[GC + "buttons." + key],) * 2)
            self.assertEqual((pressed["background-color"], pressed["border-color"]), (SPEC[GC + "buttons.pressed.background.ox"],) * 2)
            self.assertEqual(hover["background-image"], f'url("{ghostty.glyphs()[f"ring-{name}-ivory"]}")')
            self.assertEqual(hover["background-size"], px(GC + "buttons.glyph.size"))

    def test_tab_states(self):
        tab = self.rules["tabbar tab"]
        self.assertEqual(tab["min-width"], px(GC + "tab.min-width"))
        self.assertEqual(tab["padding"], SPEC[GC + "tab.padding"])
        self.assertEqual(tab["color"], SPEC[GC + "tab.color.fog"])
        hover = self.rules["tabbar tab:hover"]
        self.assertEqual((hover["background-color"], hover["color"]), (SPEC[GC + "tab.hover.background.ash"], SPEC[GC + "tab.hover.color.bone"]))
        selected = self.rules["tabbar tab:selected"]
        self.assertEqual((selected["background-color"], selected["color"], selected["font-weight"]),
                         (SPEC[GC + "tab.active.background.void"], SPEC[GC + "tab.active.color.ivory"], str(SPEC[GC + "tab.active.font-weight"])))
        left, right, art = SPEC[GC + "tab.active.line.left"], SPEC[GC + "tab.active.line.right"], SPEC[GC + "tab.active.line.color.art"]
        self.assertEqual(selected["background-image"],
                         f"linear-gradient(to right, transparent {left}px, {art} {left}px, {art} calc(100% - {right}px), "
                         f"transparent calc(100% - {right}px))")
        self.assertEqual(selected["background-size"], f"100% {px(GC + 'tab.active.line.height')}")
        backdrop = self.rules["window:backdrop tabbar tab:selected"]
        self.assertIn(SPEC[GC + "tab.unfocused.active-line.mute"], backdrop["background-image"])
        self.assertNotIn(art, backdrop["background-image"])

    def test_separators_take_the_charts_sizes(self):
        self.assertEqual(self.rules["tabbox > separator"]["min-height"], "14px")
        self.assertEqual(self.rules["headerbar splitbutton > separator"]["min-height"], "12px")
        self.assertEqual(self.rules["headerbar splitbutton > button"]["background-position"], "6px 50%")

    def test_the_new_tab_button_adds_up_to_the_charts_44_by_22(self):
        plus, arrow = self.rules["headerbar splitbutton > button"], self.rules["headerbar splitbutton > menubutton > button"]
        width, divider = SPEC[GC + "newtab-button.width"], SPEC[GC + "newtab-button.divider.x"]
        self.assertEqual(self.rules["headerbar splitbutton"]["margin-left"], "-5px")
        self.assertEqual(plus["min-width"], f"{divider}px")
        self.assertEqual(arrow["min-width"], f"{width - divider - 1}px")
        for part in (plus, arrow):
            self.assertEqual((part["min-height"], part["padding"], part["margin"]), (px(GC + "newtab-button.height"), "0", "0"))

    def test_right_buttons_split_the_charts_52_px(self):
        for selector in ("headerbar box.end > box > button", "headerbar box.end > box > menubutton > button"):
            self.assertEqual(self.rules[selector]["min-width"], f"{SPEC[GC + 'right-buttons.width'] // 2}px")
            self.assertEqual(self.rules[selector]["min-height"], px(GC + "right-buttons.height"))

    def test_hover_fill_stays_off_the_rings(self):
        filled = [selector for selector, body in self.rules.items() if body.get("background-color") == SPEC[GS + "button-hover.background"]]
        self.assertTrue(filled)
        self.assertFalse([selector for selector in filled if "windowcontrols" in selector])


class MenuAndOverview(unittest.TestCase):
    def test_menu_and_overview_values(self):
        table = rules(ghostty.css())
        expected = {
            "popover.menu > contents": {
                "background": SPEC[GS + "menu.background.gmenu"], "border-radius": px(GS + "menu.radius"),
                "padding": px(GS + "menu.padding"), "border": SPEC[GS + "menu.border"], "box-shadow": SPEC[GS + "menu.shadow"],
                "backdrop-filter": f"blur({px(GS + 'menu.blur')}) saturate({SPEC[GS + 'menu.saturate']}%)",
                "min-width": f"{SPEC[GS + 'menu.width'] - 2 * SPEC[GS + 'menu.padding']}px"},
            "popover.menu modelbutton": {
                "min-height": px(GS + "menu.item.height"), "padding": SPEC[GS + "menu.item.padding"],
                "border-radius": px(GS + "menu.item.radius"), "font-size": px(GS + "menu.item.font-size"),
                "font-family": SPEC[GS + "menu.item.font-family"], "color": SPEC[GS + "menu.item.color.bone"]},
            "popover.menu modelbutton:hover": {
                "background": SPEC[GS + "menu.item.hover.background"], "color": SPEC[GS + "menu.item.hover.color.ivory"]},
            "popover.menu modelbutton accelerator": {
                "color": SPEC[GS + "menu.shortcut.color.mute"], "font-size": px(GS + "menu.shortcut.font.size")},
            "popover.menu modelbutton:hover accelerator": {"color": SPEC[GS + "menu.item.hover.shortcut.color.fog"]},
            "taboverview > .overview": {"background": SPEC[GS + "overview.background"]},
            "taboverview searchbar entry": {
                "background": SPEC[GS + "overview.search.background.ash"],
                "border": f"1px solid {SPEC[GS + 'overview.search.border.seam']}",
                "border-radius": px(GS + "overview.search.radius"), "min-height": px(GS + "overview.search.height"),
                "color": SPEC[GS + "overview.search.color.mute"], "font-size": px(GS + "overview.search.font-size")},
            "taboverview tabthumbnail .card": {
                "border-radius": px(GS + "overview.card.thumb.radius"), "background": SPEC[GS + "overview.card.thumb.background"],
                "box-shadow": SPEC[GS + "overview.card.thumb.shadow"]},
            "taboverview tabthumbnail .tab-title": {
                "font-size": px(GS + "overview.card.title.font-size"), "color": SPEC[GS + "overview.card.title.color.fog"]},
            "taboverview tabgridchild:focus .tab-title": {
                "color": SPEC[GS + "overview.card.selected.title.color.ivory"],
                "font-weight": str(SPEC[GS + "overview.card.selected.title.font-weight"])},
            "taboverview .new-tab-button": {
                "min-height": px(GS + "overview.new-tab.height"), "padding": SPEC[GS + "overview.new-tab.padding"],
                "border-radius": px(GS + "overview.new-tab.radius"), "background": SPEC[GS + "overview.new-tab.background.blood"],
                "color": SPEC[GS + "overview.new-tab.color.ivory"],
                "font": f"{SPEC[GS + 'overview.new-tab.font.weight']} {px(GS + 'overview.new-tab.font.size')} {SPEC[GC + 'font.ui']}",
                "box-shadow": SPEC[GS + "overview.new-tab.shadow"], "margin-bottom": px(GS + "overview.new-tab.bottom")},
        }
        for selector, properties in expected.items():
            for name, value in properties.items():
                self.assertEqual(table[selector][name], value, f"{selector} {name}")

    def test_selected_card_ring_lists_its_layers_bottom_up_as_gtk_paints_them(self):
        shadow = rules(ghostty.css())["taboverview tabgridchild:focus .card"]["box-shadow"]
        gap, art = SPEC[GS + "overview.card.selected.ring.gap-color"], SPEC[GS + "overview.card.selected.ring.color.art"]
        self.assertTrue(shadow.startswith("0 10px 28px -10px rgba(0,0,0,.8), "))
        self.assertTrue(shadow.endswith(f"0 0 0 4px {art}, 0 0 0 2px {gap}"))
        self.assertEqual(ghostty.last_layer("0 0 0 1px #1d191e,0 10px 28px -10px rgba(0,0,0,.8)"), "0 10px 28px -10px rgba(0,0,0,.8)")


class Glyphs(unittest.TestCase):
    def setUp(self):
        self.css = ghostty.css()
        self.rules = rules(self.css)

    def decoded(self, name):
        return urllib.parse.unquote(ghostty.glyphs()[name])

    def test_no_icon_source_property(self):
        self.assertNotIn("-gtk-icon-source", self.css)
        hidden = [selector[: -len("image")].rstrip(" >") for selector, body in self.rules.items()
                  if selector.endswith("image") and body.get("opacity") == "0"]
        for selector, body in self.rules.items():
            if "url(" in body.get("background-image", ""):
                self.assertTrue(any(selector.startswith(prefix) for prefix in hidden), selector)

    def test_glyphs_are_the_charts_svgs(self):
        self.assertIn("M12 5v14M5 12h14", self.decoded("new-tab"))
        self.assertIn(f"stroke='{SPEC[GC + 'newtab-button.plus.stroke']}'", self.decoded("new-tab"))
        self.assertIn(SPEC[GC + "newtab-button.arrow.glyph"], self.decoded("split-arrow"))
        self.assertIn(SPEC[GC + "newtab-button.arrow.stroke"], self.decoded("split-arrow"))
        self.assertIn(f"stroke-width='{SPEC[GC + 'tab.close.glyph.stroke-width']}'", self.decoded("tab-close"))
        self.assertIn(SPEC[GC + "buttons.glyph.close"], self.decoded("tab-close"))
        self.assertIn("rect", self.decoded("overview"))
        self.assertIn("M4 7h16M4 12h16M4 17h16", self.decoded("menu"))

    def test_ring_glyphs_follow_the_spec(self):
        ivory = SPEC[GC + "buttons.hover.glyph.ivory"]
        for name in ghostty.RING_BUTTONS:
            svg = self.decoded(f"ring-{name}-ivory")
            self.assertIn(f"stroke='{ivory}'", svg)
            self.assertIn(f"width='{SPEC[GC + 'buttons.glyph.size']}'", svg)
            self.assertIn(f"stroke-width='{SPEC[GC + 'buttons.glyph.stroke']}'", svg)
        self.assertIn(SPEC[GC + "buttons.glyph.close"], self.decoded("ring-close-ivory"))
        self.assertIn("<rect", self.decoded("ring-maximize-ivory"))
        self.assertIn(SPEC[GC + "buttons.glyph.minimize"], self.decoded("ring-minimize-ivory"))

    def test_glyph_sizes_come_from_the_spec(self):
        self.assertEqual(self.rules["headerbar splitbutton > button"]["background-size"], px(GC + "newtab-button.plus.size"))
        self.assertEqual(self.rules["headerbar splitbutton > menubutton > button"]["background-size"], px(GC + "newtab-button.arrow.size"))
        self.assertEqual(self.rules["tab button.tab-close-button"]["background-size"], px(GC + "tab.close.glyph.size"))
        self.assertEqual(self.rules["headerbar box.end > box > button"]["background-size"], px(GC + "right-buttons.overview.size"))
        self.assertEqual(self.rules["headerbar box.end > box > menubutton > button"]["background-size"], px(GC + "right-buttons.menu.size"))

    def test_no_placeholder_survives(self):
        self.assertNotRegex(self.css, r"\{[\w.:-]+\}")

    def test_css_is_deterministic(self):
        self.assertEqual(ghostty.css(), ghostty.css())


if __name__ == "__main__":
    unittest.main()
