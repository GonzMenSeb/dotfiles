import tempfile
import threading
import time
import unittest
from unittest import mock
from pathlib import Path

from tests.vm import vm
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


class FedoraVmErrors(unittest.TestCase):
    def test_a_failed_command_reports_what_fedora_vm_said(self):
        fake = Path(tempfile.mkdtemp()) / "fedora-vm"
        fake.write_text("#!/bin/sh\necho 'No SSH after 300 s of running time' >&2\nexit 1\n")
        fake.chmod(0o755)
        with mock.patch.object(vm, "FEDORA_VM", fake):
            with self.assertRaisesRegex(RuntimeError, "session.*No SSH after 300 s"):
                vm.fedora_vm("session")


if __name__ == "__main__":
    unittest.main()
