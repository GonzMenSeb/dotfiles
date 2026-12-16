import filecmp
import os
import tempfile
import unittest
from pathlib import Path

from generate import icontheme, symbolic
from generate.chart import js_object
from tests.unit.helpers import REPO

ICONS = REPO / "icons" / "ichor"
GLYPHS = js_object("desktop.html", "I")
EXTENSIONS = (".png", ".svgz", ".svg", ".xpm")
MEDIA_TYPES = {"text", "application", "image", "audio", "inode", "video", "message", "model", "multipart", "x-content", "x-epoc"}


def theme(root, name, inherits, directories):
    base = root / name
    index = ["[Icon Theme]", f"Name={name}", f"Inherits={inherits}", "Directories=" + ",".join(directories)]
    for directory, size in directories.items():
        (base / directory).mkdir(parents=True)
        index += [f"[{directory}]", f"Size={size}", "Context=Applications", "Type=Fixed"]
    (base / "index.theme").write_text("\n".join(index) + "\n")
    return base


def index_of(path):
    return icontheme.read_index(path / "index.theme")


class IconTheme(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        papirus = theme(self.root, "Papirus", "hicolor", {"22x22/apps": 22, "48x48/apps": 48})
        theme(self.root, "Papirus-Dark", "Papirus", {"22x22/apps": 22})
        theme(self.root, "hicolor", "", {"48x48/apps": 48})
        for size in ("22x22", "48x48"):
            (papirus / size / "apps" / "spotify-indicator.svg").write_text(f"<svg>{size}</svg>")
            (papirus / size / "apps" / "spotify.svg").write_text("<svg>papirus spotify</svg>")
        (papirus / "22x22/apps/preferences-system-network.svg").write_text("<svg>network</svg>")
        for name in ("audio-volume-high-symbolic", "network-wireless-signal-good-symbolic", "system-suspend-hibernate",
                     "start-here-kde-fedora", "folder-symbolic", "firefox-symbolic"):
            (papirus / "22x22/apps" / f"{name}.svg").write_text(f"<svg>papirus {name}</svg>")
        self.out = Path(tempfile.mkdtemp()) / "Ichor"

    def build(self, out=None):
        icontheme.build(out or self.out, ICONS, "Papirus-Dark", [self.root])

    def theme_nodes(self):
        """KIconLoaderPrivate::addBaseThemes (kiconloader.cpp:511-560): the root, its parents depth first, hicolor last."""
        paths = {"Ichor": self.out, **{path.name: path for path in self.root.iterdir()}}
        order = []

        def add(name):
            if name in order or name not in paths:
                return
            order.append(name)
            for parent in index_of(paths[name])["Icon Theme"].get("Inherits", "").split(","):
                if parent and parent != "hicolor":
                    add(parent)

        add("Ichor")
        add("hicolor")
        return [paths[name] for name in order]

    @staticmethod
    def icon_path(theme, name):
        head = index_of(theme)["Icon Theme"]
        directories = [d for key in ("Directories", "ScaledDirectories") for d in head.get(key, "").split(",") if d]
        for extension in EXTENSIONS:
            for directory in directories:
                if (theme / directory / f"{name}{extension}").exists():
                    return theme / directory / f"{name}{extension}"
        return None

    def resolve(self, name):
        """Mirror of KIconLoaderPrivate::findMatchingIcon (kiconloader.cpp:804-845) over Ichor, Papirus-Dark, Papirus, hicolor."""
        generic = name.endswith("-x-generic")
        is_symbolic = name.endswith("-symbolic")
        for theme in self.theme_nodes():
            current = name
            while current:
                if path := self.icon_path(theme, current):
                    return path
                if generic:
                    break
                if is_symbolic:
                    current = current[:-len("-symbolic")]
                    if path := self.icon_path(theme, current):
                        return path
                cut = current.rfind("-")
                if cut > 1:
                    current = current[:cut]
                    if current.endswith("-x"):
                        current = current[:-2]
                    if is_symbolic:
                        current += "-symbolic"
                elif current in MEDIA_TYPES:
                    current += "-x-generic"
                    generic = True
                else:
                    break
        return None

    def test_app_tiles_are_installed_under_desktop_icon_names(self):
        self.build()
        apps = self.out / "apps" / "scalable"
        self.assertEqual((apps / "com.spotify.Client.svg").read_text(), (ICONS / "apps" / "waves.svg").read_text())
        self.assertEqual((apps / "org.kde.dolphin.svg").read_text(), (ICONS / "apps" / "folder.svg").read_text())
        self.assertEqual((apps / "preferences-system.svg").read_text(), (ICONS / "apps" / "sliders.svg").read_text())
        self.assertFalse((apps / "utilities-terminal.svg").exists())
        self.assertTrue((self.out / "places" / "scalable" / "user-home.svg").exists())

    def test_tray_icon_names_resolve_to_the_parent(self):
        self.build()
        links = sorted(p.relative_to(self.out) for p in self.out.rglob("spotify-indicator.svg"))
        self.assertEqual([str(p) for p in links], ["inherited/Papirus/22x22/apps/spotify-indicator.svg",
                                                   "inherited/Papirus/48x48/apps/spotify-indicator.svg"])
        self.assertEqual(links and (self.out / links[0]).read_text(), "<svg>22x22</svg>")
        index = index_of(self.out)
        directories = index["Icon Theme"]["Directories"].split(",")
        self.assertIn("inherited/Papirus/22x22/apps", directories)
        self.assertEqual(index["inherited/Papirus/48x48/apps"]["Size"], "48")
        self.assertTrue((self.out / "inherited/Papirus/22x22/apps/preferences-system-network.svg").exists())

    def test_guard_links_keep_the_parent_theme_alias(self):
        papirus = self.root / "Papirus" / "22x22" / "apps"
        (papirus / "spotify-tray.svg").symlink_to("spotify-indicator.svg")
        self.build()
        link = self.out / "inherited/Papirus/22x22/apps/spotify-tray.svg"
        self.assertEqual(os.readlink(link), str(papirus / "spotify-tray.svg"))

    def test_index_theme_inherits_papirus_dark(self):
        self.build()
        index = index_of(self.out)
        self.assertEqual(index["Icon Theme"]["Name"], "Ichor")
        self.assertEqual(index["Icon Theme"]["Inherits"], "Papirus-Dark,hicolor")
        for directory in index["Icon Theme"]["Directories"].split(","):
            self.assertIn(directory, index)
            self.assertTrue((self.out / directory).is_dir(), directory)

    def test_build_is_deterministic(self):
        other = Path(tempfile.mkdtemp()) / "Ichor"
        self.build()
        self.build(other)
        comparison = filecmp.dircmp(self.out, other)
        self.assertEqual((comparison.left_only, comparison.right_only, comparison.diff_files), ([], [], []))
        self.assertEqual((self.out / "index.theme").read_text(), (other / "index.theme").read_text())


    def test_power_actions_and_mark_ship_under_the_names_plasma_asks_for(self):
        self.build()
        for name, glyph in (("system-shutdown", "power"), ("system-reboot", "restart"), ("system-suspend", "moon"),
                            ("system-lock-screen", "lock"), ("system-log-out", "logout"), ("start-here-kde", "mark"),
                            ("keyboard-layout", "kbd"), ("video-display-brightness", "sun")):
            self.assertEqual((self.out / "symbolic" / f"{name}.svg").read_text(), symbolic.themed(GLYPHS[glyph]), name)

    def test_every_chart_glyph_ships_under_its_ichor_name(self):
        self.build()
        for glyph, paths in GLYPHS.items():
            self.assertEqual((self.out / "symbolic" / f"ichor-{glyph}.svg").read_text(), symbolic.themed(paths), glyph)

    def test_index_theme_follows_the_colour_scheme(self):
        self.build()
        index = index_of(self.out)
        self.assertEqual(index["Icon Theme"]["FollowsColorScheme"], "true")
        self.assertEqual(dict(index["symbolic"]), {"Size": "16", "MinSize": "8", "MaxSize": "512", "Type": "Scalable"})

    def test_no_symbolic_suffix_is_shipped(self):
        self.build()
        self.assertEqual([p for p in self.out.rglob("*-symbolic.svg") if "inherited" not in p.parts], [])

    def test_symbolic_requests_reach_the_ichor_glyph(self):
        self.build()
        self.assertEqual(self.resolve("start-here-kde-symbolic"), self.out / "symbolic" / "start-here-kde.svg")
        self.assertEqual(self.resolve("audio-volume-high-symbolic"), self.out / "symbolic" / "audio-volume-high.svg")

    def test_uncharted_names_still_reach_papirus(self):
        self.build()
        for name in ("system-suspend-hibernate", "network-wireless-signal-good-symbolic", "start-here-kde-fedora", "spotify-indicator"):
            self.assertIn("Papirus", self.resolve(name).resolve().parts, name)

    def test_symbolic_requests_for_tile_names_stay_on_papirus(self):
        self.build()
        for name in ("folder-symbolic", "firefox-symbolic"):
            self.assertIn("Papirus", self.resolve(name).resolve().parts, name)


if __name__ == "__main__":
    unittest.main()
