import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.unit.helpers import REPO

FAKE = """#!{python}
import json, os, sys
store = os.path.join(os.environ["FAKES"], "kconfig.json")
data = json.load(open(store)) if os.path.exists(store) else {{}}
args, groups, file, key, value, default = sys.argv[1:], [], None, None, None, ""
while args:
    arg = args.pop(0)
    if arg == "--file": file = args.pop(0)
    elif arg == "--group": groups.append(args.pop(0))
    elif arg == "--key": key = args.pop(0)
    elif arg == "--type": args.pop(0)
    elif arg == "--default": default = args.pop(0)
    elif arg == "--notify": pass
    elif arg == "--delete": value = None
    elif arg == "--": value = args.pop(0)
    elif arg.startswith("-"): sys.exit(f"kwriteconfig6: Unknown options: {{arg}}")
    else: value = arg
slot = "|".join([file, *groups, key])
if sys.argv[0].endswith("kwriteconfig6"):
    if "--delete" in sys.argv:
        data.pop(slot, None)
    else:
        data[slot] = value
    json.dump(data, open(store, "w"))
    open(os.path.join(os.environ["FAKES"], "writes"), "a").write(slot + (" notify" if "--notify" in sys.argv else "") + "\\n")
else:
    print(data.get(slot, default))
"""


class KConfig(unittest.TestCase):
    def setUp(self):
        self.fakes = Path(tempfile.mkdtemp())
        for tool in ("kreadconfig6", "kwriteconfig6"):
            (self.fakes / tool).write_text(FAKE.format(python=sys.executable))
            (self.fakes / tool).chmod(0o755)

    def run_bash(self, command):
        script = f'source "{REPO}/lib/common.sh"; source "{REPO}/lib/kconfig.sh"; set -eu; ICHOR_TALLY=$(mktemp); {command}'
        env = {**os.environ, "PATH": f"{self.fakes}:{os.environ['PATH']}", "FAKES": str(self.fakes)}
        return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)

    def store(self):
        path = self.fakes / "kconfig.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def writes(self):
        path = self.fakes / "writes"
        return path.read_text().splitlines() if path.exists() else []

    def table(self, rows, name="settings.tsv"):
        path = self.fakes / name
        path.write_text("".join("\t".join(row) + "\n" for row in rows))
        return path

    def test_writes_only_differing_keys(self):
        (self.fakes / "kconfig.json").write_text(json.dumps({"kwinrc|Plugins|blurEnabled": "false"}))
        r = self.run_bash(f"apply_settings {self.table([('kwinrc', 'Plugins', 'blurEnabled', 'false'), ('kwinrc', 'Plugins', 'better_blur_dxEnabled', 'true')])}")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.writes(), ["kwinrc|Plugins|better_blur_dxEnabled"])
        self.assertIn("changed  kwinrc", r.stdout)

    def test_notify_flag_is_passed_when_asked(self):
        notified = self.table([("kwinrc", "NightColor", "Active", "true")])
        quiet = self.table([("kwinrc", "Plugins", "blurEnabled", "false")], "quiet.tsv")
        r = self.run_bash(f"KCONFIG_NOTIFY=1 apply_settings {notified}; apply_settings {quiet}")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.writes(), ["kwinrc|NightColor|Active notify", "kwinrc|Plugins|blurEnabled"])

    def test_nested_group_path_reaches_two_groups(self):
        r = self.run_bash(f"apply_settings {self.table([('kdeglobals', 'Colors:Header/Inactive', 'ForegroundNormal', '92,84,89')])}")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.store(), {"kdeglobals|Colors:Header|Inactive|ForegroundNormal": "92,84,89"})

    def test_second_apply_writes_nothing(self):
        table = self.table([("kdeglobals", "KDE", "widgetStyle", "Darkly"), ("kcminputrc", "Mouse", "cursorSize", "24")])
        self.run_bash(f"apply_settings {table}")
        second = self.run_bash(f'apply_settings {table}; echo "KCONFIG_CHANGED=$KCONFIG_CHANGED"')
        self.assertEqual(len(self.writes()), 2)
        self.assertIn("KCONFIG_CHANGED=0", second.stdout)
        self.assertNotIn("changed", second.stdout.replace("KCONFIG_CHANGED", ""))

    def test_an_empty_value_is_written_when_the_key_is_missing(self):
        self.run_bash(f"apply_settings {self.table([('kwinrc', 'org.kde.kdecoration2', 'ButtonsOnLeft', '')])}")
        self.assertEqual(self.store(), {"kwinrc|org.kde.kdecoration2|ButtonsOnLeft": ""})

    def test_negative_values_are_not_read_as_options(self):
        r = self.run_bash(f"apply_settings {self.table([('klassy/klassyrc', 'ShadowStyle', 'ShadowCssSpreadActive', '-14')])}")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.store(), {"klassy/klassyrc|ShadowStyle|ShadowCssSpreadActive": "-14"})

    def test_values_with_spaces_and_commas_survive(self):
        font = "Geist,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,Medium,0,0"
        self.run_bash(f"apply_settings {self.table([('kdeglobals', 'WM', 'activeFont', font), ('kdeglobals', 'General', 'Name', 'Ichor dark')])}")
        self.assertEqual(self.store()["kdeglobals|WM|activeFont"], font)
        self.assertEqual(self.store()["kdeglobals|General|Name"], "Ichor dark")


if __name__ == "__main__":
    unittest.main()
