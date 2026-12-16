import unittest
from unittest import mock

from tests.vm import pointer, vm


class Pointer(unittest.TestCase):
    def test_move_and_position_go_through_the_vm(self):
        with mock.patch.object(vm, "pointer") as move, mock.patch.object(vm, "cursor", return_value=(960, 540)):
            pointer.move(960, 540)
            self.assertEqual(pointer.position(), (960, 540))
        move.assert_called_once_with(960, 540)

    def test_click_presses_where_the_cursor_is(self):
        with mock.patch.object(vm, "pointer") as move, mock.patch.object(vm, "cursor", return_value=(30, 15)):
            pointer.click()
        move.assert_called_once_with(30, 15, click=True)

    def test_only_the_left_button_exists(self):
        with mock.patch.object(vm, "pointer") as move:
            with self.assertRaises(ValueError):
                pointer.click("right")
        move.assert_not_called()


if __name__ == "__main__":
    unittest.main()
