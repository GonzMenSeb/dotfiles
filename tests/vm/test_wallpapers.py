import json
import shlex
import unittest

from generate.chart import load_surface
from generate.wallpapers import COUNT_KEYS, NAME_KEY, SIZE, package_name
from tests.vm import vm
from tests.vm.bench import first_install

ROOT = "/usr/local/share/wallpapers"
SPEC = load_surface("wallpapers")
NAMES = {match[1]: value for key, value in SPEC.items() if (match := NAME_KEY.fullmatch(key))}
READ_PACKAGES = (
    "import json, pathlib; root = pathlib.Path(%r); "
    "print(json.dumps({p.name: [json.loads((p / 'metadata.json').read_text())['KPlugin']['Name'], "
    "(p / 'contents' / 'images' / %r).is_file()] for p in sorted(root.glob('ichor-*'))}))"
)


class Wallpapers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()
        script = shlex.quote(READ_PACKAGES % (ROOT, f"{SIZE}.jpg"))
        cls.placed = json.loads(vm.ssh(f"python3 -c {script}").stdout)

    def test_the_chart_counts_nineteen(self):
        self.assertEqual(sum(SPEC[key] for key in COUNT_KEYS), 19)
        self.assertEqual(len(NAMES), 19)

    def test_every_wallpaper_is_placed_with_its_chart_name(self):
        self.assertEqual({package: name for package, (name, _) in self.placed.items()},
                         {package_name(wallpaper): name for wallpaper, name in NAMES.items()})

    def test_every_package_carries_its_image(self):
        self.assertEqual([package for package, (_, image) in self.placed.items() if not image], [])


if __name__ == "__main__":
    unittest.main()
