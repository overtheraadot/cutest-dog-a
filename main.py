#!/usr/bin/env python3
"""Cutest Dog Picture Showdown -- make.fun entry (account A).

A golden-retriever puppy sitting in a sunny meadow, head tilted ~7
degrees, big glossy eyes looking up at a small orange butterfly
resting on his nose. Pure Python 3 standard library only: a small
scanline rasterizer over a flat RGB bytearray (ellipses, polygons,
lines, arcs, per-row pre-blended soft shapes) plus a hand-rolled PNG
encoder (struct + zlib). No third-party imports, no image
files, no downloads, no network. Deterministic: fixed seed, no
timestamps, no unseeded randomness.

Writes the 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png (default
/output) and self-checks the gate (PNG, 1024x1024, <= 1 MiB).
"""

import hashlib
import math
import os
import random
import struct
import sys
import zlib

SEED = 20261201
W = H = 1024
HORIZON = 635  # sky/meadow boundary row (0.62 * 1024)

# ---------------------------------------------------------------- palette
GOLD = (224, 170, 94)
GOLD_DARK = (196, 138, 62)
GOLD_DEEP = (172, 114, 46)
GOLD_LIGHT = (240, 198, 130)
CREAM = (250, 228, 182)
CREAM_LIGHT = (253, 240, 210)
BROWN = (92, 58, 28)
DARK = (46, 30, 16)
NOSE = (58, 34, 22)
SKY_TOP = (168, 214, 240)
SKY_BOT = (255, 240, 205)
MEADOW_TOP = (150, 196, 110)
MEADOW_BOT = (96, 150, 76)
HILL = (132, 182, 104)
HILL2 = (122, 174, 98)
GLOW = (255, 244, 200)
WASH = (255, 226, 150)
VIG = (30, 20, 10)

rng = random.Random(SEED)
buf = bytearray(W * H * 3)


def lerp(a, b, t):
    return (int(a[0] + (b[0] - a[0]) * t),
            int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t))


def blend(fg, bg, alpha):
    """fg over bg at alpha/255; both RGB tuples -> RGB tuple."""
    ia = 255 - alpha
    return ((fg[0] * alpha + bg[0] * ia) // 255,
            (fg[1] * alpha + bg[1] * ia) // 255,
            (fg[2] * alpha + bg[2] * ia) // 255)


def sky_at(y):
    return lerp(SKY_TOP, SKY_BOT, min(max(y, 0), HORIZON) / HORIZON)


def meadow_at(y):
    t = (min(max(y, HORIZON), H - 1) - HORIZON) / (H - 1 - HORIZON)
    return lerp(MEADOW_TOP, MEADOW_BOT, t)


def grad_at(y):
    return sky_at(y) if y < HORIZON else meadow_at(y)


# ---------------------------------------------------------------- raster
def hspan(y, x0, x1, rgb):
    """Opaque horizontal span fill; rgb is a 3-byte bytes object."""
    if y < 0 or y >= H or x1 < x0:
        return
    if x0 < 0:
        x0 = 0
    if x1 >= W:
        x1 = W - 1
    if x1 < x0:
        return
    o = (y * W + x0) * 3
    n = x1 - x0 + 1
    buf[o:o + 3 * n] = rgb * n


def _ellipse_span(cx, cy, rx, ry, rot):
    """Yield (y, x_lo, x_hi) scanline spans of a (possibly rotated)
    ellipse. Rotation is in radians about (cx, cy)."""
    c = math.cos(rot)
    s = math.sin(rot)
    hw = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
    hh = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
    y0 = max(0, int(math.floor(cy - hh)))
    y1 = min(H - 1, int(math.ceil(cy + hh)))
    a = c / rx
    cc = -s / ry
    aa = a * a + cc * cc
    for y in range(y0, y1 + 1):
        dy = y - cy
        b = (s * dy - c * cx) / rx
        d = (s * cx + c * dy) / ry
        bb = 2.0 * (a * b + cc * d)
        c0 = b * b + d * d - 1.0
        disc = bb * bb - 4.0 * aa * c0
        if disc < 0.0:
            continue
        sq = math.sqrt(disc)
        x_lo = math.ceil((-bb - sq) / (2.0 * aa))
        x_hi = math.floor((-bb + sq) / (2.0 * aa))
        if x_hi >= x_lo:
            yield y, x_lo, x_hi


def fill_ellipse(cx, cy, rx, ry, col, rot=0.0):
    rgb = bytes(col)
    for y, x0, x1 in _ellipse_span(cx, cy, rx, ry, rot):
        hspan(y, x0, x1, rgb)


def fill_ellipse_fn(cx, cy, rx, ry, fn):
    """Opaque ellipse fill where fn(y) -> 3-byte colour for that row.
    Used for soft shapes whose colour is pre-blended against the
    vertical gradient behind them (exact, no per-pixel alpha loop)."""
    for y, x0, x1 in _ellipse_span(cx, cy, rx, ry, 0.0):
        hspan(y, x0, x1, fn(y))


def fill_ellipse_alpha(cx, cy, rx, ry, col, alpha, rot=0.0):
    """Per-pixel alpha blend fill; only for small shapes (bokeh)."""
    ia = 255 - alpha
    r0, g0, b0 = col
    ar, ag, ab = r0 * alpha, g0 * alpha, b0 * alpha
    for y, x0, x1 in _ellipse_span(cx, cy, rx, ry, rot):
        x0 = max(x0, 0)
        x1 = min(x1, W - 1)
        o = (y * W + x0) * 3
        for _ in range(x0, x1 + 1):
            buf[o] = (ar + buf[o] * ia) // 255
            buf[o + 1] = (ag + buf[o + 1] * ia) // 255
            buf[o + 2] = (ab + buf[o + 2] * ia) // 255
            o += 3


def plot(x, y, rgb, w=1):
    """Small w x w square centred on (x, y); rgb is 3-byte bytes."""
    xi = int(round(x))
    yi = int(round(y))
    r = w // 2
    for yy in range(yi - r, yi - r + w):
        hspan(yy, xi - r, xi - r + w - 1, rgb)


def line(x0, y0, x1, y1, col, width=1):
    """Bresenham line with square-cap thick points."""
    rgb = bytes(col)
    dx = x1 - x0
    dy = y1 - y0
    steps = int(max(abs(dx), abs(dy)))
    if steps == 0:
        plot(x0, y0, rgb, width)
        return
    for i in range(steps + 1):
        t = i / steps
        plot(x0 + dx * t, y0 + dy * t, rgb, width)


def polyline(pts, col, width=1):
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
             col, width)


def fill_poly(pts, col):
    """Scanline polygon fill (even-odd edge crossings)."""
    rgb = bytes(col)
    ys = [p[1] for p in pts]
    y0 = max(0, int(math.ceil(min(ys))))
    y1 = min(H - 1, int(math.floor(max(ys))))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            hspan(y, int(math.ceil(xs[k])), int(math.floor(xs[k + 1])),
                  rgb)


def arc(cx, cy, rx, ry, a0, a1, col, width=1, rot_c=None, rot_a=0.0):
    """Arc sampled as thick points; angles in degrees, 0 = 3 o'clock,
    increasing clockwise (y grows downwards). If rot_c
    is given, each point is rotated rot_a radians about rot_c."""
    rgb = bytes(col)
    span = abs(a1 - a0)
    n = max(8, int(span / 6))
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        px = cx + rx * math.cos(a)
        py = cy + ry * math.sin(a)
        if rot_c is not None:
            px, py = rot_pt(px, py, rot_c[0], rot_c[1], rot_a)
        plot(px, py, rgb, width)


def rot_pt(x, y, cx, cy, ang):
    """Rotate point (x, y) by ang radians about (cx, cy)."""
    c = math.cos(ang)
    s = math.sin(ang)
    dx = x - cx
    dy = y - cy
    return (cx + dx * c - dy * s, cy + dx * s + dy * c)


# ---------------------------------------------------------------- background
def make_background():
    # sky gradient, then meadow gradient: one opaque span per row
    for y in range(HORIZON):
        hspan(y, 0, W - 1, bytes(sky_at(y)))
    for y in range(HORIZON, H):
        hspan(y, 0, W - 1, bytes(meadow_at(y)))
    # soft sun glow, upper right: concentric discs pre-blended
    # against the sky colour of each row (exact, span fills only)
    gx, gy = 799, 164
    for r, a in ((340, 26), (260, 34), (180, 48), (120, 70)):
        fill_ellipse_fn(gx, gy, r, r,
                        lambda y, a=a: bytes(blend(GLOW, sky_at(y), a)))
    # soft haze band across the horizon
    fill_ellipse_fn(512, 640, 700, 60,
                    lambda y: bytes(blend((205, 228, 175), grad_at(y), 55)))
    # distant soft hills
    fill_ellipse(-220 + 420, 560 + 100, 420, 100, HILL)
    fill_ellipse(480 + 385, 590 + 95, 385, 95, HILL2)
    # bokeh dots drifting in the light (small: per-pixel alpha is fine)
    for _ in range(46):
        x = rng.uniform(0, W)
        y = rng.uniform(40, 560)
        r = rng.uniform(6, 26)
        col = rng.choice([(255, 255, 255), (255, 238, 180),
                          (255, 214, 150), (255, 200, 190)])
        a = rng.randint(18, 55)
        fill_ellipse_alpha(x, y, r, r, col, a)
    # tiny meadow flowers
    for _ in range(90):
        x = rng.uniform(10, W - 10)
        y = rng.uniform(640, 1000)
        r = rng.uniform(3, 7)
        col = rng.choice([(255, 255, 255), (255, 214, 120),
                          (255, 170, 190), (200, 220, 255)])
        fill_ellipse(x, y, r, r, col)
    # grass blades along the bottom
    for _ in range(160):
        x = rng.uniform(0, W)
        y0 = rng.uniform(930, 1024)
        h = rng.uniform(18, 55)
        lean = rng.uniform(-14, 14)
        col = rng.choice([(84, 138, 66), (110, 164, 84), (70, 122, 58)])
        line(x, y0, x + lean, y0 - h, col, 2)


# ---------------------------------------------------------------- dog
def fur_strokes(cx, cy, rx, ry, n, cols, rot_c=None, rot_a=0.0,
                length=14, width=3):
    """Short strokes hugging an ellipse edge, for a furry outline."""
    for _ in range(n):
        ang = rng.uniform(0, 6.28318)
        f = rng.uniform(0.92, 1.0)
        ex = cx + rx * 0.97 * f * math.cos(ang)
        ey = cy + ry * 0.97 * f * math.sin(ang)
        a2 = ang + rng.uniform(-0.5, 0.5)
        dx = math.cos(a2) * length
        dy = math.sin(a2) * length
        p0 = (ex, ey)
        p1 = (ex + dx, ey + dy)
        if rot_c is not None:
            p0 = rot_pt(p0[0], p0[1], rot_c[0], rot_c[1], rot_a)
            p1 = rot_pt(p1[0], p1[1], rot_c[0], rot_c[1], rot_a)
        line(p0[0], p0[1], p1[0], p1[1], rng.choice(cols), width)


# Head centre and tilt (radians; negative = tilted to one side).
HX, HY = 512, 430
TILT = math.radians(-7)
HC = (HX, HY)


def head_pt(x, y):
    """A point drawn in head space, rotated by the head tilt."""
    return rot_pt(x, y, HX, HY, TILT)


def make_dog():
    # soft ground shadow, pre-blended against the meadow gradient
    fill_ellipse_fn(512, 957, 212, 27,
                    lambda y: bytes(blend((40, 70, 30), meadow_at(y), 110)))

    # ---- body (sitting puppy) ----
    fill_ellipse(512, 790, 194, 190, GOLD)
    fill_ellipse(512, 805, 120, 145, CREAM)
    # haunch shading: dark gold at alpha 80 over solid gold body,
    # pre-blended to an opaque colour (exact on a solid background)
    haunch = blend(GOLD_DARK, GOLD, 80)
    fill_ellipse(394, 825, 76, 125, haunch)
    fill_ellipse(630, 825, 76, 125, haunch)
    fur_strokes(512, 790, 194, 190, 90,
                [GOLD, GOLD_DARK, GOLD_LIGHT, GOLD_DEEP])

    # ---- front legs and paws ----
    for cx in (428, 596):
        fill_ellipse(cx, 860, 52, 80, GOLD_LIGHT)
        fill_ellipse(cx, 930, 58, 32, CREAM)
        for k in (-1, 0, 1):
            x = cx + k * 26
            line(x, 928, x, 956, GOLD_DARK, 3)
    fur_strokes(428, 860, 52, 80, 24,
                [GOLD, GOLD_LIGHT, GOLD_DARK], length=10)
    fur_strokes(596, 860, 52, 80, 24,
                [GOLD, GOLD_LIGHT, GOLD_DARK], length=10)

    # ---- head: floppy ears first, skull over the top ----
    for sgn in (-1, 1):
        ex, ey = head_pt(HX + sgn * 178, HY + 50)
        fill_ellipse(ex, ey, 62, 140, GOLD_DEEP, TILT)
        ex, ey = head_pt(HX + sgn * 178, HY + 47)
        fill_ellipse(ex, ey, 44, 118, GOLD_DARK, TILT)
        ex, ey = head_pt(HX + sgn * 178, HY + 45)
        fill_ellipse(ex, ey, 26, 85, (150, 96, 40), TILT)

    # skull
    fill_ellipse(HX, HY, 195, 180, GOLD, TILT)
    # forehead tuft
    for dx, dy, w in ((-70, -150, 26), (-20, -168, 30),
                      (35, -160, 26), (80, -140, 22)):
        arc(HX + dx, HY + dy, w, w, 200, 340, GOLD_LIGHT, 7,
            rot_c=HC, rot_a=TILT)
    fur_strokes(HX, HY, 195, 180, 80,
                [GOLD, GOLD_DARK, GOLD_LIGHT, GOLD_DEEP],
                rot_c=HC, rot_a=TILT, length=11)

    # cheeks / blush: pink at alpha 60 over solid gold, pre-blended
    blush = blend((255, 150, 130), GOLD, 60)
    for sgn in (-1, 1):
        bx, by = head_pt(HX + sgn * 148, HY + 92)
        fill_ellipse(bx, by, 42, 30, blush, TILT)

    # ---- muzzle ----
    mx, my = head_pt(HX, HY + 115)
    fill_ellipse(mx, my, 118, 63, CREAM, TILT)
    mx, my = head_pt(HX, HY + 137)
    fill_ellipse(mx, my, 88, 41, CREAM_LIGHT, TILT)

    # ---- eyes: big, glossy, looking up at the butterfly ----
    for sgn in (-1, 1):
        ex, ey = head_pt(HX + sgn * 96, HY - 28)
        fill_ellipse(ex, ey, 52, 56, (250, 236, 205), TILT)
        fill_ellipse(ex, ey, 40, 46, (94, 58, 26), TILT)
        px, py = head_pt(HX + sgn * 96, HY - 34)
        fill_ellipse(px, py, 24, 28, (20, 12, 8), TILT)
        hx, hy = head_pt(HX + sgn * 96 - 12, HY - 58)
        fill_ellipse(hx, hy, 14, 14, (255, 255, 255), TILT)
        sx, sy = head_pt(HX + sgn * 96 + 19, HY - 13)
        fill_ellipse(sx, sy, 7, 7, blend((255, 255, 255),
                                          (94, 58, 26), 220), TILT)
        # upper lash line and eyebrow tuft
        arc(HX + sgn * 96, HY - 37, 54, 49, 180, 360, BROWN, 6,
            rot_c=HC, rot_a=TILT)
        arc(HX + sgn * 96, HY - 98, 44, 22, 200, 340, GOLD_LIGHT, 7,
            rot_c=HC, rot_a=TILT)

    # ---- nose ----
    nose_pts = [head_pt(x, y) for (x, y) in
                ((HX - 52, HY + 62), (HX + 52, HY + 62),
                 (HX + 34, HY + 108), (HX - 34, HY + 108))]
    fill_poly(nose_pts, NOSE)
    nx, ny = head_pt(HX, HY + 80)
    fill_ellipse(nx, ny, 52, 24, NOSE, TILT)
    hx, hy = head_pt(HX - 13, HY + 72)
    fill_ellipse(hx, hy, 14, 10,
                 blend((255, 255, 255), NOSE, 110), TILT)
    # mouth: gentle smile curves
    arc(HX - 29, HY + 127, 29, 31, 20, 160, BROWN, 5,
        rot_c=HC, rot_a=TILT)
    arc(HX + 29, HY + 127, 29, 31, 20, 160, BROWN, 5,
        rot_c=HC, rot_a=TILT)
    # whisker dots
    dot = blend((150, 110, 70), CREAM_LIGHT, 160)
    for sgn in (-1, 1):
        for dx, dy in ((58, 18), (78, 38), (52, 44)):
            wx, wy = head_pt(HX + sgn * dx, HY + 96 + dy)
            fill_ellipse(wx, wy, 3, 3, dot, TILT)

    # ---- butterfly resting on the nose bridge ----
    # Wings spread up between the eyes: rimmed orange wings, white
    # spots, dark body, curled antennae with dotted tips. Each wing
    # is rotated sgn*16 degrees about the body point, then the whole
    # head tilt is applied on top.
    bx, by = HX, HY + 66
    for sgn in (-1, 1):
        wang = math.radians(sgn * 16)
        for (ox, oy, rx, ry, col) in (
                # upper wing: rim, orange, pale inner, white dots
                (sgn * 30, -38, 30, 36, (198, 108, 32)),
                (sgn * 30, -38, 25, 31, (255, 176, 66)),
                (sgn * 30, -38, 16, 22, (255, 205, 110)),
                (sgn * 30 - 2, -58, 6, 6, (255, 255, 255)),
                (sgn * 30 + 4, -28, 6, 6, (255, 255, 255)),
                # lower wing: smaller, same rim treatment
                (sgn * 26, 10, 22, 20, (198, 108, 32)),
                (sgn * 26, 10, 18, 16, (255, 158, 80)),
                (sgn * 26, 10, 10, 9, (255, 196, 130))):
            wx, wy = rot_pt(bx + ox, by + oy, bx, by, wang)
            wx, wy = rot_pt(wx, wy, HX, HY, TILT)
            fill_ellipse(wx, wy, rx, ry, col, wang + TILT)
    # body, head dot and antennae (drawn last, on top of the wings)
    b0 = head_pt(bx, by - 46)
    b1 = head_pt(bx, by + 24)
    line(b0[0], b0[1], b1[0], b1[1], DARK, 6)
    hx, hy = head_pt(bx, by - 46)
    fill_ellipse(hx, hy, 6, 6, DARK, TILT)
    for sgn in (-1, 1):
        pts = [head_pt(bx - sgn * dx, by - dy) for (dx, dy) in
               ((2, 48), (5, 58), (11, 68), (17, 76), (23, 80))]
        polyline(pts, DARK, 3)
        fill_ellipse(pts[-1][0], pts[-1][1], 4, 4, DARK, TILT)


# ---------------------------------------------------------------- finish
def warm_light_vignette():
    """Warm sun wash from the upper right + gentle vignette, in one
    bounded per-pixel pass over only the pixels either effect can
    touch (the wash disc and the frame edges). Wash alpha is the
    cumulative 60/34/14 of the three nested discs; the vignette
    blends toward dark brown by up to 35% at the corners."""
    wcx, wcy = 819, 123
    for y in range(H):
        dyw = y - wcy
        dyw2 = dyw * dyw
        intervals = []
        if dyw2 < 313600:  # 560^2: inside the wash disc
            wr = int(math.sqrt(313600 - dyw2))
            intervals.append((max(0, wcx - wr), min(W - 1, wcx + wr)))
        # vignette: q = ((x-512)^2 + (y-512)^2) / 512^2; darkens
        # once q passes 0.6, up to 35% at q = 1.5
        dyv = y - 512
        dyv2 = dyv * dyv
        need = 157286 - dyv2  # 0.6 * 512^2
        if need <= 0:
            intervals.append((0, W - 1))
        else:
            vx = int(math.sqrt(need))
            if 512 - vx - 1 >= 0:
                intervals.append((0, 512 - vx - 1))
            if 512 + vx + 1 <= W - 1:
                intervals.append((512 + vx + 1, W - 1))
        if not intervals:
            continue
        intervals.sort()
        merged = [list(intervals[0])]
        for a, b in intervals[1:]:
            if a <= merged[-1][1] + 1:
                if b > merged[-1][1]:
                    merged[-1][1] = b
            else:
                merged.append([a, b])
        for x0, x1 in merged:
            o = (y * W + x0) * 3
            for x in range(x0, x1 + 1):
                dxw = x - wcx
                d2 = dxw * dxw + dyw2
                if d2 < 78400:
                    a = 60
                elif d2 < 176400:
                    a = 34
                elif d2 < 313600:
                    a = 14
                else:
                    a = 0
                if a:
                    ia = 255 - a
                    buf[o] = (buf[o] * ia + 255 * a) // 255
                    buf[o + 1] = (buf[o + 1] * ia + 226 * a) // 255
                    buf[o + 2] = (buf[o + 2] * ia + 150 * a) // 255
                dxv = x - 512
                qnum = dxv * dxv + dyv2
                if qnum > 157286:
                    k = 350 * (qnum - 157286) // 235930
                    if k > 350:
                        k = 350
                    ik = 1000 - k
                    buf[o] = (buf[o] * ik + 30 * k) // 1000
                    buf[o + 1] = (buf[o + 1] * ik + 20 * k) // 1000
                    buf[o + 2] = (buf[o + 2] * ik + 10 * k) // 1000
                o += 3


# ---------------------------------------------------------------- PNG
def _chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return out


def encode_png():
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: None
        raw += buf[y * W * 3:(y + 1) * W * 3]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    return png


# ---------------------------------------------------------------- main
def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")

    make_background()
    make_dog()
    warm_light_vignette()
    png = encode_png()
    with open(out_path, "wb") as f:
        f.write(png)

    # ---- gate self-check ----
    ok = False
    fmt = "?"
    size = (0, 0)
    nbytes = os.path.getsize(out_path)
    with open(out_path, "rb") as f:
        head = f.read(33)
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", head[16:24])
        size = (w, h)
        fmt = "PNG"
    ok = fmt == "PNG" and size == (W, H) and nbytes <= 1_048_576
    sha = hashlib.sha256(png).hexdigest()
    print(f"wrote {out_path}")
    print(f"format={fmt} size={size[0]}x{size[1]} bytes={nbytes} "
          f"sha256={sha} gate={'PASS' if ok else 'FAIL'}")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
