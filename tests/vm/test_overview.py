import unittest

from tests.vm import vm
from tests.vm.bench import first_install

OUTPUTS = 3


class InputPlumbing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install(outputs=OUTPUTS)

    def test_input_reaches_the_guest(self):
        vm.pointer(1000, 300)
        self.assertEqual(vm.cursor(), (1000, 300))
        vm.key("tap", "shift")
        self.assertEqual(vm.cursor(), (1000, 300))

    def test_pointer_reaches_every_output(self):
        found = vm.outputs()
        self.assertEqual(len(found), OUTPUTS)
        for output in found:
            target = (output["x"] + output["width"] // 2, output["y"] + output["height"] // 2)
            vm.pointer(*target)
            self.assertEqual(vm.cursor(), target)
