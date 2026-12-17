import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TESTS = REPO / "tests"
SURFACES = sorted(path.stem for path in (REPO / "spec" / "surfaces").glob("*.json"))
EXCEPTIONS = {}


def references(surface):
    id_ = re.escape(surface)
    return re.compile(rf"""load_surface\(\s*["']{id_}["']\s*\)|surfaces/{id_}\.json|["']{id_}\.""")


def checking_files():
    unit = TESTS / "unit"
    return [path for path in sorted(TESTS.rglob("*")) if path.suffix in (".py", ".md") and unit not in path.parents]


class SurfaceReference(unittest.TestCase):
    def test_a_bare_word_is_not_a_reference(self):
        self.assertIsNone(references("windows").search("the windows are drawn, type windows"))
        self.assertIsNone(references("type").search("typed = type_of(x)"))

    def test_the_three_explicit_forms_are_references(self):
        pattern = references("nv-syntax")
        self.assertTrue(pattern.search('spec = load_surface("nv-syntax")'))
        self.assertTrue(pattern.search("see spec/surfaces/nv-syntax.json"))
        self.assertTrue(pattern.search("""spec[f"nv-syntax.mode.{name}"]"""))

    def test_a_longer_id_is_not_its_prefix(self):
        self.assertIsNone(references("nv").search('load_surface("nv-syntax") "nv-syntax.mode"'))

    def test_exceptions_name_real_surfaces(self):
        self.assertLessEqual(set(EXCEPTIONS), set(SURFACES))


class Coverage(unittest.TestCase):
    def test_every_surface_is_checked(self):
        for surface, reason in EXCEPTIONS.items():
            print(f"surface {surface} is not checked: {reason}")
        texts = [path.read_text(errors="ignore") for path in checking_files()]
        unchecked = [surface for surface in SURFACES
                     if surface not in EXCEPTIONS and not any(references(surface).search(text) for text in texts)]
        self.assertEqual(unchecked, [], "surfaces no test outside tests/unit refers to by load_surface, surfaces/<id>.json or a quoted spec key")


if __name__ == "__main__":
    unittest.main()
