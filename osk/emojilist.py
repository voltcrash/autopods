#!/usr/bin/env python3
"""Writes app/src/emoji.blood, the emoji of the picker: ./emojilist.py emoji-test.txt

The list comes from Unicode, under the Unicode License v3 (https://www.unicode.org/license.txt):
https://unicode.org/Public/emoji/latest/emoji-test.txt
"""
import pathlib
import re
import sys
import textwrap

NEWEST = 16  # the version of Unicode's emoji that most fonts have by now
TONES = range(0x1F3FB, 0x1F400)
STYLE = 0xFE0F  # asks for the colourful form
SHAKE = 0x1F91D  # between two people, a handshake takes no tone of its own
NAMES = {
    "Smileys & Emotion": "SMILEYS", "People & Body": "PEOPLE", "Animals & Nature": "NATURE", "Food & Drink": "FOOD",
    "Travel & Places": "TRAVEL", "Activities": "ACTIVITIES", "Objects": "OBJECTS", "Symbols": "SIGNS", "Flags": "FLAGS",
}

group, found = "", []
for line in open(sys.argv[1], encoding="utf-8"):
    if line.startswith("# group: "):
        group = line[9:].strip()
    if match := re.match(r"([0-9A-F ]+?)\s*; fully-qualified\s*# \S+ E([\d.]+)", line):
        found.append((group, tuple(int(c, 16) for c in match[1].split()), float(match[2])))
every = {codes for _, codes, version in found if version <= NEWEST}
# What a tone can follow.
skin = {codes[i - 1] for codes in every for i in range(1, len(codes)) if codes[i] in TONES}


def places(codes):
    """The emoji with a ^ wherever a tone goes, if it can have one."""
    out = []
    for code in codes:
        out.append(code)
        if code in skin and not (code == SHAKE and len(codes) > 1):
            out.append("^")
    # The tone takes the place of the style.
    toned = tuple(TONES[0] if c == "^" else c for i, c in enumerate(out) if not (c == STYLE and out[i - 1] == "^"))
    return out if toned in every else codes


out = """/// The emoji, in Unicode's order. A ^ is where a skin tone goes, in place of the U+FE0F that may follow it.
///
/// Made by emojilist.py from Unicode's emoji-test.txt, © Unicode, Inc., https://www.unicode.org/license.txt.
namespace emoji
"""
for name, const in NAMES.items():
    words = ["".join(c if c == "^" else chr(c) for c in places(codes)) for g, codes, _ in found
             if g == name and codes in every and not set(codes) & set(TONES)]
    text = textwrap.fill(" ".join(words), 120, initial_indent="    ", subsequent_indent="    ", break_long_words=False, break_on_hyphens=False)
    out += f'\npub const {const}: str = """\n{text}\n    """\n'
(pathlib.Path(__file__).parent / "app/src/emoji.blood").write_text(out, encoding="utf-8")
