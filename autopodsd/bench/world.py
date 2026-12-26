"""A fake Bluetooth and audio world for the helper: AirPods, BlueZ, PipeWire and wpctl.

Everything runs on one GLib loop in a thread of its own. Nothing here touches the real Bluetooth
adapter, the real system bus or the real PipeWire.
"""

import json
import os
import shutil
import signal
import socket
import struct
import subprocess
import tempfile
import threading
import time

import dbus
import dbus.bus
import dbus.lowlevel
import dbus.mainloop.glib
from gi.repository import GLib

HERE = os.path.dirname(os.path.abspath(__file__))
ADDRESS = "AA:BB:CC:11:22:33"
ADAPTER = "/org/bluez/hci0"
DEVICE = ADAPTER + "/dev_" + ADDRESS.replace(":", "_")
AAP_UUID = "74ec2172-0bad-4d01-8f77-997b2be0722a"
PROPERTIES = "org.freedesktop.DBus.Properties"
OBJECT_MANAGER = "org.freedesktop.DBus.ObjectManager"
PROVIDER_ROOT = "/org/noctalia/autopods"

BUS_CONFIG = """<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>system</type><listen>unix:path={path}</listen>
<policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/></policy>
</busconfig>"""


# ── PipeWire's binary values ──


def pod(kind, body):
    return struct.pack("<II", len(body), kind) + body + b"\0" * (-len(body) % 8)


def Int(n):
    return pod(4, struct.pack("<i", n))


def Id(n):
    return pod(3, struct.pack("<I", n))


def Long(n):
    return pod(5, struct.pack("<q", n))


def Str(s):
    return pod(1, b"") if s is None else pod(8, s.encode() + b"\0")


def Struct(*items):
    return pod(14, b"".join(items))


def Dict(d):
    return Struct(Int(len(d)), *(Str(x) for pair in d.items() for x in pair))


def Profile(param, index, name, priority, available):
    values = [(1, Int(index)), (2, Str(name)), (3, Str(name + " profile")), (4, Int(priority)), (5, Id(available))]
    body = struct.pack("<II", 0x40007, param) + b"".join(struct.pack("<II", k, 0) + v for k, v in values)
    return pod(15, body)


def parse(data):
    out, at = [], 0
    while at + 8 <= len(data):
        size, kind = struct.unpack_from("<II", data, at)
        body = data[at + 8 : at + 8 + size]
        at += 8 + (size + 7) // 8 * 8
        if kind == 14:
            out.append(parse(body))
        elif kind in (3, 4):
            out.append(struct.unpack("<i", body)[0])
        elif kind == 8:
            out.append(body[:-1].decode())
        else:
            out.append(None)
    return out


PROFILES = [
    (0, "off", 0, 2),
    (1, "a2dp-sink", 130, 2),
    (2, "a2dp-sink-sbc", 129, 2),
    (3, "headset-head-unit-cvsd", 2, 2),
    (4, "headset-head-unit", 3, 2),
]
STATES = {"error": -1, "creating": 0, "suspended": 1, "idle": 2, "running": 3}


class FakePipeWire:
    """Enough of the PipeWire daemon for a client that mirrors the graph."""

    def __init__(self, path):
        self.globals = {}  # id -> (interface, registry props)
        self.info = {}  # id -> what an info event needs
        self.clients = []
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(path)
        self.server.listen(8)
        GLib.unix_fd_add_full(0, self.server.fileno(), GLib.IO_IN, self.accept)
        self.profile = 1
        self.serial = 0
        self.metadata = {70: {}, 79: {}}
        self.add(70, "Metadata", {"metadata.name": "default"})
        self.add(79, "Metadata", {"metadata.name": "sm-settings"})
        self.set_metadata(70, "default.audio.source", json.dumps({"name": "mic.builtin"}))
        self.set_metadata(79, "bluetooth.autoswitch-to-headset-profile", "true")
        self.node(50, "idle", {"node.name": "mic.builtin", "node.description": "Built-in Mic", "media.class": "Audio/Source"})

    def accept(self, *_):
        conn, _ = self.server.accept()
        client = {"conn": conn, "data": b"", "seq": 0, "bound": {}, "registry": None}
        self.clients.append(client)
        GLib.unix_fd_add_full(0, conn.fileno(), GLib.IO_IN | GLib.IO_HUP, self.on_data, client)
        return True

    def send(self, client, object_id, event, payload):
        header = struct.pack("<IIII", object_id, event << 24 | len(payload), client["seq"], 0)
        client["seq"] += 1
        try:
            client["conn"].sendall(header + payload)
        except OSError:
            pass

    def on_data(self, _fd, _condition, client):
        try:
            data = client["conn"].recv(65536)
        except OSError:
            data = b""
        if not data:
            client["conn"].close()
            self.clients.remove(client)
            return False
        client["data"] += data
        while len(client["data"]) >= 16:
            object_id, word = struct.unpack_from("<II", client["data"])
            size = word & 0xFFFFFF
            if len(client["data"]) < 16 + size:
                break
            args = parse(client["data"][16 : 16 + size])
            client["data"] = client["data"][16 + size :]
            self.on_call(client, object_id, word >> 24, args[0] if args else [])
        return True

    def on_call(self, client, object_id, method, args):
        if object_id == 0 and method == 1:  # Hello
            props = {"core.name": "pipewire-0"}
            self.send(client, 0, 0, Struct(Int(0), Int(1), Str("me"), Str("host"), Str("1.6.0"), Str("pipewire-0"), Long(1), Dict(props)))
        elif object_id == 0 and method == 2:  # Sync
            self.send(client, 0, 1, Struct(Int(args[0]), Int(args[1])))
        elif object_id == 0 and method == 5:  # GetRegistry
            client["registry"] = args[1]
            for i in sorted(self.globals):
                self.announce(client, i)
        elif object_id == client["registry"] and method == 1:  # Bind
            global_id, _, _, new_id = args
            if global_id in self.globals:
                client["bound"][new_id] = global_id
                self.send(client, 0, 8, Struct(Int(new_id), Int(global_id), Dict({})))
                self.send_info(client, new_id, True)
        elif object_id in client["bound"] and method == 2:  # EnumParams
            seq, param = args[0], args[1]
            chosen = PROFILES if param == 8 else [p for p in PROFILES if p[0] == self.profile]
            for n, p in enumerate(chosen):
                self.send(client, object_id, 1, Struct(Int(seq), Id(param), Int(n), Int(n + 1), Profile(param, *p)))

    def announce(self, client, i):
        interface, props = self.globals[i]
        version = 3
        self.send(client, client["registry"], 0, Struct(Int(i), Int(0o770), Str("PipeWire:Interface:" + interface), Int(version), Dict(props)))

    def send_info(self, client, proxy, first=False):
        i = client["bound"][proxy]
        interface = self.globals[i][0]
        if interface == "Node":
            state, props = self.info[i]
            self.send(client, proxy, 0, Struct(Int(i), Int(0), Int(0), Long(0x1F if first else 0xC), Int(0), Int(0), Id(STATES[state] & 0xFFFFFFFF), Str(None), Dict(props), Struct(Int(0))))
        elif interface == "Device":
            flags = 6 | self.serial
            params = Struct(Int(3), Id(1), Int(2), Id(8), Int(6), Id(9), Int(flags))
            self.send(client, proxy, 0, Struct(Int(i), Long(3 if first else 2), Dict(self.info[i]), params))
        elif interface == "Metadata":
            for key, value in self.metadata[i].items():
                self.send(client, proxy, 0, Struct(Int(0), Str(key), Str("Spa:String:JSON"), Str(value)))

    def updated(self, i):
        for client in self.clients:
            for proxy, global_id in client["bound"].items():
                if global_id == i:
                    self.send_info(client, proxy)

    def add(self, i, interface, props):
        self.globals[i] = (interface, props)
        for client in self.clients:
            if client["registry"] is not None:
                self.announce(client, i)

    def remove(self, i):
        if self.globals.pop(i, None) is None:
            return
        for client in self.clients:
            if client["registry"] is None:
                continue
            for proxy in [p for p, g in client["bound"].items() if g == i]:
                del client["bound"][proxy]
                self.send(client, 0, 4, Struct(Int(proxy)))
            self.send(client, client["registry"], 1, Struct(Int(i)))

    def node(self, i, state, props):
        self.info[i] = (state, props)
        if i in self.globals:
            self.updated(i)
        else:
            self.add(i, "Node", {k: props[k] for k in ("node.name", "media.class") if k in props})

    def furnish(self):
        """Adds what a desktop's graph is full of and the helper doesn't need."""
        for i in range(200, 215):
            props = {"node.name": "stream.%d" % i, "node.description": "Stream", "media.class": "Stream/Output/Audio"}
            props.update({"some.property.%d" % n: "some value %d" % n for n in range(30)})
            self.node(i, "suspended", props)
        for i in range(300, 400):
            self.add(i, "Port", {"port.id": str(i), "port.name": "output_FL", "format.dsp": "32 bit float mono audio", "node.id": "200"})

    def link(self, i, output, input_):
        self.add(i, "Link", {"link.output.node": str(output), "link.input.node": str(input_)})

    def set_metadata(self, i, key, value):
        self.metadata[i][key] = value
        for client in self.clients:
            for proxy, global_id in client["bound"].items():
                if global_id == i:
                    self.send(client, proxy, 0, Struct(Int(0), Str(key), Str(value and "Spa:String:JSON"), Str(value)))

    def pods_device(self, profile, codec):
        """Shows the AirPods with a profile, as WirePlumber does after a switch."""
        self.profile = profile
        self.serial ^= 1
        self.info[90] = {"device.api": "bluez5", "api.bluez5.address": ADDRESS, "device.name": "bluez_card"}
        if 90 in self.globals:
            self.updated(90)
        else:
            self.add(90, "Device", {"device.api": "bluez5"})
        shared = {"api.bluez5.address": ADDRESS, "api.bluez5.codec": codec, "device.id": "90", "node.description": "Pods"}
        self.remove(91)
        self.remove(92)
        self.node(91, "running", {"node.name": "bluez_output", "media.class": "Audio/Sink", **shared})
        if profile >= 3:
            self.node(92, "running", {"node.name": "bluez_input", "media.class": "Audio/Source", **shared})


# ── BlueZ ──


class FakeBlueZ:
    def __init__(self, address, log):
        self.log = log
        self.bus = dbus.bus.BusConnection(address)
        self.bus.request_name("org.bluez")
        self.powered = True
        self.device = {
            "Address": ADDRESS,
            "Alias": "Test Pods",
            "Name": "Test Pods",
            "Modalias": "bluetooth:v004Cp2014d1234",
            "Adapter": dbus.ObjectPath(ADAPTER),
            "Connected": False,
            "Paired": True,
            "UUIDs": dbus.Array([AAP_UUID], signature="s"),
        }
        self.connect_error = None
        self.scanner = None
        self.provider = None
        self.bus.add_match_string("type='signal',path_namespace='%s'" % PROVIDER_ROOT)
        self.bus.add_match_string("type='signal',sender='org.freedesktop.DBus',member='NameOwnerChanged'")
        self.bus.add_message_filter(self.on_message)

    def changed(self, path, interface, **properties):
        """Tells whoever listens, as BlueZ does."""
        msg = dbus.lowlevel.SignalMessage(path, PROPERTIES, "PropertiesChanged")
        msg.append(interface, properties, dbus.Array([], signature="s"), signature="sa{sv}as")
        self.bus.send_message(msg)

    def power(self, on):
        self.powered = on
        self.changed(ADAPTER, "org.bluez.Adapter1", Powered=on)

    def connect(self, on):
        self.device["Connected"] = on
        self.changed(DEVICE, "org.bluez.Device1", Connected=on)

    def objects(self):
        def typed(d):
            return dbus.Dictionary(d, signature="sv")

        adapter = {"org.bluez.Adapter1": typed({"Powered": self.powered, "Address": "00:11:22:33:44:55"})}
        device = {"org.bluez.Device1": typed(self.device)}
        return dbus.Dictionary(
            {dbus.ObjectPath(p): dbus.Dictionary(i, signature="sa{sv}") for p, i in ((ADAPTER, adapter), (DEVICE, device))},
            signature="oa{sa{sv}}",
        )

    def reply(self, msg, *args, signature=None):
        out = dbus.lowlevel.MethodReturnMessage(msg)
        if signature:
            out.append(*args, signature=signature)
        self.bus.send_message(out)

    def refuse(self, msg, name, text):
        self.bus.send_message(dbus.lowlevel.ErrorMessage(msg, name, text))

    def on_message(self, _bus, msg):
        member, args = msg.get_member(), msg.get_args_list()
        if isinstance(msg, dbus.lowlevel.SignalMessage):
            if member == "NameOwnerChanged" and args[0] == self.scanner and not args[2]:
                self.scanner = None
                self.log("scan", "stopped")
            elif msg.get_path().startswith(PROVIDER_ROOT):
                self.log("battery", [member, plain(args)])
            return dbus.lowlevel.HANDLER_RESULT_NOT_YET_HANDLED
        if not isinstance(msg, dbus.lowlevel.MethodCallMessage) or msg.get_destination() not in ("org.bluez", self.bus.get_unique_name()):
            return dbus.lowlevel.HANDLER_RESULT_NOT_YET_HANDLED
        if member == "GetManagedObjects":
            self.reply(msg, self.objects(), signature="a{oa{sa{sv}}}")
        elif member == "Connect":
            self.log("bluez", [member, msg.get_path()])
            if self.connect_error:
                self.refuse(msg, "org.bluez.Error.Failed", self.connect_error)
            else:
                self.connect(True)
                self.reply(msg)
        elif member == "Set":
            self.log("bluez", [member, msg.get_path(), plain(args)])
            self.device["Alias"] = str(args[2])
            self.reply(msg)
        elif member == "SetDiscoveryFilter":
            self.log("scan", ["filter", msg.get_path(), plain(args)])
            self.reply(msg)
        elif member == "StartDiscovery":
            self.scanner = msg.get_sender()
            self.log("scan", ["started", msg.get_path()])
            self.reply(msg)
        elif member == "StopDiscovery":
            self.scanner = None
            self.log("scan", "stopped")
            self.reply(msg)
        elif member == "RegisterBatteryProvider":
            self.provider = msg.get_sender()
            self.log("battery", [member, msg.get_path(), plain(args)])
            self.reply(msg)
        elif member == "UnregisterBatteryProvider":
            self.log("battery", [member, msg.get_path(), plain(args)])
            self.reply(msg)
        else:
            self.refuse(msg, "org.freedesktop.DBus.Error.UnknownMethod", "no such method")
        return dbus.lowlevel.HANDLER_RESULT_HANDLED

    def ask_provider(self, path, interface, method, *args):
        """What the helper answers when BlueZ asks about its battery object."""
        try:
            return plain(self.bus.call_blocking(self.provider, path, interface, method, "s" * len(args), args, timeout=3))
        except dbus.DBusException as e:
            return [e.get_dbus_name(), e.get_dbus_message()]

    def broadcast(self, address, data):
        """One Bluetooth LE advertisement with Apple manufacturer data."""
        path = ADAPTER + "/dev_" + address.replace(":", "_")
        msg = dbus.lowlevel.SignalMessage(path, PROPERTIES, "PropertiesChanged")
        value = dbus.Dictionary({dbus.UInt16(0x4C): dbus.Array(data, signature="y", variant_level=1)}, signature="qv")
        msg.append("org.bluez.Device1", {"ManufacturerData": value}, dbus.Array([], signature="s"), signature="sa{sv}as")
        self.bus.send_message(msg)


def plain(v):
    if isinstance(v, dict):
        return {str(k): plain(x) for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))}
    if isinstance(v, (list, tuple)):
        return [plain(x) for x in v]
    if isinstance(v, (bool, dbus.Boolean)):
        return bool(v)
    return int(v) if isinstance(v, int) else str(v)


# ── AirPods ──


class FakePods:
    def __init__(self, directory, log):
        self.log = log
        self.conn = None
        self.received = 0
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self.server.bind("%s/pods-%s-1001" % (directory, ADDRESS.replace(":", "").lower()))
        self.server.listen(4)
        GLib.unix_fd_add_full(0, self.server.fileno(), GLib.IO_IN, self.accept)

    def accept(self, *_):
        self.conn, _ = self.server.accept()
        self.log("aap", "opened")
        GLib.unix_fd_add_full(0, self.conn.fileno(), GLib.IO_IN | GLib.IO_HUP, self.on_packet, self.conn)
        return True

    def on_packet(self, _fd, _condition, conn):
        try:
            packet = conn.recv(4096)
        except OSError:
            packet = b""
        if not packet:
            conn.close()
            if self.conn is conn:
                self.conn = None
            self.log("aap", "closed")
            return False
        self.received += 1
        self.log("aap", packet.hex())
        self.heard(packet)
        return True

    def heard(self, packet):
        """These AirPods never answer by themselves."""

    def send(self, packet):
        self.conn.send(packet)

    def hang_up(self):
        self.conn.shutdown(socket.SHUT_RDWR)


# ── The helper under test ──


class World:
    """The fakes, and one running helper. `events` is all that happened, as (channel, value)."""

    def __init__(self, binary, pods=FakePods, bluez=FakeBlueZ):
        self.binary = os.path.abspath(binary)
        self.dir = tempfile.mkdtemp(prefix="apw-", dir="/tmp")
        self.events = []
        self.lines = []
        self.lock = threading.Condition()
        os.makedirs(self.dir + "/bin")
        with open(self.dir + "/bin/wpctl", "w") as f:
            f.write('#!/bin/sh\necho "$*" >> %s/wpctl.log\n[ -e %s/wpctl.fail ] && { echo "wpctl: boom" >&2; exit 1; }\nexit 0\n' % (self.dir, self.dir))
        os.chmod(self.dir + "/bin/wpctl", 0o755)
        shim = self.dir + "/shim.so"
        subprocess.run(["cc", "-shared", "-fPIC", "-o", shim, HERE + "/l2cap_shim.c"], check=True)
        with open(self.dir + "/bus.conf", "w") as f:
            f.write(BUS_CONFIG.format(path=self.dir + "/bus"))
        self.bus_daemon = subprocess.Popen(["dbus-daemon", "--config-file=" + self.dir + "/bus.conf", "--nofork", "--nopidfile"])
        while not os.path.exists(self.dir + "/bus"):
            time.sleep(0.01)
        address = "unix:path=" + self.dir + "/bus"
        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
        self.bluez = bluez(address, self.log)
        self.pods = pods(self.dir, self.log)
        self.pipewire = FakePipeWire(self.dir + "/pipewire-0")
        self.loop = GLib.MainLoop()
        self.thread = threading.Thread(target=self.loop.run, daemon=True)
        self.thread.start()
        self.base_env = {
            "PATH": self.dir + "/bin:" + os.environ["PATH"],
            "HOME": self.dir,
            "XDG_RUNTIME_DIR": self.dir,
            "XDG_STATE_HOME": self.dir + "/state",
            "DBUS_SYSTEM_BUS_ADDRESS": address,
            "FAKE_PODS": self.dir,
            "LANG": "C.UTF-8",
        }
        self.env = {**self.base_env, "LD_PRELOAD": shim}
        self.process = None

    def log(self, channel, value):
        with self.lock:
            self.events.append((channel, value))
            self.lock.notify_all()

    def on_loop(self, f, *args):
        """Runs `f` on the GLib thread and returns what it returns."""
        box, done = [], threading.Event()

        def call():
            try:
                box.append(f(*args))
            finally:
                done.set()

        GLib.idle_add(call, priority=GLib.PRIORITY_HIGH)
        done.wait(10)
        return box[0]

    def start(self, scope=False):
        """Starts the daemon, in a systemd scope of its own if asked."""
        command, env = [self.binary, "daemon"], self.env
        if scope:
            command = ["systemd-run", "--user", "--scope", "--quiet", "env", "-i"] + ["%s=%s" % kv for kv in env.items()] + command
            env = None
        self.process = subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        threading.Thread(target=self.read_state, args=(self.process,), daemon=True).start()
        threading.Thread(target=self.read_log, args=(self.process,), daemon=True).start()

    def read_state(self, process):
        for line in process.stdout:
            with self.lock:
                self.lines.append(line.rstrip("\n"))
                self.lock.notify_all()

    def read_log(self, process):
        for line in process.stderr:
            self.log("log", line.rstrip("\n"))

    def state(self):
        return json.loads(self.lines[-1]) if self.lines else {}

    def wait(self, what, test, timeout=10):
        """Waits until `test(world)` holds."""
        with self.lock:
            if not self.lock.wait_for(lambda: test(self), timeout):
                raise AssertionError("%s: no %s; last state %s" % (os.path.basename(self.binary), what, self.lines[-1:]))

    def request(self, line):
        """One raw exchange over the control socket."""
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(10)
        s.connect(self.dir + "/autopods/control.sock")
        s.sendall(line if isinstance(line, bytes) else line.encode())
        out = b""
        while not out.endswith(b"\n"):
            more = s.recv(65536)
            if not more:
                break
            out += more
        s.close()
        return out.decode()

    def command(self, *words):
        """Runs the helper's own client. Returns its exit code and output."""
        r = subprocess.run([self.binary, *words], env=self.base_env, capture_output=True, text=True)
        return r.returncode, r.stdout, r.stderr

    def stop(self):
        code = None
        if self.process:
            self.process.send_signal(signal.SIGTERM)
            code = self.process.wait(10)
        return code

    def close(self):
        if self.process and self.process.poll() is None:
            self.stop()
        self.loop.quit()
        self.thread.join(5)
        self.bluez.bus.close()
        self.bus_daemon.terminate()
        self.bus_daemon.wait()
        shutil.rmtree(self.dir)
