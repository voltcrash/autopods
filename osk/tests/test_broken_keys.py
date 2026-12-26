"""Exercise the generator without accessing input devices or a running daemon."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


GENERATOR = Path(__file__).resolve().parents[1] / "broken-keys.py"
DEVICE = "0001:0002:1234ABCD"


def generate(*args):
    return subprocess.run([sys.executable, GENERATOR, *args], text=True, capture_output=True)


class BrokenKeys(unittest.TestCase):
    def test_defaults(self):
        result = generate(DEVICE)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, """[ids]
k:0001:0002:1234abcd

[main]
capslock = overload(broken, capslock)

[broken]
k = j
i = u
comma = m
8 = 7
h = left
minus = equal
""")

    def test_replace(self):
        result = generate("0001:0002", "--hold", "space", "--no-tap",
                          "--map", "a:left", "--map", "s:right")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.split("[main]\n")[1],
                         "space = layer(broken)\n\n[broken]\na = left\ns = right\n")

    def test_invalid_input_emits_nothing(self):
        for args in [[], ["*"], [DEVICE + "\n*"], [DEVICE, "--hold", "k"],
                     [DEVICE, "--map", "a:b", "--map", "a:c"],
                     [DEVICE, "--map", "k:command(foo)"], [DEVICE, "--map", "x"]]:
            with self.subTest(args=args):
                result = generate(*args)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")


@unittest.skipUnless(os.environ.get("KEYD_TEST_IO"), "set KEYD_TEST_IO to keyd's bin/test-io")
class KeydEvents(unittest.TestCase):
    def test_events(self):
        # keyd test-io takes one input block and one expected output block per file.
        cases = [
            ("capslock", "capslock"),
            ("k i , 8 h -", "k i , 8 h -"),
            ("+capslock k i , 8 h - a -capslock k", "j u m 7 left = a k"),
            ("+capslock +shift - -shift -capslock", "+shift = -shift"),
            ("+control +capslock h -capslock -control", "+control left -control"),
            ("+capslock +k -capslock a -k k", "+j a -j k"),
        ]

        def events(sequence):
            lines = []
            for key in sequence.split():
                if len(key) > 1 and key[0] in "+-":
                    lines.append(key[1:] + (" down" if key[0] == "+" else " up"))
                else:
                    lines.extend([key + " down", key + " up"])
            return "\n".join(lines) + "\n"

        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "osk.conf"
            config.write_text(generate(DEVICE).stdout)
            for source, expected in cases:
                with self.subTest(source=source):
                    trace = Path(directory) / "input.t"
                    trace.write_text(events(source) + "\n" + events(expected))
                    subprocess.run([os.environ["KEYD_TEST_IO"], config, trace], check=True)


if __name__ == "__main__":
    unittest.main()
