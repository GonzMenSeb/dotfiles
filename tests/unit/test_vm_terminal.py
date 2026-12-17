import json
import unittest
from unittest import mock

from tests.vm import terminal


class Command(unittest.TestCase):
    def test_capture_quotes_what_the_guest_shell_would_eat(self):
        reply = mock.Mock(stdout=json.dumps({"exit": 0, "snapshots": []}))
        with mock.patch.object(terminal.vm, "ssh", return_value=reply) as ssh:
            terminal.capture(["htop"], 128, 40, sends=[(4.5, r"\e[B")], snapshots=[3.0], timeout=10)
        command = ssh.call_args.args[0]
        self.assertIn(r"--send '4.5:\e[B'", command)
        self.assertIn("--env TERM=xterm-ghostty", command)
        self.assertTrue(command.endswith("-- htop"))


class Sections(unittest.TestCase):
    OUTPUT = ("ichor: system part\n61-ghostty\n  ok       a\n  took     12 ms\n68-monitors\n  ok       b\n  changed  c\n  took     340 ms\n"
              "69-graphs\n  ok       d\n  took     5 ms\nichor: system changed=1 ok=3 in 0.4s\n")

    def test_only_the_named_steps_lines(self):
        self.assertEqual(terminal.section(self.OUTPUT, "68-monitors"), ["  ok       b", "  changed  c"])
        self.assertEqual(terminal.section(self.OUTPUT, "70-none"), [])


if __name__ == "__main__":
    unittest.main()
