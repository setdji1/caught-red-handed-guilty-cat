#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

A pure-stdlib cartoon renderer. Draws at 2x and box-downsamples to a
1024x1024 PNG at /output/entry.png (falls back to ./entry.png locally).
"""
import math
import os
import struct
import zlib

S = 2                 # supersampling factor
W = H = 1024
CW = CH = W * S

# palette
INK = (74, 44, 32)
WALL_TOP = (250, 231, 199)
WALL_BOT = (244, 205, 155)
TABLE = (150, 94, 55)
TABLE_D = (122, 72, 40)
ORANGE = (243, 146, 55)
ORANGE_D = (214, 104, 33)
ORANGE_L = (255, 183, 102)
CREAM = (255, 240, 214)
PINK = (244, 143, 152)
PINK_D = (222, 96, 110)
COFFEE = (92, 52, 30)
COFFEE_D = (62, 34, 20)
COFFEE_L = (150, 96, 58)
RED = (205, 52, 52)
RED_D = (158, 32, 38)
WHITE = (255, 253, 248)
BLUE = (110, 190, 230)
YELLOW = (255, 209, 84)

buf = bytearray(CW * CH * 3)


def put(x, y, c, a=1.0):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        if a >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = c
        else:
            buf[i] = int(buf[i] * (1 - a) + c[0] * a)
            buf[i + 1] = int(buf[i + 1] * (1 - a) + c[1] * a)
            buf[i + 2] = int(buf[i + 2] * (1 - a) + c[2] * a)


def span(y, x0, x1, c, a=1.0):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0); x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    n = x1 - x0 + 1
    if a >= 1.0:
        buf[i:i + n * 3] = bytes(c) * n
    else:
        for x in range(x0, x1 + 1):
            put(x, y, c, a)


def rect(x, y, w, h, c, a=1.0):
    for yy in range(int(y * S), int((y + h) * S)):
        span(yy, int(x * S), int((x + w) * S) - 1, c, a)


def ellipse(cx, cy, rx, ry, c, a=1.0, rot=0.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    if rot == 0.0:
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            span(yy, int(cx - dx), int(cx + dx), c, a)
    else:
        ca, sa = math.cos(rot), math.sin(rot)
        R = max(rx, ry)
        for yy in range(int(cy - R), int(cy + R) + 1):
            for xx in range(int(cx - R), int(cx + R) + 1):
                dx, dy = xx - cx, yy - cy
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                if u * u + v * v <= 1.0:
                    put(xx, yy, c, a)


def oellipse(cx, cy, rx, ry, c, ow=7, a=1.0, rot=0.0):
    ellipse(cx, cy, rx + ow, ry + ow, INK, a, rot)
    ellipse(cx, cy, rx, ry, c, a, rot)


def polygon(pts, c, a=1.0):
    P = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in P]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(P)):
            x1, y1 = P[i]; x2, y2 = P[(i + 1) % len(P)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, int(xs[i]), int(xs[i + 1]), c, a)


def opolygon(pts, c, ow=7, a=1.0):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    big = []
    for x, y in pts:
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy) or 1
        big.append((x + dx / d * ow, y + dy / d * ow))
    polygon(big, INK, a)
    polygon(pts, c, a)


def capsule(x1, y1, x2, y2, r, c, a=1.0):
    x1, y1, x2, y2, r = x1 * S, y1 * S, x2 * S, y2 * S, r * S
    vx, vy = x2 - x1, y2 - y1
    L2 = vx * vx + vy * vy or 1
    for yy in range(int(min(y1, y2) - r), int(max(y1, y2) + r) + 1):
        for xx in range(int(min(x1, x2) - r), int(max(x1, x2) + r) + 1):
            t = max(0.0, min(1.0, ((xx - x1) * vx + (yy - y1) * vy) / L2))
            dx, dy = xx - (x1 + t * vx), yy - (y1 + t * vy)
            if dx * dx + dy * dy <= r * r:
                put(xx, yy, c, a)


def ocapsule(x1, y1, x2, y2, r, c, ow=7, a=1.0):
    capsule(x1, y1, x2, y2, r + ow, INK, a)
    capsule(x1, y1, x2, y2, r, c, a)


def polyline(pts, r, c, a=1.0):
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, c, a)


def arc(cx, cy, rx, ry, a0, a1, r, c, alpha=1.0):
    steps = max(12, int(abs(a1 - a0) * 40))
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    polyline(pts, r, c, alpha)


def bezier(p0, p1, p2, p3, r, c, a=1.0):
    pts = []
    for i in range(41):
        t = i / 40; u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    polyline(pts, r, c, a)


def rrect(x, y, w, h, rad, c, a=1.0):
    rect(x + rad, y, w - 2 * rad, h, c, a)
    rect(x, y + rad, w, h - 2 * rad, c, a)
    for cx, cy in ((x + rad, y + rad), (x + w - rad, y + rad),
                   (x + rad, y + h - rad), (x + w - rad, y + h - rad)):
        ellipse(cx, cy, rad, rad, c, a)


def orrect(x, y, w, h, rad, c, ow=7):
    rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, rad + ow, INK)
    rrect(x, y, w, h, rad, c)


# ---- tiny stroke font (grid 0..4 wide, 0..6 tall) ----
FONT = {
    'A': [[(0, 6), (2, 0), (4, 6)], [(1, 4), (3, 4)]],
    'B': [[(0, 0), (0, 6)], [(0, 0), (3, 0), (4, 1.5), (3, 3), (0, 3)],
          [(3, 3), (4, 4.5), (3, 6), (0, 6)]],
    'C': [[(4, 1), (2.5, 0), (1, 0.5), (0, 2), (0, 4), (1, 5.5),
           (2.5, 6), (4, 5)]],
    'D': [[(0, 0), (0, 6)], [(0, 0), (2.5, 0), (4, 2), (4, 4),
                             (2.5, 6), (0, 6)]],
    'E': [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    'F': [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
    'G': [[(4, 1), (2.5, 0), (1, 0.5), (0, 2), (0, 4), (1, 5.5),
           (2.5, 6), (4, 5), (4, 3.5), (2.5, 3.5)]],
    'H': [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    'I': [[(2, 0), (2, 6)], [(0.5, 0), (3.5, 0)], [(0.5, 6), (3.5, 6)]],
    'J': [[(4, 0), (4, 5), (3, 6), (1, 6), (0, 5)]],
    'K': [[(0, 0), (0, 6)], [(4, 0), (0.5, 3)], [(1.2, 2.4), (4, 6)]],
    'L': [[(0, 0), (0, 6), (4, 6)]],
    'M': [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    'N': [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    'O': [[(2, 0), (3.5, 0.5), (4, 2), (4, 4), (3.5, 5.5), (2, 6),
           (0.5, 5.5), (0, 4), (0, 2), (0.5, 0.5), (2, 0)]],
    'P': [[(0, 6), (0, 0), (3, 0), (4, 1.5), (3, 3), (0, 3)]],
    'R': [[(0, 6), (0, 0), (3, 0), (4, 1.5), (3, 3), (0, 3)],
          [(2, 3), (4, 6)]],
    'S': [[(4, 1), (2.5, 0), (1, 0.5), (0.5, 1.8), (1.5, 3), (3, 3.6),
           (3.8, 4.6), (3, 5.8), (1.2, 6), (0, 5)]],
    'T': [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    'U': [[(0, 0), (0, 4.5), (1, 6), (3, 6), (4, 4.5), (4, 0)]],
    'V': [[(0, 0), (2, 6), (4, 0)]],
    'W': [[(0, 0), (1, 6), (2, 2.5), (3, 6), (4, 0)]],
    'Y': [[(0, 0), (2, 3), (4, 0)], [(2, 3), (2, 6)]],
    '.': [[(2, 5.8), (2, 6)]],
    '!': [[(2, 0), (2, 4.2)], [(2, 5.8), (2, 6)]],
    "'": [[(2, 0), (1.6, 1.4)]],
    '-': [[(0.5, 3), (3.5, 3)]],
}


def text(s, cx, y, size, c, weight=4.5, tracking=0.32):
    """Draw centred uppercase stroke text; size = cap height in px."""
    unit = size / 6.0
    adv = (4 + tracking * 4) * unit
    total = adv * len(s) - tracking * 4 * unit
    x = cx - total / 2
    for ch in s:
        if ch != ' ' and ch in FONT:
            for stroke in FONT[ch]:
                pts = [(x + px * unit, y + py * unit) for px, py in stroke]
                polyline(pts, weight, c)
        x += adv
    return total


def pawprint(cx, cy, scale, rot, c, a=0.85):
    ca, sa = math.cos(rot), math.sin(rot)

    def tr(dx, dy):
        return (cx + (dx * ca - dy * sa) * scale,
                cy + (dx * sa + dy * ca) * scale)
    x, y = tr(0, 6)
    ellipse(x, y, 11 * scale, 9 * scale, c, a, rot)
    for dx, dy in ((-13, -4), (-4.5, -9), (4.5, -9), (13, -4)):
        x, y = tr(dx, dy)
        ellipse(x, y, 4.6 * scale, 6 * scale, c, a, rot)


def sweat(cx, cy, s, rot=0.0):
    pts = []
    for i in range(25):
        t = i / 24 * 2 * math.pi
        # teardrop: narrow at top
        r = s * (0.55 + 0.45 * math.sin(t / 2) ** 2)
        pts.append((cx + r * math.sin(t) * 0.8, cy - s + (1 - math.cos(t)) * s * 0.75))
    polygon(pts, BLUE)
    ellipse(cx - s * 0.25, cy + s * 0.25, s * 0.18, s * 0.3, WHITE, 0.8, rot)


def draw():
    # ---------- room ----------
    for yy in range(CH):
        t = yy / CH
        c = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                  for i in range(3))
        span(yy, 0, CW - 1, c)
    # faint wall tiles
    for gx in range(0, 1025, 128):
        rect(gx, 0, 3, 735, (232, 190, 140), 0.55)
    for gy in range(0, 736, 128):
        rect(0, gy, 1024, 3, (232, 190, 140), 0.55)
    # crooked picture of a fish, knocked askew
    cx, cy, ang = 128, 128, -0.16
    ca, sa = math.cos(ang), math.sin(ang)

    def rot_pt(x, y):
        dx, dy = x - cx, y - cy
        return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)
    frame = [rot_pt(48, 58), rot_pt(208, 58), rot_pt(208, 198), rot_pt(48, 198)]
    opolygon(frame, (255, 248, 230), 8)
    inner = [rot_pt(66, 76), rot_pt(190, 76), rot_pt(190, 180), rot_pt(66, 180)]
    polygon(inner, (190, 224, 238))
    fx, fy = rot_pt(118, 128)
    ellipse(fx, fy, 42, 20, (240, 130, 70), 1, ang)
    polygon([rot_pt(152, 128), rot_pt(182, 106), rot_pt(182, 150)], (240, 130, 70))
    ex, ey = rot_pt(96, 122)
    ellipse(ex, ey, 5, 5, INK)
    # clock, hands at coffee o'clock
    oellipse(915, 300, 52, 52, WHITE, 7)
    for k in range(12):
        a = k * math.pi / 6
        capsule(915 + 40 * math.cos(a), 300 + 40 * math.sin(a),
                915 + 47 * math.cos(a), 300 + 47 * math.sin(a), 2.5, INK)
    capsule(915, 300, 915, 262, 4, INK)
    capsule(915, 300, 945, 312, 4, INK)
    ellipse(915, 300, 6, 6, RED)

    # ---------- table ----------
    rect(0, 735, 1024, 289, TABLE)
    rect(0, 735, 1024, 14, (196, 138, 88))
    capsule(0, 735, 1024, 735, 4, INK)
    for gy in (812, 890, 968):
        rect(0, gy, 1024, 4, TABLE_D, 0.7)
    for gx, gy in ((180, 812), (620, 890), (330, 968), (860, 812)):
        rect(gx, gy - 77, 4, 77, TABLE_D, 0.5)

    # soft shadows
    ellipse(430, 918, 300, 42, (90, 52, 28), 0.35)
    ellipse(825, 858, 185, 34, (90, 52, 28), 0.30)

    # ---------- coffee spill (under mug, reaching for the cat) ----------
    spill = [(612, 838), (700, 806), (830, 800), (940, 822), (978, 856),
             (930, 892), (800, 906), (680, 896), (618, 872)]
    polygon(spill, COFFEE)
    ellipse(795, 850, 150, 34, COFFEE_L, 0.55)
    ellipse(720, 836, 70, 14, (196, 140, 92), 0.7)
    for dx, dy, r in ((600, 862, 13), (575, 830, 8), (965, 800, 10),
                      (990, 848, 7), (660, 912, 9), (905, 918, 8)):
        ellipse(dx, dy, r, r * 0.62, COFFEE)
    # paw-print trail of evidence: spill -> cat
    pawprint(640, 878, 1.15, -0.5, COFFEE_D, 0.9)
    pawprint(575, 905, 1.05, 0.35, COFFEE_D, 0.85)
    pawprint(512, 880, 0.95, -0.4, COFFEE_D, 0.8)

    # ---------- tail, curled round with the tip in the spill ----------
    bezier((610, 860), (760, 930), (905, 905), (895, 800), 34, INK)
    bezier((610, 860), (760, 930), (905, 905), (895, 800), 27, ORANGE)
    for tx, ty, a in ((700, 902, 0.5), (790, 908, 0.1), (862, 872, -0.7)):
        capsule(tx, ty - 24, tx + 14 * math.sin(a), ty + 24, 9, ORANGE_D, 0.85)
    ellipse(895, 798, 30, 30, COFFEE)          # coffee-dipped tail tip
    ellipse(884, 786, 11, 8, COFFEE_L, 0.8)
    # front edge of the puddle, spreading toward the viewer and the cat
    polygon([(618, 884), (730, 858), (880, 862), (968, 892), (930, 928),
             (760, 940), (648, 922)], COFFEE)
    ellipse(800, 900, 130, 20, COFFEE_L, 0.5)
    ellipse(706, 890, 52, 10, (196, 140, 92), 0.65)
    pawprint(672, 912, 1.0, -0.6, COFFEE_D, 0.9)
    pawprint(940, 902, 0.9, 0.5, COFFEE_D, 0.85)

    # ---------- body ----------
    oellipse(425, 712, 228, 218, ORANGE, 8)
    ellipse(425, 762, 128, 142, CREAM)                       # belly
    for sx, sy in ((255, 640), (242, 712), (595, 640), (608, 712)):
        capsule(sx, sy, sx + (26 if sx < 425 else -26), sy + 12, 10,
                ORANGE_D, 0.8)
    # haunches + feet
    oellipse(238, 862, 92, 62, ORANGE, 7)
    oellipse(612, 862, 92, 62, ORANGE, 7)
    oellipse(268, 916, 88, 34, ORANGE_L, 7)
    oellipse(582, 916, 88, 34, ORANGE_L, 7)
    for fx in (268, 582):
        for off in (-34, 0, 34):
            capsule(fx + off, 896, fx + off, 922, 3.5, INK)
    ellipse(610, 914, 26, 13, COFFEE, 0.9)     # stained foot
    # collar + bell
    arc(425, 585, 128, 62, 0.25, math.pi - 0.25, 13, RED)
    oellipse(425, 652, 21, 21, YELLOW, 5)
    capsule(410, 660, 440, 660, 3, INK)
    ellipse(425, 668, 4, 4, INK)

    # ---------- raised surrender arms ----------
    ocapsule(268, 668, 140, 505, 44, ORANGE, 8)      # left arm up
    ocapsule(582, 668, 718, 492, 44, ORANGE, 8)      # right arm up
    for sx, sy in ((205, 585), (652, 578)):
        capsule(sx - 26, sy, sx + 26, sy + 16, 9, ORANGE_D, 0.8)
    # paws: left clean, right caught coffee-handed
    oellipse(130, 462, 58, 66, ORANGE_L, 8, rot=-0.25)
    oellipse(730, 448, 58, 66, ORANGE_L, 8, rot=0.25)
    for px, py, rot in ((130, 462, -0.25), (730, 448, 0.25)):
        ellipse(px, py + 16, 26, 21, PINK, 1, rot)
        for off in (-34, 0, 34):
            ellipse(px + off, py - 30 + abs(off) * 0.35, 12, 16, PINK, 1, rot)
    # coffee all over the right paw, dripping
    ellipse(744, 476, 40, 34, COFFEE, 0.92, 0.4)
    ellipse(718, 430, 26, 20, COFFEE, 0.85, -0.3)
    ellipse(764, 420, 17, 24, COFFEE, 0.9, 0.3)
    capsule(742, 502, 742, 546, 6, COFFEE)
    ellipse(742, 556, 9, 13, COFFEE)
    capsule(780, 482, 780, 514, 5, COFFEE)
    ellipse(780, 522, 7, 10, COFFEE)

    # ---------- ears, flattened flat in guilt ----------
    opolygon([(300, 228), (72, 338), (182, 448), (300, 398)], ORANGE, 8)
    opolygon([(550, 228), (778, 338), (668, 448), (550, 398)], ORANGE, 8)
    polygon([(272, 286), (140, 344), (196, 404), (272, 368)], PINK)
    polygon([(578, 286), (710, 344), (654, 404), (578, 368)], PINK)

    # ---------- head ----------
    oellipse(425, 408, 252, 218, ORANGE, 9)
    # forehead + cheek stripes
    for sx, ln in ((360, 52), (425, 62), (490, 52)):
        capsule(sx, 200, sx, 200 + ln, 11, ORANGE_D, 0.85)
    for sx, sy, d in ((196, 440, 1), (206, 492, 1), (654, 440, -1), (644, 492, -1)):
        capsule(sx, sy, sx + 52 * d, sy + 10, 10, ORANGE_D, 0.8)
    # cream muzzle
    ellipse(425, 528, 138, 84, CREAM)
    # coffee splash on the cheek - the smoking gun
    ellipse(598, 512, 30, 22, COFFEE, 0.9, 0.5)
    ellipse(632, 482, 13, 10, COFFEE, 0.9)
    ellipse(568, 548, 10, 8, COFFEE, 0.85)
    capsule(606, 530, 612, 562, 5, COFFEE, 0.9)

    # huge guilty eyes, pupils slid hard away from the mug
    oellipse(332, 398, 72, 88, WHITE, 7)
    oellipse(518, 398, 72, 88, WHITE, 7)
    for ex in (332, 518):
        ellipse(ex - 40, 372, 27, 36, (52, 84, 52))       # iris, looking left
        ellipse(ex - 44, 372, 15, 24, (24, 20, 18))       # pupil
        ellipse(ex - 52, 356, 8, 10, WHITE)               # glint
        ellipse(ex - 34, 388, 4, 5, WHITE, 0.9)
    # worried raised brows, slanted up in the middle
    capsule(262, 300, 388, 268, 10, INK)
    capsule(588, 300, 462, 268, 10, INK)
    # drooping whiskers
    for sx, sy, exx, eyy in ((300, 516, 150, 548), (302, 544, 162, 596),
                              (550, 516, 700, 548), (548, 544, 688, 596)):
        capsule(sx, sy, exx, eyy, 3.5, (120, 88, 66), 0.85)
    # nose + tiny trembling "o" mouth
    opolygon([(402, 492), (448, 492), (425, 518)], PINK_D, 4)
    capsule(425, 518, 425, 534, 4, INK)
    oellipse(425, 556, 17, 21, (120, 52, 48), 5)
    ellipse(425, 564, 9, 9, PINK)
    # blush
    ellipse(262, 512, 40, 20, PINK, 0.55, -0.2)
    ellipse(588, 512, 40, 20, PINK, 0.35, 0.2)
    # sweat drops flying
    sweat(168, 268, 30)
    sweat(688, 252, 34)
    sweat(742, 350, 24)
    sweat(112, 392, 22)

    # ---------- the knocked-over mug ----------
    # handle peeking up behind
    arc(905, 726, 52, 58, -1.9, 1.2, 15, INK)
    arc(905, 726, 52, 58, -1.9, 1.2, 8, RED)
    # body on its side, mouth facing the cat / spill
    opolygon([(742, 700), (898, 676), (916, 800), (756, 826)], RED, 8)
    polygon([(742, 700), (898, 676), (904, 716), (748, 740)], RED_D)
    polygon([(756, 786), (910, 762), (916, 800), (756, 826)], RED_D)
    # open mouth ellipse with coffee inside
    oellipse(748, 763, 34, 64, (255, 244, 226), 7, rot=0.06)
    ellipse(748, 763, 24, 52, COFFEE_D, 1, 0.06)
    ellipse(740, 736, 10, 20, COFFEE_L, 0.8, 0.06)
    # coffee still pouring out
    polygon([(730, 800), (762, 812), (742, 852), (706, 848)], COFFEE)
    # label: BOSS, sideways like the mug
    for i, ch in enumerate("BOSS"):
        text(ch, 836, 700 + i * 30, 24, WHITE, weight=3.2)
    ellipse(836, 686, 7, 7, WHITE, 0.9)
    # splash droplets + impact stars
    for dx, dy, r in ((706, 700, 9), (678, 742, 7), (700, 790, 6),
                      (940, 660, 8), (968, 716, 6)):
        ellipse(dx, dy, r, r * 1.25, COFFEE)
    for sx, sy in ((668, 668), (962, 632)):
        for a in (0.4, 1.2, 2.0, 2.8, 3.6, 4.4, 5.2, 6.0):
            capsule(sx + 12 * math.cos(a), sy + 12 * math.sin(a),
                    sx + 26 * math.cos(a), sy + 26 * math.sin(a), 4, YELLOW)
    # steam curls off the fresh spill
    for sx, sy in ((752, 742), (688, 760)):
        bezier((sx, sy), (sx - 26, sy - 34), (sx + 26, sy - 58),
               (sx, sy - 92), 6, WHITE, 0.75)

    # ---------- speech bubble: the defence ----------
    opolygon([(598, 168), (560, 238), (664, 182)], WHITE, 6)
    orrect(528, 36, 452, 148, 44, WHITE, 7)
    text("IT FELL BY ITSELF.", 742, 56, 30, INK, weight=5)
    text("TWICE.", 742, 102, 44, RED_D, weight=6)

    # ---------- caption plate ----------
    orrect(262, 946, 500, 58, 28, INK, 5)
    text("CAUGHT RED-HANDED", 512, 960, 33, YELLOW, weight=5)


def write_png(path):
    # box downsample 2x -> 1024
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            for k in range(3):
                raw.append((buf[i0 + k] + buf[i0 + 3 + k] +
                            buf[i1 + k] + buf[i1 + 3 + k] + 2) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"
    if not os.access(os.path.dirname(out) or ".", os.W_OK):
        out = "entry.png"
    n = write_png(out)
    print(f"wrote {out} ({n} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
