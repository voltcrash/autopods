"""Exercise the release binary on an isolated 1280x720 Wayland desktop."""
import io
import os
from pathlib import Path
import signal
import socket
import struct
import subprocess
import tempfile
import time
from contextlib import contextmanager

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
OSK = HERE.parent / "osk"


@contextmanager
def running(env, *command, stderr=None):
    with subprocess.Popen(command, env=env, stderr=stderr) as process:
        try:
            yield process
        finally:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()


def desktop(root):
    # Inherit neither a session socket nor osk's live settings and locks.
    env = dict(PATH=os.environ["PATH"], HOME=str(root), XDG_RUNTIME_DIR=str(root),
               WLR_BACKENDS="headless", WLR_RENDERER="pixman", WLR_LIBINPUT_NO_DEVICES="1")
    # Multilib systems can have both 32-bit and 64-bit manifests. Let Vulkan choose.
    drivers = sorted(Path("/usr/share/vulkan/icd.d").glob("lvp*.json"))
    if not drivers:
        raise RuntimeError("Mesa Lavapipe driver not found in /usr/share/vulkan/icd.d")
    env["VK_DRIVER_FILES"] = os.pathsep.join(map(str, drivers))
    font = next(Path(os.environ.get("OSK_FONT_DIR", "/usr/share/fonts")).rglob("DejaVuSans.ttf"))
    fonts = root / "fonts"
    fonts.mkdir()
    (fonts / font.name).symlink_to(font)
    config = root / "fonts.conf"
    config.write_text(f"<fontconfig><dir>{fonts}</dir><cachedir>{root}/cache</cachedir></fontconfig>")
    env["FONTCONFIG_FILE"] = str(config)
    return env


def capture(env):
    data = subprocess.check_output(["grim", "-t", "ppm", "-"], env=env, timeout=5)
    return Image.open(io.BytesIO(data)).convert("RGB")


def settled(env, empty, visible):
    # Software rendering may compile shaders on the first show. Wait for the
    # transition to start before allowing the entrance animation to finish.
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        screen = capture(env)
        if (screen != empty) == visible:
            if not visible:
                return screen
            time.sleep(1)
            return capture(env)
        time.sleep(0.1)
    raise AssertionError("keyboard did not appear" if visible else "keyboard did not disappear")


def compare(empty, screen):
    bounds = ImageChops.difference(empty, screen).getbbox()
    expected = (587, 12, 1268, 356)
    if bounds != expected:
        raise AssertionError(f"keyboard bounds {bounds}, expected {expected}")
    reference = Image.open(HERE / "keyboard.png").convert("RGB")
    actual = screen.crop(expected)
    diff = ImageChops.difference(reference, actual).convert("L")
    # Allow small rasterizer differences between FreeType and Mesa versions.
    changed = sum(diff.histogram()[33:])
    print(f"{changed} pixels differ by more than 32 gray levels")
    if changed > reference.width * reference.height * 0.01:
        raise AssertionError("keyboard appearance changed")


def usage(pid):
    proc = Path("/proc") / str(pid)
    fields = (proc / "stat").read_text().rsplit(")", 1)[1].split()
    cpu = (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
    status = dict(line.split(":", 1) for line in (proc / "status").read_text().splitlines())
    return cpu, int(status["voluntary_ctxt_switches"])


def check_idle(keyboard, phase):
    cpu, switches = usage(keyboard.pid)
    start = time.monotonic()
    time.sleep(2)
    end_cpu, end_switches = usage(keyboard.pid)
    elapsed = time.monotonic() - start
    busy = (end_cpu - cpu) / elapsed
    rate = (end_switches - switches) / elapsed
    print(f"{phase}: {busy:.1%} CPU, {rate:.1f} voluntary switches/s")
    if busy > 0.03 or rate > 15:
        raise AssertionError(f"unexpected activity while {phase}")


def check_stall(root, env, empty, sway):
    # Sway sends a second size once the first frame arrives. Freeze it in between,
    # so that size is still to come when osk gives up waiting and hides. Answering
    # it then is a protocol error, which would end the keyboard (ui/unmap.patch).
    log = root / "wayland.log"
    debug = dict(env, WAYLAND_DEBUG="client")
    with log.open("w") as out, running(debug, OSK, "show", stderr=out) as keyboard:
        settled(env, empty, True)
        subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
        settled(env, empty, False)
        with log.open() as lines:
            lines.seek(0, os.SEEK_END)
            subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
            deadline = time.monotonic() + 5
            while "ack_configure" not in (line := lines.readline()):
                if time.monotonic() >= deadline:
                    raise AssertionError("keyboard was not told its size")
                if not line:
                    time.sleep(0.0005)
        sway.send_signal(signal.SIGSTOP)
        try:
            subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
            time.sleep(0.5)
        finally:
            sway.send_signal(signal.SIGCONT)
        settled(env, empty, False)
        subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
        settled(env, empty, True)
        if keyboard.poll() is not None or "wrong configure serial" in log.read_text():
            raise AssertionError("keyboard did not survive a stalled compositor")
        print("hiding survived a stalled compositor")


class Client:
    """A bare Wayland connection, for what headless Sway lacks and swaymsg can't stand in for."""

    def __init__(self, path):
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.settimeout(5)
        self.socket.connect(str(path))
        self.send(1, 1, struct.pack("=I", 2))  # get_registry
        self.send(1, 0, struct.pack("=I", 3))  # sync
        self.names, data, done = {}, b"", False
        while not done:
            data += self.socket.recv(65536)
            while len(data) >= 8:
                sender, header = struct.unpack_from("=II", data)
                size = header >> 16
                if len(data) < size:
                    break
                if sender == 2:
                    name, length = struct.unpack_from("=II", data, 8)
                    self.names[data[16:15 + length]] = name
                done = done or sender == 3
                data = data[size:]

    def bind(self, name, new):
        text = name + bytes(4 - len(name) % 4)
        self.send(2, 0, struct.pack("=II", self.names[name], len(name) + 1) + text + struct.pack("=II", 1, new))

    def send(self, target, opcode, body=b"", files=()):
        socket.send_fds(self.socket, [struct.pack("=II", target, (len(body) + 8) << 16 | opcode) + body], files)


class Keyboard(Client):
    """A virtual keyboard. To osk it is a real one, as only its own has its name in the keymap."""

    def __init__(self, path):
        super().__init__(path)
        self.bind(b"wl_seat", 4)
        self.bind(b"zwp_virtual_keyboard_manager_v1", 5)
        self.send(5, 0, struct.pack("=II", 4, 6))
        keymap = b"""xkb_keymap {
            xkb_keycodes { include "evdev+aliases(qwerty)" };
            xkb_types { include "complete" };
            xkb_compatibility { include "complete" };
            xkb_symbols { include "pc+us+inet(evdev)" };
        };\0"""
        with tempfile.TemporaryFile() as file:
            file.write(keymap)
            file.flush()
            self.send(6, 0, struct.pack("=II", 1, len(keymap)), [file.fileno()])

    def type_a(self):
        for down in 1, 0:
            self.send(6, 1, struct.pack("=III", 0, 30, down))
            time.sleep(0.03)


class Pointer(Client):
    """A virtual mouse."""

    def __init__(self, path):
        super().__init__(path)
        self.bind(b"zwlr_virtual_pointer_manager_v1", 4)
        self.send(4, 0, struct.pack("=II", 0, 5))

    def act(self, opcode, *values):
        self.send(5, opcode, struct.pack("=I" + "i" * len(values), time.monotonic_ns() // 1000000 & 0xffffffff, *values))
        self.send(5, 4)
        time.sleep(0.02)

    def move_to(self, x, y):
        self.act(1, x, y, 1280, 720)

    def move_by(self, x, y):
        self.act(0, x * 256, y * 256)

    def button(self, down):
        self.act(2, 0x110, down)

    def drag(self, x, y, *steps):
        self.move_to(x, y)
        time.sleep(0.1)
        self.button(1)
        time.sleep(0.1)
        for step in steps:
            self.move_by(*step)
        time.sleep(0.1)
        self.button(0)
        self.move_to(5, 715)
        time.sleep(0.5)


def check_drag(env, settings, pointer):
    pointer.move_to(5, 715)
    time.sleep(0.2)
    empty = capture(env)

    def expect(what, x, y):
        bounds = ImageChops.difference(empty, settled(env, empty, True)).getbbox()
        if bounds != (x, y, x + 681, y + 344):
            raise AssertionError(f"{what}: keyboard bounds {bounds}, expected it at {x}, {y}")

    with running(env, OSK, "show"):
        expect("before dragging", 587, 12)
        pointer.drag(927, 30, *[(-20, 10)] * 15)
        expect("after a drag", 287, 162)
        pointer.drag(627, 180, (2, 1))
        expect("after a shaky click", 287, 162)
        pointer.drag(627, 180, *[(0, 60)] * 10)
        expect("after a drag past the edge", 287, 376)
        pointer.drag(627, 394, *[(0, -20)] * 10)
        subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
        settled(env, empty, False)
        subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
        expect("after hiding", 287, 176)
    settled(env, empty, False)
    if 'position = "47.9% 46.8%"' not in settings.read_text():
        raise AssertionError(f"dragged position not saved: {settings.read_text()}")
    with running(env, OSK, "show"):
        expect("in a new process", 287, 176)
    print("dragging works, and the keyboard stays where it was put")


def check_resize(env, settings, pointer):
    settings.write_text('fade_seconds = 0\nread_fields = false\nposition = "50% 50%"\n')
    pointer.move_to(5, 715)
    time.sleep(0.2)
    empty = capture(env)

    def bounds():
        return ImageChops.difference(empty, settled(env, empty, True)).getbbox()

    with running(env, OSK, "show"):
        before = bounds()
        pointer.move_to(before[0] + 4, 360)
        time.sleep(0.1)
        pointer.button(1)
        time.sleep(0.1)
        for step in range(20):
            pointer.move_by(-5, 0)
            if step % 4 == 3:
                # The size and the place have to change in the same frame.
                right = ImageChops.difference(empty, capture(env)).getbbox()[2]
                if right != before[2]:
                    raise AssertionError(f"right edge at {right} while the left one moves, expected {before[2]}")
        time.sleep(0.1)
        pointer.button(0)
        pointer.move_to(5, 715)
        time.sleep(0.5)
        after = bounds()
        if abs(after[0] - (before[0] - 100)) > 2 or after[2] != before[2] or after[3] - after[1] < 380:
            raise AssertionError(f"left edge dragged by 100: {before} became {after}")
        # Down past the smallest size.
        pointer.drag(after[2] - 4, after[3] - 4, *[(-60, -40)] * 12)
        smallest = bounds()
        if smallest[2] - smallest[0] != 341 or abs(smallest[0] - after[0]) > 1 or abs(smallest[1] - after[1]) > 1:
            raise AssertionError(f"corner dragged in: {after} became {smallest}")
    settled(env, empty, False)
    if 'size = "50.0%"' not in settings.read_text():
        raise AssertionError(f"size not saved: {settings.read_text()}")
    with running(env, OSK, "show"):
        if bounds() != smallest:
            raise AssertionError(f"keyboard bounds {bounds()} in a new process, expected {smallest}")
    settled(env, empty, False)
    print("resizing works, and the edge across from the pointer stays still")


def swaymsg(root, env, *command):
    env = dict(env, SWAYSOCK=str(next(root.glob("sway-ipc.*"))))
    subprocess.run(["swaymsg", "-q", *command], env=env, check=True, timeout=5)


def check_turning(root, env, settings):
    settings.write_text('fade_seconds = 0\nread_fields = false\nsize = "extra_large"\nposition = "50.0% 100.0%"\n')
    # Sideways it has to shrink, and get larger again. Then the scale is no whole number.
    turns = (("90", "1", (12, 929, 708, 1280)), ("normal", "1", (151, 226, 1130, 720)),
             ("normal", "1.25", (28, 103, 1252, 720)))

    def turn(transform, scale):
        swaymsg(root, env, "output", "HEADLESS-1", "transform", transform, "scale", scale)
        # Some versions draw the pointer into the picture, and a turn moves it.
        swaymsg(root, env, "seat", "seat0", "cursor", "set", "0", "0")
        time.sleep(0.5)

    empty = []
    for transform, scale, _ in turns:
        turn(transform, scale)
        empty.append(capture(env))
    with running(env, OSK, "show"):
        settled(env, empty[-1], True)
        for (transform, scale, expected), before in zip(turns, empty):
            turn(transform, scale)
            bounds = ImageChops.difference(before, capture(env)).getbbox()
            if bounds is None or any(abs(a - b) > 2 for a, b in zip(bounds, expected)):
                raise AssertionError(f"turned {transform} at scale {scale}: keyboard bounds {bounds}, expected {expected}")
    turn("normal", "1")
    print("the keyboard follows a screen that is turned or scaled")


def check_screens(root, env, settings):
    def sway(*command):
        swaymsg(root, env, *command)

    settings.write_text('fade_seconds = 0\nread_fields = false\nposition = "0.0% 0.0%"\n'
                        '[screen.HEADLESS-2]\nposition = "100.0% 100.0%"\nsize = "extra_large"\n')
    # Some versions draw the pointer into the picture, so it has to stay where it is.
    sway("mouse_warping", "none")
    sway("output", "HEADLESS-1", "position", "0", "0")
    sway("create_output")
    sway("output", "HEADLESS-2", "mode", "800x600", "position", "1280", "0")
    time.sleep(0.5)
    empty = capture(env)
    # On the second one it has to shrink.
    small = (1305, 211, 2080, 600)

    def expect(screen, expected):
        bounds = ImageChops.difference(empty, settled(env, empty, True)).getbbox()
        if bounds != expected:
            raise AssertionError(f"keyboard bounds {bounds} on {screen}, expected {expected}")

    try:
        sway("focus", "output", "HEADLESS-2")
        with running(env, OSK, "show"):
            expect("HEADLESS-2", small)
            # A keyboard that is already there has to move over and back.
            for screen, expected in ("HEADLESS-1", (0, 0, 681, 344)), ("HEADLESS-2", small):
                subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
                settled(env, empty, False)
                sway("focus", "output", screen)
                subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
                expect(screen, expected)
        settled(env, empty, False)
    finally:
        sway("output", "HEADLESS-2", "unplug")
    print("each screen has its own size and position")


def listen(pointer):
    """Someone who hears of each keymap that osk types with. Only when osk is there does the seat have a keyboard."""
    listener = Client(pointer.socket.getpeername())
    listener.bind(b"wl_seat", 4)
    listener.send(4, 1, struct.pack("=I", 5))  # get_keyboard
    return listener


def keys_heard(listener, name):
    """What each keymap has on the key. The compositor takes no broken ones, so it hands out none."""
    maps = []
    listener.socket.settimeout(0.3)
    try:
        while (received := socket.recv_fds(listener.socket, 65536, 16))[0]:
            for fd in received[1]:
                with open(fd, "rb") as file:
                    maps.append(os.pread(fd, os.fstat(fd).st_size, 0))
    except TimeoutError:
        pass
    return [keymap.rpartition(b"<" + name + b">")[2].partition(b"};")[0] for keymap in maps]


def check_reduced_motion(env, settings, pointer):
    settings.write_text("fade_seconds = 0\nread_fields = false\nreduce_motion = true\n")
    pointer.move_to(5, 715)
    time.sleep(0.2)
    empty = capture(env)
    with running(env, OSK, "show"):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            first = capture(env)
            if first != empty:
                break
        else:
            raise AssertionError("keyboard did not appear with reduced motion")
        time.sleep(0.7)
        if first != capture(env):
            raise AssertionError("keyboard moved or faded after appearing with reduced motion")
    settled(env, empty, False)
    print("reduced motion shows the keyboard in its final position immediately")


def check_arrows(root, env, settings, pointer):
    settings.write_text("fade_seconds = 0\nread_fields = false\nrepeat_ms = 0\n")
    pointer.move_to(5, 715)
    time.sleep(0.2)
    empty = capture(env)
    presses = root / "arrows"
    presses.touch()
    # Sway keycodes are the Linux codes plus eight. Count actual presses only.
    arrows = [(113, 1146, 340), (114, 1238, 340), (111, 1192, 318), (116, 1192, 340)]
    try:
        for code, _, _ in arrows:
            swaymsg(root, env, f"bindcode --no-repeat {code} exec echo {code} >> ~/arrows")
        with running(env, OSK, "show"):
            settled(env, empty, True)
            for code, x, y in arrows:
                presses.write_text("")
                pointer.drag(x, y)
                if presses.read_text().splitlines() != [str(code)]:
                    raise AssertionError(f"tap on {code} should send one press")
                pointer.move_to(x, y)
                pointer.button(1)
                deadline = time.monotonic() + 3
                while len(presses.read_text().splitlines()) < 4 and time.monotonic() < deadline:
                    time.sleep(0.05)
                if code == 113:
                    pointer.move_to(900, 300)
                else:
                    pointer.button(0)
                time.sleep(0.3)
                sent = presses.read_text().splitlines()
                time.sleep(0.4)
                if code == 113:
                    pointer.button(0)
                if len(sent) < 4 or set(sent) != {str(code)} or presses.read_text().splitlines() != sent:
                    raise AssertionError(f"arrow {code} should repeat only while held on the key")
            # Some compositors include the cursor in the empty desktop comparison.
            pointer.move_to(5, 715)
            # Reload with automatic repeat off. A long press should act only on release.
            subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
            settled(env, empty, False)
            settings.write_text(settings.read_text() + "repeat_delay_ms = 0\n")
            subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
            settled(env, empty, True)
            presses.write_text("")
            pointer.move_to(1146, 340)
            pointer.button(1)
            time.sleep(1)
            if presses.read_text():
                raise AssertionError("holding Left typed before release with repeat off")
            pointer.button(0)
            deadline = time.monotonic() + 3
            while not presses.read_text() and time.monotonic() < deadline:
                time.sleep(0.05)
            time.sleep(0.3)
            if presses.read_text().splitlines() != ["113"]:
                raise AssertionError("releasing Left with repeat off should send one press")
            # Release just inside the adjacent key. Only the original press may count.
            presses.write_text("")
            pointer.drag(1146, 340, (28, 0))
            if presses.read_text():
                raise AssertionError("default release margin accepted a slip")
            subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
            settled(env, empty, False)
            settings.write_text(settings.read_text() + "tolerance_percent = 30\n")
            subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
            settled(env, empty, True)
            pointer.drag(1146, 340, (28, 0))
            pointer.drag(1146, 340, (46, 0))
            if presses.read_text().splitlines() != ["113"]:
                raise AssertionError("expected only the short slip to type Left")
    finally:
        for code, _, _ in arrows:
            swaymsg(root, env, f"unbindcode {code}")
        pointer.move_to(5, 715)
    print("arrows tap once and repeat until released or left")


def check_switches(env, settings, pointer):
    settings.write_text("fade_seconds = 0\nread_fields = false\nrepeat_ms = 0\n")
    pointer.move_to(5, 715)
    time.sleep(0.2)
    empty = capture(env)

    def switch(*args):
        subprocess.run([OSK, "switch", *args], env=env, check=True, timeout=5)

    def changed(before):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            screen = capture(env)
            if screen != before:
                return screen
        raise AssertionError("switch did not change the highlight")

    def expect_rounds(count, source):
        # A command only queues a press. A repaint can precede the atomic save.
        deadline = time.monotonic() + 3
        while True:
            lines = settings.read_text().splitlines()
            if f"scan_passes = {count}" in lines:
                return
            if time.monotonic() >= deadline:
                actual = next((line for line in lines if line.startswith("scan_passes")), "missing")
                raise AssertionError(f"{source} should save {count} rounds, got {actual}")
            time.sleep(0.02)

    switch("back")  # Must return even with no keyboard process.
    switch("previous")
    switch("pause")
    with running(env, OSK, "show"):
        plain = settled(env, empty, True)
        switch("pause")  # No scan to pause yet.
        switch()
        held = changed(plain)
        switch("pause")
        time.sleep(1.9)  # Past the first automatic step at 1.5 times scan_ms.
        if capture(env) != held:
            raise AssertionError("paused scan lost its highlight")
        switch("pause")
        following = changed(held)
        switch("previous")
        if changed(following) != held:
            raise AssertionError("resumed scan skipped the next row")
        switch("back")
        if changed(held) != plain:
            raise AssertionError("pausing changed the scan level")
        switch("next")
        row = changed(plain)
        switch()
        block = changed(row)
        switch()
        key = changed(block)
        for parent in (block, row, plain):
            switch("back")
            key = changed(key)
            if key != parent:
                raise AssertionError("switch back did not restore the previous highlight")
        subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
        settled(env, empty, False)
        switch("back")
        switch("previous")
        switch("pause")
        time.sleep(0.5)
        if capture(env) != empty:
            raise AssertionError("an inactive scan command opened a hidden keyboard")
        settings.write_text(settings.read_text() + 'scan_first = "m j u 7 left equal"\n')
        subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
        plain = settled(env, empty, True)
        switch("next")
        group = changed(plain)
        switch()
        first = changed(group)
        bounds = ImageChops.difference(first, plain).getbbox()
        if not bounds or not (965 <= bounds[0] < 995 < bounds[2] <= 1025 and 255 <= bounds[1] < 283 < bounds[3] <= 310):
            raise AssertionError(f"expected only M to light up, got {bounds}")
        switch("next")
        second = changed(first)
        switch("previous")
        if changed(second) != first:
            raise AssertionError("previous did not recover M after advancing to J")
        switch("back")
        if changed(first) != group:
            raise AssertionError("switch back did not restore the shortcut group")
        switch("next")
        if changed(group) != row:
            raise AssertionError("shortcut group displaced the first ordinary row")
        switch("back")
        changed(row)
        subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
        settled(env, empty, False)
        settings.write_text("scan_first_direct = true\n" + settings.read_text())
        subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
        plain = settled(env, empty, True)
        switch("next")
        if changed(plain) != first:
            raise AssertionError("direct scanning did not start on M")
        switch("back")
        if changed(first) != group:
            raise AssertionError("direct scanning lost the shortcut row")
        switch("back")
        changed(group)
        pointer.drag(1245, 32)  # General settings
        pointer.drag(1128, 121)  # One fewer round
        expect_rounds(1, "pointer")
        # Advance past hot corners and scan time, then select the plus button.
        for args in (("next",), ("next",), ("next",), (), ("next",)):
            before = capture(env)
            switch(*args)
            changed(before)
        switch()
        expect_rounds(2, "switch")
    print("switch back, shortcut groups and scan round controls work")


def check_pointer_entry(root, env, settings, pointer):
    settings.write_text("fade_seconds = 0\nread_fields = false\ndwell = true\ndwell_ms = 300\n")
    # Count actual M presses on this isolated seat, including any on show.
    presses = root / "presses"
    presses.touch()
    swaymsg(root, env, "bindcode 58 exec echo m >> ~/presses")
    try:
        pointer.move_to(995, 283)
        time.sleep(0.2)
        empty = capture(env)
        with running(env, OSK, "show"):
            for count in range(2):
                if count:
                    subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
                    settled(env, empty, False)
                    subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
                settled(env, empty, True)
                if presses.read_text() != "m\n" * count:
                    raise AssertionError("showing beneath a stationary pointer typed M")
                pointer.move_to(5, 715)
                time.sleep(0.2)
                pointer.move_to(995, 283)  # One jump, no follow-up motion.
                deadline = time.monotonic() + 3
                while time.monotonic() < deadline and presses.read_text() == "m\n" * count:
                    time.sleep(0.05)
                time.sleep(0.5)
                if presses.read_text() != "m\n" * (count + 1):
                    raise AssertionError("landing directly on M should type it once")
    finally:
        swaymsg(root, env, "unbindcode 58")
        pointer.move_to(5, 715)
    print("entering on a key starts dwell, opening under the pointer does not")


def check_wide_keys(root, env, settings, pointer):
    normal = "fade_seconds = 0\nread_fields = false\n"
    settings.write_text(normal + 'wide_keys = "m j u 7 left equal"\n')
    pointer.move_to(5, 715)
    time.sleep(0.2)
    empty = capture(env)
    sent = root / "wide"
    try:
        for code in (58, 59, 113):
            swaymsg(root, env, f"bindcode --no-repeat {code} exec echo {code} >> ~/wide")
        with running(env, OSK, "show"):
            settled(env, empty, True)
            pointer.drag(1028, 283)  # Normally comma, now inside M.
            pointer.drag(1112, 340)  # Left extends into the old Option cell.
            subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
            settled(env, empty, False)
            settings.write_text(normal)
            subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
            settled(env, empty, True)
            pointer.drag(1028, 283)
            if sent.read_text().splitlines() != ["58", "113", "59"]:
                raise AssertionError(f"unexpected keys after resizing and restoring: {sent.read_text()}")
            subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
            settled(env, empty, False)
            settings.write_text(normal + 'swap_keys = "m:comma"\nwide_keys = "m"\n')
            subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
            settled(env, empty, True)
            sent.write_text("")
            pointer.drag(1000, 283)
            pointer.drag(1045, 283)
            if sent.read_text().splitlines() != ["59", "58"]:
                raise AssertionError(f"expected comma and M after swapping: {sent.read_text()}")
    finally:
        for code in (58, 59, 113):
            swaymsg(root, env, f"unbindcode {code}")
    print("wide M and Left take clicks across their old edges and reset on show")


def check_magnifier(env, settings, pointer):
    settings.write_text("magnify_keys = true\nread_fields = false\nfade_seconds = 0\n")
    pointer.move_to(5, 715)
    time.sleep(0.2)
    empty = capture(env)
    with running(env, OSK, "show"):
        before = settled(env, empty, True)
        pointer.move_to(995, 283)  # M
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            screen = capture(env)
            bounds = ImageChops.difference(before, screen).getbbox()
            if bounds and bounds[1] < 210 and bounds[0] < 975 and bounds[2] > 1015:
                break
        else:
            raise AssertionError(f"missing enlarged preview above M: {bounds}")
        pointer.move_to(5, 715)
        deadline = time.monotonic() + 3
        while capture(env) != before:
            if time.monotonic() >= deadline:
                raise AssertionError("preview stayed visible after leaving the keyboard")
    print("hover magnification appears above M and clears on exit")


def check_key_release(env, settings, pointer):
    settings.write_text("fade_seconds = 0\nread_fields = false\n")
    pointer.move_to(5, 715)
    empty = capture(env)
    with running(env, OSK, "show"):
        before = settled(env, empty, True)
        # Sample the fill left of each label, away from the pointer and the border.
        m, a = (985, 283), (686, 237)
        pointer.move_to(995, 283)
        pointer.button(1)
        time.sleep(0.15)
        if capture(env).getpixel(m) == before.getpixel(m):
            raise AssertionError("M did not light up")
        pointer.button(0)
        pointer.move_to(698, 237)
        # Wait for the pointer move to reach the display, not a fixed frame rate.
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            screen = capture(env)
            if screen.getpixel(a) != before.getpixel(a):
                if screen.getpixel(m) != before.getpixel(m):
                    raise AssertionError("M stayed lit after moving to A")
                break
        else:
            raise AssertionError("A did not show hover")
        pointer.move_to(5, 715)
    print("a released key goes dark as the pointer moves on")


def check_accents(env, settings, pointer):
    settings.write_text("fade_seconds = 0\nread_fields = false\n")
    pointer.move_to(5, 715)
    time.sleep(0.2)
    empty = capture(env)
    with running(env, OSK, "show"):
        before = settled(env, empty, True)
        listener = listen(pointer)
        pointer.move_to(785, 191)
        pointer.button(1)
        time.sleep(0.8)
        strip = (780, 126, 1130, 165)
        if ImageChops.difference(before.crop(strip), capture(env).crop(strip)).getbbox() is None:
            raise AssertionError("holding e shows no accents")
        # The second one, which has to be let go of as well.
        for _ in range(5):
            pointer.move_by(9, -11)
        pointer.button(0)
        pointer.move_to(5, 715)
        time.sleep(0.7)
        if capture(env) != before:
            raise AssertionError("the accents did not go")
    # Some versions of xkbcommon write it as a number.
    symbols = keys_heard(listener, b"AD03")
    if not any(b"eacute" in key or b"0xe9" in key for key in symbols):
        raise AssertionError(f"no keymap with the accent: {symbols}")
    print("holding a key offers accents, and types the one the pointer goes to")


def check_picker(root, env, settings, pointer):
    settings.write_text("fade_seconds = 0\nread_fields = false\n")
    pointer.move_to(5, 715)
    time.sleep(0.2)
    empty = capture(env)
    with running(env, OSK, "show"):
        settled(env, empty, True)
        listener = listen(pointer)
        # The button in the title bar, and then the relaxed face, which is two characters.
        for place in [(1149, 32), (928, 166)]:
            pointer.move_to(*place)
            pointer.button(1)
            pointer.button(0)
            time.sleep(0.7)
    pointer.move_to(5, 715)
    symbols = keys_heard(listener, b"AD02")
    if not any(b"fe0f" in key.lower() for key in symbols):
        raise AssertionError(f"no keymap with the emoji: {symbols}")
    if (root / ".local/state/osk/emoji").read_text(encoding="utf-8") != "\u263a\ufe0f\n":
        raise AssertionError("the picker did not remember the emoji")
    print("the picker types an emoji and remembers it")


def check_real_keyboard(env, settings, pointer, keyboard):
    pointer.move_to(5, 715)
    time.sleep(0.2)
    empty = capture(env)
    for hides in "true", "false":
        settings.write_text(f"fade_seconds = 0\nread_fields = false\nhide_on_typing = {hides}\n")
        with running(env, OSK, "show"):
            before = settled(env, empty, True)
            # Click M, move away, then resume typing on the physical keyboard.
            pointer.drag(995, 283)
            keyboard_stays = capture(env) != empty
            keyboard.type_a()
            time.sleep(0.5)
            after = capture(env)
            if hides == "false" and after.getpixel((985, 283)) != before.getpixel((985, 283)):
                raise AssertionError("physical typing lit the last clicked letter again")
            if not keyboard_stays or (after == empty) != (hides == "true"):
                raise AssertionError(f"hide_on_typing = {hides}: wrong after a real key, or gone before it")
            subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
            settled(env, empty, True)
            # It has to listen without a click too.
            time.sleep(0.5)
            keyboard.type_a()
            time.sleep(0.5)
            if (capture(env) == empty) != (hides == "true"):
                raise AssertionError(f"hide_on_typing = {hides}: wrong after a real key without a click")
        settled(env, empty, False)
    print("typing on a real keyboard hides it when it should")


def check_profiles(env, settings, pointer):
    def profile(*args, ok=True):
        result = subprocess.run([OSK, "profile", *args], env=env, capture_output=True, text=True, timeout=5)
        if (result.returncode == 0) != ok:
            raise AssertionError(f"profile {args}: {result.stderr}")
        return result.stdout.strip()

    original = 'read_fields = false\nfade_seconds = 0\nscan_first = "m j"\n'
    settings.write_text(original)
    if profile() != "default":
        raise AssertionError("expected default profile")
    profile("create", "large")
    other = settings.with_name("profile-large.toml")
    if other.read_text() != original:
        raise AssertionError("profile copy lost file-only settings")
    other.write_text('high_contrast = true\nrecent_emoji = false\nswap_keys = "m:f"\n' + original)
    history = Path(env["HOME"]) / ".local/state/osk/emoji"
    history.parent.mkdir(parents=True, exist_ok=True)
    history.write_text("😀\n", encoding="utf-8")
    profile("create", "large", ok=False)
    profile("use", "../large", ok=False)
    profile("use", "missing", ok=False)
    pointer.move_to(5, 715)
    time.sleep(0.2)
    empty = capture(env)
    with running(env, OSK, "show"):
        plain = settled(env, empty, True)
        profile("use", "large")
        if profile() != "large":
            raise AssertionError("profile did not change")
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            screen = capture(env)
            if screen.getpixel((985, 283)) == (0, 0, 0) and screen != empty:
                break
        else:
            raise AssertionError("visible keyboard did not apply high contrast")
        time.sleep(0.5)
        pointer.drag(1245, 32)
        pointer.drag(1128, 121)
        if "scan_passes = 1" not in other.read_text() or settings.read_text() != original:
            raise AssertionError("setting not isolated to the active profile")
        if history.read_text(encoding="utf-8") != "😀\n":
            raise AssertionError("unrelated settings erased shared emoji history")
        profile("use", "default")
        deadline = time.monotonic() + 5
        while capture(env) != plain:
            if time.monotonic() >= deadline:
                raise AssertionError("default keyboard not restored")
    print("profiles switch live and keep settings separate")


def check_spoken_settings(root, env, settings, pointer):
    # The pointer is now parked outside the keyboard. Some compositors capture it too.
    empty = capture(env)
    engine = root / "espeak-ng"
    engine.write_text('''#!/bin/sh
case "$1" in
    --voices*) echo "5 en M English_(Great_Britain) gmw/en" ;;
    --stdin) echo "$(cat)" >> "$HOME/feedback" ;;
esac
''')
    engine.chmod(0o700)
    env = dict(env, PATH=f"{root}:{env['PATH']}")
    feedback = root / "feedback"
    feedback.write_text("")

    def expect(words):
        deadline = time.monotonic() + 3
        while not feedback.read_text() and time.monotonic() < deadline:
            time.sleep(0.05)
        if feedback.read_text().splitlines() != [words]:
            raise AssertionError(f"expected {words!r}, heard {feedback.read_text()!r}")
        feedback.write_text("")

    settings.write_text('speak_scan = true\nscan_first = "m j u"\nread_fields = false\nrepeat_ms = 0\n')
    with running(env, OSK, "show"):
        settled(env, empty, True)
        def scan(*args):
            subprocess.run([OSK, "switch", *args], env=env, check=True, timeout=5)

        scan("next")
        expect("m to u")
        scan()
        expect("m")
        scan("next")
        expect("j")
        scan("previous")
        expect("m")
        mailbox = str(root / f"osk-shown-{env['WAYLAND_DISPLAY']}.sock")
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as channel:
            channel.sendto(b"secret", mailbox)
            scan("next")
            time.sleep(0.5)
            if feedback.read_text():
                raise AssertionError("scan announced a secret field target")
            channel.sendto(b"field", mailbox)
            expect("j")
            scan("previous")
            expect("m")
    settled(env, empty, False)

    recent = root / ".local/state/osk/emoji"
    recent.parent.mkdir(parents=True, exist_ok=True)
    recent.write_text("😀\n", encoding="utf-8")
    settings.write_text("speak_keys = true\nread_fields = false\nfade_seconds = 0\nrepeat_ms = 0\n")
    with running(env, OSK, "show"):
        settled(env, empty, True)
        subprocess.run([OSK, "switch", "next"], env=env, check=True, timeout=5)
        for words in ("scan resumed", "scan paused"):
            subprocess.run([OSK, "switch", "pause"], env=env, check=True, timeout=5)
            expect(words)
        subprocess.run([OSK, "switch", "back"], env=env, check=True, timeout=5)
        pointer.drag(1149, 32)
        expect("emoji picker Recent")
        pointer.drag(1149, 32)
        expect("keyboard")
        pointer.drag(1245, 32)
        expect("general settings")
        pointer.drag(1128, 121)
        expect("scan rounds 1")
        pointer.drag(836, 32)
        expect("look settings")
        pointer.drag(1224, 121)
        expect("reduce motion on")
        pointer.drag(1224, 78)
        expect("keyboard layout split")
        pointer.drag(1106, 32)
        expect("sound settings")
        pointer.drag(1224, 177)
        expect("voice English Great Britain")
        pointer.drag(1224, 177)
        expect("voice Default")
        pointer.drag(1224, 121)
        pointer.drag(836, 32)
        pointer.drag(1224, 121)
        saved = settings.read_text()
        if "speak_keys = false" not in saved or "reduce_motion = false" not in saved or feedback.read_text():
            raise AssertionError("spoken settings did not go quiet")


def check_speech(root, env, settings, empty):
    # Hold the first sentence until a command skips it. The next two must
    # advance on child exit alone, including when the engine exits immediately.
    for name, script in {
        "wl-paste": "echo 'One. Two. Three.'",
        "espeak-ng": '''text=$(cat)
echo "$text" >> "$HOME/spoken"
if [ "$text" = One. ]; then exec sleep 30; fi''',
    }.items():
        executable = root / name
        executable.write_text("#!/bin/sh\n" + script + "\n")
        executable.chmod(0o700)
    env = dict(env, PATH=f"{root}:{env['PATH']}")
    spoken = root / "spoken"
    for controls in ("true", "false"):
        settings.write_text(f"speech_controls = {controls}\n")
        spoken.write_text("")
        with running(env, OSK, "speak") as reader:
            if controls == "true":
                settled(env, empty, True)
            deadline = time.monotonic() + 5
            while not spoken.stat().st_size:
                if reader.poll() is not None or time.monotonic() >= deadline:
                    raise AssertionError("speech engine did not start")
                time.sleep(0.05)
            check_idle(reader, f"speech with speech_controls={controls}")
            subprocess.run([OSK, "speak", "forward"], env=env, check=True, timeout=5)
            if reader.wait(timeout=5) != 0 or spoken.read_text().splitlines() != ["One.", "Two.", "Three."]:
                raise AssertionError("speech command or sentence completion missed")


def run(root):
    env = desktop(root)
    config = root / "sway.conf"
    config.write_text("swaybg_command -\noutput * mode 1280x720\n")
    settings = root / ".config/osk/config.toml"
    settings.parent.mkdir(parents=True)
    settings.write_text("fade_seconds = 0\nread_fields = false\n")
    with running(env, "sway", "-c", config) as sway:
        for _ in range(100):
            sockets = [p for p in root.glob("wayland-*") if p.is_socket()]
            if sockets or sway.poll() is not None:
                break
            time.sleep(0.05)
        if len(sockets) != 1 or sway.poll() is not None:
            raise RuntimeError("private Sway desktop did not start")
        env["WAYLAND_DISPLAY"] = sockets[0].name
        empty = capture(env)
        with running(env, OSK, "show") as keyboard:
            compare(empty, settled(env, empty, True))
            check_idle(keyboard, "visible")
            subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
            settled(env, empty, False)
            check_idle(keyboard, "hidden")
            subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
            compare(empty, settled(env, empty, True))
            if keyboard.poll() is not None:
                raise AssertionError("keyboard exited during hide/show")
            if os.environ.get("OSK_TEST_RETIRE") == "1":
                subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
                settled(env, empty, False)
                start = time.monotonic()
                if keyboard.wait(timeout=75) != 0 or time.monotonic() - start < 55:
                    raise AssertionError("expected a clean exit after a minute hidden")
                with running(env, OSK, "toggle"):
                    compare(empty, settled(env, empty, True))

        settled(env, empty, False)
        check_stall(root, env, empty, sway)
        settled(env, empty, False)
        pointer = Pointer(root / env["WAYLAND_DISPLAY"])
        check_drag(env, settings, pointer)
        check_resize(env, settings, pointer)
        check_reduced_motion(env, settings, pointer)
        check_arrows(root, env, settings, pointer)
        check_switches(env, settings, pointer)
        check_pointer_entry(root, env, settings, pointer)
        check_wide_keys(root, env, settings, pointer)
        check_magnifier(env, settings, pointer)
        check_key_release(env, settings, pointer)
        check_accents(env, settings, pointer)
        check_picker(root, env, settings, pointer)
        check_real_keyboard(env, settings, pointer, Keyboard(root / env["WAYLAND_DISPLAY"]))
        check_profiles(env, settings, pointer)
        check_spoken_settings(root, env, settings, pointer)
        check_turning(root, env, settings)
        check_screens(root, env, settings)
        check_speech(root, env, settings, empty)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        run(Path(directory))
