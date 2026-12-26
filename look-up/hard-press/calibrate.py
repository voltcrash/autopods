"""Suggest a pressure preset from five ordinary and five intentional hard clicks."""
import os
import statistics
import struct
import sys
import time
from select import select


def recommend(light, hard):
    if max(light) >= min(hard):
        raise ValueError("Pressures overlap. Repeat with more distinct clicks.")
    midpoint = (statistics.median(light) + statistics.median(hard)) / 2
    choices = {420: "light", 500: "medium", 700: "firm"}
    valid = [p for p in choices if max(light) < p <= min(hard)]
    if not valid:
        raise ValueError("No preset separates these clicks. Keep the current setting.")
    return choices[min(valid, key=lambda p: abs(p - midpoint))]


def samples(fd, kind):
    print(f"Make five {kind} clicks with one finger. Release fully each time.", flush=True)
    peaks = []
    pressure = 0
    peak = None
    end = time.monotonic() + 60
    event = struct.Struct("@llHHi")
    while len(peaks) < 5:
        if not select([fd], [], [], max(0, end - time.monotonic()))[0]:
            raise ValueError("Timed out. Stop filter mode before calibration.")
        _, _, typ, code, value = event.unpack(os.read(fd, event.size))
        if (typ, code) == (0, 3):
            raise ValueError("Missed input. Please retry.")
        if (typ, code) == (3, 0x3a):  # ABS_MT_PRESSURE, as in the helper
            pressure = value
            if peak is not None:
                peak = max(pressure, peak)
        if (typ, code) == (1, 272):
            if value:
                peak = pressure
            elif peak is not None:
                peaks.append(peak)
                print(f"{len(peaks)} of 5, peak {peak}", flush=True)
                peak = None
    return peaks


if __name__ == "__main__":
    try:
        pad = os.open("/dev/hardpress/trackpad", os.O_RDONLY)
        print("Suggested preset", recommend(samples(pad, "ordinary"), samples(pad, "hard")))
    except (OSError, ValueError) as error:
        sys.exit(str(error))
