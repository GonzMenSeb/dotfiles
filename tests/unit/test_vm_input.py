import json
import unittest
from unittest import mock

from tests.vm import vm

KSCREEN = {"outputs": [
    {"name": "Virtual-1", "connected": True, "enabled": True, "pos": {"x": 0, "y": 0}, "scale": 1, "priority": 2,
     "size": {"width": 1920, "height": 1080}},
    {"name": "Virtual-2", "connected": True, "enabled": True, "pos": {"x": 1920, "y": 0}, "scale": 2, "priority": 1,
     "size": {"width": 3840, "height": 2160}},
    {"name": "Virtual-3", "connected": True, "enabled": False, "pos": {"x": 3840, "y": 0}, "scale": 1, "priority": 0,
     "size": {"width": 1920, "height": 1080}},
    {"name": "Virtual-4", "connected": False, "enabled": True, "pos": {"x": 5760, "y": 0}, "scale": 1, "priority": 3,
     "size": {"width": 1920, "height": 1080}},
]}


def infos(*rows):
    return json.dumps({"type": "a(ssssssaiai)", "data": [[[name, name, "kwin", "KWin", "default", "default", keys, keys]
                                                          for name, keys in rows]]})


class Unreachable(unittest.TestCase):
    def run_with(self, *results):
        replies = [mock.Mock(returncode=code, stdout="out", stderr=message) for code, message in results]
        with mock.patch.object(vm.subprocess, "run", side_effect=replies) as run:
            return vm.fedora_vm("ssh", "true", check=False), run.call_count

    def test_a_banner_timeout_is_retried_because_the_command_never_ran(self):
        result, calls = self.run_with((255, vm.UNREACHABLE), (255, vm.UNREACHABLE), (0, ""))
        self.assertEqual((result.returncode, calls), (0, 3))

    def test_other_failures_are_not_retried(self):
        result, calls = self.run_with((1, "Call failed"))
        self.assertEqual((result.returncode, calls), (1, 1))

    def test_a_guest_that_stays_unreachable_gives_up(self):
        result, calls = self.run_with(*[(255, vm.UNREACHABLE)] * vm.UNREACHABLE_ATTEMPTS)
        self.assertEqual((result.returncode, calls), (255, vm.UNREACHABLE_ATTEMPTS))


class CombinedKey(unittest.TestCase):
    def test_letters_and_modifiers_follow_qt(self):
        self.assertEqual(vm.combined_key("Meta+W"), 0x10000057)
        self.assertEqual(vm.combined_key("Ctrl+Shift+a"), 0x06000041)

    def test_named_keys(self):
        self.assertEqual(vm.combined_key("Alt+Tab"), 0x09000001)
        self.assertEqual(vm.combined_key("Space"), 0x20)

    def test_unknown_key_is_an_error(self):
        with self.assertRaises(ValueError):
            vm.combined_key("Meta+Hyper")


class Outputs(unittest.TestCase):
    def test_connected_enabled_outputs_in_logical_pixels_with_the_primary(self):
        with mock.patch.object(vm, "kscreen", return_value=json.dumps(KSCREEN)):
            self.assertEqual(vm.outputs(), [
                {"name": "Virtual-1", "x": 0, "y": 0, "width": 1920, "height": 1080, "primary": False},
                {"name": "Virtual-2", "x": 1920, "y": 0, "width": 1920, "height": 1080, "primary": True},
            ])

    def test_make_primary_asks_kscreen_doctor(self):
        with mock.patch.object(vm, "kscreen") as kscreen:
            vm.make_primary("Virtual-2")
        kscreen.assert_called_once_with("output.Virtual-2.primary")


class OwnerOf(unittest.TestCase):
    def owner(self, keys, reply):
        with mock.patch.object(vm, "in_session", return_value=reply) as in_session:
            owner = vm.owner_of(keys)
        self.assertIn("allShortcutInfos", in_session.call_args.args[0])
        return owner

    def test_the_action_holding_the_key(self):
        reply = infos(("Grid View", [0x10000047]), ("Overview", [0x10000057]), ("Cycle Overview", []))
        self.assertEqual(self.owner("Meta+W", reply), "Overview")

    def test_nobody_holds_the_key(self):
        self.assertEqual(self.owner("Meta+Q", infos(("Overview", [0x10000057]))), "")


class Shortcuts(unittest.TestCase):
    def test_invoke_quotes_the_action_name(self):
        with mock.patch.object(vm, "in_session") as in_session:
            vm.invoke_shortcut("Cycle Overview")
        self.assertTrue(in_session.call_args.args[0].endswith("invokeShortcut s 'Cycle Overview'"))


class Pointer(unittest.TestCase):
    def test_waits_until_the_cursor_is_on_the_target(self):
        moves = iter([(0, 0), (500, 300), (1000, 300)])
        with mock.patch.object(vm, "fedora_vm") as fedora_vm, mock.patch.object(vm, "cursor", side_effect=lambda: next(moves)), \
                mock.patch.object(vm, "wait_until", side_effect=lambda predicate, seconds: any(predicate() for _ in range(3))):
            vm.pointer(1000, 300, click=True)
        fedora_vm.assert_called_once_with("pointer", "1000", "300", "click")

    def test_reports_where_the_cursor_stopped(self):
        with mock.patch.object(vm, "fedora_vm"), mock.patch.object(vm, "cursor", return_value=(999, 300)), \
                mock.patch.object(vm, "wait_until", return_value=False):
            with self.assertRaisesRegex(RuntimeError, r"\(1000, 300\).*\(999, 300\)"):
                vm.pointer(1000, 300)


class PushEdge(unittest.TestCase):
    OUTPUTS = [{"name": "Virtual-1", "x": 0, "y": 0, "width": 1920, "height": 1080},
               {"name": "Virtual-2", "x": 1920, "y": 0, "width": 1920, "height": 1080}]

    def sent(self, edge, inside):
        qmp = mock.MagicMock()
        with mock.patch.object(vm, "outputs", return_value=self.OUTPUTS), mock.patch.object(vm.socket, "socket") as sock, \
                mock.patch.object(vm.time, "sleep"):
            sock.return_value.__enter__.return_value = qmp
            vm.push_edge(edge, inside)
        lines = [line for call in qmp.sendall.call_args_list for line in call.args[0].decode().splitlines()]
        events = [json.loads(line)["arguments"]["events"][0]["data"] for line in lines[1:]]
        return lines[0], [(x["value"], y["value"]) for x, y in zip(events[0::2], events[1::2])]

    def test_tablet_value_rounds_up_like_fedora_vm(self):
        self.assertEqual(vm.tablet_value(0, 3840), 0)
        self.assertEqual(vm.tablet_value(1920, 3840), 16384)
        self.assertEqual(vm.tablet_value(1, 3840), 9)

    def test_the_pointer_alternates_between_the_edge_and_a_point_inside_it(self):
        greeting, moves = self.sent((0, 0), (4, 4))
        self.assertEqual(json.loads(greeting), {"execute": "qmp_capabilities"})
        edge, inside = (0, 0), (vm.tablet_value(4, 3840), vm.tablet_value(4, 1080))
        self.assertEqual(moves, [edge, inside, edge, inside, edge])


class TypeText(unittest.TestCase):
    def typed(self, text):
        with mock.patch.object(vm, "key") as key, mock.patch.object(vm, "chord") as chord:
            vm.type_text(text)
        return key, chord

    def test_every_supported_character_is_one_tap_in_order(self):
        key, chord = self.typed("ls -a /tmp.x9\n")
        key.assert_called_once_with("tap", "l", "s", "spc", "minus", "a", "spc", "slash", "t", "m", "p", "dot", "x", "9", "ret")
        chord.assert_not_called()

    def test_tilde_is_shift_grave_between_the_taps(self):
        key, chord = self.typed("cd ~/x")
        self.assertEqual(key.call_args_list, [mock.call("tap", "c", "d", "spc"), mock.call("tap", "slash", "x")])
        chord.assert_called_once_with("shift", "grave_accent")

    def test_the_order_is_taps_then_chord_then_taps(self):
        order = mock.Mock()
        with mock.patch.object(vm, "key", order.key), mock.patch.object(vm, "chord", order.chord):
            vm.type_text("a~b")
        self.assertEqual(order.mock_calls, [mock.call.key("tap", "a"), mock.call.chord("shift", "grave_accent"), mock.call.key("tap", "b")])

    def test_an_unsupported_character_types_nothing(self):
        for text in ("ls A", "echo $x", "a\tb"):
            with self.subTest(text=text):
                with mock.patch.object(vm, "key") as key, mock.patch.object(vm, "chord") as chord:
                    with self.assertRaises(ValueError):
                        vm.type_text(text)
                key.assert_not_called()
                chord.assert_not_called()

    def test_nothing_to_type_sends_nothing(self):
        key, chord = self.typed("")
        key.assert_not_called()
        chord.assert_not_called()


class PlasmaEval(unittest.TestCase):
    def test_returns_the_script_result_with_the_script_quoted(self):
        reply = json.dumps({"type": "s", "data": ["panel 1"]})
        with mock.patch.object(vm, "in_session", return_value=reply) as in_session:
            self.assertEqual(vm.plasma_eval("print('a b'); 'panel 1'"), "panel 1")
        command = in_session.call_args.args[0]
        self.assertIn("org.kde.PlasmaShell evaluateScript s 'print('\"'\"'a b'\"'\"'); ", command)
        self.assertTrue(in_session.call_args.kwargs["check"])


class KwinEval(unittest.TestCase):
    def test_returns_the_payload_printed_under_this_calls_marker(self):
        journal = 'js: ICHOR-7 {"x":1,"y":2}'
        with mock.patch.object(vm.time, "time_ns", return_value=7), mock.patch.object(vm, "kwin_script") as script, \
                mock.patch.object(vm, "in_session", return_value=journal) as in_session:
            self.assertEqual(vm.kwin_eval("workspace.cursorPos"), '{"x":1,"y":2}')
        self.assertIn('console.warn("ICHOR-7 "', script.call_args.args[0])
        self.assertIn("grep -F 'ICHOR-7 '", in_session.call_args.args[0])

    def test_cursor_reads_the_position(self):
        with mock.patch.object(vm, "kwin_eval", return_value='{"x":1000,"y":300}'):
            self.assertEqual(vm.cursor(), (1000, 300))

    def test_nothing_printed_is_an_error(self):
        with mock.patch.object(vm, "kwin_script"), mock.patch.object(vm, "in_session", return_value=""), \
                mock.patch.object(vm, "wait_until", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "printed nothing"):
                vm.kwin_eval("1")


if __name__ == "__main__":
    unittest.main()
