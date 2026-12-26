"""Exercise the generator without accessing input devices or a running daemon."""

from pathlib import Path
import subprocess
import sys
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


if __name__ == "__main__":
    unittest.main()
