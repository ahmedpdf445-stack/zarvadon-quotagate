"""Render the demo video from real command output.

The frames are drawn, not screen-captured: this machine has no display. What
they show is the literal stdout of ``python3 -m quotagate demo``, captured to
``demo/demo_output.txt`` and revealed line by line. No output is edited.

    python3 -m quotagate demo > demo/demo_output.txt
    python3 demo/render_video.py
"""
from __future__ import annotations

import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT_TXT = HERE / "demo_output.txt"
OUT_MP4 = HERE / "quotagate-demo.mp4"

W, H = 1280, 720
BG = (13, 17, 23)
BAR = (22, 27, 34)
FG = (230, 237, 243)
DIM = (139, 148, 158)
ACCENT = (88, 166, 255)
GREEN = (63, 185, 80)
YELLOW = (210, 168, 255)
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

font = ImageFont.truetype(FONT_PATH, 16)
font_bold = ImageFont.truetype(FONT_BOLD, 16)
font_title = ImageFont.truetype(FONT_BOLD, 16)

MAX_CHARS = 120
MAX_LINES = 29  # what fits between the title bar and the bottom edge
FPS = 12
HOLD_FRAMES = 18


def wrap(line: str) -> list[str]:
    if len(line) <= MAX_CHARS:
        return [line]
    return textwrap.wrap(line, MAX_CHARS, subsequent_indent="    ", break_long_words=True) or [""]


def colour_for(line: str) -> tuple:
    if line.startswith("$"):
        return GREEN
    if line.strip() and set(line.strip()) == {"="}:
        return ACCENT
    if line.strip().startswith("source:") or line.strip().startswith("weights:"):
        return DIM
    if line.startswith("input tokens") or line.startswith("wrong answers") or line.startswith("list cost"):
        return YELLOW
    return FG


def chrome(draw: ImageDraw.ImageDraw, title: str) -> None:
    draw.rectangle([0, 0, W, 38], fill=BAR)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        draw.ellipse([18 + i * 22, 13, 30 + i * 22, 25], fill=c)
    draw.text((110, 11), title, font=font_title, fill=DIM)


def frame(lines: list[str], title: str) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    chrome(draw, title)
    y = 58
    for line in lines:
        draw.text((28, y), line, font=font_bold if line.startswith("$") else font, fill=colour_for(line))
        y += 21
    return img


def main() -> int:
    raw = OUT_TXT.read_text(encoding="utf-8").splitlines()
    lines: list[str] = []
    for line in raw:
        lines.extend(wrap(line))

    script: list[tuple[list[str], int]] = []
    visible: list[str] = ["$ python3 -m quotagate demo", ""]
    for line in lines:
        visible.append(line)
        script.append((list(visible[-MAX_LINES:]), 1))
        if line.strip() and set(line.strip()) == {"="}:
            script.append((list(visible), HOLD_FRAMES // 2))
    script.append((list(visible[-MAX_LINES:]), HOLD_FRAMES))

    end_card = [
        "",
        "  github.com/ahmedpdf445-stack/zarvadon-quotagate",
        "",
        "  46 tests   |   no API key   |   no network   |   every number reproducible offline",
        "",
        "  ZARVADON",
    ]

    tmp = HERE / "frames"
    tmp.mkdir(exist_ok=True)
    n = 0
    for snapshot, hold in script:
        img = frame(snapshot, "quotagate - python3 -m quotagate demo")
        for _ in range(hold):
            img.save(tmp / f"f{n:05d}.png")
            n += 1
    for _ in range(FPS * 4):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        chrome(d, "quotagate")
        y = 260
        for line in end_card:
            d.text((90, y), line, font=font_title if line.strip().startswith("github") else font, fill=FG)
            y += 34
        img.save(tmp / f"f{n:05d}.png")
        n += 1

    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
         "-i", str(tmp / "f%05d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-crf", "24", str(OUT_MP4)],
        check=True,
    )
    print(f"{n} frames -> {OUT_MP4} ({OUT_MP4.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
