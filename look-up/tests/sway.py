"""Run real screen recognition and check the rendered definition on private Sway."""
import argparse
import io
import statistics
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PIL import ImageOps, Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
# Reuse the repo's virtual pointer and compositor process cleanup.
sys.path.insert(0, str(ROOT.parent / "osk/tests"))
from desktop import Pointer, capture, running


def wait_for_frame(env, ready):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        image = capture(env)
        if ready(image):
            return image
        time.sleep(0.025)
    raise AssertionError("expected frame did not appear")


def has_yellow(image):
    # Allow antialiasing and the entrance fade over the greyscale fixture.
    return any(min(r, g) - b > 50 for _, (r, g, b) in image.getcolors(image.width * image.height))


def check(root, env, font, pointer, light):
    theme = "light" if light else "dark"
    config = root / ".config/look-up/config.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(f'offline = true\ntheme = "{theme}"\n')
    bg, fg = (255, 0) if light else (0, 255)
    page = Image.new("RGB", (1280, 720), (bg,) * 3)
    ImageDraw.Draw(page).text((640, 180), "serendipity", anchor="mm",
                              fill=(fg,) * 3, font=ImageFont.truetype(str(font), 26))
    path = root / "page.png"
    page.save(path)
    with running(env, "swaybg", "-i", path, "-m", "center"):
        # Some compositors include the virtual cursor in screencopies.
        pointer.move_to(5, 715)
        box = (500, 150, 780, 210)
        word = page.crop(box)
        wait_for_frame(env, lambda im: im.crop(box) == word)
        pointer.move_to(640, 180)
        started = time.monotonic()
        with running(env, ROOT / "look-up") as app:
            feedback = highlight = None
            frames = []
            paper = (246, 246, 248) if light else (42, 42, 45)
            while time.monotonic() - started < 3:
                screen = capture(env)
                elapsed = time.monotonic() - started
                # Both the cue and the highlight are yellow. Only the latter
                # extends well beyond the 20 px pointer cue.
                if feedback is None and has_yellow(screen.crop(box)):
                    feedback = elapsed
                if highlight is None and has_yellow(screen.crop((575, 165, 620, 195))):
                    highlight = elapsed
                if screen.getpixel((640, 230)) != (bg,) * 3:
                    frames.append((elapsed, screen.crop((458, 235, 820, 363))))
                    if elapsed - frames[0][0] >= 0.2:
                        break
            if not frames or feedback is None or highlight is None:
                raise AssertionError(f"missing card or feedback: {feedback=} {highlight=}")
            if screen.getpixel((640, 230)) != paper:
                raise AssertionError(f"expected settled {theme} card")
            status = Path(f"/proc/{app.pid}/status").read_text().splitlines()
            peak = int(next(row for row in status if row.startswith("VmHWM:")).split()[1])
        # Read the captured frames after sampling so OCR cannot delay the next frame.
        if not readable(frames[-1][1], light):
            raise AssertionError("missing dictionary heading or definition")
        visible = next(t for t, card in frames if t == frames[-1][0] or readable(card, light))
        print(f"{theme} feedback {feedback:.3f}s, highlight {highlight:.3f}s, "
              f"definition {visible:.3f}s, peak app RSS {peak} KiB")
        if visible > 3 or peak > 96 * 1024:
            raise AssertionError("lookup exceeded desktop budget")
        return feedback, highlight, visible, peak


def readable(card, light):
    if not light:
        card = ImageOps.invert(card)
    data = io.BytesIO()
    card.resize((724, 256)).save(data, "PNG")
    text = subprocess.check_output(["tesseract", "stdin", "stdout", "--psm", "6"],
                                   input=data.getvalue(), timeout=10).decode().lower()
    return "dictionary" in text and "fortunate discoveries" in " ".join(text.split())


def run(root, runs):
    env = dict(HOME=str(root), PATH=os.environ["PATH"], XDG_RUNTIME_DIR=str(root),
               WLR_BACKENDS="headless", WLR_RENDERER="pixman", WLR_LIBINPUT_NO_DEVICES="1")
    font = next(Path(os.getenv("LOOK_UP_FONT_DIR", "/usr/share/fonts")).rglob("DejaVuSans.ttf"))
    fonts = root / "fonts"
    fonts.mkdir()
    (fonts / font.name).symlink_to(font)
    config = root / "fonts.conf"
    config.write_text(f"<fontconfig><dir>{fonts}</dir><cachedir>{root}/cache</cachedir></fontconfig>")
    env["FONTCONFIG_FILE"] = str(config)
    sway_config = root / "sway.conf"
    sway_config.write_text("swaybg_command -\noutput * mode 1280x720\nxwayland disable\n")
    with running(env, "sway", "-c", sway_config) as sway:
        for _ in range(100):
            sockets = [p for p in root.glob("wayland-*") if p.is_socket()]
            if sockets or sway.poll() is not None:
                break
            time.sleep(0.05)
        if len(sockets) != 1 or sway.poll() is not None:
            raise RuntimeError("private Sway did not start")
        env["WAYLAND_DISPLAY"] = sockets[0].name
        pointer = Pointer(sockets[0])
        for light in (False, True):
            samples = [check(root, env, font, pointer, light) for _ in range(runs)]
            if runs > 1:
                theme = "light" if light else "dark"
                for name, values in zip(("feedback_s", "highlight_s", "definition_s", "rss_KiB"),
                                        zip(*samples)):
                    print(f"{theme} {name} median={statistics.median(values):.3f} "
                          f"max={max(values):.3f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=1, help="fresh launches per theme")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        run(Path(directory), args.runs)
