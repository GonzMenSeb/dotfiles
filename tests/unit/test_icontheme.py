import filecmp
import os
import tempfile
import unittest
from pathlib import Path

from generate import icontheme
from tests.unit.helpers import REPO

ICONS = REPO / "icons" / "ichor"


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
        self.out = Path(tempfile.mkdtemp()) / "Ichor"

    def build(self, out=None):
        icontheme.build(out or self.out, ICONS, "Papirus-Dark", [self.root])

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


if __name__ == "__main__":
    unittest.main()
