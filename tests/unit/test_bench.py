import os
import unittest
from unittest import mock

from tests.vm import bench


class FirstInstall(unittest.TestCase):
    def setUp(self):
        self.vm = mock.MagicMock()
        self.vm.running.return_value = False
        self.vm.outputs.return_value = []
        self.vm.ssh.return_value.stdout = "EXIT=0\n"
        patches = [mock.patch.object(bench, "vm", self.vm), mock.patch.object(bench, "atexit"),
                   mock.patch.object(bench, "_first", None), mock.patch.object(bench, "_outputs", None),
                   mock.patch.object(bench, "_halt_at_exit", False), mock.patch.object(bench, "_hooked", False),
                   mock.patch.dict(os.environ, {}, clear=False)]
        os.environ.pop("ICHOR_VM_REUSE", None)
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def boots(self):
        return [call.args for call in self.vm.boot.call_args_list]

    def test_one_boot_serves_every_module_with_the_same_count(self):
        bench.first_install()
        bench.first_install()
        self.assertEqual(self.boots(), [(2,)])

    def test_the_vm_is_claimed_before_it_is_reset(self):
        self.vm.reset.side_effect = lambda: self.vm.claim.assert_called_once_with()
        bench.first_install()
        self.vm.reset.assert_called_once()

    def test_asking_for_more_outputs_boots_again(self):
        bench.first_install()
        self.vm.running.return_value = True
        bench.first_install(outputs=3)
        self.assertEqual(self.boots(), [(2,), (3,)])
        self.vm.pull_cache.assert_called_once()
        self.vm.halt.assert_called_once()

    def test_more_outputs_than_asked_for_are_kept(self):
        bench.first_install(outputs=3)
        bench.first_install(outputs=1)
        bench.first_install(outputs=3)
        self.assertEqual(self.boots(), [(3,)])

    def test_reuse_keeps_a_running_vm_with_enough_outputs(self):
        os.environ["ICHOR_VM_REUSE"] = "1"
        self.vm.running.return_value = True
        self.vm.outputs.return_value = [{}, {}, {}]
        bench.first_install(outputs=2)
        self.vm.reset.assert_not_called()
        self.vm.boot.assert_not_called()
        bench.first_install(outputs=3)
        self.vm.boot.assert_not_called()
        self.vm.halt.assert_not_called()

    def test_reuse_restarts_a_running_vm_with_too_few_outputs(self):
        os.environ["ICHOR_VM_REUSE"] = "1"
        self.vm.running.return_value = True
        self.vm.outputs.return_value = [{}]
        bench.first_install(outputs=3)
        self.assertEqual(self.boots(), [(3,)])


if __name__ == "__main__":
    unittest.main()
