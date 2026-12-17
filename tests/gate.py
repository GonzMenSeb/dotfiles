import argparse
import fnmatch
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CHECKLISTS = "tests/real-machine/*.md"


class Result(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.skips = []

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.skips.append((test.id(), reason))

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        reason = getattr(getattr(test, test._testMethodName), "platform_limit", "no platform_limit reason")
        self.skips.append((test.id(), f"expected failure: {reason}"))


def allowed_skips(path):
    rows = (line.split("\t") for line in Path(path).read_text().splitlines() if line.strip())
    return [(glob, reason) for glob, reason, _justification in rows]


def unlisted(skips, allowed):
    return [(test_id, reason) for test_id, reason in skips
            if not any(fnmatch.fnmatchcase(test_id, glob) and fragment in reason for glob, fragment in allowed)]


def gate(start, top, allowed):
    suite = unittest.defaultTestLoader.discover(str(start), top_level_dir=str(top))
    result = unittest.TextTestRunner(verbosity=2, resultclass=Result).run(suite)
    refused = unlisted(result.skips, allowed_skips(allowed))
    for test_id, reason in refused:
        print(f"gate: unlisted skip {test_id}: {reason}", flush=True)
    if result.testsRun == 0:
        print("gate: no tests ran", flush=True)
    print(f"gate: {result.testsRun} tests, {len(result.failures)} failed, {len(result.errors)} errored, "
          f"{len(result.skips)} skipped ({len(refused)} unlisted)", flush=True)
    return result.wasSuccessful() and not refused and result.testsRun > 0


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=Path, default=REPO / "tests" / "vm")
    parser.add_argument("--top", type=Path, default=REPO)
    parser.add_argument("--allowed", type=Path, default=REPO / "tests" / "vm" / "skips.allowed")
    arguments = parser.parse_args(argv)
    passed = gate(arguments.start, arguments.top, arguments.allowed)
    checklists = sorted(REPO.glob(CHECKLISTS))
    if checklists:
        print("gate: real-machine checklists to work through:", flush=True)
        for path in checklists:
            print(f"  {path.relative_to(REPO)}", flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
