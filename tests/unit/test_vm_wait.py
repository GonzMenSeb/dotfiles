import tempfile
import threading
import time
import unittest
from pathlib import Path

from tests.vm.vm import wait_until


class WaitUntil(unittest.TestCase):
    def setUp(self):
        self.log = Path(tempfile.mkdtemp()) / "guard.log"

    def test_returns_true_when_the_predicate_holds(self):
        self.assertTrue(wait_until(lambda: True, 5, guard_log=self.log, poll=0.05))

    def test_gives_up_after_the_budget(self):
        started = time.monotonic()
        self.assertFalse(wait_until(lambda: False, 0.3, guard_log=self.log, poll=0.05))
        self.assertLess(time.monotonic() - started, 2)

    def test_paused_time_does_not_count(self):
        self.log.write_text("12:00:00 paused at 98 C\n")
        calls, outcome = [], []
        waiter = threading.Thread(target=lambda: outcome.append(
            wait_until(lambda: calls.append(1) or False, 0.3, guard_log=self.log, poll=0.05)))
        waiter.start()
        time.sleep(1)
        self.assertTrue(waiter.is_alive())
        self.assertEqual(calls, [])
        self.log.write_text("12:00:00 paused at 98 C\n12:00:01 resumed at 80 C\n")
        waiter.join(5)
        self.assertEqual(outcome, [False])
        self.assertTrue(calls)


if __name__ == "__main__":
    unittest.main()
