#!/usr/bin/env python3
"""Cutest Dog Picture Showdown — make.fun entry (account A).

Draws a golden-retriever puppy sitting in a sunny meadow, head tilted,
big glossy eyes looking up at a small butterfly resting on its nose.
Everything is drawn programmatically with Pillow: shapes, gradients,
layered fur tones and soft shading. No image files, no downloads,
no network. Deterministic: fixed seed, no timestamps, no unseeded
randomness.

Writes the 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png (default
/output) and self-checks the gate (PNG, 1024x1024, <= 1 MiB).
"""

import hashlib
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

SEED = 20261201
W = 1024          # final size
S = 2             # supersample factor (draw at 2048, downscale)
CW = W * S        # canvas size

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

rng = random.Random(SEED)


def B(x0, y0, x1, y1):
    """Scale a 1024-space bounding box to canvas space."""
    return [x0 * S, y0 * S, x1 * S, y1 * S]


def P(x, y):
    return (x * S, y * S)


def ellipse(draw, box, **kw):
    draw.ellipse(B(*box), **kw)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- background
def make_background():
    bg = Image.new("RGB", (CW, CW))
    d = ImageDraw.Draw(bg)
    horizon = int(0.62 * CW)
    # sky gradient
    for y in range(horizon):
        d.line([(0, y), (CW, y)], fill=lerp(SKY_TOP, SKY_BOT, y / horizon))
    # meadow gradient
    for y in range(horizon, CW):
        t = (y - horizon) / (CW - horizon)
        d.line([(0, y), (CW, y)], fill=lerp(MEADOW_TOP, MEADOW_BOT, t))
    # soft sun glow, upper right
    glow = Image.new("RGBA", (CW, CW), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx, cy = int(0.78 * CW), int(0.16 * CW)
    for r, a in ((340, 26), (260, 34), (180, 48), (120, 70)):
        gd.ellipse([cx - r, cy - r, cx + r, cy + r],
                   fill=(255, 244, 200, a))
    bg = Image.alpha_composite(bg.convert("RGBA"), glow)
    del glow, gd  # free the full-size glow layer promptly (peak memory)
    d = ImageDraw.Draw(bg)
    # distant soft hills
    d.ellipse(B(-220, 560, 620, 760), fill=HILL + (255,))
    d.ellipse(B(480, 590, 1250, 780), fill=(122, 174, 98, 255))
    # bokeh dots drifting in the light
    for _ in range(46):
        x = rng.uniform(0, W)
        y = rng.uniform(40, 560)
        r = rng.uniform(6, 26)
        col = rng.choice([(255, 255, 255), (255, 238, 180),
                          (255, 214, 150), (255, 200, 190)])
        a = rng.randint(18, 55)
        d.ellipse(B(x - r, y - r, x + r, y + r), fill=col + (a,))
    # tiny meadow flowers (will blur into soft colour)
    for _ in range(90):
        x = rng.uniform(10, W - 10)
        y = rng.uniform(640, 1000)
        r = rng.uniform(3, 7)
        col = rng.choice([(255, 255, 255), (255, 214, 120),
                          (255, 170, 190), (200, 220, 255)])
        d.ellipse(B(x - r, y - r, x + r, y + r), fill=col + (255,))
    # grass blades along the bottom
    for _ in range(160):
        x = rng.uniform(0, W)
        y0 = rng.uniform(930, 1024)
        h = rng.uniform(18, 55)
        lean = rng.uniform(-14, 14)
        col = rng.choice([(84, 138, 66), (110, 164, 84), (70, 122, 58)])
        d.line([P(x, y0), P(x + lean, y0 - h)], fill=col + (255,),
               width=2 * S)
    return bg.filter(ImageFilter.GaussianBlur(radius=9 * S))


# ---------------------------------------------------------------- dog
def fur_strokes(draw, cx, cy, rx, ry, n, cols, length=14, width=3):
    """Short strokes hugging an ellipse edge, for a furry outline."""
    for _ in range(n):
        ang = rng.uniform(0, 6.28318)
        ex = cx + rx * 0.97 * rng.uniform(0.92, 1.0) * __import__("math").cos(ang)
        ey = cy + ry * 0.97 * rng.uniform(0.92, 1.0) * __import__("math").sin(ang)
        a2 = ang + rng.uniform(-0.5, 0.5)
        dx = __import__("math").cos(a2) * length
        dy = __import__("math").sin(a2) * length
        draw.line([P(ex, ey), P(ex + dx, ey + dy)],
                  fill=rng.choice(cols) + (255,), width=width * S)


def make_dog():
    import math
    layer = Image.new("RGBA", (CW, CW), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # soft ground shadow
    sh = Image.new("RGBA", (CW, CW), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse(B(300, 930, 724, 985),
                               fill=(40, 70, 30, 110))
    layer = Image.alpha_composite(layer,
                                  sh.filter(ImageFilter.GaussianBlur(10 * S)))
    del sh  # free the full-size shadow layer promptly (peak memory)
    d = ImageDraw.Draw(layer)

    # ---- body (sitting puppy) ----
    ellipse(d, (318, 600, 706, 980), fill=GOLD + (255,))
    # belly / chest patch, lighter
    ellipse(d, (392, 660, 632, 950), fill=CREAM + (255,))
    # haunches shading (own layer: ImageDraw replaces pixels, so a
    # semi-transparent fill drawn directly would let the meadow show
    # through — blend it properly instead)
    shade = Image.new("RGBA", (CW, CW), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.ellipse(B(318, 700, 470, 950), fill=GOLD_DARK + (80,))
    sd.ellipse(B(554, 700, 706, 950), fill=GOLD_DARK + (80,))
    layer = Image.alpha_composite(
        layer, shade.filter(ImageFilter.GaussianBlur(6 * S)))
    del shade  # free the full-size shade layer promptly (peak memory)
    d = ImageDraw.Draw(layer)
    fur_strokes(d, 512, 790, 194, 190, 90,
                [GOLD, GOLD_DARK, GOLD_LIGHT, GOLD_DEEP])

    # ---- front legs and paws ----
    for cx in (428, 596):
        ellipse(d, (cx - 52, 780, cx + 52, 940), fill=GOLD_LIGHT + (255,))
        ellipse(d, (cx - 58, 898, cx + 58, 962), fill=CREAM + (255,))
        # toe lines
        for k in (-1, 0, 1):
            x = cx + k * 26
            d.line([P(x, 928), P(x, 956)], fill=GOLD_DARK + (200,),
                   width=3 * S)
    fur_strokes(d, 428, 860, 52, 80, 24,
                [GOLD, GOLD_LIGHT, GOLD_DARK], length=10)
    fur_strokes(d, 596, 860, 52, 80, 24,
                [GOLD, GOLD_LIGHT, GOLD_DARK], length=10)

    # ---- head (own layer, tilted) ----
    head = Image.new("RGBA", (CW, CW), (0, 0, 0, 0))
    hd = ImageDraw.Draw(head)
    hx, hy = 512, 430

    # floppy ears, hanging beside the head
    for sgn in (-1, 1):
        ex = hx + sgn * 178
        # ear: long rounded flap
        hd.ellipse(B(ex - 62, hy - 90, ex + 62, hy + 190),
                   fill=GOLD_DEEP + (255,))
        hd.ellipse(B(ex - 44, hy - 70, ex + 44, hy + 165),
                   fill=GOLD_DARK + (255,))
        # ear inner shading
        hd.ellipse(B(ex - 26, hy - 40, ex + 26, hy + 130),
                   fill=(150, 96, 40, 255))

    # skull
    ellipse(hd, (hx - 195, hy - 185, hx + 195, hy + 175), fill=GOLD + (255,))
    # forehead tuft
    for k, (dx, dy, w) in enumerate(((-70, -150, 26), (-20, -168, 30),
                                     (35, -160, 26), (80, -140, 22))):
        hd.arc(B(hx + dx - w, hy + dy - w, hx + dx + w, hy + dy + w),
               start=200, end=340, fill=GOLD_LIGHT + (255,), width=7 * S)
    fur_strokes(hd, hx, hy, 195, 180, 80,
                [GOLD, GOLD_DARK, GOLD_LIGHT, GOLD_DEEP], length=11)

    # cheeks / blush
    for sgn in (-1, 1):
        bl = Image.new("RGBA", (CW, CW), (0, 0, 0, 0))
        ImageDraw.Draw(bl).ellipse(
            B(hx + sgn * 148 - 42, hy + 62, hx + sgn * 148 + 42, hy + 122),
            fill=(255, 150, 130, 60))
        head = Image.alpha_composite(head, bl.filter(
            ImageFilter.GaussianBlur(8 * S)))
        del bl  # free the full-size blush layer promptly (peak memory)
        hd = ImageDraw.Draw(head)

    # ---- muzzle ----
    ellipse(hd, (hx - 118, hy + 52, hx + 118, hy + 178), fill=CREAM + (255,))
    ellipse(hd, (hx - 88, hy + 96, hx + 88, hy + 178),
             fill=CREAM_LIGHT + (255,))

    # ---- eyes: big, glossy, looking up at the butterfly ----
    for sgn in (-1, 1):
        ex = hx + sgn * 96
        ey = hy - 28
        # eye white hint / lid
        hd.ellipse(B(ex - 52, ey - 56, ex + 52, ey + 56),
                   fill=(250, 236, 205, 255))
        # iris
        hd.ellipse(B(ex - 40, ey - 46, ex + 40, ey + 46),
                   fill=(94, 58, 26, 255))
        # pupil, shifted up (gaze on the butterfly)
        hd.ellipse(B(ex - 24, ey - 34, ex + 24, ey + 22),
                   fill=(20, 12, 8, 255))
        # big glossy highlight
        hd.ellipse(B(ex - 26, ey - 44, ex + 2, ey - 16),
                   fill=(255, 255, 255, 255))
        # small secondary sparkle
        hd.ellipse(B(ex + 12, ey + 8, ex + 26, ey + 22),
                   fill=(255, 255, 255, 220))
        # upper lash line
        hd.arc(B(ex - 54, ey - 58, ex + 54, ey + 40), start=180, end=360,
               fill=BROWN + (255,), width=6 * S)
        # eyebrow tuft
        hd.arc(B(ex - 44, ey - 92, ex + 44, ey - 48), start=200, end=340,
               fill=GOLD_LIGHT + (255,), width=7 * S)

    # ---- nose ----
    hd.polygon([P(hx - 52, hy + 62), P(hx + 52, hy + 62),
                P(hx + 34, hy + 108), P(hx - 34, hy + 108)],
               fill=NOSE + (255,))
    hd.ellipse(B(hx - 52, hy + 56, hx + 52, hy + 104), fill=NOSE + (255,))
    hd.ellipse(B(hx - 26, hy + 62, hx + 2, hy + 82),
               fill=(255, 255, 255, 110))
    # mouth: gentle smile curves
    hd.arc(B(hx - 58, hy + 96, hx, hy + 158), start=20, end=160,
           fill=BROWN + (255,), width=5 * S)
    hd.arc(B(hx, hy + 96, hx + 58, hy + 158), start=20, end=160,
           fill=BROWN + (255,), width=5 * S)
    # whisker dots
    for sgn in (-1, 1):
        for dx, dy in ((58, 18), (78, 38), (52, 44)):
            hd.ellipse(B(hx + sgn * dx - 3, hy + 96 + dy - 3,
                         hx + sgn * dx + 3, hy + 96 + dy + 3),
                       fill=(150, 110, 70, 160))

    # ---- butterfly resting on the nose bridge ----
    # Perched on the nose, wings spread up between the eyes: rimmed
    # orange wings, a dark body and curled antennae with dotted tips.
    bx, by = hx, hy + 66
    wing = Image.new("RGBA", (CW, CW), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wing)
    for sgn in (-1, 1):
        wl = Image.new("RGBA", (CW, CW), (0, 0, 0, 0))
        wld = ImageDraw.Draw(wl)
        ucx, ucy = bx + sgn * 30, by - 38
        lcx, lcy = bx + sgn * 26, by + 10
        # upper wing: dark rim, orange, pale inner, white dots
        wld.ellipse(B(ucx - 30, ucy - 36, ucx + 30, ucy + 36),
                    fill=(198, 108, 32, 255))
        wld.ellipse(B(ucx - 25, ucy - 31, ucx + 25, ucy + 31),
                    fill=(255, 176, 66, 255))
        wld.ellipse(B(ucx - 16, ucy - 22, ucx + 16, ucy + 22),
                    fill=(255, 205, 110, 255))
        wld.ellipse(B(ucx - 8, ucy - 26, ucx + 4, ucy - 14),
                    fill=(255, 255, 255, 230))
        wld.ellipse(B(ucx - 2, ucy + 4, ucx + 10, ucy + 16),
                    fill=(255, 255, 255, 200))
        # lower wing: smaller, same rim treatment
        wld.ellipse(B(lcx - 22, lcy - 20, lcx + 22, lcy + 20),
                    fill=(198, 108, 32, 255))
        wld.ellipse(B(lcx - 18, lcy - 16, lcx + 18, lcy + 16),
                    fill=(255, 158, 80, 255))
        wld.ellipse(B(lcx - 10, lcy - 9, lcx + 10, lcy + 9),
                    fill=(255, 196, 130, 255))
        wl = wl.rotate(sgn * 16, center=P(bx, by),
                       resample=Image.BICUBIC)
        wing = Image.alpha_composite(wing, wl)
        del wl, wld  # free the full-size wing layer promptly (peak memory)
    # body, head dot and antennae (drawn last, on top of the wings)
    wd.line([P(bx, by - 46), P(bx, by + 24)], fill=DARK + (255,),
            width=6 * S)
    wd.ellipse(B(bx - 6, by - 52, bx + 6, by - 40), fill=DARK + (255,))
    for sgn in (-1, 1):
        pts = [(bx - sgn * 2, by - 48), (bx - sgn * 5, by - 58),
               (bx - sgn * 11, by - 68), (bx - sgn * 17, by - 76),
               (bx - sgn * 23, by - 80)]
        wd.line([P(x, y) for x, y in pts], fill=DARK + (255,),
                width=3 * S, joint="curve")
        tipx, tipy = pts[-1]
        wd.ellipse(B(tipx - 4, tipy - 4, tipx + 4, tipy + 4),
                   fill=DARK + (255,))
    head = Image.alpha_composite(head, wing)
    del wing, wd  # free the full-size wing layer promptly (peak memory)

    # tilt the whole head (and butterfly) a touch to one side
    head = head.rotate(-7, center=P(hx, hy), resample=Image.BICUBIC)
    layer = Image.alpha_composite(layer, head)
    return layer


# ---------------------------------------------------------------- finish
def warm_light(img):
    """Soft warm sun wash from the upper right + gentle vignette."""
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    cx, cy = int(0.80 * CW), int(0.12 * CW)
    for r, a in ((560, 14), (420, 20), (280, 26)):
        d.ellipse([cx - r, cy - r, cx + r, cy + r],
                  fill=(255, 226, 150, a))
    img = Image.alpha_composite(img, ov)
    del ov, d  # free the full-size wash layer promptly (peak memory)
    # vignette
    vg = Image.new("L", (CW, CW), 0)
    vd = ImageDraw.Draw(vg)
    vd.ellipse([-int(0.18 * CW), -int(0.18 * CW),
                int(1.18 * CW), int(1.18 * CW)], fill=255)
    vg = vg.filter(ImageFilter.GaussianBlur(120 * S))
    black = Image.new("RGBA", (CW, CW), (30, 20, 10, 255))
    darkened = Image.alpha_composite(img, black)
    del black  # free the full-size black layer promptly (peak memory)
    img = Image.composite(img, darkened,
                          vg.point(lambda p: 255 - int((255 - p) * 0.35)))
    del darkened, vg, vd
    return img


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")

    img = make_background().convert("RGBA")
    img = Image.alpha_composite(img, make_dog())
    img = warm_light(img).convert("RGB")
    img = img.resize((W, W), Image.LANCZOS)
    img.save(out_path, format="PNG")

    # ---- gate self-check ----
    with Image.open(out_path) as im:
        fmt, size = im.format, im.size
    nbytes = os.path.getsize(out_path)
    ok = fmt == "PNG" and size == (W, W) and nbytes <= 1_048_576
    sha = hashlib.sha256(open(out_path, "rb").read()).hexdigest()
    print(f"wrote {out_path}")
    print(f"format={fmt} size={size[0]}x{size[1]} bytes={nbytes} "
          f"sha256={sha} gate={'PASS' if ok else 'FAIL'}")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
