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
    # The capture uses output-local points. Don't guess a global origin.
    output, = [o for o in query("outputs") if o["enabled"]]
    if output["position"] != {"x": 0, "y": 0}:
        return None
    for layer in query("layers"):
        if (layer["mapped"] and layer["layer"] in ("overlay", "top")
                and layer["pid"] != os.getppid() and contains(layer, x, y)):
            return None
    window, = [w for w in query("windows") if w["visible"] and contains(w, x, y)]
    if window["focused"] and window["pid"] > 0 and window["output"] == output["name"]:
        return window
    return None
