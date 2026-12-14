"""The game's hit and guard marks (the sparks where a blow lands or is blocked), drawn from its own
models, for tools/sprites.py and the pictures made with it.

  python tools/hit_marks.py --sheet marks.png          every frame of each mark, side by side
  python tools/hit_marks.py hit 2 --frame 3 -o h.png    one frame of hit mark 2
  python tools/hit_marks.py --web                       every frame, for the site (docs/sprites/marks.js)

The marks aren't sprites. They are small textured 3D models in the effect model file EFKYPOL.BIN,
with their textures in EFKYTEX.BIN (python tools/mvc2.py extract puts both in game/), drawn over the
fight by the code in the NAOMI decompilation (github.com/gibletto/mvc2-naomi-dc):

  hit mark 0 (MARK_N1, a light normal's)   hit_mark.c hit_mark_make: flash model 0x52 (4 frames),
      a second flash 0x53 (9), a ring 0x54 that turns and flattens (11), a star that steps through
      0x58-0x5D from frame 3, and 10 chips (models 96-98) thrown out of the hit
  hit marks 1 and 2 (MARK_N2, MARK_N3)     hit_mark_1.c hit_mark_1_set: flash 82 (4 frames), a
      flash 83 that grows (5), a star stepping through 108-113 and another through 114-120;
      mark 1 at 0.8 of the size; the same 10 chips, faster for a stronger mark
  hit marks 3 and 8                        hit_mark_1_plain_set: marks 1 and 2's pieces, no chips
  the guard mark                           guard_ef.c guard_mark_ef_set: flash 32 (6 frames), a
      ring 33 that swells (12) and chips 40 (12), turned 225 or 315 degrees about the upright
      axis by the side the guard faces

Each piece's fade (its colour, multiplied in) and size follow the code's MOTION curves frame by
frame (get_motion: straight from point to point). The textured pieces are drawn as the game sets
their polygons: the texture's colour times the piece's, added to what is under it by the texture's
alpha (PVR blend SRC_ALPHA, ONE). The chips are lit by the fight's light (light.c light_init:
direction (0, 1, 1), ambience 1) and drawn over it, fading out.

The model file (as the game reads it, tex_load.c obj_file_reloc and the port's ports/port/nl/
nl_obj.c and nl_tex.c): a header of u32 the object table's address, the object count and the
texture table's address, the file built to sit at the first word less 16. A texture (NLthd, 16
bytes): s16 width, s16 height, u32 type (the kind in bits 8-15, 3 = VQ; the texel format in 0-7:
0 ARGB1555, 1 RGB565, 2 ARGB4444), u32 address (in EFKYTEX.BIN, from the first texture's),
u32 its global index; ended by one of width 0. A VQ texture is a codebook of 256 2x2 blocks of
u16 texels (2048 bytes), then a byte a block, twiddled (Morton order).
An object: 6 words (word 1 bit 1: unlit), then groups, a zero word last. A group: PVR words pcw,
isp, tsp, tcw (0-15), a bounding sphere (16-31), the texture number (32, -1 none), lighting
(36, s8: -1 flat, -3 vertex colours, 0 and up lit), ambient (40), face ARGB floats (44), the
primitives' length (76), the primitives (80). A primitive: a header word (bit 3 triangles, else
a strip), a count, then 32-byte vertices (x y z, normal or ARGB at 16, u v at 24) when bit 0 of
x is set, else 8 bytes whose second word points back (from the record's end) to a vertex.

Where the marks sit: the effect lists (7-9) place a model at a tenth of its position, so a model
unit is 10 game units. The pictures are in the sprites' dots (scale: picture pixels a dot), and a
dot is 5/3 of a unit across and 15/7 down (docs/sprite-rendering.md), so a model unit is 6 dots
across and 4.67 down. The fight camera looks from 320 / tan(21.5 degrees) game units in front
(scr.c), 81.24 model units: a model's depth enlarges what comes towards it by that perspective.
The marks face the camera (OBJ_FACE_X, OBJ_FACE_Y), taken here as straight ahead.

Standard library and Pillow only. The pictures are the game's art: keep them out of the repo.
"""
import argparse
import math
import random
import struct
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_files                                    # noqa: E402

UNIT = 10.0                                          # game units a model unit, at the hit's depth
DOT_X, DOT_Y = UNIT * 3 / 5, UNIT * 7 / 15            # and dots: a dot is 5/3 of a unit across, 15/7 down
LIGHT, AMBIENCE = (0.0, 1.0, 1.0), 1.0               # light.c light_init: the fight's light
EYE = 320.0 / math.tan(math.radians(0xf4a * 360 / 65536)) / UNIT   # the camera's distance, model units


# ---- the model file -----------------------------------------------------------------------------

def _w(b, o):
    return struct.unpack_from('<I', b, o)[0]


def _f(b, o):
    return struct.unpack_from('<f', b, o)[0]


@lru_cache(None)
def _files():
    pol, tex = game_files.read('EFKYPOL.BIN'), game_files.read('EFKYTEX.BIN')
    base = _w(pol, 0) - 16
    objs = [_w(pol, _w(pol, 0) - base + 4 * i) - base for i in range(_w(pol, 4))]
    thd, o = [], _w(pol, 8) - base
    while struct.unpack_from('<h', pol, o)[0]:
        w, h, typ, adr = struct.unpack_from('<hhII', pol, o)
        thd.append((w, h, typ, adr))
        o += 16
    thd = [(w, h, typ, adr - thd[0][3]) for w, h, typ, adr in thd]
    return pol, tex, objs, thd


def _spread(v):
    i = k = 0
    while v >> k:
        i |= (v >> k & 1) << (2 * k)
        k += 1
    return i


def _texel(fmt, c):
    if fmt == 0:                                      # ARGB1555
        return ((c >> 10 & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31, (c & 31) * 255 // 31, 255 if c >> 15 else 0)
    if fmt == 1:                                      # RGB565
        return ((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31, 255)
    return ((c >> 8 & 15) * 17, (c >> 4 & 15) * 17, (c & 15) * 17, (c >> 12) * 17)   # ARGB4444


@lru_cache(None)
def texture(n):
    """Texture n of the effect file as an RGBA picture (VQ textures: nl_tex.c unpack_level)."""
    _pol, tex, _objs, thd = _files()
    w, h, typ, at = thd[n]
    kind, fmt = typ >> 8 & 255, typ & 255
    if kind != 3:
        raise ValueError(f'effect texture {n}: kind {kind} is not drawn here (only VQ)')
    book = [_texel(fmt, c) for c in struct.unpack_from('<1024H', tex, at)]
    index = tex[at + 2048:]
    px = [None] * (w * h)
    n2 = min(w, h) // 2
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            bx, by = x // 2, y // 2
            i = index[(_spread(bx % n2) << 1) + _spread(by % n2) + (bx // n2 + by // n2) * n2 * n2] * 4
            px[y * w + x], px[(y + 1) * w + x] = book[i], book[i + 1]
            px[y * w + x + 1], px[(y + 1) * w + x + 1] = book[i + 2], book[i + 3]
    im = Image.new('RGBA', (w, h))
    im.putdata(px)
    return im


@lru_cache(None)
def model(n):
    """Object n's groups: [{texno, lit, vtxcol, ambient, face (ARGB), additive, triangles}], a
    triangle three vertices (x, y, z, (nx, ny, nz) or ARGB word, u, v)."""
    pol, _tex, objs, _thd = _files()
    p = objs[n]
    unlit = _w(pol, p + 4) & 2
    q, groups = p + 24, []
    while _w(pol, q):
        pcw, tsp = _w(pol, q), _w(pol, q + 8)
        mode = struct.unpack_from('<b', pol, q + 36)[0]
        g = {'texno': struct.unpack_from('<i', pol, q + 32)[0], 'lit': mode >= 0 and not unlit,
             'vtxcol': mode == -3, 'ambient': _f(pol, q + 40),
             'face': [_f(pol, q + 44 + 4 * k) for k in range(4)] if (pcw >> 4 & 3) == 2 else [1.0] * 4,
             'additive': (tsp >> 29, tsp >> 26 & 7) == (4, 1), 'triangles': []}
        prim, end = q + 80, q + 80 + _w(pol, q + 76)
        while prim < end:
            head = _w(pol, prim)
            if head == 0 or head >= 0x80000000:
                break
            count, prim = _w(pol, prim + 4), prim + 8
            recs = []
            for _ in range(count * 3 if head & 8 else count):
                if _w(pol, prim) & 1:
                    r, prim = prim, prim + 32
                else:
                    r, prim = prim + 8 + struct.unpack_from('<i', pol, prim + 4)[0], prim + 8
                xyz = struct.unpack_from('<3f', pol, r)
                extra = _w(pol, r + 16) if g['vtxcol'] else struct.unpack_from('<3f', pol, r + 12)
                recs.append(xyz + (extra,) + struct.unpack_from('<2f', pol, r + 24))
            if head & 8:
                g['triangles'] += [recs[k:k + 3] for k in range(0, len(recs), 3)]
            else:
                g['triangles'] += [(recs[k - 2], recs[k - 1], recs[k]) if k % 2 == 0 else
                                   (recs[k - 1], recs[k - 2], recs[k]) for k in range(2, len(recs))]
        groups.append(g)
        q = end
    return groups


# ---- matrices (column vectors: a point is M v) ----------------------------------------------------

def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _unit():
    return [[float(i == j) for j in range(4)] for i in range(4)]


def _move(x, y, z):
    m = _unit()
    m[0][3], m[1][3], m[2][3] = x, y, z
    return m


def _size(x, y, z):
    m = _unit()
    m[0][0], m[1][1], m[2][2] = x, y, z
    return m


def _turn(axis, ang):
    """A turn of ang (0x10000 a whole turn) about axis 0 (x), 1 (y) or 2 (z), as nlRotateAX/AY/AZ."""
    a = ang * 2 * math.pi / 65536
    c, s = math.cos(a), math.sin(a)
    m = _unit()
    i, j = [(1, 2), (2, 0), (0, 1)][axis]
    m[i][i], m[i][j], m[j][i], m[j][j] = c, -s, s, c
    return m


def _apply(m, x, y, z):
    return tuple(m[i][0] * x + m[i][1] * y + m[i][2] * z + m[i][3] for i in range(3))


def motion(points, t):
    """get_motion: the curve's value at frame t, straight from point to point, held past the last."""
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        if t <= t1:
            return v0 + (max(t, t0) - t0) * (v1 - v0) / (t1 - t0)
    return points[-1][1]


# ---- drawing -----------------------------------------------------------------------------------

class _Canvas:
    """Where a mark is drawn: light added (RGB, black where none) and the chips over it (RGBA),
    `scale` picture pixels a dot, the hit's point at (cx, cy). The light is kept in two parts:
    `back`, what lies behind the defender (depth below his), which his sprite hides, and `light`,
    what is in front of him."""

    def __init__(self, scale, half, split=True):
        size = 2 * half + 1
        self.scale, self.cx, self.cy, self.split = scale, half, half, split
        self.light = Image.new('RGB', (size, size))
        self.back = Image.new('RGB', (size, size))
        self.over = Image.new('RGBA', (size, size))

    def screen(self, p):
        x, y, z = p
        k = EYE / max(EYE - z, 1e-3) * self.scale
        return self.cx + x * k * DOT_X, self.cy - y * k * DOT_Y

    def put(self, m, groups, fade=(1.0, 1.0, 1.0), trnsl=1.0):
        for g in groups:
            col = [min(1.0, max(0.0, g['face'][1 + k] * fade[k])) for k in range(3)]
            tex = texture(g['texno']) if g['texno'] >= 0 else None
            # a group's light, in front and behind: its triangles' edges added once
            groups_ = {True: Image.new('RGB', self.light.size), False: Image.new('RGB', self.light.size)}
            for tri in g['triangles']:
                world = [_apply(m, *v[:3]) for v in tri]
                pts = [self.screen(p) for p in world]
                if tex is not None:
                    self.group = groups_[not self.split or sum(p[2] for p in world) >= 0]
                    self._textured(pts, tri, tex, col, trnsl, g['additive'])
                else:
                    c = col
                    if g['lit']:
                        n = [sum(v[3][k] for v in tri) / 3 for k in range(3)]
                        ln = math.sqrt(sum(a * a for a in n)) or 1.0
                        lit = AMBIENCE * g['ambient'] + max(0.0, sum(n[k] / ln * LIGHT[k] for k in range(3)))
                        c = [min(1.0, a * lit) for a in col]
                    rgba = tuple(round(a * 255) for a in c) + (round(255 * trnsl),)
                    layer = Image.new('RGBA', self.over.size)
                    ImageDraw.Draw(layer).polygon(pts, fill=rgba)
                    self.over.alpha_composite(layer)
            if tex is not None and g['additive']:
                self.light = ImageChops.add(self.light, groups_[True])
                self.back = ImageChops.add(self.back, groups_[False])

    def _textured(self, pts, tri, tex, col, trnsl, additive):
        x0, y0 = math.floor(min(p[0] for p in pts)), math.floor(min(p[1] for p in pts))
        x1, y1 = math.ceil(max(p[0] for p in pts)), math.ceil(max(p[1] for p in pts))
        x0, y0 = max(x0, 0), max(y0, 0)
        x1, y1 = min(x1, self.light.width), min(y1, self.light.height)
        if x1 <= x0 or y1 <= y0:
            return
        (ax, ay), (bx, by), (cx, cy) = pts
        det = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(det) < 1e-6:
            return
        tw, th = tex.size
        uv = [(v[4] * tw, v[5] * th) for v in tri]
        # texture place = A (x, y, 1): solved from the three corners, on the bounding box's pixels
        coef = []
        for k in range(2):
            t0, t1, t2 = uv[0][k], uv[1][k], uv[2][k]
            a = ((t1 - t0) * (cy - ay) - (t2 - t0) * (by - ay)) / det
            b = ((t2 - t0) * (bx - ax) - (t1 - t0) * (cx - ax)) / det
            coef += [a, b, t0 - a * ax - b * ay + a * (x0 + 0.5) + b * (y0 + 0.5) - 0.5 * a - 0.5 * b]
        part = tex.transform((x1 - x0, y1 - y0), Image.AFFINE, coef, resample=Image.BILINEAR)
        r, g, b, a = part.split()
        a = a.point(lambda v: round(v * trnsl))
        mask = Image.new('L', part.size)
        ImageDraw.Draw(mask).polygon([(px - x0, py - y0) for px, py in pts], fill=255)
        a = ImageChops.multiply(a, mask)
        r, g, b = (ch.point(lambda v, k=k: round(v * col[k])) for k, ch in enumerate((r, g, b)))
        if additive:                                  # SRC_ALPHA, ONE
            add = Image.merge('RGB', [ImageChops.multiply(ch, a) for ch in (r, g, b)])
            self.group.paste(add, (x0, y0), mask)
        else:
            self.over.alpha_composite(Image.merge('RGBA', (r, g, b, a)), (x0, y0))


def _chips(cv, base, e, speed, rnd, direction=0):
    """hit_mark.c hit_mark_burst_set: 10 chips (models 96-98) thrown out at `speed`, slowing to a
    stop at frame 30, fading as they go (trnsl 1 less 1/60 a frame)."""
    ang = direction * 2 * math.pi / 32
    for _ in range(10):
        obj = 96 + rnd.randrange(3)
        sx = speed * (rnd.random() + math.sin(ang) * 0.5 - 0.5)
        sy = speed * (rnd.random() + math.cos(ang) * 0.5 - 0.5)
        sz = speed * rnd.random() * 0.5
        t = min(e, 30)
        go = t - t * (t - 1) / 60                     # move_pos_spd: speed less 1/30 of it a frame
        pos = (sx * go / UNIT, sy * go / UNIT, sz * go / UNIT)
        if e <= 30:
            cv.put(_mul(_move(*pos), base), model(obj), trnsl=max(0.0, 1 - e / 60))


def frames(kind):
    """How many frames a mark lasts: 11 for a hit mark, 12 for the guard mark."""
    return 12 if kind == 'guard' else 11


def draw(kind='hit', e=0, no=0, scale=1.0, face_right=True, seed=0, chips=True, part='all'):
    """Frame e of a mark -> (light, over, (cx, cy)): `light` (RGB) is added to the picture under it,
    then `over` (RGBA, the chips) is drawn over; (cx, cy) is the hit's point in both. kind 'hit'
    with mark `no` (the hit record's hit_mark: 0 to 3, 8), or 'guard'. scale: picture pixels a
    dot, as in tools/sprites.py. face_right: the side the defender faces, which turns the guard
    mark.

    part: 'all'; 'back', the light behind the defender (a mark sits at his depth, and the game's
    depth test hides what is behind his sprite: the far side of the turned guard ring), to draw
    before the fighters; 'front', the rest and the chips, to draw after them."""
    rnd = random.Random(seed)
    cv = _Canvas(scale, math.ceil(32 * DOT_X * scale), split=part != 'all')
    if kind == 'guard':
        turn = _turn(1, 0xa000 if face_right else 0xe001)          # guard_rot_tbl by disp_dir
        if e < 6:
            cv.put(turn, model(32), [motion([(0, 1.0), (6, 0.0)], e)] * 3)
        if e < 12:
            s = motion([(0, 1.0), (12, 2.5)], e)
            cv.put(_mul(turn, _size(1.0, s, s)), model(33), [motion([(0, 0.0), (3, 1.0), (12, 0.0)], e)] * 3)
            spd = (0.3535 if face_right else -0.3535, 0.0, -0.3535)
            s = motion([(0, 1.0), (20, 2.5)], e)
            m = _mul(_move(*(a * e / UNIT for a in spd)), _mul(turn, _size(s, s, s)))
            cv.put(m, model(40), [motion([(0, 0.0), (3, 1.0), (12, 0.0)], e)] * 3)
    elif no == 0:
        base = _unit()
        if e <= 3:
            cv.put(base, model(0x52), [motion([(0, 1.0), (5, 0.1)], e)] * 3)
        if e <= 8:
            cv.put(base, model(0x53), [motion([(0, 0.0), (3, 1.0), (8, 0.2)], e)] * 3)
        if e <= 10:
            m = _mul(_turn(0, round(motion([(0, 0.0), (11, 45.0)], e) * 65536 / 360)),
                     _size(1.0, motion([(0, 1.0), (5, 0.12), (9, 0.12)], e), motion([(0, 1.0), (5, 1.0), (9, 7.0)], e)))
            cv.put(m, model(0x54), [motion([(0, 100.0), (10, 0.2)], e)] * 3)
        star = _turn(2, round(rnd.randrange(90) * 65536 / 360))
        if 3 <= e <= 8:
            fade = (1.0, 1.0, 1.0, 1.0, 0.5, 0.2)[e - 3]
            cv.put(star, model(0x58 + e - 3), [fade] * 3)
        if chips:
            _chips(cv, base, e, 10.0, rnd)
    elif no in (1, 2, 3, 8):
        base = _size(0.8, 0.8, 0.8) if no == 1 else _unit()
        if e < 4:
            cv.put(base, model(82), [motion([(0, 1.0), (5, 0.1)], e)] * 3)
        if e < 5:
            s = motion([(0, 1.0), (5, 1.5)], e)
            cv.put(_mul(base, _size(s, s, 1.0)), model(83), [motion([(0, 1.0), (5, 0.1)], e)] * 3)
        if e < 6:
            cv.put(base, model(108 + e), [(0.5, 1.0, 1.0, 1.0, 1.0, 0.5)[e]] * 3)
        if e < 7:
            cv.put(base, model(114 + e), [(0.5, 1.0, 1.0, 1.0, 1.0, 1.0, 0.5)[e]] * 3)
        if chips and no in (1, 2):
            _chips(cv, base, e, 20.0 if no == 1 else 30.0, rnd)
    else:
        raise ValueError(f'hit mark {no}: only marks 0 to 3 and 8 are drawn here')
    if part == 'back':
        return cv.back, Image.new('RGBA', cv.over.size), (cv.cx, cv.cy)
    if part == 'front':
        return cv.light, cv.over, (cv.cx, cv.cy)
    return cv.light, cv.over, (cv.cx, cv.cy)


def put(im, x, y, kind='hit', e=0, no=0, scale=1.0, face_right=True, seed=0, chips=True, part='all'):
    """Frame e of a mark drawn on picture `im` (RGB or RGBA, changed in place) with the hit's
    point at (x, y): its light added to what is there, its chips over it. part: as in draw();
    put(..., part='back') before drawing the fighters and part='front' after hides the far side
    of the mark behind them as the game does."""
    light, over, (cx, cy) = draw(kind, e, no, scale, face_right, seed, chips, part)
    box = (round(x) - cx, round(y) - cy)
    l, t = max(0, box[0]), max(0, box[1])
    r, b = min(im.width, box[0] + light.width), min(im.height, box[1] + light.height)
    if r <= l or b <= t:
        return
    src = (l - box[0], t - box[1], r - box[0], b - box[1])
    region = im.crop((l, t, r, b)).convert('RGBA')
    rgb = ImageChops.add(region.convert('RGB'), light.crop(src))
    alpha = ImageChops.lighter(region.getchannel('A'), light.crop(src).convert('L'))
    region = Image.merge('RGBA', (*rgb.split(), alpha))
    region.alpha_composite(over.crop(src))
    im.paste(region.convert(im.mode), (l, t))


WEB_SCALE = 2                                        # picture pixels a dot in docs/sprites/marks.js
WEB_MARKS = (0, 1, 2)                                # marks 3 and 8 are mark 2's light without the chips


def _url(im):
    """im cut to what it shows -> [x, y, data URL] (x, y: its corner), or None. A light (RGB, added
    to what is under it, so black adds nothing) goes as a JPEG; the chips (RGBA) as a PNG."""
    import base64
    import io
    box = im.getbbox()
    if not box:
        return None
    buf, rgb = io.BytesIO(), im.mode == 'RGB'
    im.crop(box).save(buf, 'JPEG', quality=88) if rgb else im.crop(box).save(buf, 'PNG', optimize=True)
    return [box[0], box[1], f'data:image/{"jpeg" if rgb else "png"};base64,' + base64.b64encode(buf.getvalue()).decode('ascii')]


def web(out):
    """Every frame of hit marks 0-2 and of the guard mark (facing each way), for the site's scenes
    (design/marks.ts): window.MVC2_MARKS = {scale, hit: {no: [frame]}, guard: {r, l}}. A frame is
    {b, l, o}, each [x, y, data URL] or null, the corner from the hit's point in picture pixels at
    `scale` a dot: b the light behind the defender (drawn before the fighters, added), l the light
    in front (added after them), o the chips (drawn over). The game's own art, made from your disc
    into docs/sprites/, which is never committed."""
    import json
    def frame(kind, e, no=0, face_right=True):
        if kind == 'guard':
            back, _, (cx, cy) = draw(kind, e, no, WEB_SCALE, face_right, part='back')
            light, over, _ = draw(kind, e, no, WEB_SCALE, face_right, part='front')
        else:
            back, (light, over, (cx, cy)) = None, draw(kind, e, no, WEB_SCALE)
        def at(im):
            p = _url(im) if im is not None else None
            return p and [p[0] - cx, p[1] - cy, p[2]]
        return {'b': at(back), 'l': at(light), 'o': at(over)}
    data = {'scale': WEB_SCALE,
            'hit': {no: [frame('hit', e, no) for e in range(frames('hit'))] for no in WEB_MARKS},
            'guard': {side: [frame('guard', e, face_right=side == 'r') for e in range(frames('guard'))] for side in 'rl'}}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text('window.MVC2_MARKS=' + json.dumps(data, separators=(',', ':')) + ';\n', encoding='utf-8')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('kind', nargs='?', default='hit', choices=('hit', 'guard'))
    ap.add_argument('no', nargs='?', type=int, default=0, help='the hit mark (0-3, 8)')
    ap.add_argument('--frame', type=int, default=3)
    ap.add_argument('--scale', type=float, default=1.0)
    ap.add_argument('--sheet', help='every frame of hit marks 0-2 and the guard mark, in rows')
    ap.add_argument('--web', action='store_true', help="every frame for the site's scenes: docs/sprites/marks.js")
    ap.add_argument('-o', '--out', default='mark.png')
    a = ap.parse_args()
    if a.web:
        out = web(Path(__file__).resolve().parent.parent / 'docs' / 'sprites' / 'marks.js')
        print(f'{out}: {out.stat().st_size // 1024} KiB')
        return
    bg = (11, 8, 13, 255)
    if a.sheet:
        rows = [('hit', 0), ('hit', 1), ('hit', 2), ('guard', 0)]
        cell = round(2 * 22 * DOT_X * a.scale)
        sheet = Image.new('RGBA', (cell * 12, cell * len(rows)), bg)
        for i, (kind, no) in enumerate(rows):
            for e in range(frames(kind)):
                put(sheet, e * cell + cell / 2, i * cell + cell / 2, kind, e, no, a.scale)
        sheet.save(a.sheet)
        return
    side = round(2 * 24 * DOT_X * a.scale)
    im = Image.new('RGBA', (side, side), bg)
    put(im, side / 2, side / 2, a.kind, a.frame, a.no, a.scale)
    im.save(a.out)


if __name__ == '__main__':
    main()
