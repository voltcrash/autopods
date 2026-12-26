#!/usr/bin/env python3
"""Lightweight reliability, size, startup-latency, and memory regression checks for look-up."""
import argparse
import py_compile
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BINARY = ROOT / "look-up"
DICTIONARY = ROOT / "dictionary.txt"

MAX_BINARY_MB = 5.0
MAX_HELP_MS = 150.0
MAX_HELP_RSS_MB = 8.0


def measure_help():
    """Run `./look-up help` and return (elapsed_ms, peak_rss_mb_or_none)."""
    start = time.monotonic()
    time_bin = Path("/usr/bin/time")
    if time_bin.exists():
        proc = subprocess.run(
            [str(time_bin), "-f", "%M", str(BINARY), "help"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        elapsed_ms = (time.monotonic() - start) * 1000.0
        if proc.returncode != 0:
            raise RuntimeError(f"./look-up help exited with status {proc.returncode}")
        lines = [line.strip() for line in proc.stderr.splitlines() if line.strip()]
        rss_mb = int(lines[-1]) / 1024.0 if lines and lines[-1].isdigit() else None
        return elapsed_ms, rss_mb
    proc = subprocess.run(
        [str(BINARY), "help"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    elapsed_ms = (time.monotonic() - start) * 1000.0
    if proc.returncode != 0:
        raise RuntimeError(f"./look-up help exited with status {proc.returncode}")
    return elapsed_ms, None


def check_python_helpers():
    for rel in ("accessible.py", "hard-press/calibrate.py", "hard-press/hard-press-settings"):
        py_compile.compile(str(ROOT / rel), doraise=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if thresholds are exceeded")
    args = parser.parse_args()

    if not BINARY.exists():
        sys.exit(f"bench: {BINARY} not found; run ./build.sh first")

    size_mb = BINARY.stat().st_size / (1024.0 * 1024.0)
    runs = [measure_help() for _ in range(5)]
    median_ms = sorted(r[0] for r in runs)[len(runs) // 2]
    rss_samples = [r[1] for r in runs if r[1] is not None]
    max_rss_mb = max(rss_samples) if rss_samples else None
    check_python_helpers()

    print(f"binary size:   {size_mb:.2f} MB (limit {MAX_BINARY_MB:.1f} MB)")
    print(f"cold help:     {median_ms:.1f} ms median (limit {MAX_HELP_MS:.0f} ms)")
    if max_rss_mb is not None:
        print(f"peak RSS:      {max_rss_mb:.2f} MB (limit {MAX_HELP_RSS_MB:.1f} MB)")
    else:
        print("peak RSS:      skipped (/usr/bin/time not installed)")
    if DICTIONARY.exists():
        dict_mb = DICTIONARY.stat().st_size / (1024.0 * 1024.0)
        print(f"dictionary:    {dict_mb:.2f} MB")
    print("python syntax: ok")

    if args.check:
        failures = []
        if size_mb > MAX_BINARY_MB:
            failures.append(f"binary size {size_mb:.2f} MB > {MAX_BINARY_MB:.1f} MB")
        if median_ms > MAX_HELP_MS:
            failures.append(f"cold help {median_ms:.1f} ms > {MAX_HELP_MS:.0f} ms")
        if max_rss_mb is not None and max_rss_mb > MAX_HELP_RSS_MB:
            failures.append(f"peak RSS {max_rss_mb:.2f} MB > {MAX_HELP_RSS_MB:.1f} MB")
        if failures:
            sys.exit("bench: regression detected: " + "; ".join(failures))


if __name__ == "__main__":
    main()
