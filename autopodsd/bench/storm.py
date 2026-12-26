#!/usr/bin/env python3
"""Puts the helper through random trouble with fake AirPods, and checks that it gets over it.

    bench/storm.py <autopodsd> [--seed N] [--runs N] [--seconds N]

Each round does a few things that go wrong in real life, or worse: damaged packets, a Bluetooth
service that hangs or restarts, AirPods that come and go, PipeWire restarting, clients that
misbehave, a frozen computer. Then everything works again, and the helper has to show within a few
seconds how things really are. When someone asked it to connect or release the AirPods last, that is
also how things have to be. On the way it may not crash, claim what was never true, keep a client
waiting, leak files or memory, or keep the processor busy.

The runs go side by side, each with a seed of its own. A failure prints its seed and what happened.
"""

import argparse
import json
import os
import random
import signal
import socket
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import dbus
import dbus.lowlevel

from compare import ENC, IRK, SETTINGS, VALUES, case_broadcast, metadata, packet, private_address, random_packet
from gi.repository import GLib
from world import ADAPTER, ADDRESS, DEVICE, PROPERTIES, FakeBlueZ, FakePods, World, pod

ASK_STATE = bytes.fromhex("040004000f00ffffffff")
ASK_KEYS = bytes.fromhex("0400040030000500")
KEYS = packet("3100", "02 01001000 " + IRK.hex() + " 04001000 " + ENC.hex())
CONTROL = bytes.fromhex("040004000900")
MODES = {1: "off", 2: "anc", 3: "transparency", 4: "adaptive"}
EARS = ["in", "out", "case"]
STATUSES = {"starting", "no_device", "bluetooth_off", "connecting", "connected", "error"}
# How soon the helper has to show how things are, and how soon after BlueZ or the AirPods didn't
# answer: it gives them time, and waits a while before it bothers them again.
RECOVERS = 8
RECOVERS_FROM_SILENCE = 20
# How often it may wake up in a second with nothing to do. Something may still be settling; a loop that
# never waits wakes up 100 times.
WAKES = 30
# The longest a client may have to wait for its answer: for two others that say nothing, and for a
# channel that opens.
PATIENCE = 3.5


class Failed(Exception):
    pass


class Pods(FakePods):
    """AirPods that know how they are, and tell whoever asks."""

    def __init__(self, directory, log):
        super().__init__(directory, log)
        self.controls = {0x0D: b"\2\0\0\0", 0x1A: b"\x0e\0\0\0", 0x1B: b"\1\0\0\0", 0x2E: b"\x32\0\0\0"}
        self.levels = [90, 80, 70]  # right, left, case
        self.ears = [0, 0]  # the first one is the bud in charge
        self.swapped = False
        self.silent = False
        self.bluez = None

    def accept(self, *_):
        super().accept()
        # The channel ends with the link, also one that was just being opened.
        if not self.bluez.device["Connected"]:
            self.leave()
        return True

    def say(self, *packets):
        for p in packets:
            try:
                if self.conn:
                    self.conn.send(p, socket.MSG_DONTWAIT)
            except OSError:
                pass

    def report(self):
        right, left, case = self.levels
        # The bud in charge comes first.
        buds = ["0201%02x0201" % right, "0401%02x0201" % left]
        self.say(
            metadata("Storm Pods"),
            packet("0400", "03 " + "".join(buds[::-1] if self.swapped else buds) + "0801%02x0201" % case),
            packet("0600", "%02x%02x" % tuple(self.ears)),
            *(CONTROL + bytes([i]) + v for i, v in self.controls.items()),
        )

    def heard(self, data):
        if self.silent:
            return
        if data == ASK_STATE:
            self.report()
        elif data == ASK_KEYS:
            self.say(KEYS)
        elif data.startswith(CONTROL) and len(data) >= 11:
            self.controls[data[6]] = data[7:11]
            self.say(data)

    def leave(self):
        if self.conn:
            self.hang_up()


class BlueZ(FakeBlueZ):
    """BlueZ on a bad day: `trouble` says what happens to the next calls."""

    def __init__(self, address, log):
        super().__init__(address, log)
        self.trouble = []
        self.pods = None
        # How many seconds a connect takes, and the one under way.
        self.slow = 0
        self.connecting = None
        # The link that turns up after all: there is only one.
        self.late = 0

    def connect(self, on):
        self.log("pods", "connected" if on else "disconnected")
        self.unlink()
        if not on and self.pods:
            self.pods.leave()
        super().connect(on)

    def finish(self, msg):
        if self.connecting is msg:
            self.connecting = None
            self.connect(True)
            self.reply(msg)
        return False

    def disconnect(self, msg):
        """As BlueZ does it: a disconnect only cancels the request to connect. The AirPods may turn up
        connected a second later all the same."""
        connecting, self.connecting = self.connecting, None
        self.connect(False)
        self.reply(msg)
        if connecting:
            self.refuse(connecting, "org.bluez.Error.Failed", "br-connection-canceled")
            self.late = GLib.timeout_add(int(self.slow * 1000), self.turn_up)

    def turn_up(self):
        self.late = 0
        self.connect(True)
        return False

    def troubles(self, msg):
        """Whether the next trouble is for this call. Only a search is worth no answer."""
        return self.trouble and (self.trouble[-1] != "silent" or msg.get_member() == "GetManagedObjects")

    def on_message(self, bus, msg):
        if isinstance(msg, dbus.lowlevel.MethodCallMessage) and msg.get_destination() == "org.bluez" and self.troubles(msg):
            kind = self.trouble.pop()
            if msg.get_interface() == "org.bluez.Device1":
                kind = "refused"  # it answers calls about the AirPods in the end, whatever happens
            self.log("trouble", [kind, msg.get_member()])
            if kind == "silent":
                return dbus.lowlevel.HANDLER_RESULT_HANDLED
            if kind == "refused":
                self.refuse(msg, "org.bluez.Error.Failed", "br-connection-canceled")
                return dbus.lowlevel.HANDLER_RESULT_HANDLED
            if kind == "strange":
                self.reply(msg, {"a": dbus.Array([1, 2], signature="i")}, signature="a{sai}")
                return dbus.lowlevel.HANDLER_RESULT_HANDLED
        if isinstance(msg, dbus.lowlevel.MethodCallMessage) and msg.get_interface() == "org.bluez.Device1":
            if msg.get_member() == "Disconnect":
                self.log("bluez", ["Disconnect", msg.get_path()])
                self.disconnect(msg)
                return dbus.lowlevel.HANDLER_RESULT_HANDLED
            if msg.get_member() == "Connect" and self.slow and not self.device["Connected"]:
                self.log("bluez", ["Connect", msg.get_path()])
                self.connecting = msg
                GLib.timeout_add(int(self.slow * 1000), self.finish, msg)
                return dbus.lowlevel.HANDLER_RESULT_HANDLED
        return super().on_message(bus, msg)

    def strange_signal(self, rng):
        """A signal whose values have the wrong type, or none."""
        values = [dbus.String("yes"), dbus.Int32(1), dbus.Array([], signature="s"), dbus.Struct([1, "x"]), dbus.Boolean(True)]
        msg = dbus.lowlevel.SignalMessage(rng.choice([DEVICE, ADAPTER, "/", "/org/bluez/hci9/dev_x"]), PROPERTIES, "PropertiesChanged")
        kind = rng.randrange(3)
        if kind == 0:
            names = ("Connected", "Paired", "Powered", "ManufacturerData", "Alias")
            changed = {rng.choice(names): rng.choice(values) for _ in range(3)}
            msg.append("org.bluez.Device1", dbus.Dictionary(changed, signature="sv"), dbus.Array([], signature="s"), signature="sa{sv}as")
        elif kind == 1:
            msg.append(5, signature="i")
        self.bus.send_message(msg)

    def cut_off(self):
        """The link to the AirPods is gone at once, and so is one that was on its way."""
        connecting, self.connecting = self.connecting, None
        if connecting:
            self.refuse(connecting, "org.bluez.Error.Failed", "br-connection-canceled")
        self.unlink()
        self.pods.leave()
        self.device["Connected"] = False

    def unlink(self):
        if self.late:
            GLib.source_remove(self.late)
            self.late = 0

    def restart(self):
        """The Bluetooth service goes away and comes back. All it was doing is forgotten."""
        self.cut_off()
        self.bus.release_name("org.bluez")
        self.scanner = self.provider = None
        self.trouble = []

    def restarted(self):
        self.bus.request_name("org.bluez")


class Storm:
    def __init__(self, binary, seed, seconds):
        self.rng = random.Random(seed)
        self.end = time.monotonic() + seconds
        self.did = []
        self.checked = 0
        self.slowest = 0
        self.longest = 0
        # Since the last recovery: whether Bluetooth was off or looked like it, and whether someone
        # didn't answer.
        self.dark = self.silence = False
        self.seen = 0
        self.profile = "a2dp"
        self.deck = []
        self.w = w = World(binary, Pods, BlueZ)
        # The real one would talk to the real PipeWire.
        with open(w.dir + "/bin/pipewire", "w") as f:
            f.write("#!/bin/sh\nexec sleep 1000\n")
        os.chmod(w.dir + "/bin/pipewire", 0o755)
        w.bluez.pods, w.pods.bluez = w.pods, w.bluez
        w.env["ASAN_OPTIONS"] = "verify_asan_link_order=0"
        self.on(w.pipewire.pods_device, 1, "aac")
        w.bluez.device["Connected"] = True

    def on(self, f, *args):
        return self.w.on_loop(f, *args)

    # ── What goes wrong ──

    def damaged_packets(self):
        """What the AirPods never send, or not like this."""
        good = [packet("0400", "03 02015a0201 04014e0201 0801ff0401"), packet("0900", "0d 02000000"), metadata("Pods"),
                KEYS, packet("2e00", "01 00 02 00")]
        for _ in range(self.rng.randrange(1, 200)):
            kind = self.rng.randrange(3)
            if kind == 0:
                p = random_packet(self.rng)
            elif kind == 1:
                p = bytes.fromhex("04000400") + bytes([self.rng.randrange(0x60), 0]) + self.rng.randbytes(self.rng.choice([0, 1, 2, 7, 40, 600, 4000]))
            else:
                p = self.damage(self.rng.choice(good))
            if p:
                self.on(self.w.pods.say, p)

    def damage(self, data):
        data = bytearray(data)
        for _ in range(self.rng.randrange(1, 4)):
            data[self.rng.randrange(len(data))] = self.rng.choice([0, 1, 0x7F, 0x80, 0xFF, self.rng.randrange(256)])
        return bytes(data[: self.rng.choice([len(data), self.rng.randrange(len(data) + 1)])])

    def damaged_graph(self):
        """PipeWire messages that make no sense, about objects it knows."""
        pw = self.w.pipewire

        def send():
            for client in pw.clients:
                for _ in range(40):
                    size = self.rng.choice([0, 1, 7, 8, 16, 60, 300])
                    body = self.rng.randbytes(size) if self.rng.random() < 0.5 else pod(14, self.damage(pod(4, b"\1\0\0\0") * 6))
                    target = self.rng.choice([client["registry"] or 2, 1, 2, 3, 4, 5, 0xFFFFFFFF, *client["bound"]])
                    pw.send(client, target, self.rng.randrange(6), body)

        self.on(send)
        # Whatever it understood is wrong, so it has to start over.
        self.pipewire_restarts()

    def pipewire_restarts(self):
        pw = self.w.pipewire

        def drop():
            clients, pw.clients = pw.clients, []
            # What changes now, nobody gets told.
            self.switch_audio()
            pw.clients = clients
            for client in clients:
                client["conn"].shutdown(socket.SHUT_RDWR)

        self.on(drop)

    def switch_audio(self):
        """The AirPods get another profile, or PipeWire loses them."""
        self.profile = self.rng.choice(["a2dp", "headset", None, None])
        if self.profile:
            self.w.pipewire.pods_device(*{"a2dp": (1, "aac"), "headset": (4, "lc3_a127")}[self.profile])
        else:
            for i in (90, 91, 92):
                self.w.pipewire.remove(i)

    def audio_changes(self):
        self.on(self.switch_audio)

    def pods_vanish(self):
        self.on(self.w.bluez.connect, False)

    def pods_return(self):
        self.on(self.w.bluez.connect, True)

    def channel_drops(self):
        self.on(self.w.pods.leave)

    def pods_fall_silent(self):
        self.silence = True
        self.w.pods.silent = True

    def pods_change(self):
        pods = self.w.pods
        pods.levels = [self.rng.randrange(1, 101) for _ in range(3)]
        pods.swapped = self.rng.random() < 0.5
        pods.ears = [self.rng.choice([0, 0, 0, 1, 2]) for _ in range(2)]
        pods.controls[0x0D] = bytes([self.rng.choice(list(MODES)), 0, 0, 0])
        self.on(pods.report)

    def buds_swap(self):
        """The other bud takes charge, and nothing else changes."""
        pods = self.w.pods
        pods.swapped = not pods.swapped
        pods.ears.reverse()
        self.on(pods.report)

    def bluetooth_blinks(self):
        self.dark = True
        self.on(self.w.bluez.cut_off)
        self.on(self.w.bluez.power, False)
        self.rest()
        self.on(self.w.bluez.power, True)

    def bluez_restarts(self):
        self.dark = True
        self.on(self.w.bluez.restart)
        self.rest()
        self.on(self.w.bluez.restarted)

    def bluez_acts_up(self):
        self.w.bluez.trouble = [self.rng.choice(["silent", "refused", "strange"]) for _ in range(self.rng.randrange(1, 4))]

    def connects_get_slow(self):
        self.w.bluez.slow = self.rng.choice([0.3, 1, 2.5])

    def call_off(self):
        """A release while the AirPods are being connected."""
        self.pods_vanish()
        self.w.wait("disconnected", lambda w: not w.state()["connected"])
        self.connects_get_slow()
        self.ask(["reconnect"])
        time.sleep(self.rng.uniform(0, 1) * self.w.bluez.slow)
        return self.ask(["release"])

    def change_of_mind(self):
        """Someone presses the button again and again."""
        self.connects_get_slow()
        for _ in range(self.rng.randrange(1, 5)):
            self.ask([self.rng.choice(["reconnect", "release"])])
            self.rest()

    def bluez_hangs(self):
        """BlueZ doesn't answer the search for AirPods whose channel broke."""
        self.w.bluez.trouble = ["silent"]
        self.on(self.w.pods.leave)
        # It searches after a second.
        until = time.monotonic() + 2
        while self.w.bluez.trouble and time.monotonic() < until:
            time.sleep(0.05)

    def strange_signals(self):
        for _ in range(20):
            self.on(self.w.bluez.strange_signal, self.rng)

    def broadcasts(self):
        for _ in range(30):
            data = case_broadcast(self.rng.randrange(128), self.rng.random() < 0.5)
            if self.rng.random() < 0.7:
                data = self.damage(data)
            address = private_address(*self.rng.randbytes(3)) if self.rng.random() < 0.7 else "11:22:33:44:55:66"
            self.on(self.w.bluez.broadcast, address, data)

    def commands(self):
        for _ in range(self.rng.randrange(1, 8)):
            words = self.rng.choice([
                ["release"], ["reconnect"], ["locate", "5"], ["watch"], ["cycle"], ["heart_rate"], ["audio"], ["settings"], ["rename", "é" * self.rng.randrange(20)],
                ["mode", self.rng.choice(list(MODES.values()))], ["set", self.rng.choice(SETTINGS), self.rng.choice(VALUES)],
                ["audio", "mic", self.rng.choice(["airpods", "computer", "headset"])], ["audio", "profile", self.rng.choice(["a2dp", "headset"])],
                ["audio", "revive"], ["nonsense", "\0"], [],
            ])
            self.ask(words)

    def rude_clients(self):
        """Clients that send nonsense, too much or nothing, and leave whenever they like."""
        path = self.w.dir + "/autopods/control.sock"
        for _ in range(self.rng.randrange(1, 6)):
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.settimeout(2)
            try:
                s.connect(path)
                s.sendall(self.rng.choice([b"", b"\n", b"\xff\xfe\n", b'{"cmd":', b"[" * 5000 + b"\n", b"x" * 70000 + b"\n", b'{"cmd":"status"}\n', self.rng.randbytes(300)]))
                if self.rng.random() < 0.3:
                    s.recv(100)
            except OSError:
                pass
            s.close()

    def slow_clients(self):
        """Clients that connect and say nothing hold nobody up for long."""
        idle = []
        for _ in range(2):
            idle.append(socket.socket(socket.AF_UNIX, socket.SOCK_STREAM))
            idle[-1].connect(self.w.dir + "/autopods/control.sock")
        self.ask(["status"])
        for s in idle:
            s.close()

    def computer_freezes(self):
        self.w.process.send_signal(signal.SIGSTOP)
        self.rest()
        self.pods_change()
        self.w.process.send_signal(signal.SIGCONT)

    # ── What has to hold ──

    def rest(self):
        time.sleep(self.rng.choice([0, 0.02, 0.1, 0.3, 0.8]))

    def ask(self, words):
        request = {"cmd": words[0], "args": words[1:]} if words else {}
        began = time.monotonic()
        reply = json.loads(self.w.request(json.dumps(request) + "\n"))
        self.w.log("asked", "%s: %s" % (" ".join(words), reply.get("error", "ok")))
        self.longest = max(self.longest, time.monotonic() - began)
        if self.longest > PATIENCE:
            raise Failed("answered %s after %.1f s" % (words, self.longest))
        if not isinstance(reply.get("ok"), bool):
            raise Failed("answered %s with %s" % (words, reply))
        return reply

    def alive(self):
        code = self.w.process.poll()
        if code is not None:
            raise Failed("the helper ended with %s" % code)

    def check_lines(self):
        """Every state printed so far makes sense."""
        lines = self.w.lines
        while self.checked < len(lines):
            line = lines[self.checked]
            self.checked += 1
            try:
                s = json.loads(line)
                assert s["type"] == "state" and s["status"] in STATUSES
                assert not s["connected"] or s["status"] == "connected"
                assert s["bluetooth"] or self.dark, "Bluetooth was never off"
                for part in s.get("battery", {}).values():
                    assert part["level"] is None or 0 <= part["level"] <= 255
                assert set(s.get("ear", {}).values()) <= {"in", "out", "case", None}
            except (ValueError, KeyError, AssertionError) as e:
                raise Failed("printed a broken state (%r): %s" % (e, line[:500]))

    def wrong(self, s):
        """How `s` differs from how things are."""
        w = self.w
        first, second = ("left", "right") if w.pods.swapped else ("right", "left")
        want = {"bluetooth": True, "connected": bool(w.bluez.device["Connected"])}
        if want["connected"]:
            right, left, case = w.pods.levels
            want.update({
                "status": "connected",
                "error": "",
                "battery": {"right": right, "left": left, "case": case},
                "ear": {first: EARS[w.pods.ears[0]], second: EARS[w.pods.ears[1]]},
                "mode": MODES.get(w.pods.controls[0x0D][0]),
                "profile": self.profile,
            })
        else:
            want["status"] = "no_device"
        got = dict(s)
        if s.get("connected"):
            got["battery"] = {k: v["level"] for k, v in s["battery"].items()}
            got["mode"] = s["settings"].get("listening_mode")
            got["profile"] = (s["audio"] or {}).get("profile")
        return ["%s is %s, not %s" % (k, got.get(k), v) for k, v in want.items() if got.get(k) != v]

    def calm(self):
        self.w.bluez.trouble = []
        self.w.pods.silent = False

    def recover(self):
        """Everything works again. The helper has to notice by itself."""
        w = self.w
        # Between two calls, so that all trouble there was is in the events.
        self.on(self.calm)
        # Someone asks for the AirPods, or sends them away, or they come and go by themselves.
        last = self.rng.choice(["reconnect", "release", "call off", "return", "drop", "vanish"])
        self.did.append(last)
        troubles = [v for c, v in w.events[self.seen :] if c == "trouble"]
        self.seen = len(w.events)
        # BlueZ only refuses to list its devices while it isn't there.
        self.dark |= any(t in (["refused", "GetManagedObjects"], ["strange", "GetManagedObjects"]) for t in troubles)
        self.silence |= any(t[0] == "silent" for t in troubles)
        w.log("trouble", "over: " + last)
        if last == "call off":
            wanted = False if self.call_off()["ok"] else None
        elif last in ("reconnect", "release"):
            # Before it knows them it can't release them, and says so.
            wanted = last == "reconnect" if self.ask([last])["ok"] else None
        else:
            wanted = None
            {"return": self.pods_return, "drop": self.channel_drops, "vanish": self.pods_vanish}[last]()
        # Old news doesn't count.
        self.pods_change()
        # A release may have to undo a connect that BlueZ still finishes.
        stays = w.bluez.slow + 1 if last in ("release", "call off") else 0.5
        soon = (RECOVERS_FROM_SILENCE if self.silence else RECOVERS) + stays
        began = time.monotonic()
        right_since = None
        while True:
            self.alive()
            now = time.monotonic()
            # Both what a client gets and what the shell was told last.
            wrong = self.wrong(self.ask(["status"])["state"]) or self.wrong(w.state())
            if wanted is not None and w.bluez.device["Connected"] != wanted:
                wrong.append("the AirPods are %s" % ("gone" if wanted else "here"))
            if wrong:
                right_since = None
            elif right_since is None:
                right_since = now
            elif now - right_since > stays:
                break
            if now - began > soon:
                raise Failed("after %d s: %s" % (soon, "; ".join(wrong) or "it keeps changing"))
            time.sleep(0.05)
        self.slowest = max(self.slowest, right_since - began)
        self.check_lines()
        self.dark = self.silence = False
        w.bluez.slow = 0

    def usage(self):
        """Open files, memory in MB, and how often it woke up."""
        pid = self.w.process.pid
        with open("/proc/%d/status" % pid) as f:
            status = dict(line.split(":", 1) for line in f)
        return len(os.listdir("/proc/%d/fd" % pid)), int(status["VmRSS"].split()[0]) / 1024, int(status["voluntary_ctxt_switches"])

    def draw(self, troubles):
        """The next trouble. All of them get their turn."""
        if not self.deck:
            self.deck = self.rng.sample(troubles, len(troubles))
        return self.deck.pop()

    def run(self):
        w = self.w
        w.start()
        w.wait("state", lambda w: w.lines)
        troubles = [self.damaged_packets, self.damaged_graph, self.pipewire_restarts, self.pods_vanish, self.pods_return, self.channel_drops,
                    self.pods_fall_silent, self.pods_change, self.bluetooth_blinks, self.bluez_restarts, self.bluez_acts_up, self.bluez_hangs, self.strange_signals,
                    self.broadcasts, self.commands, self.rude_clients, self.audio_changes, self.computer_freezes,
                    self.slow_clients, self.buds_swap, self.connects_get_slow, self.change_of_mind]
        self.recover()
        rounds, first = 0, None
        while time.monotonic() < self.end:
            rounds += 1
            self.did = []
            for trouble in [self.draw(troubles) for _ in range(self.rng.randrange(1, 6))]:
                self.did.append(trouble.__name__)
                self.w.log("trouble", trouble.__name__)
                trouble()
                self.rest()
                self.alive()
            self.recover()
            if rounds == 1:
                first = self.usage()
        self.did = ["quiet"]
        time.sleep(1)
        files, memory, before = self.usage()
        time.sleep(2)
        wakes = (self.usage()[2] - before) / 2
        if wakes > WAKES:
            raise Failed("wakes up %d times a second with nothing to do" % wakes)
        if first and files > first[0] + 4:
            raise Failed("%d open files, after %d in the beginning" % (files, first[0]))
        # AddressSanitizer keeps freed memory for a while.
        if first and memory > first[1] * 3:
            raise Failed("%.1f MB of memory, after %.1f MB in the beginning" % (memory, first[1]))
        self.did = ["quit"]
        self.ask(["quit"])
        if w.process.wait(10) != 0:
            raise Failed("quit with %d" % w.process.returncode)
        if os.path.exists(w.dir + "/autopods/control.sock"):
            raise Failed("left its socket behind")
        self.check_lines()
        return "%d rounds, %d states, at most %.1f s to recover and %.1f s to answer, %d files, %.1f MB" % (
            rounds, len(w.lines), self.slowest, self.longest, files, memory)


def one(binary, seed, seconds):
    """One run in this process. Returns whether all went well."""
    storm = Storm(binary, seed, seconds)
    try:
        print("seed %d: %s" % (seed, storm.run()))
        return True
    except (Failed, AssertionError, OSError, ValueError) as e:
        w = storm.w
        time.sleep(0.5)
        print("seed %d: FAILED after %s\n  %s: %s" % (seed, ", ".join(storm.did), type(e).__name__, e))
        # The packets are too many to read, and a search asks for the status all the time.
        told = [e for e in w.events if e[0] != "aap" and e != ("asked", "status: ok")]
        for channel, value in told[-60:]:
            print("    %-8s %s" % (channel, str(value)[:300]))
        for line in w.lines[-3:]:
            print("    state    " + line[:1500])
        return False
    finally:
        storm.w.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("binary")
    parser.add_argument("--seed", type=int, help="the first seed; random by default")
    parser.add_argument("--runs", type=int, default=4)
    parser.add_argument("--seconds", type=float, default=40)
    parser.add_argument("--one", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    seed = args.seed if args.seed is not None else random.randrange(1 << 30)
    if args.one:
        return 0 if one(args.binary, seed, args.seconds) else 1
    # A process each: the fakes share no state.
    command = [sys.executable, __file__, args.binary, "--one", "--seconds", str(args.seconds), "--seed"]
    with ThreadPoolExecutor(args.runs) as pool:
        runs = list(pool.map(lambda n: subprocess.run(command + [str(seed + n)], capture_output=True, text=True), range(args.runs)))
    for run in runs:
        print(run.stdout + run.stderr, end="")
    return 1 if any(run.returncode for run in runs) else 0


if __name__ == "__main__":
    sys.exit(main())
