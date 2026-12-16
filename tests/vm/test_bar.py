import unittest

from tests.vm import pointer, vm
from tests.vm.bench import first_install


class Bench(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        first_install()

    def test_two_outputs_side_by_side_first_is_primary(self):
        found = {output["name"]: output for output in vm.outputs()}
        self.assertEqual(found["Virtual-1"], {"name": "Virtual-1", "x": 0, "y": 0, "width": 1920, "height": 1080, "primary": True})
        self.assertEqual(found["Virtual-2"], {"name": "Virtual-2", "x": 1920, "y": 0, "width": 1920, "height": 1080, "primary": False})

    def test_pointer_lands_where_asked(self):
        pointer.move(960, 540)
        self.assertEqual(pointer.position(), (960, 540))


if __name__ == "__main__":
    unittest.main()
