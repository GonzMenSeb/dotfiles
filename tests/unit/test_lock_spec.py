import json
import re
import unittest
from datetime import datetime

from generate.chart import load_surface
from generate.greeter import QT_DATE_FORMATS
from generate.surfaces import value_grounded
from tests.unit.helpers import REPO

MOMENT = datetime(2026, 12, 14, 22, 40)
NEW_ENTRIES = ("lock.clock.date.sample", "lock.login.date.sample", "lock.login.session_row.other_user",
               "lock.login.corner_left.separator", "lock.login.background_key")


def qt_format(pattern, moment):
    fields = {"dddd": moment.strftime("%A"), "ddd": moment.strftime("%a"), "d": str(moment.day),
              "MMMM": moment.strftime("%B"), "MMM": moment.strftime("%b"), "HH": f"{moment.hour:02d}",
              "mm": f"{moment.minute:02d}"}
    return re.sub("|".join(sorted(fields, key=len, reverse=True)), lambda m: fields[m.group()], pattern)


def surface(name):
    return json.loads((REPO / "spec" / "surfaces" / f"{name}.json").read_text())


class LockSpec(unittest.TestCase):
    def test_once_a_second_is_grounded(self):
        self.assertEqual(load_surface("geometry")["geometry.motion.lock_colon.period"], 1)
        self.assertNotIn("geometry.motion.lock_colon.period", [item["key"] for item in surface("geometry")["derived"]])

    def test_colon_fade_comes_from_the_motion_table(self):
        geometry = load_surface("geometry")
        self.assertEqual([geometry[f"geometry.motion.lock_colon.{name}"] for name in ("opacity_from", "opacity_to", "period")],
                         [100, 45, 1])

    def test_qt_date_formats_reproduce_the_chart_samples(self):
        lock = load_surface("lock")
        self.assertEqual(qt_format(QT_DATE_FORMATS["lock"], MOMENT).upper(), lock["lock.clock.date.sample"].upper())
        self.assertEqual(qt_format(QT_DATE_FORMATS["login"], MOMENT), lock["lock.login.date.sample"])

    def test_conflicts_d11_and_minutes_have_rulings(self):
        conflicts = {c["topic"]: c for c in json.loads((REPO / "spec" / "conflicts.json").read_text())}
        for topic in ("lock and login wallpaper", "lock minutes colour"):
            self.assertGreaterEqual(len(conflicts[topic]["sides"]), 2, topic)
            self.assertTrue(conflicts[topic]["ruling"].strip(), topic)

    def test_new_entries_are_grounded(self):
        entries = {entry["key"]: entry for entry in surface("lock")["entries"]}
        for key in NEW_ENTRIES:
            self.assertIn(key, entries)
            self.assertTrue(value_grounded(entries[key]), key)


if __name__ == "__main__":
    unittest.main()
