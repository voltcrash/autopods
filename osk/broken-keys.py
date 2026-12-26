#!/usr/bin/env python3
"""Print a keyd configuration for one physical keyboard. Never apply it."""

import argparse
import re


DEFAULTS = {
    "k": "j",
    "i": "u",
    "comma": "m",
    "8": "7",
    "h": "left",
    "minus": "equal",
}


def keyboard_id(value):
    if not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{4}(:[0-9a-f]{8})?", value.lower()):
        raise argparse.ArgumentTypeError("expected a keyboard ID from keyd monitor")
    return value.lower()


def render(device, hold, tap, bindings):
    action = f"overload(broken, {hold})" if tap else "layer(broken)"
    lines = [
        "[ids]",
        f"k:{device}",
        "",
        "[main]",
        f"{hold} = {action}",
        "",
        "[broken]",
    ]
    lines.extend(f"{source} = {target}" for source, target in bindings.items())
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("device", type=keyboard_id, help="keyboard ID from keyd monitor")
    args = parser.parse_args()
    print(render(args.device, "capslock", True, DEFAULTS))


if __name__ == "__main__":
    main()
