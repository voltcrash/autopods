"""Short-lived AT-SPI point query. No result means use the captured pixels."""
import json
import os
import re
import subprocess
import sys


def query(topic):
    return json.loads(subprocess.check_output(["umbriel", topic, "--json"]))


def contains(rect, x, y):
    return (rect["x"] <= x < rect["x"] + rect["w"] and
            rect["y"] <= y < rect["y"] + rect["h"])


def window_at(x, y):
    # Umbriel reports global logical points, including fractional-scale outputs.
    matches = []
    for output in query("outputs"):
        if not output["enabled"]:
            continue
        pos, size = output["position"], output["logical_size"]
        if (pos["x"] <= x < pos["x"] + size["width"] and
                pos["y"] <= y < pos["y"] + size["height"]):
            matches.append(output)
    output, = matches
    for layer in query("layers"):
        if (layer["mapped"] and layer["layer"] in ("overlay", "top")
                and layer["pid"] != os.getppid() and contains(layer, x, y)):
            return None
    candidates = []
    for w in query("windows"):
        if not w["visible"] or not contains(w, x, y):
            continue
        if w["output"] == output["name"]:
            candidates.append(w)
        elif w["floating"] or w["pinned"]:
            # Only ignore scrolled-off tiles. A float may cover the target.
            return None
    window, = candidates
    if window["focused"] and window["pid"] > 0:
        return window
    return None


def text_at(api, window, x, y):
    coords = api.CoordType.WINDOW
    app, = [a for a in api.get_desktop(0) if a.get_process_id() == window["pid"]]
    root, = [w for w in app if w.get_name() == window["title"]
             and w.get_state_set().contains(api.StateType.SHOWING)]
    bounds = root.get_extents(coords)
    if (bounds.width, bounds.height) != (window["w"], window["h"]):
        return
    x, y = x - window["x"], y - window["y"]
    node = root
    for _ in range(16):
        if node.get_role() == api.Role.PASSWORD_TEXT:
            return
        child = node.get_accessible_at_point(x, y, coords)
        if not child or child == node:
            break
        node = child
    else:
        return
    parent = node.get_parent()
    if parent and parent.get_role() == api.Role.PASSWORD_TEXT:
        return
    if "Text" not in node.get_interfaces() or not node.get_state_set().contains(api.StateType.SHOWING):
        return
    offset = node.get_offset_at_point(x, y, coords)
    if offset < 0:
        return
    word = node.get_string_at_offset(offset, api.TextGranularity.WORD)
    line = node.get_string_at_offset(offset, api.TextGranularity.LINE)
    if not (line.start_offset <= word.start_offset <= offset < word.end_offset <= line.end_offset):
        return
    if not word.content.strip() or len(line.content) > 1024:
        return
    # Preserve punctuation inside URLs and identifiers. Return screen boxes in
    # the same TSV columns as the OCR reader so both paths share hit testing.
    # GTK measures between character starts. Its one-character ranges and
    # character extents are empty, even for the last glyph on a line.
    probe = node.get_range_extents(offset, offset + 1, coords)
    extra = 1 if probe.width == 0 and node.get_character_extents(offset, coords).width == 0 else 0
    rows = []
    hit = False
    for token in re.finditer(r"\S+", line.content):
        start = line.start_offset + token.start()
        end = line.start_offset + token.end()
        box = node.get_range_extents(start, end + extra, coords)
        if box.width <= 0 or box.height <= 0:
            return
        if start <= offset < end:
            hit = box.x <= x < box.x + box.width and box.y <= y < box.y + box.height
        rows.append((5, 1, 1, 1, 1, len(rows) + 1, window["x"] + box.x,
                     window["y"] + box.y, box.width, box.height, 100, token.group()))
    if hit:
        for row in rows:
            print(*row, sep="\t")


def main():
    x, y = map(int, sys.argv[1:])
    window = window_at(x, y)
    if not window:
        return
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi, Gio, GLib
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        enabled = bus.call_sync("org.a11y.Bus", "/org/a11y/bus", "org.freedesktop.DBus.Properties",
                                "Get", GLib.Variant("(ss)", ("org.a11y.Status", "IsEnabled")),
                                None, Gio.DBusCallFlags.NO_AUTO_START, 50, None)
        if enabled.unpack()[0]:
            text_at(Atspi, window, x, y)
    except GLib.Error:
        # The bus or accessible may disappear during a query.
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except (ImportError, ValueError, KeyError, OSError, subprocess.CalledProcessError):
        sys.exit(1)
