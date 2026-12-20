#!/usr/bin/env python3
"""Deny Everything: Caught on the Keyboard.

Draws one 1024x1024 picture with the standard library only (the
program/v1 sandbox has no network and no third-party packages, so no
Pillow): a big orange cat sitting squarely on a keyboard, caught in
the act, staring at the viewer with wide innocent eyes, one paw
raised in denial and the other still planted on a glowing key, while
the monitor behind it glows with the gibberish it just typed and a
few keycaps fly off the board.

The scene is rasterised at 2x supersampling with scanline fills and
box-downsampled, which gives clean anti-aliased cartoon edges, then
encoded as a PNG with zlib. Deterministic: same bytes every run.
Output goes to $MAKEFUN_OUTPUT_DIR/entry.png, else /output/entry.png.
"""

import math
import os
import struct
import zlib
from pathlib import Path

SIZE = 1024
SS = 2  # supersampling factor
W = SIZE * SS

# Palette: orange cat against a teal screen on a deep navy room, so
# the gag survives at thumbnail size.
INK = (38, 28, 46)
NAVY_TOP = (24, 22, 58)
NAVY_BOT = (52, 34, 84)
SCREEN_TOP = (64, 224, 208)
SCREEN_BOT = (28, 150, 190)
SCREEN_DARK = (16, 92, 120)
GIB_WHITE = (240, 255, 250)
GIB_GREEN = (150, 255, 170)
GIB_YELLOW = (255, 240, 150)
CAT = (248, 148, 52)
CAT_DARK = (214, 104, 32)
CAT_STRIPE = (186, 82, 26)
CREAM = (255, 238, 214)
PINK = (250, 140, 160)
NOSE = (232, 92, 120)
EYE_WHITE = (255, 255, 255)
PUPIL = (30, 24, 40)
KEY_FACE = (232, 236, 248)
KEY_EDGE = (150, 158, 190)
BOARD = (44, 46, 78)
BOARD_EDGE = (24, 24, 48)
GLOW_KEY = (255, 214, 64)
DESK = (92, 58, 92)
SWEAT = (140, 220, 255)


class Canvas:
    """Tiny RGB rasteriser: scanline fills, all coordinates in the
    final 1024 space, scaled internally by SS."""

    def __init__(self):
        self.px = bytearray(W * W * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(color) * n

    def vgradient(self, top, bottom, y0=0, y1=SIZE):
        for y in range(int(y0 * SS), int(y1 * SS)):
            t = (y / SS - y0) / max(1.0, y1 - y0)
            c = tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
            self._span(y, 0, W - 1, c)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, int(x0 * SS), int(x1 * SS), color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._span(y, int(cx - dx), int(cx + dx), color)

    def ellipse_ring(self, cx, cy, rx, ry, width, color):
        cx, cy, rx, ry, width = cx * SS, cy * SS, rx * SS, ry * SS, width * SS
        irx, iry = rx - width, ry - width
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            idy = (y - cy) / iry if iry > 0 else 2
            if abs(idy) <= 1:
                idx = irx * math.sqrt(1 - idy * idy)
                self._span(y, int(cx - dx), int(cx - idx), color)
                self._span(y, int(cx + idx), int(cx + dx), color)
            else:
                self._span(y, int(cx - dx), int(cx + dx), color)

    def poly(self, points, color):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if y0 == y1:
                    continue
                if min(y0, y1) <= y < max(y0, y1):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(y, int(xs[i]), int(xs[i + 1]), color)

    def line(self, x0, y0, x1, y1, width, color):
        """Thick line as a chain of discs (round caps)."""
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist / max(1.0, width * 0.4)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                         width / 2, width / 2, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / max(1.0, width * 0.4)))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                         width / 2, width / 2, color)

    def outlined_ellipse(self, cx, cy, rx, ry, fill, width=7):
        self.ellipse(cx, cy, rx + width, ry + width, INK)
        self.ellipse(cx, cy, rx, ry, fill)

    def outlined_poly(self, points, fill, width=7):
        self.poly(points, fill)
        for i in range(len(points)):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % len(points)]
            self.line(x0, y0, x1, y1, width, INK)

    def downsample(self):
        out = bytearray(SIZE * SIZE * 3)
        src, stride = self.px, W * 3
        for y in range(SIZE):
            r0 = (2 * y) * stride
            r1 = r0 + stride
            o = y * SIZE * 3
            for x in range(SIZE):
                i = x * 6
                j = o + x * 3
                out[j] = (src[r0 + i] + src[r0 + i + 3] +
                          src[r1 + i] + src[r1 + i + 3]) >> 2
                out[j + 1] = (src[r0 + i + 1] + src[r0 + i + 4] +
                              src[r1 + i + 1] + src[r1 + i + 4]) >> 2
                out[j + 2] = (src[r0 + i + 2] + src[r0 + i + 5] +
                              src[r1 + i + 2] + src[r1 + i + 5]) >> 2
        return bytes(out)


# 5x7 bitmap glyphs for the gibberish on the screen and keycap letters.
FONT = {
    "a": "01110 10001 10001 11111 10001 10001 10001",
    "b": "11110 10001 10001 11110 10001 10001 11110",
    "c": "01110 10001 10000 10000 10000 10001 01110",
    "d": "11100 10010 10001 10001 10001 10010 11100",
    "e": "11111 10000 10000 11110 10000 10000 11111",
    "f": "11111 10000 10000 11110 10000 10000 10000",
    "g": "01110 10001 10000 10111 10001 10001 01111",
    "h": "10001 10001 10001 11111 10001 10001 10001",
    "i": "01110 00100 00100 00100 00100 00100 01110",
    "j": "00111 00010 00010 00010 00010 10010 01100",
    "k": "10001 10010 10100 11000 10100 10010 10001",
    "l": "10000 10000 10000 10000 10000 10000 11111",
    "m": "10001 11011 10101 10101 10001 10001 10001",
    "n": "10001 11001 10101 10011 10001 10001 10001",
    "o": "01110 10001 10001 10001 10001 10001 01110",
    "p": "11110 10001 10001 11110 10000 10000 10000",
    "q": "01110 10001 10001 10001 10101 10010 01101",
    "r": "11110 10001 10001 11110 10100 10010 10001",
    "s": "01111 10000 10000 01110 00001 00001 11110",
    "t": "11111 00100 00100 00100 00100 00100 00100",
    "u": "10001 10001 10001 10001 10001 10001 01110",
    "v": "10001 10001 10001 10001 10001 01010 00100",
    "w": "10001 10001 10001 10101 10101 10101 01010",
    "x": "10001 01010 00100 00100 00100 01010 10001",
    "y": "10001 10001 01010 00100 00100 00100 00100",
    "z": "11111 00001 00010 00100 01000 10000 11111",
    ";": "00000 00110 00110 00000 00110 00100 01000",
    "1": "00100 01100 00100 00100 00100 00100 01110",
    "9": "01110 10001 10001 01111 00001 00001 01110",
}


def draw_text(cv, text, x, y, scale, color):
    cx = x
    for ch in text:
        glyph = FONT.get(ch)
        if glyph:
            for row, bits in enumerate(glyph.split()):
                for col, bit in enumerate(bits):
                    if bit == "1":
                        cv.rect(cx + col * scale, y + row * scale,
                                cx + (col + 1) * scale - 1,
                                y + (row + 1) * scale - 1, color)
        cx += 6 * scale
    return cx


def rounded_rect(cv, x0, y0, x1, y1, r, color):
    cv.rect(x0 + r, y0, x1 - r, y1, color)
    cv.rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        cv.ellipse(cx, cy, r, r, color)


def draw_monitor(cv):
    # Glow halo, frame, glowing screen.
    cv.ellipse(512, 300, 520, 320, (38, 70, 110))
    rounded_rect(cv, 56, 44, 968, 548, 36, INK)
    rounded_rect(cv, 76, 64, 948, 528, 26, SCREEN_BOT)
    for y in range(64, 529, 4):
        t = (y - 64) / 464
        c = tuple(int(SCREEN_TOP[k] + (SCREEN_BOT[k] - SCREEN_TOP[k]) * t)
                  for k in range(3))
        cv.rect(84, y, 940, y + 3, c)
    # Window bar with three dots.
    cv.rect(76, 64, 948, 112, SCREEN_DARK)
    for i, c in enumerate(((255, 110, 110), (255, 210, 90), (130, 255, 150))):
        cv.ellipse(112 + i * 44, 88, 13, 13, c)
    # The gibberish it just typed, filling the screen edge to edge.
    lines = [
        "asdfghjkl;asdfghjkl;qwertyuiop",
        "zxcvbnmzxcvbnm;lkjhgfdsalkjhg",
        "ppppppppqqqqqqqqwwwwwwweeeeee",
        "asdasdasd fghfghfgh jkljkljkl",
        "qwertyuiopasdfghjklzxcvbnm123",
        "mmmmmmmmmmnnnnnnnnbbbbbbbbvvvv",
        "lkjhgfdsa;lkjhgfdsa;poiuytrewq",
        "asdf asdf asdf asdf asdf asdfa",
        "zzzzxxxxccccvvvvbbbbnnnnmmmm;;",
        "hgfdsa hgfdsa hgfdsa hgfdsa hgf",
    ]
    colors = [GIB_WHITE, GIB_GREEN, GIB_YELLOW]
    for i, line in enumerate(lines):
        draw_text(cv, line, 96, 132 + i * 40, 4, colors[i % 3])
    # Blinking cursor block at the end of the last gibberish line.
    cv.rect(884, 132 + 9 * 40, 910, 132 + 9 * 40 + 30, GIB_WHITE)


def draw_keyboard(cv):
    # Desk, then the board in perspective across the foreground.
    cv.rect(0, 806, SIZE, SIZE, DESK)
    cv.line(0, 806, SIZE, 806, 6, INK)
    board = [(120, 706), (904, 706), (992, 1024), (32, 1024)]
    cv.outlined_poly(board, BOARD, 9)
    # Key rows, widening toward the viewer.
    rows = [(720, 768, 12), (776, 828, 12), (836, 892, 11),
            (900, 958, 10), (966, 1016, 8)]
    for r, (y0, y1, count) in enumerate(rows):
        t0, t1 = (y0 - 706) / 318, (y1 - 706) / 318
        lx0, rx0 = 120 - 88 * t0 + 26, 904 + 88 * t0 - 26
        lx1, rx1 = 120 - 88 * t1 + 26, 904 + 88 * t1 - 26
        for k in range(count):
            f0, f1 = k / count, (k + 1) / count
            gap = 7
            key = [
                (lx0 + (rx0 - lx0) * f0 + gap, y0),
                (lx0 + (rx0 - lx0) * f1 - gap, y0),
                (lx1 + (rx1 - lx1) * f1 - gap, y1),
                (lx1 + (rx1 - lx1) * f0 + gap, y1),
            ]
            cv.poly([(x, y + 7) for x, y in key], KEY_EDGE)
            cv.poly(key, KEY_FACE)
    # Spacebar along the bottom edge, mostly hidden under the cat.
    cv.poly([(356, 972), (668, 972), (680, 1016), (344, 1016)], KEY_EDGE)
    cv.poly([(356, 964), (668, 964), (680, 1008), (344, 1008)], KEY_FACE)


def starburst(cv, cx, cy, r_out, r_in, color, points=12):
    pts = []
    for i in range(points * 2):
        a = math.pi * i / points
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    cv.poly(pts, color)


def flying_keycap(cv, cx, cy, size, angle, letter):
    ca, sa = math.cos(angle), math.sin(angle)
    corners = []
    for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        corners.append((cx + (dx * ca - dy * sa) * size,
                        cy + (dx * sa + dy * ca) * size))
    cv.outlined_poly(corners, KEY_FACE, 6)
    draw_text(cv, letter, cx - 10, cy - 14, 4, INK)


def draw_cat(cv):
    # Tail curling out to the right, striped, cream tip.
    cv.arc(700, 800, 215, 150, -0.5, 1.5, 74, INK)
    cv.arc(700, 800, 215, 150, -0.5, 1.5, 58, CAT)
    for a in (-0.15, 0.35, 0.85):
        x = 700 + 215 * math.cos(a)
        y = 800 + 150 * math.sin(a)
        cv.line(x - 18, y - 24, x + 18, y + 24, 15, CAT_STRIPE)
    cv.ellipse(892, 742, 34, 34, CAT)
    cv.ellipse_ring(892, 742, 34, 34, 6, INK)
    cv.line(872, 720, 898, 756, 13, CAT_STRIPE)

    # Body sitting squarely on the keys, cream belly.
    cv.outlined_ellipse(512, 688, 252, 222, CAT, 9)
    cv.ellipse(512, 742, 150, 150, CREAM)
    for sx, sy in ((300, 640), (292, 716), (724, 640), (732, 716)):
        cv.arc(sx, sy, 34, 52, -1.1, 1.1, 14, CAT_STRIPE)

    # Feet planted on the board, toe beans toward the viewer.
    for fx in (318, 612):
        cv.outlined_ellipse(fx, 896, 92, 52, CAT, 8)
        for tx in (-44, 0, 44):
            cv.line(fx + tx, 862, fx + tx, 892, 7, CAT_STRIPE)

    # Left arm raised in denial: "wasn't me."
    cv.line(322, 640, 238, 548, 86, INK)
    cv.line(322, 640, 238, 548, 68, CAT)
    cv.outlined_ellipse(226, 522, 62, 70, CAT, 8)
    cv.ellipse(226, 540, 30, 34, PINK)
    for px, py in ((188, 478), (226, 464), (264, 478)):
        cv.ellipse(px, py, 15, 19, PINK)
    # Denial motion arcs by the raised paw.
    cv.arc(226, 522, 104, 104, math.pi * 0.95, math.pi * 1.45, 9, GIB_WHITE)
    cv.arc(226, 522, 132, 132, math.pi * 1.0, math.pi * 1.4, 9, GIB_YELLOW)

    # Right arm reaching down, paw still planted on the glowing key.
    # The one key still pressed flat, glowing under the paw.
    cv.poly([(648, 812), (848, 812), (868, 902), (628, 902)], KEY_EDGE)
    cv.poly([(648, 802), (848, 802), (868, 892), (628, 892)], GLOW_KEY)
    starburst(cv, 748, 856, 104, 84, (255, 240, 150))
    cv.line(700, 660, 744, 828, 88, INK)
    cv.line(700, 660, 744, 828, 70, CAT)
    cv.outlined_ellipse(748, 856, 78, 58, CAT, 8)
    for tx in (-42, -14, 14, 42):
        cv.line(748 + tx, 818, 748 + tx, 850, 7, CAT_STRIPE)
    cv.ellipse(748, 884, 34, 20, PINK)

    # Ears, slightly flattened back in guilt.
    cv.outlined_poly([(330, 300), (356, 128), (486, 216)], CAT, 9)
    cv.outlined_poly([(694, 300), (668, 128), (538, 216)], CAT, 9)
    cv.poly([(362, 268), (378, 172), (448, 222)], PINK)
    cv.poly([(662, 268), (646, 172), (576, 222)], PINK)

    # Head: big, close-up, cheek fluff.
    cv.outlined_ellipse(512, 408, 224, 198, CAT, 9)
    cv.poly([(300, 470), (356, 540), (300, 560)], CAT)
    cv.poly([(724, 470), (668, 540), (724, 560)], CAT)
    # Forehead stripes.
    for sx in (440, 512, 584):
        cv.line(sx, 228, sx, 292, 17, CAT_STRIPE)
    # Cream muzzle.
    cv.ellipse(512, 508, 128, 84, CREAM)

    # Huge innocent eyes locked on the viewer, brows raised.
    for ex in (420, 604):
        cv.outlined_ellipse(ex, 404, 62, 74, EYE_WHITE, 7)
        cv.ellipse(ex, 412, 34, 48, PUPIL)
        cv.ellipse(ex - 13, 388, 13, 17, EYE_WHITE)
        cv.ellipse(ex + 14, 430, 7, 9, EYE_WHITE)
    cv.arc(420, 330, 66, 34, math.pi * 1.12, math.pi * 1.88, 11, CAT_STRIPE)
    cv.arc(604, 330, 66, 34, math.pi * 1.12, math.pi * 1.88, 11, CAT_STRIPE)

    # Tiny nose and a small round "o" of denial.
    cv.poly([(486, 486), (538, 486), (512, 514)], NOSE)
    cv.ellipse_ring(512, 548, 21, 25, 8, INK)
    # Whiskers.
    for side in (-1, 1):
        for i, dy in enumerate((-16, 8, 32)):
            cv.line(512 + side * 92, 500 + dy,
                    512 + side * 238, 486 + dy + i * 14, 6, EYE_WHITE)
    # Blush and one guilty sweat drop.
    cv.ellipse(352, 500, 34, 20, PINK)
    cv.ellipse(672, 500, 34, 20, PINK)
    cv.poly([(268, 238), (238, 300), (298, 300)], SWEAT)
    cv.ellipse(268, 302, 31, 31, SWEAT)
    cv.ellipse(256, 292, 9, 13, EYE_WHITE)


def draw_scene(cv):
    cv.vgradient(NAVY_TOP, NAVY_BOT)
    draw_monitor(cv)
    draw_keyboard(cv)
    # Keycaps blown off the board by the typing frenzy.
    flying_keycap(cv, 138, 648, 42, -0.4, "q")
    flying_keycap(cv, 884, 620, 46, 0.35, "9")
    flying_keycap(cv, 806, 500, 34, 0.7, "z")
    draw_cat(cv)


def encode_png(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    cv = Canvas()
    draw_scene(cv)
    png = encode_png(cv.downsample())
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "entry.png"
    target.write_bytes(png)
    print(f"Wrote {target}: {SIZE}x{SIZE}, {len(png)} bytes")


if __name__ == "__main__":
    main()
