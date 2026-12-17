# SPDX-License-Identifier: MIT
"""A tiny earnest kitchen robot proudly holding a hilariously lopsided
sourdough loaf. Pure Python standard library: a small supersampling
rasterizer (scanline ellipses / polygons / thick strokes) renders the
scene at 2048x2048, box-downscales to 1024x1024 for anti-aliasing, and
writes a PNG with zlib/struct. Deterministic, no external assets.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = 1024 * S
H = 1024 * S
buf = bytearray(W * H * 3)

# ---------------------------------------------------------------- palette
INK    = (86, 47, 40)      # warm brown outline
INK2   = (64, 34, 32)
CREAM  = (255, 243, 222)
WHITE  = (255, 252, 245)
MINT   = (168, 224, 205)
MINT_D = (110, 190, 170)
MINT_L = (214, 244, 231)
CORAL  = (244, 105, 84)
CORAL_D= (205, 72, 58)
TEAL   = (38, 128, 133)
TEAL_D = (26, 96, 103)
NAVY   = (38, 42, 66)
PINK   = (255, 158, 152)
GOLD   = (232, 158, 70)
GOLD_L = (250, 196, 110)
GOLD_D = (178, 104, 44)
CRUST  = (196, 116, 50)
WOOD   = (176, 116, 72)
WOOD_D = (140, 86, 52)


def lerp(a, b, t):
    return (int(a[0] + (b[0] - a[0]) * t),
            int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t))


def _span(y, x0, x1, color):
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 >= W:
        x1 = W - 1
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def rect(x, y, w, h, color):
    x0, x1 = int(x * S), int((x + w) * S) - 1
    for yy in range(int(y * S), int((y + h) * S)):
        _span(yy, x0, x1, color)


def vgrad(x, y, w, h, top, bottom):
    x0, x1 = int(x * S), int((x + w) * S) - 1
    y0, y1 = int(y * S), int((y + h) * S)
    for yy in range(y0, y1):
        t = (yy - y0) / max(1, y1 - y0 - 1)
        _span(yy, x0, x1, lerp(top, bottom, t))


def ellipse(cx, cy, rx, ry, color, outline=None, ow=7):
    if outline:
        ellipse(cx, cy, rx + ow, ry + ow, outline)
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    y0, y1 = int(cy - ry), int(cy + ry)
    for yy in range(y0, y1 + 1):
        t = (yy - cy) / ry if ry else 0
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, int(cx - dx), int(cx + dx), color)


def ellipse_grad(cx, cy, rx, ry, top, bottom, outline=None, ow=7):
    if outline:
        ellipse(cx, cy, rx + ow, ry + ow, outline)
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    y0, y1 = int(cy - ry), int(cy + ry)
    for yy in range(y0, y1 + 1):
        t = (yy - cy) / ry if ry else 0
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, int(cx - dx), int(cx + dx), lerp(top, bottom, (t + 1) / 2))


def rrect(x, y, w, h, r, color, outline=None, ow=7):
    if outline:
        rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, outline)
    rect(x + r, y, w - 2 * r, h, color)
    rect(x, y + r, w, h - 2 * r, color)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, color)


def poly(points, color, top=None, bottom=None):
    """Scanline polygon; vertical gradient when top/bottom given."""
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for yy in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= yy < yy2) or (yy2 <= yy < yy1):
                xs.append(x1 + (yy - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        c = color
        if top is not None:
            c = lerp(top, bottom, (yy - y0) / max(1, y1 - y0))
        for i in range(0, len(xs) - 1, 2):
            _span(yy, int(xs[i]), int(xs[i + 1]), c)


def line(points, width, color):
    """Thick round-joined polyline by stamping discs along segments."""
    r = width / 2
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(1.0, r * 0.55)))
        for i in range(steps + 1):
            t = i / steps
            ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, color)


def bez(p0, p1, p2, p3, n=36):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


def blob(cx, cy, r, wobble, color, seed=0):
    pts = []
    for i in range(28):
        a = 2 * math.pi * i / 28
        rr = r * (1 + wobble * 0.42 * math.sin(3 * a + seed) +
                  wobble * 0.25 * math.sin(5 * a + seed * 2))
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a) * 0.82))
    poly(pts, color)


def sparkle(cx, cy, r, color):
    pts = []
    for i in range(8):
        a = math.pi * i / 4 - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    poly(pts, color)


def heart(cx, cy, r, color):
    ellipse(cx - r * 0.52, cy - r * 0.28, r * 0.58, r * 0.58, color)
    ellipse(cx + r * 0.52, cy - r * 0.28, r * 0.58, r * 0.58, color)
    poly([(cx - r * 1.05, cy - r * 0.05), (cx + r * 1.05, cy - r * 0.05),
          (cx, cy + r * 1.15)], color)


# ---------------------------------------------------------------- scene
def draw():
    # ---- warm kitchen backdrop
    vgrad(0, 0, 1024, 1024, (255, 226, 188), (252, 196, 154))
    # soft halo behind the hero
    ellipse(512, 470, 430, 430, (255, 238, 205))
    ellipse(512, 470, 350, 350, (255, 244, 219))
    # tile backsplash hints (very subtle)
    for gx in range(64, 1024, 128):
        rect(gx, 470, 4, 360, (246, 205, 168))
    for gy in range(534, 830, 128):
        rect(0, gy, 1024, 4, (246, 205, 168))
    # little shelf with jars, top corners (kept quiet)
    for sx in (36, 838):
        rect(sx, 300, 150, 14, WOOD)
        rect(sx, 300, 150, 5, WOOD_D)
    for jx, jc, jh in ((58, TEAL, 62), (112, CORAL, 46), (860, CORAL, 56),
                       (918, TEAL, 70)):
        rrect(jx, 300 - jh, 42, jh, 9, jc, outline=INK, ow=4)
        rect(jx + 4, 300 - jh - 12, 34, 14, WOOD_D)
    # hanging whisk, left edge
    line([(92, 360), (92, 404)], 9, WOOD_D)
    for wx in (68, 80, 92, 104, 116):
        line(bez((92, 404), (wx - 8, 452), (wx - 4, 496), (92, 512), 18),
             5, (176, 190, 196))

    # ---- counter
    rect(0, 838, 1024, 186, WOOD)
    vgrad(0, 838, 1024, 186, (196, 134, 84), (150, 96, 58))
    rect(0, 838, 1024, 16, (222, 164, 108))
    rect(0, 854, 1024, 6, WOOD_D)
    for gx in (170, 512, 854):                      # cabinet seams
        rect(gx, 880, 6, 130, (132, 82, 50))
    for kx in (250, 774):                           # knobs
        ellipse(kx, 952, 13, 13, (255, 214, 140), outline=INK, ow=3)
    # checkered cloth under the robot
    cloth = [(252, 838), (772, 838), (812, 900), (212, 900)]
    poly(cloth, (255, 248, 232))
    for i in range(6):
        x = 252 + i * 86
        poly([(x, 838), (x + 43, 838), (x + 40, 900), (x - 6, 900)],
             (250, 190, 178))
    line([(252, 838), (772, 838), (812, 900), (212, 900), (252, 838)], 5, INK)

    # ground shadow
    ellipse(512, 884, 240, 26, (216, 158, 112))
    ellipse(512, 880, 200, 20, (202, 140, 96))

    # ---- side props: flour sack (left), mixing bowl (right)
    poly([(96, 838), (112, 748), (196, 748), (212, 838)], (238, 214, 172))
    line([(96, 838), (112, 748), (196, 748), (212, 838)], 6, INK)
    ellipse(154, 748, 44, 17, WHITE, outline=INK, ow=4)
    ellipse(154, 742, 30, 13, WHITE)
    rect(126, 786, 56, 34, CORAL)
    heart(154, 802, 13, CREAM)
    blob(238, 846, 34, 0.25, WHITE, seed=2)          # spilled flour
    blob(74, 852, 26, 0.3, WHITE, seed=5)
    # bowl
    poly(bez((792, 782), (800, 838), (848, 856), (892, 856), 20) +
         bez((892, 856), (936, 856), (984, 838), (992, 782), 20),
         TEAL)
    line(bez((792, 782), (800, 838), (848, 856), (892, 856), 20) +
         bez((892, 856), (936, 856), (984, 838), (992, 782), 20), 6, INK)
    ellipse(892, 782, 100, 20, TEAL_D, outline=INK, ow=5)
    ellipse(892, 780, 84, 15, (250, 226, 184))       # batter
    line([(930, 776), (986, 706)], 13, WOOD)         # spoon handle
    ellipse(992, 696, 17, 24, WOOD, outline=INK, ow=4)
    blob(892, 772, 20, 0.3, WHITE, seed=1)

    # ================================================================ ROBOT
    # legs: knees bent, straining under the loaf; one foot tiptoe
    for pts in ([(456, 792), (424, 846)], [(572, 792), (612, 836)]):
        line(pts, 42, INK)
        line(pts, 31, MINT)
    ellipse(410, 864, 56, 24, CORAL, outline=INK, ow=6)   # shoes
    ellipse(642, 854, 56, 24, CORAL, outline=INK, ow=6)
    ellipse(410, 856, 56, 16, CORAL)
    ellipse(642, 846, 56, 16, CORAL)
    rect(358, 856, 104, 9, CREAM)
    rect(590, 846, 104, 9, CREAM)

    # arms raised high, segmented, straining (drawn before body/loaf)
    for pts in ([(392, 680), (298, 548), (300, 356)],
                [(632, 680), (726, 566), (716, 406)]):
        line(pts, 46, INK)
        line(pts, 34, MINT)
        line(pts, 13, MINT_L)
    for jx, jy in ((298, 548), (726, 566)):          # elbow joints
        ellipse(jx, jy, 19, 19, GOLD_L, outline=INK, ow=5)
        ellipse(jx, jy, 8, 8, CREAM)
    # strain marks by the arms
    for pts in ([(252, 500), (226, 478)], [(262, 452), (232, 438)],
                [(772, 516), (800, 496)], [(764, 462), (796, 450)]):
        line(pts, 8, CORAL_D)

    # body: round mint belly in a coral apron
    ellipse_grad(512, 714, 158, 120, MINT_L, MINT, outline=INK, ow=8)
    # apron
    apron = (bez((408, 648), (396, 740), (420, 820), (512, 838), 24) +
             bez((512, 838), (604, 820), (628, 740), (616, 648), 24) +
             [(560, 624), (464, 624)])
    poly(apron, CORAL)
    line(apron + [apron[0]], 7, INK)
    line([(464, 624), (512, 664), (560, 624)], 16, CREAM)   # neckerchief
    ellipse(512, 660, 15, 15, GOLD_L, outline=INK, ow=4)
    rrect(462, 748, 100, 66, 16, (255, 240, 222), outline=INK, ow=5)
    heart(512, 778, 19, CORAL)
    # flour handprint + splatters on the apron
    blob(448, 700, 20, 0.35, WHITE, seed=3)
    for fx, fy, fr in ((586, 716, 11), (470, 828, 9), (560, 806, 7),
                       (428, 770, 8)):
        blob(fx, fy, fr, 0.4, WHITE, seed=fx)

    # neck + head: big round mint head
    rect(486, 600, 52, 34, MINT_D)
    ellipse_grad(512, 512, 178, 148, MINT_L, MINT, outline=INK, ow=8)
    # ear caps
    ellipse(332, 524, 20, 36, CORAL, outline=INK, ow=6)
    ellipse(692, 524, 20, 36, CORAL, outline=INK, ow=6)
    ellipse(332, 524, 9, 20, GOLD_L)
    ellipse(692, 524, 9, 20, GOLD_L)
    # face screen: soft cream oval
    ellipse_grad(512, 512, 138, 116, (255, 250, 238), (255, 236, 210))
    # flour splat on forehead + cheek (dusted!)
    blob(428, 414, 34, 0.32, WHITE, seed=7)
    blob(620, 566, 18, 0.4, WHITE, seed=4)
    for fx, fy, fr in ((392, 468, 8), (648, 452, 9), (470, 388, 7)):
        blob(fx, fy, fr, 0.4, WHITE, seed=fy)

    # (chef hat is drawn after the loaf: squished askew under it)

    # ---- face: huge glossy eyes looking UP at the loaf, proud grin
    for ex in (452, 572):
        ellipse(ex, 500, 37, 50, NAVY)               # eye
        ellipse(ex, 478, 30, 34, (64, 72, 110))      # upper sheen
        ellipse(ex - 12, 472, 12, 16, WHITE)         # big highlight
        ellipse(ex + 13, 522, 6, 8, WHITE)           # small highlight
    # raised earnest brows
    line(bez((414, 436), (440, 420), (468, 420), (490, 434), 16), 10, INK)
    line(bez((534, 434), (556, 420), (584, 420), (610, 436), 16), 10, INK)
    # blush
    ellipse(408, 556, 30, 17, PINK)
    ellipse(616, 556, 30, 17, PINK)
    ellipse(408, 556, 18, 10, (255, 178, 168))
    ellipse(616, 556, 18, 10, (255, 178, 168))
    # tiny nose + open proud smile with tongue
    ellipse(512, 540, 9, 7, CORAL_D)
    mouth = bez((468, 566), (484, 606), (540, 606), (556, 566), 24)
    poly(mouth + [(556, 566), (468, 566)], (122, 52, 52))
    line(mouth, 7, INK)
    ellipse(512, 594, 24, 13, (255, 130, 130))       # tongue
    rect(484, 566, 56, 12, WHITE)                    # top teeth
    # sweat drop flying off (the effort!)
    drop = bez((272, 442), (250, 476), (250, 500), (272, 500), 18) + \
        bez((272, 500), (294, 500), (294, 476), (272, 442), 18)
    poly(drop, (140, 205, 240))
    line(drop + [drop[0]], 5, TEAL_D)
    ellipse(265, 480, 6, 10, WHITE)

    # ================================================================ LOAF
    # Hilariously lopsided: tall proud dome on the left, the whole right
    # side sagging and drooping down like it is melting with pride.
    loaf = []
    loaf += bez((232, 322), (162, 282), (176, 158), (300, 98), 30)
    loaf += bez((300, 98), (404, 42), (566, 48), (652, 108), 30)
    loaf += bez((652, 108), (796, 140), (888, 238), (866, 356), 30)
    loaf += bez((866, 356), (852, 438), (782, 466), (734, 408), 24)
    loaf += bez((734, 408), (698, 370), (700, 330), (646, 314), 18)
    loaf += bez((646, 314), (516, 356), (336, 364), (232, 322), 30)
    poly(loaf, GOLD, top=GOLD_L, bottom=GOLD_D)
    # toasted patches / crust shading
    ellipse(364, 182, 150, 88, (240, 172, 94))
    ellipse(336, 152, 104, 58, (248, 194, 120))
    ellipse(802, 344, 58, 86, CRUST)
    ellipse(470, 330, 200, 30, (206, 130, 60))
    ellipse(296, 306, 88, 26, (214, 140, 66))
    # re-clip shading spill with a fresh outline stroke on top
    line(loaf + [loaf[0]], 11, INK)
    # sag fold creases on the drooping right side
    line(bez((704, 204), (776, 264), (808, 342), (788, 420), 24), 8, GOLD_D)
    line(bez((650, 168), (728, 226), (766, 306), (752, 378), 24), 7,
         (196, 122, 54))
    # score slashes: pale tapered opened cuts across the proud dome
    for (x1, y1, x2, y2) in ((300, 182, 386, 130), (376, 228, 466, 172),
                             (456, 262, 542, 208)):
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - 10
        curve = bez((x1, y1), (mx - 18, my), (mx + 18, my), (x2, y2), 20)
        line(curve, 27, (255, 238, 204))
        line(curve, 12, (255, 248, 228))
    # flour dusting on the crust
    for fx, fy, fr in ((262, 238, 24), (604, 126, 19), (490, 98, 15),
                       (824, 252, 14), (380, 296, 13)):
        blob(fx, fy, fr, 0.35, (255, 244, 222), seed=fx + fy)
    # a dough drip stretching from the sagging tip
    drip = bez((788, 438), (786, 478), (792, 506), (806, 512), 18) + \
        bez((806, 512), (824, 506), (828, 472), (824, 436), 18)
    poly(drip, GOLD)
    line(drip + [drip[0]], 6, INK)
    ellipse(800, 492, 6, 10, GOLD_L)
    # steam curls
    for sx, sy, flip in ((238, 128, 1), (520, 58, -1), (742, 132, 1)):
        pts = []
        for i in range(41):
            t = i / 40
            pts.append((sx + flip * 26 * math.sin(t * math.pi * 1.7),
                        sy - t * 58))
        line(pts, 13, (255, 250, 240))
        line(pts, 6, WHITE)
    # sparkles of triumph
    sparkle(150, 150, 30, GOLD_L)
    sparkle(902, 150, 26, GOLD_L)
    sparkle(884, 500, 20, (255, 214, 140))
    sparkle(128, 596, 18, (255, 214, 140))
    heart(892, 420, 17, PINK)
    heart(140, 330, 14, PINK)

    # ---- chef hat squished askew on the top-left of the head, under loaf
    ellipse(402, 386, 62, 46, WHITE, outline=INK, ow=7)
    ellipse(344, 410, 42, 36, WHITE, outline=INK, ow=7)
    ellipse(458, 404, 40, 34, WHITE, outline=INK, ow=7)
    ellipse(402, 386, 62, 46, WHITE)
    ellipse(344, 410, 42, 36, WHITE)
    ellipse(458, 404, 40, 34, WHITE)
    poly([(330, 428), (486, 398), (494, 438), (338, 468)], CREAM)
    line([(330, 428), (486, 398), (494, 438), (338, 468), (330, 428)], 6, INK)
    line([(352, 434), (476, 410)], 5, (232, 206, 178))   # hat-band stitch
    blob(396, 378, 15, 0.35, (246, 232, 210), seed=9)

    # ---- little mitt hands cupping the loaf from underneath
    for hx, hy, side in ((300, 352, -1), (716, 402, 1)):
        ellipse(hx + side * 38, hy - 2, 20, 26, MINT, outline=INK, ow=6)
        ellipse(hx, hy + 10, 44, 34, MINT, outline=INK, ow=6)
        ellipse(hx + side * 38, hy - 2, 20, 26, MINT)
        ellipse(hx, hy + 10, 44, 34, MINT)
        line(bez((hx - 26, hy - 12), (hx, hy - 24), (hx + 26, hy - 12),
                 (hx + 30, hy + 4), 16), 6, MINT_D)      # finger crease
        blob(hx - 12, hy + 16, 13, 0.4, WHITE, seed=hx)  # floury hands
    # flour dust puffs beside the feet + drifting motes
    for fx, fy, fr in ((306, 874, 24), (724, 868, 22)):
        blob(fx, fy, fr, 0.3, (255, 250, 240), seed=fx)
    for fx, fy in ((240, 640), (796, 640), (206, 452), (830, 586),
                   (286, 756), (748, 748)):
        ellipse(fx, fy, 7, 7, WHITE)


def write_png(path):
    # box-downscale 2048 -> 1024
    out = bytearray(1024 * 1024 * 3)
    src = buf
    row = W * 3
    for y in range(1024):
        r0 = (2 * y) * row
        r1 = r0 + row
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            j = o + x * 3
            out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[j + 1] = (src[i0 + 1] + src[i0 + 4] +
                          src[i1 + 1] + src[i1 + 4]) >> 2
            out[j + 2] = (src[i0 + 2] + src[i0 + 5] +
                          src[i1 + 2] + src[i1 + 5]) >> 2
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += out[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    out_dir = "/output" if os.path.isdir("/output") else "."
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path)
    print(f"wrote {path}: 1024x1024, {size} bytes")


if __name__ == "__main__":
    main()
