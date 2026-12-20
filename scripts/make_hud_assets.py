# -*- coding: utf-8 -*-
"""Generate DOM HUD sprites (crosshair / lives tank icon) for Battlezone BlueOS.

These replace per-frame canvas vector drawing of the crosshair and life icons so
that the canvas only draws the 3D scene + radar + score.  Geometry is identical
to the canvas polylines in src/pages/Game/index.ux (v1.1.0).

Run:  python scripts/make_hud_assets.py
"""
import os
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'src', 'assets', 'images')
COL = (0x63, 0xff, 0x9e, 255)
SS = 6              # supersampling factor (draw large, downscale with LANCZOS)

V_CROSS = [
    [0, -175, 0, -75],
    [-75, -50, -75, -75, 75, -75, 75, -50],
    [75, 50, 75, 75, -75, 75, -75, 50],
    [0, 75, 0, 175],
]
V_CROSS1 = [
    [0, -175, 0, -75, 0, -35],
    [-35, -35, -75, -75, 75, -75, 35, -35],
    [35, 35, 75, 75, -75, 75, -35, 35],
    [0, 35, 0, 75, 0, 175],
]
V_TANK = [
    [0, 0, -6, 6, 3, 9, 6, 15, 42, 6, 36, 0, 0, 0],
    [18, 12, 39, 12, 39, 9, 30, 9],
]


def save_cross(polys, name):
    # logical box: x 70..90, y 56..102  (maps to page CSS box left 204 top 163 w 58 h 134)
    out_w, out_h = 58, 134
    logical_x0, logical_y0, logical_w, logical_h = 70.0, 56.0, 20.0, 46.0
    W, H = out_w * SS, out_h * SS
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    # canvas logical line width is 1 logical px (lineWidth=GAME_SCALE=2 on the 320 buffer)
    lw = max(1, int(round(logical_w and (W / logical_w) * 1.0)))
    for pl in polys:
        pts = []
        for k in range(0, len(pl), 2):
            lx = 80.0 + pl[k] * 0.115
            ly = 79.0 - pl[k + 1] * 0.115
            px = (lx - logical_x0) / logical_w * W
            py = (ly - logical_y0) / logical_h * H
            pts.append((px, py))
        dr.line(pts, fill=COL, width=lw, joint='curve')
        # round the two endpoints a bit (canvas butt caps, this is a tiny cosmetic AA)
    im = im.resize((out_w, out_h), Image.LANCZOS)
    im.save(os.path.join(OUT, name))
    print('wrote', name, im.size)


def save_tank(name):
    # page box 24 x 10 ; inner vehicle spans 21 x 6.56 page px, unchanged from the
    # canvas version (0.15 logical px per source unit * 2.9125 page px / logical).
    out_w, out_h = 24, 10
    W, H = out_w * SS, out_h * SS
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    sx = (out_w - 3.0) / 48.0   # 1.5 page px padding each side for the stroke
    lw = max(1, int(round(2.9125 * SS)))   # canvas stroke is 1 logical px = 2.9125 page px
    for pl in V_TANK:
        pts = []
        for k in range(0, len(pl), 2):
            px = (1.5 + (pl[k] + 6.0) * sx) * SS
            py = (1.5 + (15.0 - pl[k + 1]) * sx) * SS
            pts.append((px, py))
        dr.line(pts, fill=COL, width=lw, joint='curve')
    im = im.resize((out_w, out_h), Image.LANCZOS)
    im.save(os.path.join(OUT, name))
    print('wrote', name, im.size)


if __name__ == '__main__':
    save_cross(V_CROSS, 'hud_cross.png')
    save_cross(V_CROSS1, 'hud_cross1.png')
    save_tank('hud_life.png')
