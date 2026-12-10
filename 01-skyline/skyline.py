"""01 — skyline.py
Two people stand at a tall window at night, holding hands, looking out at a quiet
city skyline. One after another, explosions bloom across the buildings: a warm
flash across the glass and floor, a fireball that burns down, and dark smoke
that drifts up and thins away while the two silhouettes stay black.

Inspired by @ascii.verse's Fight Club finale ASCII loop.
Standalone renderer using only NumPy + Pillow (outputs animated GIF).
"""

import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 720, 720
BASE = 576.0
MULLIONS = [(74, 87), (356, 369), (631, 644)]
TRANSOM = (102, 113)
DESK = (628, 595)

# (time_s, x, y, size)
BLASTS = [
    (1.0, 585, 302, 46),
    (1.5, 619, 160, 50),
    (2.1, 712, 166, 38),
    (2.7, 345, 270, 36),
    (3.3, 234, 272, 32),
    (3.9, 229, 178, 42),
    (4.7, 392, 290, 48),
    (5.2, 48, 250, 44),
    (5.6, 138, 238, 38),
    (6.4, 560, 458, 42),
    (7.0, 214, 232, 35),
    (8.0, 60, 444, 42),
    (8.8, 668, 92, 38),
    (9.4, 492, 430, 38),
    (10.0, 250, 60, 32),
    (10.6, 140, 178, 36),
]

LIFE = 4.2
DURATION = 15.0
FPS = 12

# ASCII character grid: 90 cols x 45 rows (8x16 px cells)
CW, CH = 8, 16
COLS, ROWS = W // CW, H // CH
RAMP_CHARS = " .:-=+*#%@"


def smooth(x, lo, hi):
    u = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def fire_ramp(t):
    t_ = [0.0, 0.3, 0.6, 0.85, 1.0]
    c = np.array([
        [0.15, 0.05, 0.02],
        [0.90, 0.25, 0.05],
        [1.00, 0.55, 0.12],
        [1.00, 0.85, 0.45],
        [1.00, 1.00, 0.92],
    ])
    return np.stack([np.interp(t, t_, c[:, i]) for i in range(3)], -1)


def build_skyline_bg():
    """Synthesize a dark nocturnal city skyline with distant lit office windows."""
    rng = np.random.default_rng(42)
    img = np.zeros((H, W, 3), dtype=np.float32)

    # Night sky gradient (deep slate-blue)
    y_norm = np.linspace(0, 1, H)[:, None]
    img[:, :, 0] = 0.03 + 0.03 * y_norm
    img[:, :, 1] = 0.06 + 0.06 * y_norm
    img[:, :, 2] = 0.10 + 0.08 * y_norm

    # Procedural skyscrapers
    buildings = [
        (0, 140, 82, 576),
        (78, 95, 165, 576),
        (160, 190, 248, 576),
        (242, 120, 338, 576),
        (332, 210, 420, 576),
        (415, 110, 510, 576),
        (505, 160, 595, 576),
        (590, 85, 680, 576),
        (672, 145, 720, 576),
    ]
    for x0, y0, x1, y1 in buildings:
        shade = rng.uniform(0.03, 0.07)
        img[y0:y1, x0:x1] = [shade * 0.7, shade * 1.1, shade * 1.4]
        # Subtle lit office windows
        for wy in range(y0 + 14, int(BASE) - 18, 16):
            for wx in range(x0 + 8, x1 - 10, 14):
                if rng.random() < 0.22:
                    b = rng.uniform(0.25, 0.65)
                    img[wy:wy + 6, wx:wx + 6] = [b * 0.55, b * 0.82, b * 0.92]

    # Floor reflection area below window
    img[int(BASE):, :] = [0.02, 0.05, 0.07]
    return img


def build_masks():
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)

    # Two silhouettes standing at the window holding hands
    m = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(m)
    # Left figure (Narrator)
    dr.ellipse([257, 188, 309, 250], fill=255)
    dr.polygon(
        [(259, 255), (312, 253), (338, 288), (358, 388), (356, 420),
         (350, 470), (314, 540), (310, 470), (305, 390), (298, 390), (296, 360)],
        fill=255,
    )
    dr.polygon([(232, 345), (263, 343), (262, 490), (272, 714), (236, 714), (236, 640)], fill=255)
    dr.polygon([(269, 345), (301, 343), (294, 490), (300, 714), (273, 714), (272, 640)], fill=255)
    # Held hands
    dr.polygon([(348, 410), (370, 410), (384, 470), (346, 466)], fill=255)
    # Right figure (Marla)
    dr.ellipse([433, 202, 491, 280], fill=255)
    dr.polygon(
        [(400, 274), (500, 274), (526, 338), (541, 490), (538, 470),
         (531, 559), (410, 555), (388, 420), (377, 338)],
        fill=255,
    )
    dr.polygon([(425, 552), (455, 552), (449, 690), (447, 712), (427, 712), (430, 690)], fill=255)
    dr.polygon([(461, 552), (490, 552), (483, 690), (485, 706), (470, 706), (466, 690)], fill=255)
    fig = np.asarray(m.filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32) / 255.0

    frame_mask = np.zeros((H, W), dtype=np.float32)
    for a, b in MULLIONS:
        frame_mask[:, a:b] = 1.0
    frame_mask[TRANSOM[0]:TRANSOM[1], :] = 1.0

    desk = ((X >= DESK[0]) & (Y >= DESK[1])).astype(np.float32)
    glass = (Y < BASE) * (1.0 - frame_mask) * (1.0 - desk) * (1.0 - fig)
    room = (Y >= BASE) * (1.0 - fig)
    return X, Y, fig, frame_mask, glass, room


def render_ascii_frame(t, bg, X, Y, fig, frame_mask, glass, room, font):
    img = bg.copy()
    flash = 0.0
    fire = np.zeros((H, W), dtype=np.float32)
    smoke = np.zeros((H, W), dtype=np.float32)

    for tb, bx, by, size in BLASTS:
        sz = size * 1.65
        age = t - tb
        if age < 0 or age > LIFE:
            continue

        r = sz * (1.0 - math.exp(-age / 0.18)) * (1.0 + 0.35 * age)
        hot = math.exp(-age / 1.15)
        d = np.hypot(X - bx, (Y - by) * 1.15)
        ang = np.arctan2(Y - by, X - bx)
        edge = r * (1.0 + 0.22 * np.sin(5 * ang + tb * 7) + 0.12 * np.sin(11 * ang + tb * 3))
        fire = np.maximum(fire, np.clip(1.0 - d / np.maximum(edge, 1.0), 0.0, 1.0) ** 0.6 * hot)
        flash += (sz / 75.0) ** 2 * (1.0 if age < 0.08 else math.exp(-(age - 0.08) / 0.16))

        sy = by - 18.0 * age
        sr = sz * (0.7 + 0.5 * age)
        ds = np.hypot(X - bx, (Y - sy) * 1.1)
        n = 0.5 + np.sin(X / 13.0 + Y / 17.0 + tb) * 0.5 * np.sin(Y / 9.0 - X / 21.0 + age)
        fade = smooth(age, 0.3, 1.1) * (1.0 - smooth(age, 1.8, LIFE))
        smoke = np.maximum(smoke, np.clip(1.0 - ds / (sr * (1.0 + 0.2 * n)), 0.0, 1.0) ** 0.8 * fade)

    flash = min(flash, 1.0)
    g = glass[..., None]
    img = img * (1.0 - g * smoke[..., None]) + g * smoke[..., None] * np.array([0.08, 0.07, 0.07])
    img = img * (1.0 - g * fire[..., None] * 0.85) + g * fire[..., None] * fire_ramp(np.clip(fire * 1.25, 0.0, 1.0))

    lit = glass + room * smooth(Y, BASE, H) * 0.9 + 0.4 * (Y < BASE) * frame_mask
    img = img + (flash * 0.96 * lit)[..., None] * np.array([1.0, 0.62, 0.30])
    img = img * (1.0 - fig[..., None])

    # Downsample to ASCII cells
    cells = lambda a: a.reshape(ROWS, CH, COLS, CW, *a.shape[2:]).mean((1, 3))
    rgb = cells(np.clip(img, 0.0, 1.4))
    mx = rgb.max(-1)
    dens = 0.02 + 0.65 * np.clip(mx * 1.35, 0.0, 1.0) ** 1.05

    behind = smooth(cells(glass), 0.4, 0.9) * 0.14 + smooth(cells(room), 0.4, 0.9) * 0.18
    dark = mx < 0.14
    dens = np.where(dark, np.maximum(dens, behind), dens)
    want = np.clip(rgb ** 0.85 * 1.3, 0.0, 1.0)
    want = np.where(dark[..., None], np.maximum(want, np.array([0.12, 0.36, 0.42]) * (behind / 0.18)[..., None]), want)

    # Render ASCII characters onto dark #0d1117 canvas (scaled down to 540x540 for crisp fast GIF)
    canvas = Image.new("RGB", (W, H), (13, 17, 23))
    draw = ImageDraw.Draw(canvas)
    n_chars = len(RAMP_CHARS) - 1
    for r in range(ROWS):
        for c in range(COLS):
            v = float(np.clip(dens[r, c], 0.0, 1.0))
            idx = int(v * n_chars)
            ch = RAMP_CHARS[idx]
            if ch == " ":
                continue
            col = tuple(int(np.clip(want[r, c, k] * 255, 0, 255)) for k in range(3))
            draw.text((c * CW, r * CH), ch, fill=col, font=font)

    # Subtle HUD overlay like the reel
    burning = sum(1 for tb, *_ in BLASTS if 0 <= t - tb < 2.2)
    draw.text((16, H - 24), f"01/skyline  t={t:05.2f}s  burning={burning}", fill=(120, 140, 155), font=font)
    return canvas.resize((480, 480), Image.Resampling.BILINEAR)


def main():
    out_path = Path(__file__).with_name("skyline.gif")
    bg = build_skyline_bg()
    X, Y, fig, frame_mask, glass, room = build_masks()

    try:
        font = ImageFont.truetype("consola.ttf", 13)
    except OSError:
        font = ImageFont.load_default()

    total_frames = int(DURATION * FPS)
    frames = []
    for i in range(total_frames):
        t = i / FPS
        fr = render_ascii_frame(t, bg, X, Y, fig, frame_mask, glass, room, font)
        frames.append(fr.quantize(colors=64, method=Image.Quantize.FASTOCTREE))

    frames[0].save(
        out_path,
        save_all=True,
        append_images=frames[1:],
        duration=int(1000 / FPS),
        loop=0,
        optimize=True,
    )
    print(f"Saved {out_path} ({out_path.stat().st_size / 1024:.1f} KB, {total_frames} frames)")


if __name__ == "__main__":
    main()
