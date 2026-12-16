import json
import re
import subprocess
import sys
import unittest

from generate import look
from generate.chart import load_surface
from tests.unit.helpers import REPO


def table():
    return {(s.file, s.group, s.key): s.value for s in look.settings()}


def colors_ini():
    groups, current = {}, None
    for line in look.colors().splitlines():
        if line.startswith("["):
            current = groups.setdefault(line, {})
        elif "=" in line:
            key, value = line.split("=", 1)
            current[key] = value
    return groups


class Settings(unittest.TestCase):
    def setUp(self):
        self.t = table()

    def test_window_shadow_matches_the_chart(self):
        shadow = {key: value for (file, group, key), value in self.t.items() if file == "klassy/klassyrc" and group == "ShadowStyle"}
        self.assertEqual(shadow["ShadowCss"], "true")
        self.assertEqual((shadow["ShadowCssOffsetYActive"], shadow["ShadowCssBlurActive"], shadow["ShadowCssSpreadActive"]), ("28", "70", "-14"))
        self.assertEqual((shadow["ShadowCssOffsetYInactive"], shadow["ShadowCssBlurInactive"], shadow["ShadowCssSpreadInactive"]), ("14", "36", "-14"))
        self.assertEqual((shadow["ShadowStrengthActive"], shadow["ShadowStrengthInactive"]), ("217", "179"))

    def test_popup_shadow_matches_the_chart(self):
        darkly = {key: value for (file, group, key), value in self.t.items() if file == "darklyrc"}
        self.assertEqual((darkly["ShadowCssOffsetY"], darkly["ShadowCssBlur"], darkly["ShadowCssSpread"], darkly["ShadowStrength"]),
                         ("18", "44", "-8", "179"))

    def test_title_bar_is_the_chart_height(self):
        top = int(self.t[("klassy/klassyrc", "TitleBarSpacing", "TitleBarTopMargin")])
        bottom = int(self.t[("klassy/klassyrc", "TitleBarSpacing", "TitleBarBottomMargin")])
        self.assertEqual(look.KLASSY_SMALL_BUTTON + top + bottom, load_surface("windows")["windows.titlebar.height"])
        self.assertEqual(self.t[("klassy/klassyrc", "TitleBarSpacing", "TitleBarHeightFromButtons")], "true")

    def test_buttons_follow_the_chart(self):
        self.assertEqual(self.t[("kwinrc", "org.kde.kdecoration2", "ButtonsOnRight")], "IAX")
        self.assertEqual(self.t[("kwinrc", "org.kde.kdecoration2", "ButtonsOnLeft")], "")
        close = json.loads(self.t[("klassy/klassyrc", "ButtonColors", "ButtonOverrideColorsActiveClose")])
        self.assertEqual(close["BackgroundHover"], [163, 18, 31])
        self.assertEqual(close["OutlineNormal"], [143, 133, 137])
        self.assertEqual(close["IconNormal"][0], 0)
        inactive = json.loads(self.t[("klassy/klassyrc", "ButtonColors", "ButtonOverrideColorsInactiveMinimize")])
        self.assertEqual(inactive["OutlineNormal"], [46, 41, 47])
        self.assertEqual(self.t[("klassy/klassyrc", "Windeco", "ButtonOutlineWidth")], "1.5")

    def test_the_wallpaper_cannot_drive_the_accent(self):
        self.assertEqual(self.t[("kdeglobals", "General", "accentColorFromWallpaper")], "false")

    def test_darkly_controls_follow_the_chart_widgets(self):
        style = lambda *keys: tuple(self.t[("darklyrc", "Style", key)] for key in keys)
        self.assertEqual(style("ButtonBackgroundColor", "ButtonBorderColor", "ButtonHoverColor"), ("26,23,27", "46,41,47", "37,33,38"))
        self.assertEqual(style("ButtonDefaultColor", "ButtonDefaultHoverColor", "ButtonDefaultPressedColor", "ButtonDefaultTextColor"),
                         ("163,18,31", "184,26,39", "126,13,23", "242,235,233"))
        self.assertEqual(style("FocusRingColor", "FocusRingGapColor", "FocusRingGap", "FocusRingWidth"), ("212,42,53", "11,10,12", "2", "2"))
        self.assertEqual(style("InputBackgroundColor", "InputBorderColor", "InputFocusBorderColor", "InputFocusRingColor", "InputFocusRingWidth"),
                         ("26,23,27", "46,41,47", "212,42,53", "212,42,53,56", "3"))
        self.assertEqual(style("CheckBoxBorderColor", "CheckBoxBorderWidth", "CheckBoxCheckedColor", "CheckMarkColor", "CheckMarkWidth"),
                         ("143,133,137", "1.5", "163,18,31", "242,235,233", "1.1"))
        self.assertEqual(style("RadioCheckedColor", "RadioDotInset"), ("212,42,53", "3"))
        self.assertEqual(style("ProgressTrackColor", "ProgressFillColor", "ProgressThickness"), ("37,33,38", "212,42,53", "6"))
        self.assertEqual(style("SliderTrackColor", "SliderFillColor", "SliderThumbColor", "SliderTrackThickness", "SliderThumbSize"),
                         ("37,33,38", "217,207,207", "242,235,233", "4", "14"))
        self.assertEqual(style("ScrollBarWidth", "ScrollBarThumbInset", "ScrollBarThumbColor", "ScrollBarThumbHoverColor", "ScrollBarThumbRadius"),
                         ("6", "1", "242,235,233,46", "242,235,233,97", "3"))
        self.assertEqual(style("ScrollBarMarginEnd", "ScrollBarMarginEdges"), ("3", "6"))
        self.assertEqual(self.t[("darklyrc", "Common", "FancyMargins")], "false")
        self.assertEqual(style("ToolTipRadius", "ToolTipBackgroundColor", "ToolTipBorderColor", "ToolTipPaddingX", "ToolTipPaddingY"),
                         ("6", "26,23,27,245", "242,235,233,20", "10", "6"))
        self.assertEqual(style("ToolTipShadowCss", "ToolTipShadowCssOffsetY", "ToolTipShadowCssBlur", "ToolTipShadowCssSpread", "ToolTipShadowCssStrength"),
                         ("true", "8", "20", "0", "153"))

    def test_menu_colours_are_rgba_from_the_spec(self):
        self.assertEqual(self.t[("darklyrc", "Style", "MenuHoverColor")], "163,18,31,82")
        self.assertEqual(self.t[("darklyrc", "Style", "MenuBackgroundColor")], "18,16,20")
        self.assertEqual(self.t[("darklyrc", "Style", "MenuOpacity")], "90")
        self.assertEqual(self.t[("darklyrc", "Style", "MenuSeparatorMargin")], "5")
        self.assertEqual(self.t[("darklyrc", "Common", "ControlRadius")], "6")

    def test_fonts_follow_the_kde_font_table(self):
        self.assertEqual(self.t[("kdeglobals", "General", "font")], "Geist,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0")
        self.assertEqual(self.t[("kdeglobals", "General", "fixed")], "Monaspace Neon,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0")
        self.assertEqual(self.t[("kdeglobals", "General", "smallestReadableFont")], "Geist,9,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0")
        self.assertEqual(self.t[("kdeglobals", "WM", "activeFont")], "Geist,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,Medium,0,0")
        self.assertEqual(self.t[("kdeglobals", "General", "XftSubPixel")], "none")

    def test_blur_strength_is_in_range(self):
        self.assertIn(int(self.t[("kwinrc", "Effect-better-blur-dx", "BlurStrength")]), range(1, 16))
        self.assertEqual(self.t[("kwinrc", "Plugins", "blurEnabled")], "false")

    def test_inactive_title_colour_survives_scheme_applies(self):
        self.assertEqual(self.t[("kdeglobals", "Colors:Header/Inactive", "ForegroundNormal")], "92,84,89")
        self.assertNotIn(("kdeglobals", "General", "ColorScheme"), self.t)

    def test_cursor_from_the_chart(self):
        self.assertEqual(self.t[("kcminputrc", "Mouse", "cursorTheme")], "Bibata-Modern-Classic")
        self.assertEqual(self.t[("kcminputrc", "Mouse", "cursorSize")], "24")

    def test_cli_prints_the_table(self):
        r = subprocess.run([sys.executable, "-m", "generate.look", "--settings"], cwd=REPO, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = [line.split("\t") for line in r.stdout.splitlines()]
        self.assertTrue(all(len(row) == 4 for row in rows))
        self.assertIn(["kdeglobals", "KDE", "widgetStyle", "Darkly"], rows)


class Colors(unittest.TestCase):
    def setUp(self):
        self.groups = colors_ini()

    def test_every_group_and_no_accent(self):
        for group in ("[General]", "[Colors:Window]", "[Colors:View]", "[Colors:Button]", "[Colors:Selection]",
                      "[Colors:Tooltip]", "[Colors:Complementary]", "[Colors:Header]", "[Colors:Header][Inactive]", "[WM]"):
            self.assertIn(group, self.groups)
        self.assertNotIn("AccentColor", look.colors())

    def test_selection_is_clot_with_ivory_text(self):
        self.assertEqual(self.groups["[Colors:Selection]"]["BackgroundNormal"], "61,12,18")
        self.assertEqual(self.groups["[Colors:Selection]"]["ForegroundNormal"], "242,235,233")

    def test_chart_fragment_is_honoured(self):
        window = self.groups["[Colors:Window]"]
        self.assertEqual((window["BackgroundNormal"], window["DecorationFocus"], window["DecorationHover"], window["ForegroundNormal"]),
                         ("18,16,20", "212,42,53", "110,15,23", "217,207,207"))

    def test_inactive_title_is_mute(self):
        self.assertEqual(self.groups["[Colors:Header][Inactive]"]["ForegroundNormal"], "92,84,89")

    def test_every_colour_is_a_palette_token(self):
        palette = {",".join(str(int(h[i:i + 2], 16)) for i in (1, 3, 5)) for h in json.loads((REPO / "spec/tokens.json").read_text())["palette"].values()}
        for group, keys in self.groups.items():
            for key, value in keys.items():
                if re.fullmatch(r"\d+,\d+,\d+", value):
                    self.assertIn(value, palette, f"{group} {key}")


class FontsConf(unittest.TestCase):
    def test_greyscale_slight_hinting(self):
        conf = look.fonts_conf()
        self.assertIn("<const>none</const>", conf)
        self.assertIn("<const>hintslight</const>", conf)
        self.assertIn('<edit mode="assign" name="antialias"><bool>true</bool></edit>', conf)


if __name__ == "__main__":
    unittest.main()
