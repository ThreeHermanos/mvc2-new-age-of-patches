"""The arcade's character select, for Mod Builder's character picker, from your own disc.

    python tools/select_screen.py [--layout]

Reads 1ST_READ.BIN and DM01POL.BIN / DM01TEX.BIN (game/ or the disc in rom/) and writes

  web/src/data/select.json     the board: which character stands at each cell, the four corners
                               of its portrait on the screen, and its picture's place in the
                               art. Numbers only
  docs/sprites/select.js       the art: window.MVC2_SELECT = {faces, stage, back} (data URLs).
                               The game's own pictures: git ignores docs/sprites/. Without it
                               the picker shows names in place of the portraits

--layout writes only the first.

The board is the arcade's. The disc has both: the arcade's grid (ef05_grid_tbl, 0x8C161FAC, rows
from the top) and, right after it, the home version's, where some characters stand in other
cells. The places (ef05_board_pos_tbl, 0x8C1617B8) are the arcade's too: the home version moves
each character to the place of the arcade character whose cell it has.

The scene, by the names of the NAOMI decompilation (ef05.c, sel_back.c, sel_globe.c):
the portraits stand on a globe of radius 200 centered at y 190, a character's model being
object number + 10 (the numbers after 26 less 3), turned by its column. The globe is 32 copies
of object 0, and SELECT YOUR HEROES! a band around it (object 1), which turns in the game and
here stays with YOUR in front. The camera stands at (0, 190, 812.36),
its field of view 0x1d28 of a 0x10000 turn, top to bottom.
"""
import argparse
import base64
import io
import json
import math
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_files                                    # noqa: E402
from hit_marks import _spread, _texel                # noqa: E402
from sprite_dump import slug                         # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LAYOUT, ART = ROOT / 'web' / 'src' / 'data' / 'select.json', ROOT / 'docs' / 'sprites' / 'select.js'
LOAD = 0x8C010000
GRID, PLACES = 0x8C161FAC, 0x8C1617B8
TURN = [0xE402, 0xEC02, 0xF402, 0xFC02, 0x03FF, 0x0BFF, 0x13FF, 0x1BFF]    # by column (ef05_rot_set)
EYE_Y, EYE_Z = 190.0, 812.3573
FOCAL = 240.0 / math.tan(math.radians(0x1D28 * 360 / 65536) / 2)           # dots of a 640 x 480 screen
FACES, BACK = 11, 9                                   # textures
GLOBE, BAND = 0, 1                                    # objects
BOX = (-168, -168, 168, 168)                          # what the picker shows, dots from the globe's middle, y down


class Scene:
    """DM01POL.BIN and DM01TEX.BIN: the select scene's models and textures."""

    def __init__(self):
        pol, self.tex = game_files.read('DM01POL.BIN'), game_files.read('DM01TEX.BIN')
        self.pol, self.base = pol, self.w(pol, 0) - 16
        self.objs = [self.w(pol, self.w(pol, 0) - self.base + 4 * i) - self.base for i in range(self.w(pol, 4))]
        self.thd, o = [], self.w(pol, 8) - self.base
        while struct.unpack_from('<h', pol, o)[0]:
            self.thd.append(struct.unpack_from('<hhII', pol, o))
            o += 16
        self.pics = {}

    @staticmethod
    def w(b, o):
        return struct.unpack_from('<I', b, o)[0]

    def texture(self, n):
        """Texture n as stored: its first row is the picture's bottom (v 0)."""
        if n not in self.pics:
            w, h, typ, at = self.thd[n]
            if typ >> 8 & 255 != 1:
                raise ValueError(f'select texture {n}: only twiddled textures are read here')
            c = struct.unpack_from(f'<{w * h}H', self.tex, at - self.thd[0][3])
            im = Image.new('RGBA', (w, h))
            im.putdata([_texel(typ & 255, c[(_spread(x) << 1) + _spread(y)]) for y in range(h) for x in range(w)])
            self.pics[n] = im
        return self.pics[n]

    def model(self, n):
        """Object n: [(texture, triangles)], a triangle three (x, y, z, u, v). The layout is
        the effect file's (hit_marks.py model)."""
        w, pol, q, groups = self.w, self.pol, self.objs[n] + 24, []
        while w(pol, q):
            texno, tris = struct.unpack_from('<i', pol, q + 32)[0], []
            prim, end = q + 80, q + 80 + w(pol, q + 76)
            while prim < end:
                head = w(pol, prim)
                if head == 0 or head >= 0x80000000:
                    break
                count, prim, recs = w(pol, prim + 4), prim + 8, []
                for _ in range(count * 3 if head & 8 else count):
                    if w(pol, prim) & 1:
                        r, prim = prim, prim + 32
                    else:
                        r, prim = prim + 8 + struct.unpack_from('<i', pol, prim + 4)[0], prim + 8
                    recs.append(struct.unpack_from('<3f', pol, r) + struct.unpack_from('<2f', pol, r + 24))
                tris += [recs[k:k + 3] for k in (range(0, len(recs), 3) if head & 8 else range(len(recs) - 2))]
            groups.append((texno, tris))
            q = end
        return groups


def place(v, pos, ang):
    """A model's point turned about the upright axis (0x10000 a turn) and put at pos, then on the
    screen: (x, y, 1/depth), dots from the globe's middle, y down."""
    a = ang * math.tau / 65536
    x, y, z = v[0] * math.cos(a) + v[2] * math.sin(a), v[1], v[2] * math.cos(a) - v[0] * math.sin(a)
    x, y, z = x + pos[0], y + pos[1], z + pos[2]
    k = 1 / (EYE_Z - z)
    return x * FOCAL * k, -y * FOCAL * k, k


def board():
    exe = game_files.read('1ST_READ.BIN')
    grid = [struct.unpack_from('<8b', exe, GRID - LOAD + 8 * r) for r in range(8)]
    names = [n for row in grid for n in row if n >= 0]
    if len(names) != 56 or len(set(names)) != 56:
        raise SystemExit('the board is not where it is expected: is this the US disc?')
    return exe, grid


def layout(sc):
    """Each cell's character and its portrait's corners: top left, top right, bottom right, bottom left."""
    exe, grid = board()
    cells = []
    for r, row in enumerate(grid):
        for c, no in enumerate(row):
            if no < 0:
                continue
            pos = struct.unpack_from('<3f', exe, PLACES - LOAD + 12 * no)
            pts = {p[:3]: p for tri in sc.model((no if no < 27 else no - 3) + 10)[0][1] for p in tri}
            mid_x, mid_y = (sum(p[k] for p in pts) / len(pts) for k in (0, 1))
            corner = {(p[1] < mid_y, p[0] > mid_x): place(p, pos, TURN[c]) for p in pts}
            quad = [corner[k] for k in ((False, False), (False, True), (True, True), (True, False))]
            u, v = min(p[3] for p in pts.values()), min(p[4] for p in pts.values())
            cells.append({'id': slug(no), 'row': r, 'col': c, 'face': [int(u * 8), 7 - int(v * 8)],
                          'quad': [round(v, 2) for x, y, _ in quad for v in (x, y)]})
    return {'box': BOX, 'cells': cells}


def paint(im, texture, tris, scale, add):
    """Textured triangles, the texture followed by depth, each pixel once."""
    w, h, px, (tw, th), src = im.width, im.height, im.load(), texture.size, texture.load()
    for tri in tris:
        (ax, ay, ak), (bx, by, bk), (cx, cy, ck) = p = [((x - BOX[0]) * scale, (y - BOX[1]) * scale, k) for x, y, k, _, _ in tri]
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(area) < 1e-6:
            continue
        uv = [(t[3] * t[2], t[4] * t[2]) for t in tri]
        for y in range(max(0, math.floor(min(q[1] for q in p))), min(h, math.ceil(max(q[1] for q in p)) + 1)):
            for x in range(max(0, math.floor(min(q[0] for q in p))), min(w, math.ceil(max(q[0] for q in p)) + 1)):
                sx, sy = x + .5, y + .5
                b = ((sx - ax) * (cy - ay) - (cx - ax) * (sy - ay)) / area
                c = ((bx - ax) * (sy - ay) - (sx - ax) * (by - ay)) / area
                a = 1 - b - c
                if a < 0 or b < 0 or c < 0:
                    continue
                k = a * ak + b * bk + c * ck
                u, v = ((a * uv[0][i] + b * uv[1][i] + c * uv[2][i]) / k for i in (0, 1))
                t = src[int(u * tw) % tw, int(v * th) % th]
                if add:
                    o = px[x, y]
                    px[x, y] = tuple(min(255, o[i] + t[i] * t[3] // 255) for i in range(3)) + (255,)
                elif t[3]:
                    px[x, y] = t


def stage(sc, scale=3):
    """The globe's wires and the lettering, see-through where there is no light."""
    size = tuple(round((BOX[k + 2] - BOX[k]) * scale) for k in (0, 1))
    im = Image.new('RGBA', size, (0, 0, 0, 255))

    def put(obj, pos, ang, add):
        for texno, tris in sc.model(obj):
            tris = [[place(p, pos, ang) + p[3:] for p in t] for t in tris]
            # the band's far half is behind the portraits
            paint(im, sc.texture(texno), tris if add else [t for t in tris if sum(p[2] for p in t) / 3 > 1 / EYE_Z], scale, add)
    for i in range(32):
        put(GLOBE, (0, 0, 0), i * 0x800, True)
    # light on black becomes the same light, see-through
    im.putdata([(*(c * 255 // a for c in p[:3]), a) if (a := max(p[:3])) else (0, 0, 0, 0) for p in im.getdata()])
    put(BAND, (0, -1, 0), 0, False)
    return im


def url(im, **kw):
    b = io.BytesIO()
    im.save(b, 'WEBP', **kw)
    return 'data:image/webp;base64,' + base64.b64encode(b.getvalue()).decode()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--layout', action='store_true', help='only web/src/data/select.json')
    args = ap.parse_args()
    sc = Scene()
    LAYOUT.write_text(json.dumps(layout(sc), separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'wrote {LAYOUT.relative_to(ROOT).as_posix()}')
    if args.layout:
        return
    up = Image.Transpose.FLIP_TOP_BOTTOM
    back = sc.texture(BACK)
    art = {'faces': url(sc.texture(FACES).transpose(up).convert('RGB'), quality=92),
           'stage': url(stage(sc), quality=88),
           'back': url(back.crop((0, 0, back.width // 2, back.height)).transpose(up).convert('RGB'), quality=85)}
    ART.parent.mkdir(parents=True, exist_ok=True)
    ART.write_text('window.MVC2_SELECT=' + json.dumps(art, separators=(',', ':')) + ';\n', encoding='utf-8')
    print(f'wrote {ART.relative_to(ROOT).as_posix()}: {ART.stat().st_size // 1024} KB')


if __name__ == '__main__':
    main()
