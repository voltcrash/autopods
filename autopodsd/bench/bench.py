#!/usr/bin/env python3
"""Measures two builds of the helper side by side in the fake world of world.py.

    bench/bench.py rust=<autopodsd> blood=<autopodsd> [--json results.json]

Takes about a minute. Prints a Markdown table. Needs `hyperfine` and a systemd user session. On a machine
with slow and fast cores, run it under `taskset` on the fast ones.
"""

import json
import os
import statistics
import subprocess
import sys
import tempfile
import time

from world import World

ROUNDS = 5
IDLE_SECONDS = 24
# Two reports that differ, so each packet makes the helper print a new state line.
FLIP = [bytes.fromhex("0400040009002e%02x000000" % n) for n in (10, 90)]
REPORT = [
    b"\x04\x00\x04\x00\x1d\x00" + bytes(6) + b"Test Pods\0A3063\0Apple Inc.\0SERIAL\x005E133\x005E133\0",
    bytes.fromhex("040004000400" "0302015a020104014e02010801400201"),
    bytes.fromhex("0400040009000d02000000"),
    bytes.fromhex("0400040009002801000000"),
]


def hyperfine(command, env, runs):
    with tempfile.NamedTemporaryFile(suffix=".json") as f:
        subprocess.run(["hyperfine", "-N", "--warmup", "50", "--runs", str(runs), "--export-json", f.name, command], env=env, check=True, capture_output=True)
        return json.load(open(f.name))["results"][0]["median"] * 1e3


def cpu(pid):
    """Seconds of CPU used by the helper's scope: all its threads, and the processes it ran."""
    scope = open("/proc/%d/cgroup" % pid).read().strip().split("::", 1)[1]
    for line in open("/sys/fs/cgroup" + scope + "/cpu.stat"):
        if line.startswith("usage_usec"):
            return int(line.split()[1]) / 1e6


def switches(pid):
    total = 0
    for t in os.listdir("/proc/%d/task" % pid):
        for line in open("/proc/%d/task/%s/status" % (pid, t)):
            if "ctxt_switches" in line:
                total += int(line.split()[1])
    return total


def memory(pid):
    m = {}
    for line in open("/proc/%d/smaps_rollup" % pid):
        parts = line.split()
        if parts[0] in ("Rss:", "Pss:", "Private_Dirty:"):
            m[parts[0][:-1]] = int(parts[1]) / 1024
    m["threads"] = len(os.listdir("/proc/%d/task" % pid))
    return m


def started(binary, connected):
    w = World(binary)
    w.on_loop(w.pipewire.furnish)
    w.on_loop(w.pipewire.pods_device, 1, "aac")
    w.bluez.device["Connected"] = connected
    w.start(scope=True)
    if connected:
        w.wait("connection", lambda w: w.state().get("connected") and w.state()["audio"])
        for p in REPORT:
            w.on_loop(w.pods.send, p)
        w.wait("report", lambda w: w.state()["settings"].get("conversation_awareness"))
    else:
        w.wait("state", lambda w: w.state().get("status") == "no_device")
    return w


def idle(worlds, results):
    """CPU, wake-ups and memory while nothing happens, for all helpers at once."""
    time.sleep(3)
    before = [(cpu(w.process.pid), switches(w.process.pid)) for _, _, w in worlds]
    time.sleep(IDLE_SECONDS)
    for (name, prefix, w), (used, switched) in zip(worlds, before):
        pid, r = w.process.pid, results[name]
        r[prefix + "_cpu_ms_per_min"] = (cpu(pid) - used) * 1e3 * 60 / IDLE_SECONDS
        r[prefix + "_wakeups_per_min"] = (switches(pid) - switched) * 60 / IDLE_SECONDS
        for key, value in memory(pid).items():
            r[prefix + "_" + key.lower()] = value


def packets(w, n=2000):
    """(CPU, time until the new state line is out) in microseconds, for a packet that changes the state."""
    pid, times = w.process.pid, []
    before = cpu(pid)
    for i in range(n):
        seen = len(w.lines)
        start = time.perf_counter()
        w.pods.conn.send(FLIP[i % 2])
        with w.lock:
            w.lock.wait_for(lambda: len(w.lines) > seen, 5)
        times.append(time.perf_counter() - start)
    return (cpu(pid) - before) / n * 1e6, statistics.median(times) * 1e6


def requests(w, n=2000):
    """(CPU, round trip) in microseconds, for a `status` request on the control socket."""
    pid, times = w.process.pid, []
    before = cpu(pid)
    for _ in range(n):
        start = time.perf_counter()
        w.request('{"cmd":"status"}\n')
        times.append(time.perf_counter() - start)
    return (cpu(pid) - before) / n * 1e6, statistics.median(times) * 1e6


LOAD = ("packet_cpu_us", "packet_latency_us", "request_cpu_us", "request_latency_us", "client_ms", "startup_ms")


def measure(binaries):
    results = {name: {"size_kb": os.path.getsize(path) / 1024} for name, path in binaries.items()}
    worlds = [(name, prefix, started(path, prefix == "connected")) for prefix in ("waiting", "connected") for name, path in binaries.items()]
    idle(worlds, results)
    connected = {name: w for name, prefix, w in worlds if prefix == "connected"}
    for _, prefix, w in worlds:
        if prefix == "waiting":
            w.close()
    samples = {name: [] for name in connected}
    for _ in range(ROUNDS):
        for name, w in connected.items():
            samples[name].append((*packets(w), *requests(w), hyperfine(w.binary + " status", w.base_env, 200), hyperfine(w.binary + " help", w.base_env, 300)))
    for name, w in connected.items():
        for key, column in zip(LOAD, zip(*samples[name])):
            results[name][key] = statistics.median(column)
            results[name][key + "_range"] = [min(column), max(column)]
        results[name]["rss_after_load"] = memory(w.process.pid)["Rss"]
        w.close()
    return results


ROWS = [
    ("Binary size", "size_kb", "{:.0f} KB"),
    ("Start and exit (`autopodsd help`)", "startup_ms", "{:.2f} ms"),
    ("One client command (`autopodsd status`)", "client_ms", "{:.2f} ms"),
    ("Memory while connected (RSS)", "connected_rss", "{:.1f} MB"),
    ("Memory of its own while connected (dirty)", "connected_private_dirty", "{:.1f} MB"),
    ("Memory after the load below (RSS)", "rss_after_load", "{:.1f} MB"),
    ("Threads", "connected_threads", "{:.0f}"),
    ("CPU per idle minute, no AirPods", "waiting_cpu_ms_per_min", "{:.1f} ms"),
    ("CPU per idle minute, connected", "connected_cpu_ms_per_min", "{:.1f} ms"),
    ("Wake-ups per idle minute, connected", "connected_wakeups_per_min", "{:.0f}"),
    ("AirPods packet to printed state line", "packet_latency_us", "{:.0f} µs"),
    ("CPU per packet that changes the state", "packet_cpu_us", "{:.1f} µs"),
    ("CPU per `status` request", "request_cpu_us", "{:.1f} µs"),
    ("`status` request, round trip", "request_latency_us", "{:.0f} µs"),
]


def main():
    args = [a for a in sys.argv[1:] if "=" in a]
    binaries = dict(a.split("=", 1) for a in args)
    results = measure(binaries)
    names = list(binaries)
    print("| | %s | %s ÷ %s |" % (" | ".join(n.capitalize() for n in names), names[-1].capitalize(), names[0].capitalize()))
    print("|---" * (len(names) + 2) + "|")
    for label, key, form in ROWS:
        values = [results[n][key] for n in names]
        print("| %s | %s | %.2f |" % (label, " | ".join(form.format(v) for v in values), values[-1] / values[0] if values[0] else 0))
    if "--json" in sys.argv:
        json.dump(results, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)


if __name__ == "__main__":
    main()
