"""Exercise the release binary on an isolated 1280x720 Wayland desktop."""
import io
import os
from pathlib import Path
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
    driver = next(Path("/usr/share/vulkan/icd.d").glob("lvp*.json"))
    env["VK_DRIVER_FILES"] = str(driver)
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
    if changed > reference.width * reference.height * 0.015:
        raise AssertionError("keyboard appearance changed")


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
            time.sleep(2)
            screen = capture(env)
            if keyboard.poll() is not None or screen == empty:
                raise RuntimeError("keyboard did not appear")
            compare(empty, screen)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        run(Path(directory))
