import json
import re
import shlex
import time
import unittest

from generate.chart import load_surface
from generate.look import rgb, rgba
from tests.vm import vm
from tests.vm.bench import USER_FONTCONFIG, exit_code, first_install, run_install
from tests.vm.pictures import close_to, settle, shot

APPS = load_surface("apps")
CONCEPT = load_surface("concept")
PALETTE = load_surface("palette")
TYPE = load_surface("type")
EFFECTS = "busctl --user call org.kde.KWin /Effects org.kde.kwin.Effects isEffectLoaded s "
KDEGLOBALS = "kreadconfig6 --file kdeglobals --group {} --key {}"
CURSOR_THEME = CONCEPT["concept.stack.cursor.theme"].replace(" ", "-")
HEX = re.compile(r"#[0-9a-f]{6}")
STYLE_WEIGHTS = {None: 400, "Medium": 500}
FC_HINT_STYLES = {"slight": 1}
FC_RGBA_NONE = 5
SCHEME_ROLES = (
    ("Colors:Selection", "BackgroundNormal", "clot"), ("Colors:Selection", "ForegroundNormal", "ivory"),
    ("Colors:View", "BackgroundNormal", "void"), ("Colors:Window", "BackgroundNormal", "crypt"),
    ("Colors:Header", "BackgroundNormal", "crypt"), ("Colors:Button", "BackgroundNormal", "ash"),
    ("Colors:Tooltip", "BackgroundNormal", "ash"), ("Colors:Window", "ForegroundNormal", "bone"),
    ("Colors:Window", "ForegroundInactive", "fog"), ("Colors:Window", "DecorationFocus", "art"),
    ("Colors:Window", "ForegroundNegative", "alarm"), ("Colors:Window", "ForegroundPositive", "lichen"),
    ("Colors:Window", "ForegroundNeutral", "copper"), ("Colors:Window", "ForegroundLink", "dusk"),
    ("Colors:Window", "ForegroundVisited", "plum"),
)
FONT_ROWS = (
    ("General", "font", "general"), ("General", "fixed", "fixed"), ("General", "smallestReadableFont", "small"),
    ("General", "toolBarFont", "toolbar_menu"), ("General", "menuFont", "toolbar_menu"), ("WM", "activeFont", "window_title"),
)
DOLPHIN_ROLES = (
    ("Colors:Window", "BackgroundNormal", "apps.sidebar.background.crypt"), ("Colors:Window", "BackgroundNormal", "apps.toolbar.background.crypt"),
    ("Colors:Window", "BackgroundNormal", "apps.statusbar.background.crypt"), ("Colors:View", "BackgroundNormal", "apps.content.background.void"),
    ("Colors:Selection", "BackgroundNormal", "apps.row.selected.background.clot"),
    ("Colors:Selection", "BackgroundNormal", "apps.sidebar.current_place.background.clot"),
    ("Colors:Selection", "ForegroundNormal", "apps.row.selected.color.ivory"), ("Colors:Button", "BackgroundNormal", "apps.button.background.ash"),
    ("Colors:Window", "ForegroundInactive", "apps.row.meta.color.fog"), ("Colors:Window", "ForegroundNormal", "apps.stage.color.bone"),
)
SCROLLBAR_ROWS = (
    ("ScrollBarWidth", "width"), ("ScrollBarThumbInset", "thumb.inset_x"), ("ScrollBarThumbRadius", "thumb.radius"),
    ("ScrollBarMarginEnd", "right"), ("ScrollBarMarginEdges", "top"),
)
DOLPHIN_CLASS = "org.kde.dolphin"
DOLPHIN_FOLDER = "/tmp/ichor-dolphin"
DOLPHIN_AT = (300, 200)
POINTER_PARKED = (1500, 900)


def session(command):
    return vm.ssh(f"export $(systemctl --user show-environment | grep -E '^(DBUS_SESSION_BUS_ADDRESS|WAYLAND_DISPLAY|XDG_RUNTIME_DIR)='); {command}",
                  check=False).stdout.strip()


class Look(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = first_install()

    def test_effects_loaded_and_stock_blur_gone(self):
        self.assertEqual(session(EFFECTS + "better_blur_dx"), "b true")
        self.assertEqual(session(EFFECTS + "kwin4_effect_shapecorners"), "b true")
        self.assertEqual(session(EFFECTS + "blur"), "b false")

    def test_blur_strength_noise_and_corner_radius_follow_the_geometry(self):
        geometry = load_surface("geometry")
        read = "kreadconfig6 --file kwinrc --group {} --key {}"
        self.assertEqual(session(read.format("Effect-better-blur-dx", "BlurStrength")), str(geometry["geometry.glass.better_blur_dx.strength"]))
        self.assertEqual(session(read.format("Effect-better-blur-dx", "NoiseStrength")), str(geometry["geometry.glass.better_blur_dx.noise"]))
        self.assertEqual(session(read.format("Round-Corners", "Size")), str(geometry["geometry.radius.window"]))

    def test_decoration_is_klassy(self):
        info = session("busctl --user call org.kde.KWin /KWin org.kde.KWin supportInformation")
        self.assertIn("org.kde.klassy", info)

    def test_widget_style_colours_and_icons(self):
        read = "kreadconfig6 --file kdeglobals --group {} --key {}"
        self.assertEqual(session(read.format("KDE", "widgetStyle")), "Darkly")
        self.assertEqual(session(read.format("General", "ColorScheme")), "Ichor")
        self.assertEqual(session(read.format("Colors:Selection", "BackgroundNormal")), rgb(PALETTE["palette.token.clot"]))
        self.assertEqual(session(read.format("Icons", "Theme")), "Ichor")
        self.assertEqual(session("kreadconfig6 --file kcminputrc --group Mouse --key cursorTheme"), CURSOR_THEME)

    def test_app_tiles_resolve_and_nothing_else_is_captured(self):
        self.assertIn("/usr/local/share/icons/Ichor/apps/scalable/org.kde.dolphin.svg", session("kiconfinder6 org.kde.dolphin"))
        network = session("kiconfinder6 preferences-system-network")
        self.assertTrue(network, "preferences-system-network did not resolve")
        self.assertNotIn("/apps/scalable/", network)

    def test_kwin_cursor_is_the_charts_theme(self):
        info = session("busctl --user call org.kde.KWin /KWin org.kde.KWin supportInformation")
        self.assertIn(f"themeName: {CURSOR_THEME}", info)
        self.assertIn(f"themeSize: {CONCEPT['concept.stack.cursor.size']}", info)

    def test_an_app_running_before_install_follows_the_look(self):
        probe = json.loads(session("cat /tmp/ichor-probe.json"))
        self.assertEqual(probe, {"icons": "Ichor", "highlight": PALETTE["palette.token.clot"]})

    def test_the_users_fontconfig_survives_and_ichor_rendering_applies(self):
        self.assertEqual(session("cat ~/.config/fontconfig/fonts.conf") + "\n", USER_FONTCONFIG)
        rendering = session("fc-match -v Geist | grep -E '^\\s+(hintstyle|rgba):'")
        self.assertRegex(rendering, rf"hintstyle: {FC_HINT_STYLES[TYPE['type.kde_fonts.rendering.hinting']]}\(i\)")
        self.assertIn("greyscale", TYPE["type.kde_fonts.rendering"])
        self.assertRegex(rendering, rf"rgba: {FC_RGBA_NONE}\(i\)")

    def test_a_users_accent_colour_is_gone(self):
        self.assertEqual(session("kreadconfig6 --file kdeglobals --group General --key AccentColor"), "")

    def test_the_icon_theme_inherits_the_charts_stack(self):
        inherits = session("grep -m1 '^Inherits=' /usr/local/share/icons/Ichor/index.theme")
        self.assertTrue(inherits.startswith(f"Inherits={CONCEPT['concept.stack.icons.inherits']},"), inherits)

    def test_the_colour_scheme_holds_the_palettes_tokens(self):
        for group, key, token in SCHEME_ROLES:
            self.assertEqual(session(KDEGLOBALS.format(group, key)), rgb(PALETTE[f"palette.token.{token}"]), f"{group} {key}")

    def test_kde_fonts_are_the_charts_table(self):
        for group, key, name in FONT_ROWS:
            family, style, size = re.fullmatch(r"(.+?)(?: (Medium))? (\d+) pt", TYPE[f"type.kde_fonts.{name}"]).groups()
            fields = session(KDEGLOBALS.format(group, key)).split(",")
            self.assertEqual((fields[0], fields[1], int(fields[4])), (family, size, STYLE_WEIGHTS[style]), key)

    def test_font_rendering_is_the_charts(self):
        rendering = TYPE["type.kde_fonts.rendering"]
        self.assertEqual(session(KDEGLOBALS.format("General", "XftAntialias")), str(TYPE["type.kde_fonts.rendering.antialiasing"] == "on").lower())
        self.assertEqual(session(KDEGLOBALS.format("General", "XftHintStyle")), "hint" + TYPE["type.kde_fonts.rendering.hinting"])
        self.assertEqual(session(KDEGLOBALS.format("General", "XftSubPixel")), "none" if "greyscale" in rendering else "rgb")

    def test_the_charts_font_families_are_installed(self):
        families = vm.ssh("fc-list : family").stdout
        wanted = [re.match(r'"([^"]+)"', TYPE[f"type.families.{role}"]).group(1) for role in ("ui", "mono", "term")]
        for family in (*wanted, TYPE["type.terminal.nerd_font"]):
            self.assertRegex(families, rf"(?m)^(.*,)?{re.escape(family)}(,.*)?$", family)

    def test_second_install_reapplies_nothing(self):
        again = run_install()
        self.assertEqual(exit_code(again), 0, again)
        self.assertIn("look already applied to this session", again)
        self.assertRegex(again, r"ichor: session changed=0")


def icon_svg(name):
    path = session(f"kiconfinder6 {name}")
    return vm.ssh(f"cat {shlex.quote(path)}").stdout


def dolphin_windows():
    fields = ("x: w.frameGeometry.x, y: w.frameGeometry.y, width: w.frameGeometry.width, height: w.frameGeometry.height, "
              "clientHeight: w.clientGeometry.height")
    query = (f'(() => {{ const found = []; for (const w of workspace.windowList()) {{ if (w.resourceClass === "{DOLPHIN_CLASS}") '
             f'{{ found.push({{{fields}}}); }} }} return found; }})()')
    return json.loads(vm.kwin_eval(query))


class Dolphin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        vm.ssh(f"rpm -q dolphin >/dev/null || sudo dnf install -y -q dolphin; mkdir -p {DOLPHIN_FOLDER}")
        vm.in_session(f"systemd-run --user --collect dolphin --new-window {DOLPHIN_FOLDER}", check=True)
        settle(dolphin_windows, "the Dolphin window")
        cls.size = (APPS["apps.window.width"], APPS["apps.window.height"])
        place = (f'for (const w of workspace.windowList()) {{ if (w.resourceClass === "{DOLPHIN_CLASS}") {{ '
                 f'w.frameGeometry = {{x: {DOLPHIN_AT[0]}, y: {DOLPHIN_AT[1]}, width: {cls.size[0]}, height: {cls.size[1]}}}; '
                 f'workspace.activeWindow = w; }} }}')
        vm.kwin_script(place, "ichor-dolphin-place")
        wanted = {"x": DOLPHIN_AT[0], "y": DOLPHIN_AT[1], "width": cls.size[0], "height": cls.size[1]}
        settle(lambda: any(all(w[key] == value for key, value in wanted.items()) for w in dolphin_windows()), f"Dolphin at {wanted}")
        vm.pointer(*POINTER_PARKED)
        time.sleep(1.5)
        cls.frame = dolphin_windows()[0]
        cls.picture = shot("dolphin")

    @classmethod
    def tearDownClass(cls):
        vm.in_session(f"pkill -x dolphin; rmdir {DOLPHIN_FOLDER}")

    def test_title_bar_is_the_charts_height(self):
        self.assertEqual(self.frame["height"] - self.frame["clientHeight"], APPS["apps.titlebar.height"])

    def test_title_bar_is_crypt(self):
        colour = self.picture.pixel(DOLPHIN_AT[0] + 40, DOLPHIN_AT[1] + 6)
        self.assertTrue(close_to(colour, APPS["apps.titlebar.background.crypt"], 2), colour)

    def test_an_empty_file_view_is_void(self):
        colour = self.picture.pixel(DOLPHIN_AT[0] + self.size[0] * 7 // 10, DOLPHIN_AT[1] + self.size[1] - 90)
        self.assertTrue(close_to(colour, APPS["apps.content.background.void"], 2), colour)

    def test_surfaces_selection_and_text_come_from_the_charts_roles(self):
        for group, key, spec_key in DOLPHIN_ROLES:
            self.assertEqual(session(KDEGLOBALS.format(group, key)), rgb(APPS[spec_key]), spec_key)

    def test_scrollbar_has_the_charts_size_and_thumb(self):
        read = "kreadconfig6 --file darklyrc --group Style --key {}"
        for key, name in SCROLLBAR_ROWS:
            self.assertEqual(session(read.format(key)), str(APPS[f"apps.scrollbar.{name}"]), key)
        self.assertEqual(session(read.format("ScrollBarThumbColor")), rgba(APPS["apps.scrollbar.thumb.background"]))
        self.assertEqual(session(read.format("ScrollBarThumbHoverColor")), rgba(APPS["apps.scrollbar.thumb_hover.background"]))

    def test_folder_tile_is_the_charts_gradient_glyph_and_corner(self):
        svg = icon_svg("org.kde.dolphin")
        top, bottom = APPS["apps.folder_tile.background_top"], APPS["apps.folder_tile.background_bottom"]
        self.assertIn(f'<stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/>', svg)
        size, radius = re.search(r'<clipPath id="shape"><rect width="(\d+)" height="\1" rx="([\d.]+)"/>', svg).groups()
        self.assertAlmostEqual(float(radius), int(size) * APPS["apps.tile.radius"] / 100, places=2)
        scale = float(re.search(r"translate\([\d.]+ [\d.]+\) scale\(([\d.]+)\)", svg).group(1))
        self.assertAlmostEqual(APPS["apps.icon.viewbox"] * scale, int(size) * APPS["apps.folder_tile.icon_scale"], places=2)
        self.assertIn(f'stroke="{APPS["apps.folder_tile.color"]}" stroke-width="{APPS["apps.folder_tile.icon_stroke"]}"', svg)

    def test_app_tiles_are_the_charts_gradient_and_glyph_colour(self):
        svg = icon_svg("com.mitchellh.ghostty")
        top, bottom = HEX.findall(APPS["apps.tile.background"])
        self.assertIn(f'<stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/>', svg)
        self.assertIn(f'color="{APPS["apps.tile.color.bone"]}"', svg)


if __name__ == "__main__":
    unittest.main()
