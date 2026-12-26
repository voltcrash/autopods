"""Exercise the release binary on an isolated 1280x720 Wayland desktop."""
import io
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
from contextlib import contextmanager

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
OSK = HERE.parent / "osk"


@contextmanager
def running(env, *command):
    with subprocess.Popen(command, env=env) as process:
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
    with log.open("w") as out, subprocess.Popen(
        [OSK, "show"], env=dict(env, WAYLAND_DEBUG="client"), stderr=out
    ) as keyboard:
        try:
            settled(env, empty, True)
            subprocess.run([OSK, "hide"], env=env, check=True, timeout=5)
            settled(env, empty, False)
            with log.open() as lines:
                lines.seek(0, os.SEEK_END)
                subprocess.run([OSK, "show"], env=env, check=True, timeout=5)
                deadline = time.monotonic() + 5
                while "ack_configure" not in lines.readline():
                    if time.monotonic() >= deadline:
                        raise AssertionError("keyboard was not told its size")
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
        finally:
            keyboard.terminate()
            keyboard.wait(timeout=5)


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
        check_speech(root, env, settings, empty)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        run(Path(directory))
