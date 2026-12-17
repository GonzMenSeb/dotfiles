import unittest
from pathlib import Path
from unittest import mock

from tests.vm import vm


class TypeText(unittest.TestCase):
    def test_letters_digits_and_punctuation_become_one_tap(self):
        with mock.patch.object(vm, "key") as key:
            vm.type_text("ls -a /tmp/a.b 9\n")
        key.assert_called_once_with("tap", "l", "s", "spc", "minus", "a", "spc", "slash", "t", "m", "p", "slash", "a",
                                    "dot", "b", "spc", "9", "ret")

    def test_a_character_without_a_qcode_types_nothing(self):
        for text in ("Fedora", "café", "a_b"):
            with mock.patch.object(vm, "key") as key, self.assertRaises(ValueError):
                vm.type_text(text)
            key.assert_not_called()


class Greeter(unittest.TestCase):
    def reboot(self, **kwargs):
        with mock.patch.object(vm, "ssh", side_effect=[mock.Mock(), mock.Mock(), mock.Mock(returncode=255)]), \
                mock.patch.object(vm, "wait_until", side_effect=lambda predicate, seconds: predicate()), \
                mock.patch.object(vm, "fedora_vm") as fedora_vm, mock.patch.object(vm, "session", return_value="WAYLAND_DISPLAY=wayland-0") as session:
            result = vm.reboot(**kwargs)
        return result, [call.args[0] for call in fedora_vm.call_args_list], session

    def test_reboot_logs_in_by_default(self):
        result, commands, session = self.reboot()
        self.assertEqual((result, commands), ("WAYLAND_DISPLAY=wayland-0", ["unlock"]))
        session.assert_called_once_with()

    def test_reboot_without_login_stops_at_the_greeter(self):
        result, commands, session = self.reboot(login=False)
        self.assertEqual((result, commands), ("", ["unlock", "greeter"]))
        session.assert_not_called()


class ScreenLock(unittest.TestCase):
    def test_is_locked_reads_the_screensaver_state(self):
        for reply, expected in (("b true", True), ("b false", False), ("", False)):
            with mock.patch.object(vm, "in_session", return_value=reply) as in_session:
                self.assertIs(vm.is_locked(), expected)
            self.assertTrue(in_session.call_args.args[0].endswith("org.freedesktop.ScreenSaver GetActive"))

    def test_lock_asks_the_screensaver_then_waits_for_the_locker_by_its_15_character_name(self):
        with mock.patch.object(vm, "in_session", side_effect=["", "b true"]) as in_session, \
                mock.patch.object(vm, "ssh", return_value=mock.Mock(returncode=0)) as ssh, \
                mock.patch.object(vm, "wait_until", side_effect=lambda predicate, seconds: predicate()), mock.patch.object(vm.time, "sleep"):
            vm.lock()
        self.assertTrue(in_session.call_args_list[0].args[0].endswith("org.freedesktop.ScreenSaver Lock"))
        ssh.assert_called_once_with("pgrep -x kscreenlocker_g", check=False)

    def test_lock_that_never_engages_is_an_error(self):
        with mock.patch.object(vm, "in_session"), mock.patch.object(vm, "wait_until", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "did not lock"):
                vm.lock()

    def test_click_does_not_read_the_cursor_back(self):
        with mock.patch.object(vm, "fedora_vm") as fedora_vm, mock.patch.object(vm, "cursor") as cursor:
            vm.click(640, 360)
        fedora_vm.assert_called_once_with("pointer", "640", "360", "click")
        cursor.assert_not_called()

    def test_screendump_names_the_file_it_wrote(self):
        with mock.patch.object(vm, "fedora_vm") as fedora_vm:
            self.assertEqual(vm.screendump("/tmp/lock.png"), Path("/tmp/lock.png"))
        fedora_vm.assert_called_once_with("screenshot", "/tmp/lock.png")


if __name__ == "__main__":
    unittest.main()
