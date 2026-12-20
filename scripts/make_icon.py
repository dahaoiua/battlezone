# -*- coding: utf-8 -*-
"""
Procedural app icon generator for the BlueOS Battlezone remake.

114x114 (4x supersampled) phosphor-green wireframe icon on black:
  - horizon + mountain silhouette (deltas from BZMTNS.MAC MTN0 / MTN1)
  - hand-drawn 3/4 side-view wireframe battle tank (treads, road wheels,
    hull, top faces, turret, cannon, radar dish) -- bold enough to read at 114px
  - targeting corner brackets + radar wedge / sweep / blip (HUD motifs)
Lines are rasterised through a distance field (crisp core + gaussian glow)
for the vector-CRT look.  Output: src/assets/images/logo.png
"""
import math
import struct
import sys
import zlib
from pathlib import Path

OUT = 114
SS = 4
N = OUT * SS

ROOT = Path(__file__).resolve().parent.parent
DST = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "src" / "assets" / "images" / "logo.png"

COL = (99.0, 255.0, 158.0)
COL_DIM = (44.0, 150.0, 96.0)

# ------------------------------------------------------------------ buffers
R = [0.0] * (N * N)
G = [0.0] * (N * N)
B = [0.0] * (N * N)

for y in range(N):
    yy = (y + 0.5) / SS
    for x in range(N):
        xx = (x + 0.5) / SS
        d = math.hypot(xx - 57.0, yy - 58.0)
        t = 1.0 - d / 82.0
        if t < 0:
            t = 0.0
        t2 = t * t
        i = y * N + x
        R[i] = 1.0 + 7.0 * t2
        G[i] = 4.0 + 32.0 * t2
        B[i] = 2.0 + 17.0 * t2


XF = None  # optional (ox, oy, k) scale-about-point transform for a drawing block


def seg(x1, y1, x2, y2, core_w=1.5, core_i=0.9, glow_w=3.2, glow_i=0.24, col=COL):
    """Additive glowing line segment, coordinates in 114-space."""
    if XF is not None:
        ox, oy, k = XF
        x1 = ox + (x1 - ox) * k
        y1 = oy + (y1 - oy) * k
        x2 = ox + (x2 - ox) * k
        y2 = oy + (y2 - oy) * k
    X1 = x1 * SS
    Y1 = y1 * SS
    X2 = x2 * SS
    Y2 = y2 * SS
    cw = core_w * SS * 0.5
    gw = glow_w * SS
    pad = gw * 1.9 + 1.5
    minx = int(max(0, math.floor(min(X1, X2) - pad)))
    maxx = int(min(N - 1, math.ceil(max(X1, X2) + pad)))
    miny = int(max(0, math.floor(min(Y1, Y2) - pad)))
    maxy = int(min(N - 1, math.ceil(max(Y1, Y2) + pad)))
    if minx > maxx or miny > maxy:
        return
    dx = X2 - X1
    dy = Y2 - Y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-9:
        l2 = 1e-9
    inv = 1.0 / (gw * gw)
    cr, cg, cb = col
    for y in range(miny, maxy + 1):
        py = y + 0.5
        base = y * N
        ry = py - Y1
        for x in range(minx, maxx + 1):
            px = x + 0.5
            t = ((px - X1) * dx + ry * dy) / l2
            if t < 0.0:
                t = 0.0
            elif t > 1.0:
                t = 1.0
            ex = px - (X1 + t * dx)
            ey = ry - t * dy
            d2 = ex * ex + ey * ey
            a = 0.0
            if d2 < (cw + 0.5) * (cw + 0.5):
                d = math.sqrt(d2)
                if d <= cw - 0.5:
                    a = core_i
                else:
                    a = core_i * (cw + 0.5 - d)
            gl = math.exp(-d2 * inv) * glow_i
            tot = a + gl
            if tot > 0.003:
                i = base + x
                R[i] += cr * tot
                G[i] += cg * tot
                B[i] += cb * tot


def poly(pts, closed=True, **kw):
    n = len(pts)
    for i in range(n - 1):
        seg(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], **kw)
    if closed and n > 2:
        seg(pts[-1][0], pts[-1][1], pts[0][0], pts[0][1], **kw)


def circle(cx, cy, r, n=10, **kw):
    pts = []
    for k in range(n + 1):
        a = k * 2.0 * math.pi / n
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    poly(pts, closed=False, **kw)


# ------------------------------------------------------------------ background: horizon + mountains
HZ = 74.0
seg(12, HZ, 102, HZ, core_w=1.0, core_i=0.26, glow_w=2.2, glow_i=0.05, col=COL_DIM)

MTN1 = [(64, 48, 1), (32, -48, 1), (-32, 48, 0), (32, -16, 1), (64, 32, 1), (160, -64, 1),
        (-128, 32, 1), (-32, 32, 1), (-64, -32, 0), (96, -32, 1), (128, 0, 0), (160, 32, 1), (0, -32, 0)]
MTN0 = [(32, -32, 1), (-16, -8, 0), (80, 40, 1), (32, 0, 1), (32, -32, 1), (-64, 32, 1),
        (0, -64, 0), (128, 64, 1), (64, -64, 1), (32, 0, 0), (-64, 32, 1), (-32, 32, 0),
        (64, -32, 1), (64, -16, 1), (96, -16, 1)]


def draw_mtn(deltas, x0, xscale, yscale, base_y):
    x = 0.0
    y = 0.0
    for dx, dy, dr in deltas:
        nx = x + dx
        ny = y + dy
        if dr:
            seg(x0 + x * xscale, base_y - y * yscale, x0 + nx * xscale, base_y - ny * yscale,
                core_w=0.9, core_i=0.24, glow_w=2.0, glow_i=0.04, col=COL_DIM)
        x, y = nx, ny


draw_mtn(MTN1, 3.0, 0.205, 0.20, HZ)
draw_mtn(MTN0, 46.0, 0.205, 0.20, HZ)

# ------------------------------------------------------------------ hero tank (hand-drawn 3/4 side view)
XF = (57.0, 68.0, 0.90)   # shrink a touch so the hull stays inside the corner brackets
TK = dict(core_w=1.55, core_i=0.62, glow_w=3.0, glow_i=0.11, col=COL)

# tread loop (near side) + road wheels
poly([(20, 83), (82, 83), (89, 87), (87, 92), (81, 95), (22, 95), (15, 91), (15, 86)], closed=True, **TK)
circle(27, 89.4, 3.5, n=10, **TK)
circle(48.5, 89.4, 3.5, n=10, **TK)
circle(70, 89.4, 3.5, n=10, **TK)

# hull side: rear block + sloped glacis
poly([(17, 71), (70, 71), (90, 79), (88, 83), (17, 83)], closed=True, **TK)
# hull top face (far edge offset up-right => 3D wireframe hint)
seg(17, 71, 24, 65.5, **TK)
seg(24, 65.5, 77, 65.5, **TK)
seg(77, 65.5, 70, 71, **TK)
seg(77, 65.5, 97, 73.5, **TK)
seg(97, 73.5, 90, 79, **TK)

# turret: side face + top face
poly([(38, 71), (42, 58.5), (62, 58.5), (68, 71)], closed=True, **TK)
seg(42, 58.5, 47.5, 54.5, **TK)
seg(47.5, 54.5, 67.5, 54.5, **TK)
seg(67.5, 54.5, 62, 58.5, **TK)

# cannon barrel (bold) + muzzle
seg(65, 60.8, 100, 56.8, core_w=1.9, core_i=0.72, glow_w=3.4, glow_i=0.12, col=COL)
seg(67, 65.6, 101, 61.0, core_w=1.9, core_i=0.72, glow_w=3.4, glow_i=0.12, col=COL)
seg(100, 56.8, 101, 61.0, core_w=1.7, core_i=0.7, glow_w=3.0, glow_i=0.11, col=COL)
seg(95.6, 57.3, 96.6, 61.6, core_w=1.3, core_i=0.62, glow_w=2.6, glow_i=0.10, col=COL)

# radar dish on a short mast
seg(50, 54.5, 50, 47.0, **TK)
poly([(46.5, 48.0), (53.5, 41.0), (62.5, 42.0), (56.0, 49.5)], closed=True, **TK)
seg(56.0, 49.5, 59.5, 46.0, **TK)

# ------------------------------------------------------------------ HUD: corner brackets + radar
XF = None
BK = (17.0, 33.0, 97.0, 95.0)
ARM = 11.0
BR_KW = dict(core_w=2.2, core_i=0.95, glow_w=4.0, glow_i=0.28, col=COL)
x0, y0, x1, y1 = BK
seg(x0, y0 + ARM, x0, y0, **BR_KW)
seg(x0, y0, x0 + ARM, y0, **BR_KW)
seg(x1 - ARM, y0, x1, y0, **BR_KW)
seg(x1, y0, x1, y0 + ARM, **BR_KW)
seg(x0, y1 - ARM, x0, y1, **BR_KW)
seg(x0, y1, x0 + ARM, y1, **BR_KW)
seg(x1 - ARM, y1, x1, y1, **BR_KW)
seg(x1, y1, x1, y1 - ARM, **BR_KW)

RX, RY = 57.0, 27.0
RK = dict(core_w=1.6, core_i=0.95, glow_w=3.4, glow_i=0.26, col=COL)
seg(RX - 17, RY, RX + 17, RY, **RK)
seg(RX - 17, RY, RX - 17, RY - 3.2, **RK)
seg(RX + 17, RY, RX + 17, RY - 3.2, **RK)
seg(RX, RY, RX, RY - 2.6, **RK)
seg(RX - 9, RY - 9.5, RX, RY - 12.2, **RK)
seg(RX + 9, RY - 9.5, RX, RY - 12.2, **RK)
seg(RX, RY - 12.2, RX, RY - 15.5, **RK)
seg(RX, RY, RX + 9.2, RY - 12.2, **RK)
BX, BY = RX + 9.6, RY - 6.6
seg(BX - 2.0, BY, BX + 2.0, BY, **RK)
seg(BX, BY - 2.0, BX, BY + 2.0, **RK)

# ------------------------------------------------------------------ downsample + write PNG
# tile geometry matches the template icon: rounded square (11,11)-(103,103), radius 18.5,
# transparent margin around it.  Saved as RGBA (colour type 6).
TL, TT, TR, TB, TRAD = 11.0, 11.0, 103.0, 103.0, 18.5


def tile_cov(px, py):
    """1 inside the rounded-square tile, 0 outside (sub-pixel coordinates)."""
    if px < TL or px > TR or py < TT or py > TB:
        return 0.0
    cx = px
    cy = py
    if cx < TL + TRAD:
        cx = TL + TRAD
    elif cx > TR - TRAD:
        cx = TR - TRAD
    if cy < TT + TRAD:
        cy = TT + TRAD
    elif cy > TB - TRAD:
        cy = TB - TRAD
    dx = px - cx
    dy = py - cy
    return 1.0 if dx * dx + dy * dy <= TRAD * TRAD else 0.0


out = bytearray(OUT * OUT * 4)
inv = 1.0 / (SS * SS)
invS = 1.0 / SS
for oy in range(OUT):
    for ox in range(OUT):
        sr = sg = sb = sa = 0.0
        for sy in range(SS):
            base = (oy * SS + sy) * N + ox * SS
            py = (oy * SS + sy + 0.5) * invS
            for sx in range(SS):
                i = base + sx
                px = (ox * SS + sx + 0.5) * invS
                cov = tile_cov(px, py)
                if cov > 0.0:
                    sa += cov
                    sr += R[i] * cov
                    sg += G[i] * cov
                    sb += B[i] * cov
        o = (oy * OUT + ox) * 4
        if sa > 0.0:
            k = 1.0 / sa
            out[o] = int(min(255.0, sr * k))
            out[o + 1] = int(min(255.0, sg * k))
            out[o + 2] = int(min(255.0, sb * k))
            out[o + 3] = int(min(255.0, sa * inv * 255.0))
        else:
            out[o] = out[o + 1] = out[o + 2] = out[o + 3] = 0

raw = bytearray()
for y in range(OUT):
    raw.append(0)
    raw.extend(out[y * OUT * 4:(y + 1) * OUT * 4])


def chunk(tag, data):
    c = struct.pack(">I", len(data)) + tag + data
    return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


png = b"\x89PNG\r\n\x1a\n"
png += chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 6, 0, 0, 0))
png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
png += chunk(b"IEND", b"")
DST.write_bytes(png)
print("wrote", DST, len(png), "bytes")
