#!/usr/bin/env python3
"""Render the chaos-cat profile GIFs.

The banner used to be a hand-drawn binary (see commit ebe5c46, then
42aa838 which stripped the caption bar). This script is the
regeneration path: same desk, same PROD box, same WAL recovery, a
larger solid cat that stays in the ending.

    python3 scripts/render_chaos_cat.py

Writes assets/chaos-cat-v2.gif (dark) and assets/chaos-cat-v2-light.gif.
The v2 names are intentional: the profile used to ship chaos-cat.gif, and
browsers kept that cached file after the art changed.
Requires Pillow. Optional: gifsicle, used when it is on PATH.
"""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 900, 210
DESK_Y = 186
BOX_W, BOX_H = 196, 64
FONT_PATH = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf"

# Colors sampled from the original chaos-cat.gif, plus the light panel.
DARK = {
    "bg": (13, 17, 22),
    "speck": (32, 42, 54),
    "desk": (82, 94, 110),
    "desk_dim": (48, 54, 61),
    "cat": (255, 159, 67),
    "cat_dark": (218, 92, 30),
    "cat_deep": (168, 64, 16),
    "cream": (255, 228, 196),
    "ink": (62, 34, 18),
    "text": (240, 246, 252),
    "muted": (139, 148, 158),
    "green": (63, 185, 80),
    "amber": (227, 179, 65),
    "red": (248, 81, 73),
    "wal": (88, 166, 255),
    "box": (22, 27, 34),
    "mug": (122, 84, 58),
    "mug_dark": (74, 48, 34),
    "coffee": (48, 30, 20),
    "steam": (150, 162, 172),
    "blush": (255, 140, 110),
}

LIGHT = {
    "bg": (246, 241, 230),
    "speck": (214, 204, 186),
    "desk": (72, 80, 92),
    "desk_dim": (176, 166, 150),
    "cat": (242, 132, 32),
    "cat_dark": (196, 78, 16),
    "cat_deep": (150, 54, 12),
    "cream": (255, 236, 214),
    "ink": (62, 34, 18),
    "text": (28, 32, 38),
    "muted": (90, 96, 104),
    "green": (22, 120, 52),
    "amber": (168, 98, 8),
    "red": (176, 36, 36),
    "wal": (20, 86, 170),
    "box": (255, 252, 246),
    "mug": (138, 90, 58),
    "mug_dark": (84, 54, 36),
    "coffee": (62, 38, 24),
    "steam": (150, 140, 128),
    "blush": (230, 110, 90),
}


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH if bold else FONT_REG, size)


FONT_TITLE = font(15)
FONT_SUB = font(13)
FONT_BUBBLE = font(14)
FONT_TINY = font(11)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def palette_image(colors: dict) -> Image.Image:
    flat: list[int] = []
    for rgb in colors.values():
        flat.extend(rgb)
    # A few extras the AA text fringes snap toward.
    for rgb in ((0, 0, 0), (255, 255, 255), (255, 196, 120), (255, 210, 160)):
        flat.extend(rgb)
    flat.extend([0] * (768 - len(flat)))
    img = Image.new("P", (1, 1))
    img.putpalette(flat[:768])
    return img


def quantize(frame: Image.Image, pal: Image.Image) -> Image.Image:
    return frame.convert("RGB").quantize(palette=pal, dither=Image.Dither.NONE)


def draw_specks(d: ImageDraw.ImageDraw, p: dict, shift: int = 0) -> None:
    # Sparse terminal dust. Fixed spots so frames don't shimmer.
    spots = (
        (40, 28), (120, 46), (210, 18), (300, 52), (410, 24),
        (520, 40), (640, 16), (730, 48), (820, 30), (80, 90),
        (160, 120), (250, 78), (480, 88), (600, 110), (770, 96),
        (860, 70), (54, 150), (340, 140), (700, 150), (880, 130),
    )
    col = p["speck"]
    for i, (x, y) in enumerate(spots):
        if (i + shift) % 7 == 0:
            continue
        d.point((x, y), fill=col)
        if i % 4 == 0:
            d.point((x + 2, y), fill=col)


def draw_desk(d: ImageDraw.ImageDraw, p: dict) -> None:
    d.line([(18, DESK_Y), (882, DESK_Y)], fill=p["desk"], width=2)
    d.line([(18, DESK_Y + 4), (882, DESK_Y + 4)], fill=p["desk_dim"], width=1)
    for x in (28, 862):
        d.line([(x, DESK_Y), (x, H - 6)], fill=p["desk"], width=2)
        d.line([(x + 8, DESK_Y + 10), (x + 8, H - 6)], fill=p["desk_dim"], width=1)
        d.line([(x, H - 6), (x + 8, H - 6)], fill=p["desk"], width=2)


def draw_mug(d: ImageDraw.ImageDraw, p: dict, steam: float) -> None:
    x, y = 46, DESK_Y
    d.rounded_rectangle([x, y - 32, x + 20, y - 2], radius=3, fill=p["mug"], outline=p["mug_dark"], width=2)
    d.ellipse([x + 3, y - 34, x + 17, y - 28], fill=p["coffee"])
    d.arc([x + 14, y - 26, x + 28, y - 12], 280, 80, fill=p["mug_dark"], width=2)
    for i in range(3):
        sy = y - 40 - ((steam + i * 0.33) % 1.0) * 16
        sx = x + 8 + int(math.sin(steam * 6 + i) * 2)
        r = 1 if i != 1 else 2
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=p["steam"])


def text_size(text: str, fnt: ImageFont.FreeTypeFont) -> tuple[int, int]:
    b = fnt.getbbox(text)
    return b[2] - b[0], b[3] - b[1]


def draw_box_art(
    p: dict,
    kind: str,
    wal: float,
    glitch: bool,
) -> Image.Image:
    im = Image.new("RGBA", (BOX_W, BOX_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    border = {
        "ok": p["green"],
        "warn": p["amber"],
        "glitch": p["amber"],
        "crash": p["red"],
        "wal": p["wal"],
    }[kind]
    d.rounded_rectangle([1, 1, BOX_W - 2, BOX_H - 2], radius=4, fill=p["box"], outline=border, width=2)
    # Corner ticks, same idea as the original bracketed panel.
    tick = border
    for cx, cy, sx, sy in (
        (1, 1, 1, 1),
        (BOX_W - 12, 1, -1, 1),
        (1, BOX_H - 12, 1, -1),
        (BOX_W - 12, BOX_H - 12, -1, -1),
    ):
        d.rectangle([cx, cy, cx + 10, cy + 3], fill=tick)
        d.rectangle([cx if sx > 0 else cx + 7, cy, (cx + 3) if sx > 0 else cx + 10, cy + 10], fill=tick)

    if kind == "wal":
        title = "WAL REPLAY"
        pct = int(wal * 100)
        sub = f"{pct:3d}%"
        title_c = p["wal"]
        sub_c = p["wal"]
    elif kind == "crash":
        title = "CRASH"
        sub = "500 ERR"
        title_c = p["red"]
        sub_c = p["red"]
    elif kind in ("warn", "glitch"):
        title = "PR\u2588D" if glitch else "PROD"
        sub = "W RN" if glitch else "WARN!"
        title_c = p["amber"]
        sub_c = p["amber"]
    else:
        title = "PROD"
        sub = "200 OK"
        title_c = p["text"]
        sub_c = p["green"]

    tw, th = text_size(title, FONT_TITLE)
    d.text(((BOX_W - tw) / 2, 10), title, font=FONT_TITLE, fill=title_c)

    if kind == "wal":
        bar_x, bar_y, bar_w, bar_h = 16, 40, BOX_W - 70, 8
        d.rectangle([bar_x, bar_y, bar_x + bar_w, bar_y + bar_h], outline=p["wal"], width=1)
        fill_w = max(0, int((bar_w - 2) * wal))
        if fill_w:
            d.rectangle([bar_x + 1, bar_y + 1, bar_x + 1 + fill_w, bar_y + bar_h - 1], fill=p["wal"])
        d.text((bar_x + bar_w + 8, 36), sub, font=FONT_SUB, fill=sub_c)
        return im

    if glitch:
        sw = text_size("W", FONT_SUB)[0] + 16 + text_size("RN", FONT_SUB)[0]
    else:
        sw = text_size(sub, FONT_SUB)[0]
    led_n = 3
    led_r = 4
    gap = 5
    leds_w = led_n * led_r * 2 + (led_n - 1) * gap
    block = leds_w + 8 + sw
    x0 = (BOX_W - block) / 2
    y_led = 42
    on = {"ok": 2, "warn": 3, "glitch": 1, "crash": 0}[kind]
    led_color = {"ok": p["green"], "warn": p["amber"], "glitch": p["amber"], "crash": p["red"]}[kind]
    for i in range(led_n):
        x = x0 + i * (led_r * 2 + gap)
        box = [x, y_led, x + led_r * 2, y_led + led_r * 2]
        if i < on and not (glitch and i == 1):
            d.ellipse(box, fill=led_color)
        else:
            d.ellipse(box, outline=led_color, width=1)
    label_x = x0 + leds_w + 8
    label_y = 38
    if glitch:
        # W + a drawn warning triangle + RN. The font glyph for ⚠ is too small here.
        d.text((label_x, label_y), "W", font=FONT_SUB, fill=sub_c)
        ww, _ = text_size("W", FONT_SUB)
        tx = label_x + ww + 2
        ty = label_y + 2
        d.polygon([(tx + 6, ty), (tx, ty + 12), (tx + 12, ty + 12)], fill=sub_c)
        d.polygon([(tx + 6, ty + 3), (tx + 3, ty + 10), (tx + 9, ty + 10)], fill=p["box"])
        d.rectangle([tx + 5, ty + 5, tx + 7, ty + 8], fill=sub_c)
        d.text((tx + 14, label_y), "RN", font=FONT_SUB, fill=sub_c)
    else:
        d.text((label_x, label_y), sub, font=FONT_SUB, fill=sub_c)
    return im


def _ellipse(d: ImageDraw.ImageDraw, cx: float, cy: float, rx: float, ry: float, **kw) -> None:
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], **kw)


def _stroke_poly(d: ImageDraw.ImageDraw, pts: list[tuple[float, float]], color, width: int) -> None:
    if len(pts) < 2:
        return
    d.line(pts, fill=color, width=width, joint="curve")


def draw_cat_sprite(p: dict, st: dict) -> Image.Image:
    """Solid sitting cat. Feet bottom-center at (CX, SH - 2)."""
    sw, sh = 340, 176
    cx = 176
    feet = sh - 2
    im = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    stretch = st["stretch"]
    squash = st["squash"]
    body_rx = 58 * stretch
    body_ry = 40 * squash
    body_cy = feet - 28 - body_ry * 0.15
    # Head sits on the body. Glance nudges it toward the mug or the box.
    head_dx = st["glance"] * 12 + st["paw"] * 0.05
    head_rx, head_ry = 46, 36
    head_cy = body_cy - body_ry - head_ry + 22

    # Tail: one curve, behind the body, swishing with `tail`.
    tail_phase = st["tail"]
    hip = (cx - body_rx * 0.55, body_cy + 6)
    pts = []
    for i in range(18):
        t = i / 17
        swing = math.sin(tail_phase) * (10 + 16 * t)
        x = hip[0] - t * 78 - swing * 0.35
        y = hip[1] - math.sin(t * math.pi) * (52 + math.sin(tail_phase) * 14) + t * 18
        pts.append((x, y))
    _stroke_poly(d, pts, p["cat_deep"], 16)
    _stroke_poly(d, pts, p["cat_dark"], 12)
    _stroke_poly(d, pts, p["cat"], 8)
    tip = pts[-1]
    _ellipse(d, tip[0], tip[1], 6, 6, fill=p["cat"])

    # Body, outline then fill, cream chest so the round mass reads.
    _ellipse(d, cx, body_cy, body_rx + 3, body_ry + 3, fill=p["cat_deep"])
    _ellipse(d, cx, body_cy, body_rx, body_ry, fill=p["cat"])
    _ellipse(d, cx + 6, body_cy + 10, 24, 18 * squash, fill=p["cream"])

    # Ears before the head fill covers their base.
    ear_lift = st["ear"] * -8
    ear_base_y = head_cy - head_ry + 16
    ears = [
        [  # left
            (cx - 34 + head_dx, ear_base_y + 8),
            (cx - 46 + head_dx, ear_base_y + 4),
            (cx - 28 + head_dx, ear_base_y - 32 + ear_lift),
        ],
        [  # right
            (cx + 18 + head_dx, ear_base_y + 6),
            (cx + 40 + head_dx, ear_base_y + 2),
            (cx + 22 + head_dx, ear_base_y - 34 + (0 if st["ear"] else 0)),
        ],
    ]
    for tri in ears:
        d.polygon(tri, fill=p["cat_deep"])
    # Inner ears, slightly inset toward the centroid.
    for tri in ears:
        mx = sum(pt[0] for pt in tri) / 3
        my = sum(pt[1] for pt in tri) / 3
        inner = [(pt[0] * 0.72 + mx * 0.28, pt[1] * 0.72 + my * 0.28) for pt in tri]
        d.polygon(inner, fill=p["blush"])

    _ellipse(d, cx + head_dx, head_cy, head_rx + 3, head_ry + 3, fill=p["cat_deep"])
    _ellipse(d, cx + head_dx, head_cy, head_rx, head_ry, fill=p["cat"])

    # Face is the kaomoji ( • ω • ). Eyes swap; the omega stays.
    # Drawn after the pixel pass so the mouth does not collapse into a frown.
    face = {
        "fcx": cx + head_dx,
        "fcy": head_cy + 1,
        "glance": st["glance"],
        "kind": st["eyes"],
        "cream": p["cream"],
        "blush": p["blush"],
        "ink": p["ink"],
    }

    # Paws on the desk. The licking paw is drawn after the face so it covers the mouth.
    paw_y = feet - 8
    _ellipse(d, cx - 22, paw_y, 14, 8, fill=p["cream"])
    if st["paw"] > 0 and st["paw_up"] <= 0:
        x0 = cx + body_rx * 0.45
        y0 = body_cy + 4
        x1 = x0 + st["paw"]
        y1 = y0 + min(8, st["paw"] * 0.05)
        d.line([(x0, y0), (x1, y1)], fill=p["cat"], width=10)
        d.line([(x0, y0), (x1, y1)], fill=p["cat_dark"], width=2)
        _ellipse(d, x1, y1, 11, 8, fill=p["cream"])
    elif st["paw_up"] <= 0:
        _ellipse(d, cx + 20, paw_y, 14, 8, fill=p["cream"])

    # Chunk the body to 2px blocks. The face is drawn after, at full res.
    small = im.resize((sw // 2, sh // 2), Image.Resampling.BOX)
    im = small.resize((sw, sh), Image.Resampling.NEAREST)
    d = ImageDraw.Draw(im)
    _draw_face(d, face)

    if st["paw_up"] > 0:
        lift = st["paw_up"]
        px = face["fcx"] + 16
        py = face["fcy"] + 4 + (1 - lift) * 26
        _ellipse(d, px, py, 13, 10, fill=p["cream"])
        _ellipse(d, px, py, 13, 10, outline=p["cat_dark"], width=1)
        d.line([(px - 5, py + 2), (px + 5, py + 2)], fill=p["ink"], width=1)
    return im


def _bowl(cx: float, cy: float, rx: float, ry: float) -> list[tuple[float, float]]:
    """U-shaped bowl, opening upward. Two of these side by side read as ω."""
    pts = []
    for i in range(12):
        a = math.pi * i / 11
        pts.append((cx - math.cos(a) * rx, cy + math.sin(a) * ry))
    return pts


def _paren(cx: float, cy: float, rx: float, ry: float, side: int) -> list[tuple[float, float]]:
    pts = []
    for i in range(14):
        t = i / 13
        a = (math.pi / 2 + math.pi * t) if side < 0 else (-math.pi / 2 + math.pi * t)
        pts.append((cx + math.cos(a) * rx, cy + math.sin(a) * ry))
    return pts


def _draw_face(d: ImageDraw.ImageDraw, face: dict) -> None:
    cream = face["cream"]
    fcx = face["fcx"]
    fcy = face["fcy"]
    kind = face["kind"]
    eye_dx = 18
    eye_y = fcy - 6
    _stroke_poly(d, _paren(fcx - 36, fcy, 7, 16, -1), cream, 2)
    _stroke_poly(d, _paren(fcx + 36, fcy, 7, 16, 1), cream, 2)

    def eye(x: float) -> None:
        shift = face["glance"] * 8
        if kind == "blink":
            d.line([(x - 6, eye_y), (x + 6, eye_y)], fill=cream, width=2)
        elif kind == "happy":
            _stroke_poly(d, _bowl(x, eye_y - 2, 6, 4), cream, 2)
        elif kind == "big":
            d.ellipse([x - 8, eye_y - 8, x + 8, eye_y + 8], outline=cream, width=2)
            px = x + shift
            d.ellipse([px - 3, eye_y - 3, px + 3, eye_y + 3], fill=cream)
        else:
            d.ellipse([x - 4 + shift, eye_y - 4, x + 4 + shift, eye_y + 4], fill=cream)

    eye(fcx - eye_dx)
    eye(fcx + eye_dx)
    # ω sitting under the eyes.
    _stroke_poly(d, _bowl(fcx - 6, fcy + 6, 6, 5), cream, 2)
    _stroke_poly(d, _bowl(fcx + 6, fcy + 6, 6, 5), cream, 2)
    _ellipse(d, fcx - 22, fcy + 8, 4, 2, fill=face["blush"])
    _ellipse(d, fcx + 22, fcy + 8, 4, 2, fill=face["blush"])


def paste(base: Image.Image, sprite: Image.Image, xy: tuple[int, int]) -> None:
    base.alpha_composite(sprite, dest=xy)


def render_frame(p: dict, st: dict) -> Image.Image:
    im = Image.new("RGBA", (W, H), p["bg"])
    d = ImageDraw.Draw(im)
    draw_specks(d, p, shift=int(st["tail"] * 2) % 5)
    draw_desk(d, p)
    draw_mug(d, p, st["steam"])

    cat = draw_cat_sprite(p, st)
    # Sprite feet sit at the bottom center of the sprite.
    paste(im, cat, (int(st["cx"] - 176), DESK_Y - (cat.size[1] - 2)))

    if st["bubble"]:
        bub = st["bubble"]
        fnt = FONT_BUBBLE
        tw, th = text_size(bub, fnt)
        bw, bh = tw + 16, th + 10
        bx = int(st["cx"] + 58)
        by = 8
        d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=8, fill=p["box"], outline=p["cat"], width=2)
        d.text((bx + 8, by + 3), bub, font=fnt, fill=p["cat"])
        # Tail of the bubble toward the ear.
        d.polygon([(bx + 8, by + bh - 1), (bx + 16, by + bh - 1), (bx + 4, by + bh + 7)], fill=p["cat"])

    kind = st["box"]
    art = draw_box_art(p, "glitch" if st["glitch"] else kind, st["wal"], st["glitch"])
    if st["box_rot"]:
        art = art.rotate(-st["box_rot"], resample=Image.Resampling.BICUBIC, expand=True, fillcolor=(0, 0, 0, 0))
    box_x = int(st["box_x"])
    box_y = int(DESK_Y - BOX_H - 4 + st["box_dy"])
    # Center the rotated art on the unrotated box origin.
    ox = box_x - (art.size[0] - BOX_W) // 2
    oy = box_y - (art.size[1] - BOX_H) // 2
    paste(im, art, (ox, oy))

    if st["shake"]:
        shaken = Image.new("RGBA", (W, H), p["bg"])
        phase = st["shake"]
        dx = (4, -6, 5, -3)[phase % 4]
        dy = (2, -2, 1, -1)[phase % 4]
        shaken.paste(im, (dx, dy))
        # One torn scanline, two or three frames only.
        band = im.crop((0, 78, W, 96))
        shaken.paste(band, (8 if phase % 2 == 0 else -8, 78))
        im = shaken

    return im.convert("RGB")


def base_state(**over) -> dict:
    st = {
        "cx": 292.0,
        "stretch": 1.0,
        "squash": 1.0,
        "glance": 0.0,
        "ear": 0.0,
        "tail": 0.4,
        "eyes": "dot",
        "paw": 0.0,
        "paw_up": 0.0,
        "bubble": None,
        "box": "ok",
        "box_x": 528.0,
        "box_dy": 0.0,
        "box_rot": 0.0,
        "glitch": False,
        "wal": 0.0,
        "shake": 0,
        "steam": 0.0,
    }
    st.update(over)
    return st


def build_timeline() -> list[tuple[dict, int]]:
    """Storyboard. Durations are milliseconds. The last pose is held ~1.5s."""
    frames: list[tuple[dict, int]] = []

    def add(ms: int, **kw) -> None:
        frames.append((base_state(**kw), ms))

    # Idle: blink, tail, a look at the mug, an ear flick.
    add(180, tail=0.3, steam=0.0, eyes="dot")
    add(140, tail=0.8, steam=0.25, eyes="blink")
    add(200, tail=1.4, steam=0.45, eyes="dot")
    add(260, tail=2.0, steam=0.7, eyes="dot", glance=-1, ear=1)  # mug
    add(180, tail=2.5, steam=0.9, eyes="dot", glance=1)  # box
    add(140, tail=3.0, steam=1.1, eyes="blink")
    add(200, tail=3.4, steam=1.3, eyes="dot", ear=1)

    # Thought: (...) -> (!) -> (>:3)
    add(420, tail=3.8, steam=1.5, bubble="(...)", eyes="dot", glance=1)
    add(300, tail=4.3, steam=1.7, bubble="(!)", eyes="big", glance=1)
    add(460, tail=4.8, steam=1.9, bubble="(>:3)", eyes="big", glance=1, ear=1)

    # Butt wiggle + big eyes, then the pounce.
    wiggle = (-12, 14, -16, 14, -10, 8, 0)
    for i, dx in enumerate(wiggle):
        add(
            80,
            cx=292 + dx,
            tail=5.2 + i * 0.7,
            steam=2.1,
            eyes="big",
            glance=1,
            stretch=1.06,
            squash=0.94,
        )
    add(90, cx=300, tail=9.0, steam=2.3, eyes="big", stretch=1.18, squash=0.78, paw=12, glance=1)
    add(80, cx=330, tail=9.4, steam=2.4, eyes="big", stretch=1.28, squash=0.72, paw=36, glance=1)
    add(80, cx=368, tail=9.8, steam=2.5, eyes="big", stretch=1.34, squash=0.7, paw=78, glance=1)
    # Paw lands. Box bounces, text glitches, screen shakes.
    add(70, cx=386, tail=10.2, steam=2.6, eyes="big", stretch=1.22, squash=0.8, paw=96, glance=1,
        box="warn", box_dy=-8, glitch=True, shake=1)
    add(70, cx=380, tail=10.4, steam=2.7, eyes="big", stretch=1.16, squash=0.84, paw=90, glance=1,
        box="warn", box_dy=-3, glitch=True, shake=2)
    add(80, cx=376, tail=10.6, steam=2.8, eyes="big", paw=84, glance=1,
        box="warn", box_dy=0, glitch=True, shake=3)
    add(90, cx=376, tail=10.8, steam=2.9, eyes="dot", paw=70, glance=1, box="warn", box_x=548, box_dy=-2)

    # Push the box toward the right edge. Keep the panel on screen until it crashes.
    for i, (cx, bx) in enumerate(((400, 575), (428, 620), (450, 660))):
        add(80, cx=cx, tail=11 + i * 0.4, steam=3.0 + i * 0.1, eyes="big", paw=64 - i * 10,
            glance=1, box="warn", box_x=bx, stretch=1.12, squash=0.86)

    # Red crash, readable, then it tips off the desk. Cat recoils.
    add(160, cx=440, tail=12.4, steam=3.3, eyes="big", glance=1, paw=8,
        box="crash", box_x=640, box_dy=-2, box_rot=6, shake=1)
    add(140, cx=424, tail=12.7, steam=3.45, eyes="big", glance=1,
        box="crash", box_x=690, box_dy=10, box_rot=16, shake=2)
    add(80, cx=410, tail=13.0, steam=3.6, eyes="big", glance=1,
        box="crash", box_x=760, box_dy=28, box_rot=34)
    add(80, cx=400, tail=13.2, steam=3.7, eyes="big", glance=1,
        box="crash", box_x=830, box_dy=62, box_rot=58)
    add(90, cx=392, tail=13.4, steam=3.85, eyes="dot", glance=1,
        box="crash", box_x=900, box_dy=120, box_rot=84)
    # Empty beat: cat alone with the mug, looking where the box went.
    add(220, cx=392, tail=13.8, steam=4.0, eyes="dot", glance=1)
    add(160, cx=392, tail=14.2, steam=4.2, eyes="blink", glance=-1)

    # WAL replay brings the panel back up onto the desk.
    wal_steps = (0.05, 0.18, 0.32, 0.48, 0.63, 0.78, 0.9, 1.0)
    for i, pct in enumerate(wal_steps):
        dy = (1 - pct) * 36
        add(
            110,
            cx=392,
            tail=14.6 + i * 0.25,
            steam=4.4 + i * 0.15,
            eyes="dot" if i % 3 else "blink",
            glance=1,
            box="wal",
            box_x=548,
            box_dy=dy,
            wal=pct,
        )

    # Lands as 200 OK and bounces.
    add(90, cx=400, tail=16.8, steam=5.6, eyes="big", glance=1, box="ok", box_x=548, box_dy=-12)
    add(80, cx=404, tail=17.0, steam=5.7, eyes="happy", glance=1, box="ok", box_x=548, box_dy=-4)
    add(80, cx=408, tail=17.2, steam=5.8, eyes="happy", glance=0, box="ok", box_x=548, box_dy=-7)
    add(100, cx=412, tail=17.4, steam=5.9, eyes="happy", box="ok", box_x=548, box_dy=0, ear=1)

    # Proud sit, lick a paw, then look at the mug (next one).
    add(200, cx=412, tail=17.8, steam=6.1, eyes="happy", box="ok", box_x=548, squash=0.96, stretch=1.04)
    add(160, cx=412, tail=18.2, steam=6.3, eyes="blink", paw_up=0.45, box="ok", box_x=548)
    add(220, cx=412, tail=18.6, steam=6.5, eyes="happy", paw_up=1.0, box="ok", box_x=548)
    add(200, cx=412, tail=19.0, steam=6.7, eyes="blink", paw_up=1.0, box="ok", box_x=548)
    add(180, cx=412, tail=19.4, steam=6.9, eyes="happy", paw_up=0.4, box="ok", box_x=548)
    # Glance at the mug, and hold that pose beside 200 OK.
    add(260, cx=408, tail=19.8, steam=7.1, eyes="dot", glance=-1, ear=1, box="ok", box_x=548)
    add(1500, cx=404, tail=20.6, steam=7.4, eyes="dot", glance=-1, box="ok", box_x=548, ear=1)
    return frames


def render_theme(colors: dict, timeline: list[tuple[dict, int]]) -> tuple[list[Image.Image], list[int]]:
    pal = palette_image(colors)
    images: list[Image.Image] = []
    durations: list[int] = []
    for st, ms in timeline:
        images.append(quantize(render_frame(colors, st), pal))
        durations.append(ms)
    return images, durations


def save_gif(path: Path, images: list[Image.Image], durations: list[int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(
        path,
        save_all=True,
        append_images=images[1:],
        duration=durations,
        loop=0,
        optimize=True,
        disposal=1,
    )
    gifsicle = shutil.which("gifsicle")
    if gifsicle:
        subprocess.run(
            [gifsicle, "-O3", "--no-warnings", "-o", str(path), str(path)],
            check=True,
        )


def orange_pixels(im: Image.Image) -> int:
    rgb = im.convert("RGB")
    px = rgb.load()
    width, height = rgb.size
    count = 0
    for y in range(height):
        for x in range(width):
            r, g, b = px[x, y]
            if r > 180 and 60 < g < 210 and b < 140:
                count += 1
    return count


def check(path: Path) -> None:
    im = Image.open(path)
    assert im.size == (W, H), im.size
    assert 200 <= im.size[1] <= 220
    total = 0
    n = im.n_frames
    for i in range(n):
        im.seek(i)
        total += im.info.get("duration", 0)
    im.seek(0)
    first_cat = orange_pixels(im.convert("RGB"))
    im.seek(n - 1)
    end_cat = orange_pixels(im.convert("RGB"))
    end_hold = im.info.get("duration", 0)
    size = path.stat().st_size
    print(
        f"{path.name}: {im.size[0]}x{im.size[1]} {n} frames "
        f"{total/1000:.2f}s end_hold={end_hold}ms "
        f"orange first={first_cat} end={end_cat} bytes={size}"
    )
    if end_cat < 2500:
        raise SystemExit(f"{path.name}: ending frame is missing the cat ({end_cat} orange px)")
    if end_hold < 1000:
        raise SystemExit(f"{path.name}: ending pose is held {end_hold}ms, want >= 1000")
    if size > 1_000_000:
        raise SystemExit(f"{path.name}: {size} bytes exceeds 1 MB")
    if first_cat < 2500:
        raise SystemExit(f"{path.name}: cat silhouette is too thin ({first_cat} orange px)")


def write_sheet(path: Path, images: list[Image.Image], labels: list[str]) -> None:
    scale = 0.45
    tw, th = int(W * scale), int(H * scale)
    cols = 4
    rows = (len(images) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 16)), (12, 14, 18))
    draw = ImageDraw.Draw(sheet)
    label_font = font(11)
    for i, (im, label) in enumerate(zip(images, labels)):
        fr = im.convert("RGB").resize((tw, th), Image.Resampling.NEAREST)
        r, c = divmod(i, cols)
        x, y = c * tw, r * (th + 16)
        sheet.paste(fr, (x, y))
        draw.text((x + 2, y + th), label, font=label_font, fill=(255, 180, 90))
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("assets"))
    parser.add_argument("--sheet", type=Path, default=None, help="also write a contact sheet")
    parser.add_argument("--stills", type=Path, default=None, help="directory for key stills")
    args = parser.parse_args()

    timeline = build_timeline()
    total_ms = sum(ms for _, ms in timeline)
    print(f"timeline: {len(timeline)} frames, {total_ms/1000:.2f}s")

    dark_imgs, durations = render_theme(DARK, timeline)
    light_imgs, _ = render_theme(LIGHT, timeline)

    dark_path = args.out / "chaos-cat-v2.gif"
    light_path = args.out / "chaos-cat-v2-light.gif"
    save_gif(dark_path, dark_imgs, durations)
    save_gif(light_path, light_imgs, durations)
    check(dark_path)
    check(light_path)

    if args.sheet:
        labels = [f"{i}:{ms}" for i, (_, ms) in enumerate(timeline)]
        write_sheet(args.sheet, [im.convert("RGB") for im in dark_imgs], labels)
        print(f"sheet {args.sheet}")

    if args.stills:
        args.stills.mkdir(parents=True, exist_ok=True)
        # Indices picked to show idle, scheme, impact, fall, wal, ending.
        wanted = {
            0: "idle",
            7: "thought",
            9: "scheme",
            12: "wiggle",
            17: "pounce",
            22: "fall",
            28: "wal",
            len(dark_imgs) - 1: "ending",
        }
        for idx, name in wanted.items():
            dark_imgs[idx].convert("RGB").save(args.stills / f"dark-{name}.png")
            light_imgs[idx].convert("RGB").save(args.stills / f"light-{name}.png")
        print(f"stills {args.stills}")


if __name__ == "__main__":
    main()
