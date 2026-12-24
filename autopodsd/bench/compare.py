#!/usr/bin/env python3
"""Runs two builds of the helper through the same day with fake AirPods and compares all they do:
state lines, AAP packets, BlueZ calls, wpctl calls, command output, log lines and saved files.

    bench/compare.py <one autopodsd> <another autopodsd>
"""

import difflib
import json
import os
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from world import ADDRESS, DEVICE, PROVIDER_ROOT, World

IRK = bytes.fromhex("112233445566778899aabbccddeef00f")
ENC = bytes.fromhex("a0b1c2d3e4f506172839" "4a5b6c7d8e9f")
SETTINGS = (
    "listening_mode allow_off listening_cycle conversation_awareness adaptive_strength one_bud_anc volume_swipe "
    "volume_swipe_speed tone_volume press_speed press_hold_duration hold_left hold_right adaptive_volume "
    "case_sounds ear_detection auto_connect mic_side end_call mute_call head_gestures sleep_detection nonsense"
).split()
VALUES = ["on", "off", "ON", "true", "1", "0", "50", "100", "101", "-1", "x", "", "anc", "transparency", "adaptive",
          "anc transparency", "off,anc", "anc anc", "slower", "default", "auto", "left", "siri", "noise_control", "é"]


def aes(key, block):
    r = subprocess.run(["openssl", "enc", "-aes-128-ecb", "-nopad", "-K", key.hex()], input=block, capture_output=True, check=True)
    return r.stdout


def private_address(a, b, c):
    prand = bytes([(a & 0x3F) | 0x40, b, c])
    h = aes(IRK[::-1], b"\0" * 13 + prand)[13:]
    return ":".join("%02X" % x for x in prand + h)


def case_broadcast(level, charging):
    plain = bytes([0, 0xDA, 0x4E, level | (0x80 if charging else 0)]) + b"\0" * 12
    head = bytes.fromhex("1002 0b1c 0719 012720 5379d5560005".replace(" ", ""))
    return head + aes(ENC, plain)


def packet(kind, body=""):
    return bytes.fromhex(("04000400" + kind + body).replace(" ", ""))


def metadata(name):
    return packet("1d00", "000000000000") + name.encode() + b"\0A3063\0Apple Inc.\0SERIAL\x005E133\x005E133\0"


def random_packet(rng):
    """A packet the AirPods could send, or something close to one."""
    kind = rng.choice(["0900", "0900", "0900", "0400", "0600", "1d00", "4b00", "3100", "1700", "ffff"])
    if kind == "0900":
        body = bytes([rng.randrange(0x40)]) + bytes(rng.choice([0, 1, 2, 3, 4, 10, 50, 100, 255]) for _ in range(rng.choice([4, 4, 4, 4, 2, 6])))
    elif kind == "0400":
        parts = [bytes([rng.choice([2, 4, 8, 1]), 1, rng.choice([0, 1, 50, 100, 127, 255]), rng.choice([0, 1, 2, 4]), 1]) for _ in range(rng.randrange(4))]
        body = bytes([rng.choice([len(parts), rng.randrange(5)])]) + b"".join(parts)
    elif kind == "0600":
        body = bytes(rng.randrange(4) for _ in range(rng.choice([2, 2, 2, 1])))
    elif kind == "4b00":
        body = bytes([2, 0, 1, rng.choice([1, 2, 3, 8, 9, 0])])
    elif kind == "1d00":
        body = bytes(6) + rng.choice([b"", b"Pods\0A\0", "Zoë’s Pods\0A3063\0Apple\0S\x001.2\0".encode(), b"\xff\xfeX\0", b" a \0", b"\0\0\0\0"])
    else:
        body = rng.randbytes(rng.randrange(40))
    data = bytes.fromhex("04000400" + kind) + body
    if rng.random() < 0.03:
        data = data[: rng.randrange(1, len(data) + 1)]
    if rng.random() < 0.03:
        data = rng.randbytes(1) + data[1:]
    return data


def day(binary):
    """One run. Returns everything observed as {channel: [line]}."""
    seen = {}
    w = World(binary)

    def note(channel, value):
        seen.setdefault(channel, []).append(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))

    def cli(*words):
        code, out, err = w.command(*words)
        note("commands", "$ autopodsd %s -> %d\n%s%s" % (" ".join(words), code, out, err))

    def ask(cmd, *args):
        reply = w.request(json.dumps({"cmd": cmd, "args": args}) + "\n")
        note("replies", "%s %s -> %s" % (cmd, list(args), reply.strip()))
        return reply

    def settled(label):
        """The state once the helper has nothing left to read."""
        w.request('{"cmd":"status"}\n')
        note("states", "%s: %s" % (label, w.request('{"cmd":"status"}\n').strip()))

    def send(*packets):
        for p in packets:
            w.on_loop(w.pods.send, p)

    def state(what, test, timeout=10):
        w.wait(what, lambda w: test(w.state()), timeout)
        note("printed", "%s: %s" % (what, w.lines[-1]))

    try:
        cli("status")  # nobody there yet
        w.on_loop(w.bluez.power, False)
        w.on_loop(w.pipewire.pods_device, 1, "aac")
        w.start()
        state("Bluetooth off", lambda s: s.get("status") == "bluetooth_off")
        cli("status")
        cli("mode", "anc")
        cli("reconnect")
        state("why it can't connect", lambda s: s["error"] and s["status"] != "connecting")
        w.on_loop(w.bluez.power, True)
        w.bluez.connect_error = "br-connection-page-timeout"
        cli("reconnect")
        state("out of reach", lambda s: "close" in s["error"])
        w.bluez.connect_error = None
        cli("reconnect")
        state("connected", lambda s: s.get("connected") and s.get("audio"))
        w.wait("handshake", lambda w: w.pods.received == 4)

        # The AirPods tell about themselves.
        send(metadata("Zoë’s Pods"), packet("0400", "03 02015a0201 04014e0201 0801ff0401"), packet("0600", "0000"))
        send(packet("0900", "0d 02000000"), packet("0900", "1a 0e000000"), packet("0900", "2e 32000000"))
        settled("introduced")
        w.wait("battery provider", lambda w: ("battery", "InterfacesAdded") in [(c, v[0]) for c, v in w.events])
        obj = PROVIDER_ROOT + "/" + DEVICE.rsplit("/", 1)[1]
        for path in ("/", "/org", "/org/noctalia", PROVIDER_ROOT, obj, "/elsewhere", "/org/noct"):
            note("provider", [path, w.on_loop(w.bluez.ask_provider, path, "org.freedesktop.DBus.Introspectable", "Introspect")])
        properties = "org.freedesktop.DBus.Properties"
        for args in (("Get", "org.bluez.BatteryProvider1", "Percentage"), ("Get", "org.bluez.BatteryProvider1", "Device"),
                     ("Get", "org.bluez.BatteryProvider1", "Source"), ("Get", "org.bluez.BatteryProvider1", "Nope"),
                     ("Get", "a.B", "Percentage"), ("GetAll", "org.bluez.BatteryProvider1"), ("GetAll", "a.B"), ("Set", "a.B", "c")):
            note("provider", [args, w.on_loop(w.bluez.ask_provider, obj, properties, *args)])
        note("provider", w.on_loop(w.bluez.ask_provider, PROVIDER_ROOT, "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"))
        send(packet("0400", "03 02014a0201 04014e0201 0801ff0401"))
        w.wait("new level", lambda w: any(c == "battery" and v[0] == "PropertiesChanged" for c, v in w.events))

        # Commands, typed and raw.
        for words in ("status", "audio", "settings", "mode Transparency", "mode", "cycle", "cycle", "set", "set volume_swipe",
                      "set conversation_awareness on", "set listening_cycle anc transparency", "cycle", "bogus", "help", "--help"):
            cli(*words.split())
        for name in SETTINGS:
            for value in VALUES:
                ask("set", name, value)
        settled("after every setting")
        for raw in (b"{}\n", b"[]\n", b'{"cmd":"status","args":5}\n', b'{"cmd":true}\n', b'{"cmd":null,"args":[1,2.5,null]}\n',
                    b'{"cmd":"set","args":["volume_swipe",true]}\n', b'{"cmd":"mode","args":[{"a":[1,"\\u00e9"]}]}\n'):
            note("replies", "%r -> %s" % (raw, w.request(raw)))
        note("replies", "nonsense works: %s" % json.loads(w.request(b"nonsense\n"))["ok"])  # the words differ

        # Audio.
        cli("audio", "profile", "headset")
        w.on_loop(w.pipewire.pods_device, 4, "lc3_a127")
        state("headset", lambda s: s["audio"] and s["audio"]["profile"] == "headset")
        w.on_loop(w.pipewire.node, 60, "running", {"node.name": "rec", "media.class": "Stream/Input/Audio", "application.name": "Recorder"})
        w.on_loop(w.pipewire.link, 61, 92, 60)
        state("recording", lambda s: s["audio"]["recording"] and s["audio"]["recording"][0]["mic"])
        cli("audio", "keep_quality", "on")
        w.on_loop(w.pipewire.set_metadata, 79, "bluetooth.autoswitch-to-headset-profile", "false")
        w.on_loop(w.pipewire.pods_device, 1, "aac")
        w.on_loop(w.pipewire.node, 60, "idle", {"node.name": "rec", "media.class": "Stream/Input/Audio", "application.name": "Recorder"})
        state("keeps quality", lambda s: s["audio"] and s["audio"]["profile"] == "a2dp" and s["audio"]["keep_quality"] and not s["audio"]["recording"])
        for words in ("keep_quality off", "profile a2dp", "profile", "profile x", "keep_quality maybe", "volume up"):
            cli("audio", *words.split())
        open(w.dir + "/wpctl.fail", "w").close()
        cli("audio", "keep_quality", "on")
        w.on_loop(w.pipewire.set_metadata, 70, "default.audio.source", None)
        w.on_loop(w.pipewire.remove, 90)
        state("no audio device", lambda s: s["audio"] is None)
        cli("audio")
        cli("audio", "profile", "a2dp")
        note("wpctl", open(w.dir + "/wpctl.log").read())

        # Names.
        cli("rename", "Desk", "Pods")
        cli("rename")
        cli("rename", "x" * 33)
        cli("rename", "’" * 10)
        w.wait("alias", lambda w: any(c == "bluez" and v[0] == "Set" and "’" in str(v) for c, v in w.events))
        settled("renamed")

        # The case, from broadcasts.
        send(packet("3100", "02 01001000 " + IRK.hex() + " 04001000 " + ENC.hex()), packet("0600", "0200"))
        w.wait("scan", lambda w: any(c == "scan" and v[0] == "started" for c, v in w.events))
        w.on_loop(w.bluez.broadcast, private_address(1, 2, 3), case_broadcast(54, True))
        state("case", lambda s: s["battery"]["case"]["level"] == 54)
        w.on_loop(w.bluez.broadcast, "11:22:33:44:55:66", case_broadcast(10, True))
        w.on_loop(w.bluez.broadcast, private_address(9, 9, 9), case_broadcast(53, False))
        state("case again", lambda s: s["battery"]["case"]["level"] == 53)
        send(packet("0600", "0000"))
        w.wait("end of scan", lambda w: ("scan", "stopped") in w.events)
        settled("buds out")

        # Thousands of random packets, looking at the state after each one.
        rng = random.Random(7)
        for i in range(3000):
            p = random_packet(rng)
            send(p)
            settled("%d %s" % (i, p.hex()))
            if i % 10 == 0:
                ask(*rng.choice([("cycle",), ("mode", "anc"), ("mode", "off"), ("settings",), ("set", rng.choice(SETTINGS), rng.choice(VALUES))]))

        # The AirPods leave and come back.
        w.wait("quiet scanner", lambda w: True)
        w.on_loop(w.pods.hang_up)
        state("gone", lambda s: not s["connected"])
        before = w.pods.received
        state("back", lambda s: s["connected"])
        w.wait("second handshake", lambda w: w.pods.received == before + 4)
        settled("back")
        w.on_loop(w.bluez.connect, False)
        w.on_loop(w.pods.hang_up)
        state("disconnected", lambda s: s["status"] == "no_device")
        w.wait("battery withdrawn", lambda w: any(v[0] == "UnregisterBatteryProvider" for c, v in w.events if c == "battery"))
        cli("quit")
        note("exit", w.process.wait(10))
        cli("status")

        for channel, value in w.events:
            note(channel, value)
        for root, _, files in sorted(os.walk(w.dir + "/state")):
            for name in sorted(files):
                path = os.path.join(root, name)
                note("files", "%s\n%s" % (os.path.relpath(path, w.dir), open(path).read()))
                if name.endswith(".keys"):
                    note("files", "mode %o" % (os.stat(path).st_mode & 0o777))
        note("files", sorted(os.listdir(w.dir + "/autopods")))
    finally:
        w.close()
    return seen


def tidy(channel, lines):
    """What the two may differ in: when the loop looks at things, not what it says or does."""
    if channel == "log":
        return sorted(set(lines))
    if channel == "scan":  # the random packets start and stop scans at will
        return lines[:3]
    if channel == "battery":  # one helper follows every random level, the other samples them
        return lines[:3] + lines[-1:]
    return lines


def main():
    binaries = sys.argv[1:3]
    # Each run has a process of its own: the fakes share no state.
    if len(sys.argv) == 4 and sys.argv[1] == "--one":
        json.dump(day(sys.argv[2]), open(sys.argv[3], "w"))
        return 0
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        outs = [os.path.join(tmp, str(i)) for i in range(2)]
        with ThreadPoolExecutor(2) as pool:
            runs = [pool.submit(subprocess.run, [sys.executable, __file__, "--one", b, o]) for b, o in zip(binaries, outs)]
        if any(r.result().returncode for r in runs):
            return 2
        one, two = (json.load(open(o)) for o in outs)
    differ = 0
    for channel in sorted(set(one) | set(two)):
        a, b = tidy(channel, one.get(channel, [])), tidy(channel, two.get(channel, []))
        changes = [d for d in difflib.unified_diff(a, b, binaries[0], binaries[1], lineterm="", n=0)] if a != b else []
        print("%-10s %5d %s" % (channel, len(a), "same" if not changes else "DIFFERENT"))
        for line in changes[:20]:
            print("    " + line[:600])
        differ += bool(changes)
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
