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


KEYS = set("abcdefghijklmnopqrstuvwxyz0123456789") | set("""
    capslock tab space enter backspace esc grave minus equal leftbrace rightbrace
    backslash semicolon apostrophe comma dot slash left right up down home end
    pageup pagedown insert delete
""".split()) | {f"f{i}" for i in range(1, 13)}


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
    parser.add_argument("--hold", choices=sorted(KEYS), default="capslock",
                        metavar="KEY", help="layer key (default: capslock)")
    parser.add_argument("--no-tap", action="store_true",
                        help="disable the layer key's normal tap action")
    parser.add_argument("--map", action="append", metavar="FROM:TO",
                        help="replace the defaults, repeat for each binding")
    parser.add_argument("--keys", action="version", version=" ".join(sorted(KEYS)),
                        help="list supported key names and exit")
    args = parser.parse_args()

    bindings = {}
    for pair in args.map or []:
        source, _, target = pair.partition(":")
        if source not in KEYS or target not in KEYS:
            parser.error("expected FROM:TO using names from --keys")
        if source in bindings:
            parser.error(f"duplicate binding for {source}")
        bindings[source] = target
    bindings = bindings or DEFAULTS
    if args.hold in bindings:
        parser.error("the layer key cannot also be a source key")
    print(render(args.device, args.hold, not args.no_tap, bindings))


if __name__ == "__main__":
    main()
