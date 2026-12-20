#!/usr/bin/env python3
"""Wordless Christmas Eve gag, drawn procedurally with the stdlib only.

Santa's reindeer has curled up in the snow for a nap -- harness half on,
one strap trailing loose, reins slack -- dreaming of a beach holiday,
while Santa stands by the waiting sleigh, hands on hips, watch in hand,
foot tapping. No text anywhere; the joke is all in the poses.
"""
import math, os, random, struct, zlib

SS = 2                 # supersampling factor for anti-aliasing
W = H = 1024
IW, IH = W * SS, H * SS
px = [bytearray(IW * 3) for _ in range(IH)]


def C(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))


def blend(x, y, col, a=1.0):
    if 0 <= x < IW and 0 <= y < IH:
        row = px[y]; i = x * 3
        if a >= 1.0:
            row[i], row[i + 1], row[i + 2] = col
        else:
            row[i]     = int(row[i]     * (1 - a) + col[0] * a)
            row[i + 1] = int(row[i + 1] * (1 - a) + col[1] * a)
            row[i + 2] = int(row[i + 2] * (1 - a) + col[2] * a)


def S(v):            # scene coord -> internal
    return v * SS


def fill_rows(y0, y1, top, bot):
    for y in range(max(0, S(y0)), min(IH, S(y1))):
        t = (y - S(y0)) / max(1, S(y1) - S(y0))
        col = bytes(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
        px[y][:] = col * IW


OX = OY = 0
CLIP = None          # (cx, cy, rx, ry) in scene coords, or None


def span(y, x0, x1, col, a):
    if CLIP:
        ccx, ccy, crx, cry = (S(v) for v in CLIP)
        t = 1 - ((y - ccy) / cry) ** 2
        if t < 0:
            return
        half = crx * math.sqrt(t)
        x0, x1 = max(x0, ccx - half), min(x1, ccx + half)
    x0, x1 = max(0, int(x0)), min(IW - 1, int(x1))
    if x1 < x0:
        return
    if a >= 1.0:
        px[y][x0 * 3:(x1 + 1) * 3] = bytes(col) * (x1 - x0 + 1)
    else:
        for x in range(x0, x1 + 1):
            blend(x, y, col, a)


def ellipse(cx, cy, rx, ry, col, a=1.0, rot=0.0):
    cx, cy, rx, ry = S(cx + OX), S(cy + OY), S(rx), S(ry)
    cr, sr = math.cos(rot), math.sin(rot)
    ext = int(math.hypot(rx, ry)) + 2
    A = (cr / rx) ** 2 + (sr / ry) ** 2
    for y in range(max(0, int(cy - ext)), min(IH, int(cy + ext))):
        dy = y - cy
        B = 2 * dy * (cr * sr / rx**2 - sr * cr / ry**2)
        Cc = (dy * sr / rx) ** 2 + (dy * cr / ry) ** 2 - 1
        disc = B * B - 4 * A * Cc
        if disc < 0:
            continue
        root = math.sqrt(disc)
        span(y, cx + (-B - root) / (2 * A), cx + (-B + root) / (2 * A), col, a)


def circle(cx, cy, r, col, a=1.0):
    ellipse(cx, cy, r, r, col, a)


def polygon(pts, col, a=1.0):
    pts = [(S(x + OX), S(y + OY)) for x, y in pts]
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(IH, int(max(ys)) + 1)):
        nodes = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, nodes[i], nodes[i + 1], col, a)


def capsule(p1, p2, w, col, a=1.0):
    (x1, y1), (x2, y2) = p1, p2
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
             (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col, a)
    circle(x1, y1, w / 2, col, a)
    circle(x2, y2, w / 2, col, a)


def curve(pts, w, col, a=1.0):
    for p, q in zip(pts, pts[1:]):
        capsule(p, q, w, col, a)


def bez(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def arc(cx, cy, rx, ry, a0, a1, w, col, alpha=1.0, rot=0.0):
    pts = []
    n = max(12, int(abs(a1 - a0) * 30))
    for i in range(n + 1):
        t = a0 + (a1 - a0) * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + x * math.cos(rot) - y * math.sin(rot),
                    cy + x * math.sin(rot) + y * math.cos(rot)))
    curve(pts, w, col, alpha)


def pine(x, y, h, col):
    """A snowy pine: trunk + three tiers + snow caps."""
    capsule((x, y), (x, y - h * 0.18), h * 0.07, C("4a3220"))
    for i, (fy, fw) in enumerate([(0.12, 0.46), (0.42, 0.36), (0.68, 0.25)]):
        base = y - h * fy; top = y - h * (fy + 0.42)
        polygon([(x - h * fw / 2, base), (x + h * fw / 2, base), (x, top)], col)
        polygon([(x - h * fw * 0.30, base - h * 0.10), (x + h * fw * 0.30, base - h * 0.10),
                 (x, top + h * 0.02)], C("eaf4ff"), 0.55)


# ---------------------------------------------------------------- palette
NAVY, TEAL = C("101d42"), C("2c5f7c")
SNOW, SNOW_SH = C("f4f9ff"), C("c9dcf2")
BROWN, BROWN_D, TAN = C("9a6438"), C("6f4423"), C("e8c39a")
RED, RED_D, GOLD = C("c62828"), C("8e1414"), C("f2b33d")
GREEN, GREEN_D = C("1e6b4a"), C("14402e")
SKIN, WHITE = C("f2b98a"), C("ffffff")


def background(rng):
    fill_rows(0, 1024, NAVY, TEAL)
    # aurora ribbons
    for k, (yy, col, a) in enumerate([(120, C("3fd9a4"), .16), (175, C("57b8e8"), .13),
                                      (235, C("9a7fe8"), .10)]):
        top = [(x, yy + 46 * math.sin(x / 210 + k * 1.7)) for x in range(-40, 1080, 20)]
        bot = [(x, y + 44 - k * 8) for x, y in reversed(top)]
        polygon(top + bot, col, a)
    # stars
    for _ in range(220):
        x, y = rng.uniform(0, 1024), rng.uniform(0, 560)
        r = rng.choice([1.2, 1.6, 2.2, 3.0])
        circle(x, y, r, WHITE, rng.uniform(.35, .95))
    for _ in range(14):                      # sparkle crosses
        x, y = rng.uniform(30, 1000), rng.uniform(30, 420)
        capsule((x - 8, y), (x + 8, y), 2.4, WHITE, .8)
        capsule((x, y - 8), (x, y + 8), 2.4, WHITE, .8)
    # crescent moon, top left
    circle(128, 128, 84, C("f7e8b0"), .12)
    outer = [(128 + 62 * math.cos(t), 128 + 62 * math.sin(t))
             for t in [math.radians(a) for a in range(60, 301, 5)]]
    inner = bez((159, 74), (112, 104), (112, 152), (159, 182), 24)
    polygon(outer + inner, C("f7e8b0"))
    # distant hill + pines
    ellipse(240, 880, 620, 300, C("b9d2ee"))
    ellipse(880, 900, 560, 320, C("a9c6e8"))
    for x, h in [(52, 300), (118, 210), (958, 330), (1010, 230), (905, 190)]:
        pine(x, 700, h, GREEN_D)
    # main snowfield
    ellipse(512, 1180, 820, 520, SNOW)
    ellipse(180, 1010, 420, 190, C("e3eefc"))
    ellipse(880, 1030, 380, 180, C("e9f2fd"))


def sleigh():
    """Red sleigh waiting at back right, piled with gifts."""
    # runners
    curve(bez((618, 668), (760, 692), (920, 690), (972, 640)), 11, GOLD)
    curve(bez((640, 640), (780, 662), (910, 660), (950, 618)), 8, C("c98a2b"))
    for x in (676, 790, 900):
        capsule((x, 646), (x - 8, 600), 10, C("c98a2b"))
    # body: curved hull
    polygon([(628, 540), (660, 622), (740, 648), (880, 648), (946, 606),
             (962, 512), (920, 540), (880, 576), (700, 576), (652, 560)], RED)
    polygon([(628, 540), (962, 512), (946, 556), (880, 596), (700, 596),
             (652, 574)], RED_D, .45)
    curve(bez((628, 540), (760, 584), (900, 566), (962, 512)), 13, GOLD)
    # scroll at the front (left end faces the reindeer)
    arc(636, 528, 30, 30, math.radians(90), math.radians(430), 12, GOLD)
    circle(636, 528, 9, GOLD)
    # seat back + cushion
    polygon([(884, 576), (896, 470), (946, 462), (952, 560)], RED_D)
    ellipse(918, 512, 30, 52, C("7a1010"))
    # gift sack bulging behind the seat
    ellipse(812, 492, 96, 84, GREEN)
    ellipse(812, 492, 96, 84, GREEN_D, .25)
    polygon([(772, 424), (806, 386), (836, 424), (822, 446), (788, 446)], GREEN_D)
    capsule((778, 438), (838, 438), 12, GOLD)
    # gifts spilling out
    for (x, y, s, col, rib) in [(716, 500, 62, C("7a4fd0"), GOLD),
                                (770, 462, 54, C("e84f7a"), WHITE),
                                (688, 544, 48, C("2f9e8f"), RED),
                                (856, 440, 46, GOLD, RED)]:
        polygon([(x - s/2, y - s/2), (x + s/2, y - s/2), (x + s/2, y + s/2),
                 (x - s/2, y + s/2)], col)
        capsule((x, y - s/2), (x, y + s/2), 9, rib)
        capsule((x - s/2, y), (x + s/2, y), 9, rib)
        circle(x - 9, y - s/2 - 6, 9, rib); circle(x + 9, y - s/2 - 6, 9, rib)
    # lantern hanging at the front, warm glow
    circle(612, 596, 52, C("ffd97a"), .20)
    capsule((626, 556), (612, 578), 6, C("5a3a18"))
    polygon([(596, 578), (628, 578), (634, 624), (590, 624)], C("5a3a18"))
    ellipse(612, 602, 13, 17, C("ffe9a3"))


def santa():
    """Santa standing front-right of the sleigh: hands on hips, watch
    dangling from one fist, one boot tapping, eyebrows down."""
    x = 872
    ellipse(x, 852, 104, 20, SNOW_SH, .8)                    # shadow
    # legs: one planted, one toe-tapping (heel up, motion arcs)
    capsule((x - 26, 742), (x - 34, 826), 40, RED_D)
    capsule((x + 28, 742), (x + 52, 812), 40, RED_D)
    ellipse(x - 44, 838, 40, 17, C("2b2b33"))                # planted boot
    ellipse(x + 74, 824, 38, 16, C("2b2b33"), rot=-0.5)      # tapping boot
    for r in (26, 44):
        arc(x + 96, 842, r, r * .55, math.radians(-70), math.radians(35),
            5, C("7fa8cc"), .85)
    # coat: big round belly
    ellipse(x, 648, 96, 118, RED)
    ellipse(x, 648, 96, 118, RED_D, .18)
    polygon([(x - 14, 548), (x + 14, 548), (x + 12, 762), (x - 12, 762)], WHITE)
    capsule((x - 88, 700), (x + 88, 700), 30, C("2b2b33"))  # belt
    polygon([(x - 24, 682), (x + 24, 682), (x + 24, 718), (x - 24, 718)], GOLD)
    polygon([(x - 13, 691), (x + 13, 691), (x + 13, 709), (x - 13, 709)], C("2b2b33"))
    arc(x, 742, 92, 34, math.radians(15), math.radians(165), 20, WHITE)  # hem
    # arms akimbo: elbows out, fists on hips
    capsule((x - 78, 586), (x - 128, 656), 42, RED)
    capsule((x - 128, 656), (x - 74, 706), 38, RED)
    capsule((x + 78, 586), (x + 130, 652), 42, RED)
    capsule((x + 130, 652), (x + 78, 700), 38, RED)
    circle(x - 72, 708, 21, SKIN); circle(x + 78, 702, 21, SKIN)
    # pocket watch dangling from the right fist, chain swinging
    curve(bez((x + 84, 716), (x + 116, 748), (x + 96, 776), (x + 112, 800)), 5, GOLD)
    circle(x + 114, 822, 30, GOLD)
    circle(x + 114, 822, 23, WHITE)
    capsule((x + 114, 822), (x + 114, 806), 5, C("2b2b33"))
    capsule((x + 114, 822), (x + 128, 830), 5, C("2b2b33"))
    # head, beard, hat
    circle(x, 492, 58, SKIN)
    ellipse(x, 548, 62, 66, WHITE)                           # beard mass
    ellipse(x - 34, 566, 30, 52, WHITE); ellipse(x + 34, 566, 30, 52, WHITE)
    ellipse(x, 522, 34, 15, WHITE)                           # moustache
    circle(x, 508, 13, C("e88a6a"))                          # nose
    circle(x - 40, 516, 15, C("f0a184"), .8); circle(x + 40, 516, 15, C("f0a184"), .8)
    for s in (-1, 1):                                        # annoyed eyes+brows
        circle(x + s * 24, 488, 6, C("2b2b33"))
        capsule((x + s * 6, 464), (x + s * 44, 480), 11, C("d8dde6"))
    arc(x, 540, 17, 12, math.radians(205), math.radians(335), 6, C("9a5a44"))
    polygon([(x - 60, 452), (x + 60, 452), (x + 46, 382), (x - 8, 350),
             (x - 42, 394)], RED)                            # hat cone
    polygon([(x + 46, 382), (x + 90, 414), (x + 54, 442)], RED)  # flopped tip
    capsule((x - 62, 456), (x + 62, 456), 26, WHITE)
    circle(x + 90, 418, 22, WHITE)


def reindeer():
    """The star: curled asleep in the foreground, head on a gift-box
    pillow, harness half on, one strap trailing in the snow."""
    ellipse(372, 918, 320, 42, SNOW_SH, .85)                 # shadow
    ellipse(372, 900, 300, 52, C("e8f1fc"))                  # snow nest
    # slack reins from harness to sleigh, drooping onto the snow
    curve(bez((520, 700), (586, 806), (612, 742), (604, 512)), 9, C("7a4a22"))
    curve(bez((512, 724), (578, 830), (600, 756), (596, 540)), 7, C("96602e"))
    # tail + haunch
    ellipse(128, 764, 44, 34, TAN, rot=0.6)
    # body, curled loaf
    ellipse(360, 776, 262, 142, BROWN, rot=-0.06)
    ellipse(360, 800, 240, 118, C("a9713f"), rot=-0.06)
    ellipse(392, 848, 196, 76, TAN, rot=-0.05)               # pale belly
    ellipse(196, 790, 104, 96, C("8a5830"))                  # haunch shading
    # folded hind leg + hoof
    capsule((214, 852), (330, 884), 52, BROWN_D)
    ellipse(356, 886, 34, 20, C("3a2a1c"), rot=0.15)
    # front legs stretched out under the chin
    capsule((470, 846), (612, 878), 44, BROWN)
    capsule((452, 876), (596, 902), 40, BROWN_D)
    ellipse(632, 880, 32, 19, C("3a2a1c"), rot=0.1)
    ellipse(614, 904, 30, 18, C("2e2014"), rot=0.1)
    # gift-box pillow under the head
    polygon([(540, 812), (700, 812), (700, 892), (540, 892)], C("2f9e8f"))
    polygon([(540, 812), (700, 812), (700, 838), (540, 838)], C("268578"))
    capsule((620, 812), (620, 892), 14, RED)
    circle(598, 800, 17, RED); circle(642, 800, 17, RED)
    # neck + head resting sideways on the pillow
    capsule((486, 736), (578, 762), 108, BROWN)
    ellipse(606, 742, 104, 82, BROWN, rot=0.32)
    ellipse(668, 782, 62, 44, TAN, rot=0.32)                 # muzzle
    circle(716, 764, 26, C("e53935"))                        # red nose, dim glow
    circle(716, 764, 40, C("e53935"), .18)
    circle(708, 756, 8, C("ff9a8a"))
    arc(690, 800, 20, 13, math.radians(20), math.radians(150), 6, BROWN_D)
    # closed, blissful eye + cheek
    arc(612, 736, 26, 17, math.radians(15), math.radians(165), 8, C("33241a"))
    circle(586, 776, 20, C("e8a184"), .75)
    # ear flopped back
    ellipse(528, 688, 46, 20, BROWN_D, rot=-0.7)
    ellipse(532, 690, 30, 11, C("d99a72"), rot=-0.7)
    # antlers: one upright with a bauble, one drooping with a Santa hat
    for (bx, by, lean) in [(566, 668, -0.25), (616, 656, 0.30)]:
        pts = [(bx + lean * t * 130 + 26 * math.sin(t * 2.2), by - t * 168)
               for t in [i / 24 for i in range(25)]]
        curve(pts, 17, C("c9a06a"))
        for t, ang, ln in [(0.30, -0.9, 62), (0.55, 0.8, 72), (0.78, -0.7, 56)]:
            sx = bx + lean * t * 130 + 26 * math.sin(t * 2.2); sy = by - t * 168
            curve(bez((sx, sy), (sx + math.sin(ang) * ln * .5, sy - ln * .55),
                      (sx + math.sin(ang) * ln, sy - ln * .8),
                      (sx + math.sin(ang) * ln * 1.05, sy - ln)), 12, C("c9a06a"))
    circle(508, 566, 17, RED)                                # bauble on antler
    capsule((508, 540), (508, 552), 6, GOLD)
    circle(502, 560, 5, WHITE, .9)
    # ---- harness, half on: collar crooked, chest strap on, girth
    # strap undone and trailing in the snow with its buckle
    arc(512, 748, 66, 84, math.radians(-115), math.radians(120), 26, RED, rot=0.35)
    for ang in range(-100, 121, 36):                         # bells on collar
        t = math.radians(ang)
        x = 512 + 66 * math.cos(t) * .94 - 84 * math.sin(t) * .34
        y = 748 + 66 * math.cos(t) * .34 + 84 * math.sin(t) * .94
        circle(x, y, 13, GOLD); circle(x - 4, y - 4, 4, WHITE, .9)
    curve(bez((456, 664), (518, 724), (524, 820), (454, 886)), 34, RED)
    curve(bez((456, 664), (518, 724), (524, 820), (454, 886)), 11, GOLD)
    for (bx, by) in [(498, 706), (514, 774), (500, 842)]:    # strap bells
        circle(bx, by, 13, GOLD); circle(bx - 4, by - 4, 4, WHITE, .9)
    # undone girth strap trailing flat in the snow, buckle at the end
    curve(bez((424, 894), (356, 940), (430, 958), (516, 936)), 24, RED_D)
    polygon([(508, 918), (556, 924), (554, 958), (506, 952)], GOLD)
    polygon([(520, 930), (544, 933), (543, 947), (519, 944)], C("e8f1fc"))
    # breath puffs drifting from the nose
    for (x, y, r, a) in [(762, 742, 15, .55), (796, 716, 21, .42), (838, 684, 28, .30)]:
        circle(x, y, r, WHITE, a)
    # snore rings above the head (wordless sleep cue)
    for r, a in [(30, .8), (52, .55), (76, .35)]:
        arc(640, 636, r, r * .62, math.radians(195), math.radians(345), 7,
            C("bcd8f5"), a)


def dream_bubble():
    """Dream: the reindeer on a beach hammock, coconut drink in hoof."""
    for (x, y, r) in [(588, 602, 11), (546, 550, 16), (500, 500, 22)]:
        circle(x, y, r, WHITE, .92)
        arc(x, y, r, r, 0, math.tau, 4, C("bcd8f5"))
    cx, cy, rx, ry = 330, 330, 238, 168
    ellipse(cx, cy, rx + 10, ry + 10, WHITE, .95)
    ellipse(cx, cy, rx, ry, C("aee3f5"))
    global CLIP
    CLIP = (cx, cy, rx - 4, ry - 4)
    # inside the dream, clipped by hand to the bubble's ellipse
    def inside(x, y):
        return ((x - cx) / (rx - 6)) ** 2 + ((y - cy) / (ry - 6)) ** 2 <= 1
    circle(486, 238, 40, C("ffd94d"))                        # dream sun
    for ang in range(0, 360, 45):
        t = math.radians(ang)
        capsule((486 + 50 * math.cos(t), 238 + 50 * math.sin(t)),
                (486 + 66 * math.cos(t), 238 + 66 * math.sin(t)), 7, C("ffd94d"))
    ellipse(cx, cy + 150, rx, 74, C("f7e3ac"))               # sand
    ellipse(cx - 120, cy + 96, 150, 40, C("57c4d8"))         # sea edge
    # two palms + hammock
    for (x, lean) in [(168, 1), (492, -1)]:
        curve(bez((x, 452), (x + lean * 14, 380), (x + lean * 40, 322),
                  (x + lean * 66, 286)), 17, C("8a5a30"))
        tx, ty = x + lean * 66, 286
        for ang in (-2.6, -1.9, -1.2, -0.5, 0.2):
            curve(bez((tx, ty), (tx + 62 * math.cos(ang), ty + 40 * math.sin(ang) - 16),
                      (tx + 96 * math.cos(ang), ty + 62 * math.sin(ang) + 18),
                      (tx + 104 * math.cos(ang), ty + 66 * math.sin(ang) + 44)),
                  10, GREEN)
    for hx in range(238, 430, 24):                           # hammock ropes
        capsule((234, 292), (hx, 300 + 78 * math.sin((hx - 234) / 194 * math.pi)), 4, C("8a5a30"))
        capsule((428, 292), (hx, 300 + 78 * math.sin((hx - 234) / 194 * math.pi)), 4, C("8a5a30"))
    curve(bez((234, 300), (320, 432), (400, 432), (428, 300)), 46, C("e84f7a"))
    curve(bez((240, 322), (322, 444), (398, 444), (422, 322)), 14, C("ffd94d"))
    # dream reindeer lounging, sunglasses on, drink raised
    ellipse(330, 344, 92, 40, BROWN, rot=0.10)
    ellipse(414, 312, 42, 34, BROWN, rot=0.3)
    ellipse(446, 330, 28, 19, TAN, rot=0.3)
    circle(466, 322, 12, C("e53935"))
    polygon([(388, 292), (458, 304), (456, 330), (390, 318)], C("22222c"))
    capsule((392, 302), (372, 292), 7, C("22222c"))
    for (bx, by) in [(398, 282), (428, 278)]:
        curve(bez((bx, by), (bx - 8, by - 34), (bx + 8, by - 52), (bx + 2, by - 74)),
              10, C("c9a06a"))
        capsule((bx - 4, by - 30), (bx - 30, by - 48), 8, C("c9a06a"))
    capsule((380, 356), (458, 288), 22, BROWN)               # raised foreleg
    circle(472, 272, 19, C("6f4423"))                        # coconut
    capsule((472, 258), (496, 226), 6, RED)                  # straw
    capsule((268, 372), (330, 396), 22, BROWN_D)             # dangling leg
    ellipse(344, 400, 18, 11, C("3a2a1c"))
    CLIP = None
    arc(cx, cy, rx + 8, ry + 8, 0, math.tau, 7, WHITE)
    arc(cx, cy, rx + 8, ry + 8, math.radians(130), math.radians(250), 7, C("bcd8f5"))


def alarm_clock():
    """A ringing alarm clock in the snow, thoroughly ignored."""
    x, y = 756, 932
    ellipse(x, y + 58, 74, 14, SNOW_SH, .8)
    for s in (-1, 1):
        capsule((x + s * 34, y + 44), (x + s * 48, y + 66), 10, C("5a5a66"))
        circle(x + s * 46, y - 52, 24, GOLD)                 # bells
        capsule((x + s * 20, y - 34), (x + s * 42, y - 50), 8, C("5a5a66"))
        for r in (34, 50):                                   # ring waves
            arc(x + s * 46, y - 52, r, r, math.radians(-40 if s > 0 else 140),
                math.radians(50 if s > 0 else 230), 5, C("ffd97a"), .9)
    circle(x, y, 58, RED)
    circle(x, y, 47, WHITE)
    for ang in range(0, 360, 30):
        t = math.radians(ang)
        capsule((x + 38 * math.cos(t), y + 38 * math.sin(t)),
                (x + 44 * math.cos(t), y + 44 * math.sin(t)), 5, C("2b2b33"))
    capsule((x, y), (x, y - 32), 7, C("2b2b33"))             # hands: midnight-ish
    capsule((x, y), (x + 24, y + 12), 7, C("2b2b33"))
    circle(x, y, 7, RED)


def foreground(rng):
    for _ in range(130):                                     # falling snow
        x, y = rng.uniform(0, 1024), rng.uniform(0, 1024)
        circle(x, y, rng.choice([2.0, 3.0, 4.2]), WHITE, rng.uniform(.35, .9))
    # warm vignette corners
    for (x, y) in [(0, 0), (1024, 0), (0, 1024), (1024, 1024)]:
        circle(x, y, 520, C("0a1430"), .07)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        r0, r1 = px[2 * y], px[2 * y + 1]
        for x in range(W):
            i = 6 * x
            for k in range(3):
                raw.append((r0[i + k] + r0[i + 3 + k] +
                            r1[i + k] + r1[i + 3 + k] + 2) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    rng = random.Random(1225)
    background(rng)
    global OX, OY
    OX, OY = -36, -104
    sleigh()
    OX = OY = 0
    santa()
    dream_bubble()
    reindeer()
    alarm_clock()
    foreground(rng)
    out = os.environ.get("OUTPUT", "/output/entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    write_png(out)
    print("wrote", out)


if __name__ == "__main__":
    main()
