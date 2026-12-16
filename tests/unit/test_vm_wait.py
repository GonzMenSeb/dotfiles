import os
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


FAKE_FEDORA_VM = """#!/bin/bash
case $1 in
  push) rm -rf "$FAKE_GUEST/$3" && mkdir -p "$FAKE_GUEST/$3" && tar -C "$2" -cf - . | tar -C "$FAKE_GUEST/$3" -xf - ;;
  ssh) HOME=$FAKE_GUEST bash -c "sudo() { \"\\$@\"; }; $2" ;;
esac
"""


class CacheSync(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.host, self.guest = root / "host", root / "guest"
        self.guest.mkdir()
        fake = root / "fedora-vm"
        fake.write_text(FAKE_FEDORA_VM)
        fake.chmod(0o755)
        self.patches = [mock.patch.object(vm, "FEDORA_VM", fake), mock.patch.object(vm, "HOST_CACHE", self.host),
                        mock.patch.object(vm, "DNF_CACHE", str(self.guest / "var/cache/libdnf5")),
                        mock.patch.dict(os.environ, {"FAKE_GUEST": str(self.guest)})]
        for patch in self.patches:
            patch.start()
        self.addCleanup(lambda: [patch.stop() for patch in self.patches])

    def test_push_cache_sends_downloads_and_rpms(self):
        for relative in ("downloads/font-v1/font.zip", "rpms/klassy-0123/klassy.rpm"):
            (self.host / relative).parent.mkdir(parents=True)
            (self.host / relative).write_text(relative)
        vm.push_cache()
        for relative in ("downloads/font-v1/font.zip", "rpms/klassy-0123/klassy.rpm"):
            self.assertEqual((self.guest / ".cache/ichor" / relative).read_text(), relative)

    def test_dnf_packages_survive_a_reset(self):
        kept = self.host / "dnf/fedora-1234/packages/papirus-icon-theme.rpm"
        kept.parent.mkdir(parents=True)
        kept.write_text("from an earlier run")
        vm.push_cache()
        self.assertEqual((self.guest / "var/cache/libdnf5/fedora-1234/packages/papirus-icon-theme.rpm").read_text(), "from an earlier run")
        fetched = self.guest / "var/cache/libdnf5/updates-5678/packages/rpm-build.rpm"
        fetched.parent.mkdir(parents=True)
        fetched.write_text("fetched by this run")
        vm.pull_cache()
        self.assertEqual((self.host / "dnf/updates-5678/packages/rpm-build.rpm").read_text(), "fetched by this run")

    def test_pull_cache_brings_back_what_the_guest_built(self):
        vm.push_cache()
        built = self.guest / ".cache/ichor/rpms/darkly-4567/darkly.rpm"
        built.parent.mkdir(parents=True)
        built.write_text("built in the guest")
        vm.pull_cache()
        self.assertEqual((self.host / "rpms/darkly-4567/darkly.rpm").read_text(), "built in the guest")


if __name__ == "__main__":
    unittest.main()
