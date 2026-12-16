"""Draw any character's move as the game draws it: body, overlays (Magneto's cape, Ryu's hyper
fists) and effects (projectiles, sparks), frame by frame. See docs/sprite-rendering.md.

  python tools/sprites.py magneto --list                       his moves, catalogue and groups
  python tools/sprites.py magneto "hyper grav" -o hg.gif       a move as a GIF (or .mp4, .webp)
  python tools/sprites.py magneto "magnetic tempest" --sheet t.png --every 4
  python tools/sprites.py magneto --anim 0/0 --frame 0 -o stand.png --scale 3
  python tools/sprites.py ryu "shinkuu" --colour HP --face left -o ryu.gif
  python tools/sprites.py --scene meaty "stand guard" -o meaty.mp4   a wake-up explorer scene

What to draw on each frame comes from the site's own code (tools/sprite_plan.ts runs
web/src/moves/render.ts and web/src/design/scene.ts in Node), so a picture here is what
docs/moves.html and the wake-up explorer show. This file draws those layers from the sprite data
with the same transforms (render.ts drawSprite).

It needs docs/sprites/ (python tools/sprite_dump.py, from your own disc), the viewer's data in
docs/ (move_effects.js, move_list.js, move_sequences*.js, anim_groups.js), Node and web/'s
packages (npm install in web/). The pictures are the game's art: keep them out of the repo.

As a library:

  import sprites as S
  clip = S.render('magneto', 'hyper grav', colour='LP', scale=2)
  clip.frames[t]          # an RGBA picture a game frame (60 a second), all the same size
  clip.feet               # where the character's feet are in each picture
  clip.save('hg.gif'); clip.sheet(every=4).save('hg.png')
  S.moves('magneto')      # what can be picked: move list, catalogue, showcases
  st = S.Stage(1920, 1080, floor=968, scale=3)                       # pieces played over time
  st.add(S.Track('mega', (25, 19), path=S.motion(-48, 259, vx=4), face='right'))
  st.save('frames/')      # transparent PNGs, 30 a second (or .mp4, .gif)
  st.save('x.mp4', audio=mix)                   # with sounds (tools/sounds.py Mix)
"""
import argparse
import base64
import json
import math
import os
import re
import shutil
import subprocess
import sys
import zlib
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
DOCS = Path(os.environ.get('MVC2_DOCS', ROOT / 'docs'))
PLAN_TS = ROOT / 'tools' / 'sprite_plan.ts'
PLAN_JS = ROOT / 'build' / 'sprite_plan.mjs'
def _plan_sources():
    """What build/sprite_plan.mjs is made from: the script and the site code it imports."""
    src = ROOT / 'web' / 'src'
    return [PLAN_TS, *(src / 'moves').glob('*.ts'), *(src / 'design').glob('*.ts'), *(src / 'design').glob('*.json')]

COLOURS = {'LP': 0, 'LK': 1, 'HP': 2, 'HK': 3, 'A1': 4, 'A2': 5}
KINDS = ('body', 'projectile', 'particle')


# ---- characters ----------------------------------------------------------------------------

@lru_cache(None)
def index():
    """[(id, name)] of every character in docs/sprites/index.js."""
    t = (DOCS / 'sprites' / 'index.js').read_text(encoding='utf-8')
    return [tuple(x) for x in json.loads(t[t.index('=') + 1:].strip().rstrip(';'))]


def char_id(who):
    """A character id from an id, a name or a slug: 44, 0x2C, 'Magneto', 'spider-man', 'bb hood'."""
    if isinstance(who, int):
        return who
    if re.fullmatch(r'(0x)?[0-9a-fA-F]+', str(who)) and str(who).lower().startswith('0x'):
        return int(who, 16)
    if str(who).isdigit():
        return int(who)
    key = re.sub(r'[^a-z0-9]', '', str(who).lower())
    hits = [i for i, n in index() if re.sub(r'[^a-z0-9]', '', n.lower()) == key]
    hits = hits or [i for i, n in index() if re.sub(r'[^a-z0-9]', '', n.lower()).startswith(key)]
    if len(hits) != 1:
        raise SystemExit(f'character {who!r}: ' + ('none matches' if not hits else
                         'which one? ' + ', '.join(n for i, n in index() if i in hits)))
    return hits[0]


class Char:
    """A character's sprite data (docs/sprites/PLxx.js): parts, sprites, palettes, zoom records."""

    def __init__(self, cid):
        self.id = cid
        path = DOCS / 'sprites' / f'PL{cid:02X}.js'
        if not path.exists():
            raise SystemExit(f'{path} is missing: run python tools/sprite_dump.py')
        t = path.read_text(encoding='utf-8')
        self.d = json.loads(t[t.index('=', t.index(']')) + 1:].rstrip().rstrip(';'))
        self.name = self.d.get('name', f'PL{cid:02X}')
        self.pix = zlib.decompress(base64.b64decode(self.d['pixels']))
        self.parts = self.d['parts']
        self.zoom = self.d.get('zoom') or []
        self.pal = []
        for row in self.d['palettes']:
            self.pal.append([(int(row[k * 3], 16) * 17, int(row[k * 3 + 1], 16) * 17, int(row[k * 3 + 2], 16) * 17,
                              255 if k else 0) for k in range(16)])
        self._parts, self._sprites = {}, {}

    def palette(self, colour, line):
        """The palette a cell of palette line `line` takes in colour `colour` (model.ts palFor):
        line counts within the colour's 8 lines. A line past them (Blackheart's 23/10 has 26) is
        the same line of a palette further along the game's window, another player's (sprite.c:
        col_no * 16 + the cell's line): it is drawn with the character's own, line & 7. A line
        past the palettes falls back to the colour's line 0."""
        i = colour * 8 + (line if line < 8 else line & 7)
        return i if i < len(self.pal) else colour * 8

    def part(self, n, pal):
        key = (n, pal)
        if key not in self._parts:
            off, w, h = self.parts[n]
            cs = self.pal[pal]
            im = Image.new('RGBA', (w, h))
            im.putdata([cs[(self.pix[q >> 1] >> 4) if q & 1 else self.pix[q >> 1] & 15]
                        for q in range(off, off + w * h)])
            self._parts[key] = im
        return self._parts[key]

    def sprite(self, no, colour=0, add=0, lines=None):
        """Sprite `no` in colour `colour`, its cells' palette lines moved by `add` -> (image,
        (x0, y0)): the picture, and where its top left corner is from the sprite's origin (the
        character's feet for his body), the data's way round (facing left, y down). None for a
        sprite with no cells. lines: {line: file palette} for lines the game has recoloured
        (ef_color_set; see ef_line()), the line counted after `add`."""
        key = (no & 0x7FFF, colour, add) if not lines else (no & 0x7FFF, colour, add, tuple(sorted(lines.items())))
        if key not in self._sprites:
            recs = self.d['sprites'][key[0]] if key[0] < len(self.d['sprites']) else None
            if not recs:
                self._sprites[key] = None
            else:
                boxes = [(x, y, x + self.parts[p][1], y + self.parts[p][2]) for x, y, p, _f, _l in recs]
                x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
                x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
                im = Image.new('RGBA', (x1 - x0, y1 - y0))
                # the first cell is in front (sprite.c: each one a little further back): last to first
                for x, y, p, fl, line in reversed(recs):
                    ln = (line or 0) + add
                    rc = lines.get(ln, lines.get(ln & 7) if ln >= 8 else None) if lines else None
                    g = self.part(p, rc if rc is not None else self.palette(colour, ln))
                    if fl & 2:
                        g = g.transpose(Image.FLIP_LEFT_RIGHT)
                    if fl & 1:
                        g = g.transpose(Image.FLIP_TOP_BOTTOM)
                    im.alpha_composite(g, (x - x0, y - y0))
                self._sprites[key] = (im, (x0, y0))
        return self._sprites[key]

    def zoom_of(self, rec):
        """A frame's zoom record (model.ts frameZoom) -> (zx, zy, angle, ox, oy, flip), or None
        when it changes nothing."""
        z = self.zoom[rec] if rec and rec < len(self.zoom) else None
        if not z or (z[0] == 1000 and z[1] == 1000 and not z[2] and not z[5] & 1):
            return None
        return z[0] / 1000, z[1] / 1000, z[2] * math.pi * 2 / 65536, z[3], z[4], bool(z[5] & 1)


@lru_cache(None)
def char(who):
    return Char(char_id(who))


@lru_cache(None)
def _unsorted_lines(cid):
    """{(g, i): {line: [file palette per colour]}} of the character's animations nothing plays
    that the game's code recolours where it plays their pictures (anim_groups.js lines: the
    ef_color_set palettes, tools/anim_groups.py recolour_unsorted)"""
    p = DOCS / 'anim_groups.js'
    if not p.exists():
        return {}
    t = p.read_text(encoding='utf-8')
    d = json.JSONDecoder().raw_decode(t, t.index('MVC2_ANIM_GROUPS=') + len('MVC2_ANIM_GROUPS='))[0]
    return {tuple(u['anim']): {int(k): v for k, v in u['lines'].items()}
            for u in d.get(str(cid), {}).get('unsorted', []) if u.get('lines')}


def anim_lines(cid, g, i, colour=0):
    """{line: file palette} that animation g/i, one nothing plays, takes in colour `colour`: the
    lines the game's code recolours where it plays the same pictures; {} for any other"""
    return {ln: v[colour] for ln, v in _unsorted_lines(cid).get((g, i), {}).items() if v[colour] is not None}


# ---- 2D transforms (3x3, column vectors) -----------------------------------------------------

def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _T(x, y):
    return [[1, 0, x], [0, 1, y], [0, 0, 1]]


def _S(x, y):
    return [[x, 0, 0], [0, y, 0], [0, 0, 1]]


def _R(a):                                   # canvas rotate(a): y points down
    c, s = math.cos(a), math.sin(a)
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def _chain(*ms):
    out = _T(0, 0)
    for m in ms:
        out = _mul(out, m)
    return out


def _apply(m, x, y):
    return m[0][0] * x + m[0][1] * y + m[0][2], m[1][0] * x + m[1][1] * y + m[1][2]


def _inverse(m):
    a, b, c = m[0]
    d, e, f = m[1]
    det = a * e - b * d
    return [[e / det, -b / det, (b * f - c * e) / det], [-d / det, a / det, (c * d - a * f) / det], [0, 0, 1]]


def layer_matrix(C, layer, face_right=True):
    """Where a plan layer's sprite goes, as Stage.tsx draws it: from the sprite's own coordinates
    (facing left, y down, origin at its anchor) to the world's (dots from the character's feet,
    y down, facing the way asked): turned to face right, moved to the layer's place, sized by the
    piece's own size and then by the frame's zoom record (which may mirror or turn it). A piece
    whose facing the code fixes (`fixed`: Fatal Claw's slashes) turns over with the character
    facing left, so it faces the same way on the screen whichever way he faces."""
    ms = [_S(-1, 1)] if face_right else []
    # places come from game units times 3/5 and 7/15: 31.998 is 32 (a floor would leave seams
    # between a beam's pieces)
    ms += [_T(-round(layer['x'], 2), -round(layer['y'], 2))]
    sx = layer.get('sx', 1) * (-1 if layer.get('fixed') and not face_right else 1)
    if sx != 1 or layer.get('sy', 1) != 1:
        ms.append(_S(sx, layer.get('sy', 1)))
    z = C.zoom_of(layer.get('z', 0))
    if z:
        zx, zy, ang, ox, oy, flip = z
        if flip:
            ms.append(_S(-1, 1))
        if ang:
            # the game turns a sprite in world units, where a dot is 5/3 wide and 15/7 tall
            ms += [_T(ox * zx, oy * zy), _S(3 / 5, 7 / 15), _R(-ang), _S(5 / 3, 15 / 7), _S(zx, zy), _T(-ox, -oy)]
        else:
            ms.append(_S(zx, zy))
    return _chain(*ms)


# ---- the plan --------------------------------------------------------------------------------

def _bundle():
    """Bundle tools/sprite_plan.ts (and the viewer's code it imports) into build/sprite_plan.mjs
    when it is missing or older than its sources."""
    if PLAN_JS.exists() and all(PLAN_JS.stat().st_mtime >= p.stat().st_mtime for p in _plan_sources()):
        return
    PLAN_JS.parent.mkdir(exist_ok=True)
    npx = shutil.which('npx') or shutil.which('npx.cmd')
    if not npx:
        raise SystemExit('npx (Node) is needed to run the move viewer\'s code')
    r = subprocess.run([npx, 'rolldown', str(PLAN_TS), '-o', str(PLAN_JS), '--format', 'esm'],
                       cwd=ROOT / 'web', capture_output=True, text=True)
    if r.returncode or not PLAN_JS.exists():
        raise SystemExit('bundling tools/sprite_plan.ts failed (npm install in web/?):\n' + r.stdout + r.stderr)


def _node(cid, *args):
    _bundle()
    r = subprocess.run(['node', str(PLAN_JS), str(DOCS), str(cid), *args], capture_output=True, text=True,
                       encoding='utf-8')
    if r.returncode:
        raise SystemExit(r.stderr.strip().splitlines()[0] if r.stderr.strip() else 'sprite_plan failed')
    return json.loads(r.stdout)


@lru_cache(None)
def moves(who):
    """What can be picked for a character: {'moves': the move list (move_list.js) with each
    move's n, name, section, input and variants; 'groups': the animation catalogue
    (anim_groups.js); 'showcases'; 'anim_groups': how many animations each group has}."""
    return _node(char_id(who), 'list')


def find(who, query, variant=None):
    """A pick for a move named like `query` (case and spacing ignored; a move list name, or
    'catalogue: name', or 'showcase: name'), or 'G/I' for animation I of group G. variant: a
    variant's label or number."""
    if isinstance(query, dict):
        return query
    q = str(query).strip()
    m = re.fullmatch(r'(\d+)\s*/\s*(\d+)', q)
    if m:
        return {'t': 'anim', 'gr': int(m[1]), 'ix': int(m[2])}
    L = moves(who)
    norm = lambda s: re.sub(r'[^a-z0-9]', '', s.lower())
    where, _, name = q.partition(':') if re.match(r'(catalogue|showcase)\s*:', q, re.I) else ('', '', q)
    key = norm(name)
    if where.lower().startswith('showcase'):
        hits = [s for s in L['showcases'] if key in norm(s['name'])]
        if len(hits) == 1:
            return {'t': 'show', 'n': hits[0]['n']}
    elif where.lower().startswith('catalogue'):
        hits = [(g, it) for g in L['groups'] for it in g['items'] if key in norm(it['name'])]
        exact = [h for h in hits if norm(h[1]['name']) == key]
        hits = exact or hits
        if len(hits) == 1:
            return {'t': 'grp', 'g': hits[0][0]['g'], 'n': hits[0][1]['n']}
    else:
        hits = [mv for mv in L['moves'] if key in norm(mv['name'])]
        exact = [mv for mv in hits if norm(mv['name']) == key]
        hits = exact or hits
        if len(hits) == 1:
            mv = hits[0]
            v = 0
            if variant is not None:
                labels = mv['variants']
                v = int(variant) if str(variant).isdigit() else next(
                    (k for k, lab in enumerate(labels) if norm(lab) == norm(str(variant))), None)
                if v is None:
                    raise SystemExit(f'{mv["name"]}: no variant {variant!r} (has {labels})')
            return {'t': 'list', 'n': mv['n'], 'v': v}
    names = [h['name'] if isinstance(h, dict) else h[1]['name'] for h in hits]
    raise SystemExit(f'{query!r}: ' + ('no move matches (python tools/sprites.py CHARACTER --list)' if not hits
                                       else 'which one? ' + '; '.join(names)))


def plan(who, pick):
    """The move viewer's frames for a pick: {name, total, after, frames: [{k, layers}]}, one entry
    a game frame. Each layer is {spr, z, x, y, pal, sx, sy, kind, name} in drawing order."""
    return _node(char_id(who), 'plan', json.dumps(pick))


# ---- drawing ---------------------------------------------------------------------------------

class Clip:
    """A move drawn frame by frame: frames (RGBA, one a game frame, all the same size), feet
    (where the character's feet are in them), fps (60) and the plan it was drawn from."""

    def __init__(self, frames, feet, plan_, scale):
        self.frames, self.feet, self.plan, self.scale, self.fps = frames, feet, plan_, scale, 60

    def __len__(self):
        return len(self.frames)

    def on(self, bg):
        """The frames over a solid colour, '#rrggbb' or (r, g, b)."""
        rgb = tuple(int(bg.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)) if isinstance(bg, str) else tuple(bg)
        out = []
        for f in self.frames:
            b = Image.new('RGBA', f.size, rgb + (255,))
            b.alpha_composite(f)
            out.append(b)
        return out

    def sheet(self, every=1, cols=None, bg='#0b080d', label=True):
        """Every `every`-th game frame side by side, numbered, rows of `cols`."""
        pick = list(range(0, len(self.frames), max(1, every)))
        cols = cols or min(len(pick), 8)
        w, h = self.frames[0].size
        rows = (len(pick) + cols - 1) // cols
        rgb = tuple(int(bg.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4))
        out = Image.new('RGB', (w * cols, h * rows), rgb)
        d = ImageDraw.Draw(out)
        for j, t in enumerate(pick):
            x, y = (j % cols) * w, (j // cols) * h
            out.paste(self.frames[t], (x, y), self.frames[t])
            if label:
                d.text((x + 4, y + 2), str(t), fill=(200, 190, 210))
        return out

    def save(self, path, bg='#0b080d', every=1):
        """By extension: .gif/.webp (animated, transparent unless bg), .mp4 (needs ffmpeg),
        .png (a sheet of every `every`-th frame), or a folder (one PNG a frame)."""
        path = Path(path)
        if path.suffix.lower() in ('.gif', '.webp'):
            fr = self.on(bg) if bg else self.frames
            fr = fr[::max(1, every)]
            fr[0].save(path, save_all=True, append_images=fr[1:], duration=round(1000 * every / self.fps),
                       loop=0, disposal=2)
        elif path.suffix.lower() == '.mp4':
            ff = shutil.which('ffmpeg')
            if not ff:
                raise SystemExit('ffmpeg is needed for .mp4')
            w, h = self.frames[0].size
            p = subprocess.Popen([ff, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{w}x{h}',
                                  '-r', str(self.fps), '-i', '-', '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2',
                                  '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-crf', '16', str(path)],
                                 stdin=subprocess.PIPE)
            for f in self.on(bg or '#000000'):
                p.stdin.write(f.tobytes())
            p.stdin.close()
            p.wait()
        elif path.suffix.lower() == '.png':
            self.sheet(every=every, bg=bg or '#0b080d').save(path)
        else:
            path.mkdir(parents=True, exist_ok=True)
            for t, f in enumerate(self.frames):
                f.save(path / f'{t:04d}.png')


def draw_layers(C, layers, colour=0, scale=1, face_right=True, kinds=KINDS):
    """One frame's layers -> list of (image, (left, top)) in world dots times scale, from the
    feet, y down. Layers of kinds not asked for are left out."""
    out = []
    for L in layers:
        if L.get('kind', 'body') not in kinds:
            continue
        s = C.sprite(L['spr'], colour, L.get('pal') or 0, L.get('lines'))
        if not s:
            continue
        im, (x0, y0) = s
        m = _chain(_S(scale, scale), layer_matrix(C, L, face_right), _T(x0, y0))
        g, at = _place(im, m)
        # how solid it is drawn (an effect's alpha, sprite.c spr.trnsl): blended over what is
        # behind by that much
        if L.get('alpha', 1) < 1:
            g = g.copy()
            g.putalpha(g.getchannel('A').point(lambda v, k=L['alpha']: round(v * k)))
        out.append((g, at))
    return out


def _place(im, m):
    """The picture moved by matrix m (its pixels to the world, times scale), nearest pixel."""
    w, h = im.size
    pts = [_apply(m, x, y) for x, y in ((0, 0), (w, 0), (0, h), (w, h))]
    left, top = math.floor(min(p[0] for p in pts) + 1e-6), math.floor(min(p[1] for p in pts) + 1e-6)
    right, bottom = math.ceil(max(p[0] for p in pts) - 1e-6), math.ceil(max(p[1] for p in pts) - 1e-6)
    if (m[0][1], m[1][0]) == (0, 0) and abs(m[0][0]) == round(abs(m[0][0])) and abs(m[1][1]) == round(abs(m[1][1])):
        # whole-pixel sizes and mirrors, no turn: exact and quick
        g = im
        if m[0][0] < 0:
            g = g.transpose(Image.FLIP_LEFT_RIGHT)
        if m[1][1] < 0:
            g = g.transpose(Image.FLIP_TOP_BOTTOM)
        if abs(m[0][0]) != 1 or abs(m[1][1]) != 1:
            g = g.resize((w * int(abs(m[0][0])), h * int(abs(m[1][1]))), Image.NEAREST)
        return g, (left, top)
    inv = _inverse(_chain(m))
    # output pixel (u, v) of the region is world (u + left, v + top)
    a, b, c = inv[0]
    d, e, f = inv[1]
    data = (a, b, a * left + b * top + c, d, e, d * left + e * top + f)
    return im.transform((max(1, right - left), max(1, bottom - top)), Image.AFFINE, data, Image.NEAREST), (left, top)


STAGE = (640, 480, 640, 240)    # the default window, dots from the feet: back, up, forward, down


def render(who, move, variant=None, colour=0, scale=1, face='right', kinds=KINDS, overlays=True, pad=4,
           bounds=STAGE):
    """A move drawn frame by frame -> Clip. move: a name for find() ('hyper grav', 'catalogue:
    ...', 'showcase: ...', '21/3') or a pick dict. colour: 0-5 or 'LP' 'LK' 'HP' 'HK' 'A1' 'A2'.
    kinds: which layers to draw ('body' is the character and his overlays). overlays=False leaves
    out the overlays (his cape...): the body sprite alone, which is NOT what the game draws. Every
    frame has the same size, what the move covers, with the feet at the same place. bounds (back,
    up, forward, down) in dots from the feet caps that, so rocks and shots flying off screen don't
    make a huge picture: a stage's width (640 dots) each way; None for all of it."""
    C = char(who)
    colour = COLOURS.get(str(colour).upper(), colour)
    colour = int(colour)
    pick = find(C.id, move, variant)
    p = plan(C.id, pick)
    # an animation nothing plays, drawn alone, in the lines the code gives its pictures
    rc = anim_lines(C.id, pick['gr'], pick['ix'], colour) if isinstance(pick, dict) and pick.get('t') in ('anim', 'clip') else {}
    if rc:
        for fr in p['frames']:
            for L in fr['layers']:
                L.setdefault('lines', rc)
    if not overlays:
        for fr in p['frames']:
            fr['layers'] = [L for L in fr['layers'] if L['kind'] != 'body' or L['name'] == C.name]
    drawn = [draw_layers(C, fr['layers'], colour, scale, face != 'left', kinds) for fr in p['frames']]
    boxes = [(x, y, x + im.width, y + im.height) for d in drawn for im, (x, y) in d]
    if not boxes:
        raise SystemExit(f'{p["name"]}: nothing to draw')
    x0, y0 = min(b[0] for b in boxes) - pad, min(b[1] for b in boxes) - pad
    x1, y1 = max(b[2] for b in boxes) + pad, max(b[3] for b in boxes) + pad
    if bounds:
        back, up, fwd, down = (round(v * scale) for v in bounds)
        if face == 'left':
            back, fwd = fwd, back
        x0, y0, x1, y1 = max(x0, -back), max(y0, -up), min(x1, fwd), min(y1, down)
    frames = []
    for d in drawn:
        f = Image.new('RGBA', (x1 - x0, y1 - y0))
        for im, (x, y) in d:
            f.alpha_composite(im, (x - x0, y - y0))
        frames.append(f)
    return Clip(frames, (-x0, -y0), p, scale)


# ---- the wake-up explorer's scenes --------------------------------------------------------------

@lru_cache(None)
def scenes():
    """The wake-up explorer's scenes (docs/design.html#explorer, Magneto against Ryu): {'attacks':
    [{id, name}], 'defences': [{id, name}]}. A scene is an attack against a defence."""
    return _node('scenes')


def _scene_id(kind, q):
    opts = scenes()[kind]
    norm = lambda v: re.sub(r'[^a-z0-9]', '', v.lower())
    hits = [o for o in opts if o['id'] == q] or [o for o in opts if norm(q) in norm(o['name'])]
    if len(hits) != 1:
        raise SystemExit(f'{kind[:-1]} {q!r}: ' + ('none matches' if not hits else 'which one? ' + '; '.join(o['name'] for o in hits))
                         + '\n  ' + '\n  '.join(f'{o["id"]:8} {o["name"]}' for o in opts))
    return hits[0]['id']


SPARK = {'hit': (255, 209, 102), 'guard': (125, 207, 255), 'tech': (195, 232, 141), 'whiff': (167, 150, 179)}


def scene(attack, defence, tr=True, scale=2, kinds=KINDS, floor=True, bg='#0b080d'):
    """A wake-up explorer scene drawn frame by frame, as design/Duel.tsx draws it: Magneto's attack
    (an id or part of a name from scenes()) against Ryu's defence, with True Reversals (the
    patch) or without. -> Clip over the explorer's view of the stage (feet: the middle of the
    floor), with the sparks where hits land; clip.plan has the scene's name, verdict, labels."""
    q = {'a': _scene_id('attacks', attack), 'd': _scene_id('defences', defence), 'tr': bool(tr)}
    P = _node('scene', json.dumps(q))
    V = P['view']
    W, H = round((V['x1'] - V['x0']) * scale), round((V['y1'] - V['y0']) * scale)
    ox, oy = -V['x0'] * scale, -V['y0'] * scale
    rgb = tuple(int(bg.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)) if bg else None
    chars = [char(a['id']) for a in P['actors']]
    frames = []
    ox0, oy0 = ox, oy
    for t, items in enumerate(P['frames']):
        # the view follows the game's camera (view_shift)
        sx, sy = view_shift(P, t)
        ox, oy = ox0 - sx * scale, oy0 + sy * scale
        h = (lambda c: tuple(v >> 1 for v in c)) if stopped(P, t) else (lambda c: c)
        f = Image.new('RGBA', (W, H), h(rgb) + (255,) if rgb else (0, 0, 0, 0))
        if floor:
            d = ImageDraw.Draw(f)
            # (the camera risen far enough leaves the floor below the view)
            if oy + 2 * scale < H:
                d.rectangle((0, oy + 2 * scale, W, H), fill=h((26, 20, 32)))
            if oy < H:
                d.rectangle((0, oy, W, min(H, oy + 2 * scale - 1)), fill=h((42, 33, 51)))
        for it in items:
            if it['kind'] not in kinds:
                continue
            C, col = chars[it['a']], P['actors'][it['a']]['colour']
            for im, (x, y) in draw_layers(C, [it], col, scale, it['face'] > 0):
                if it['white']:
                    im = Image.merge('RGBA', (*Image.new('RGB', im.size, (255, 255, 255)).split(), im.getchannel('A')))
                elif it.get('dim'):
                    im = dim(im)
                px, py = round(ox + it['fx'] * scale) + x, round(oy - it['fy'] * scale) + y
                if it['glow']:
                    g = Image.merge('RGBA', (*Image.new('RGB', im.size, (125, 207, 255)).split(),
                                             im.getchannel('A').filter(ImageFilter.GaussianBlur(5 * scale / 2))))
                    _paste(f, g, px, py)
                _paste(f, im, px, py)
        for sp in P['sparks']:
            e = t - sp['at']
            if 0 <= e < sp['n']:
                _spark(f, ox + sp['x'] * scale, oy - sp['y'] * scale, e, sp['n'], sp['kind'], scale, sp.get('mark', 0), vector=sp.get('vector', 0))
        frames.append(f)
    return Clip(frames, (round(ox0), round(oy0)), P, scale)


# pl_color_set colour 2 (a hyper combo's stop, the other side): col_send halves each colour's
# red, green and blue, four bits each (n * 17 -> (n >> 1) * 17)
_HALF = [(round(v / 17) >> 1) * 17 for v in range(256)]


def dim(im):
    """An RGBA picture at half brightness, as the game draws a side in colour 2."""
    r, g, b, a = im.split()
    return Image.merge('RGBA', (r.point(_HALF), g.point(_HALF), b.point(_HALF), a))


def view_shift(P, t):
    """How far a scene plan's drawn view moves on frame t, in dots (across, up): the game camera's
    eye from where it is on frame 1 (design/camera.ts viewShift, the plan's `shift`), so a still eye
    draws the explorer's fixed view."""
    s = P.get('shift') or ()
    return tuple(s[max(0, min(t, len(s) - 1))]) if s else (0, 0)


def stopped(P, t):
    """Whether a scene plan is in a hyper combo's stop at frame t (its `dim`): the stage at half
    brightness (all_move.c bright_set(0.5))."""
    return any(d['at'] <= t < d['at'] + d['n'] for d in P.get('dim') or ())


def _paste(f, im, x, y):
    """im over f at (x, y), cut to f (a sprite may reach past the view)."""
    l, t = max(0, x), max(0, y)
    r, b = min(f.width, x + im.width), min(f.height, y + im.height)
    if r > l and b > t:
        f.alpha_composite(im.crop((l - x, t - y, r - x, b - y)), (l, t))


def _spark(f, x, y, e, n, kind, scale, mark=0, face_right=True, vector=0):
    """What marks a hit or a block where it lands, e frames in (of the scene's n). A hit or a guard
    is the game's own mark, drawn from its models by tools/hit_marks.py: hit mark `mark` (the hit
    record's hit_mark: 0 a light normal's, 1 medium, 2 heavy) or the guard mark, turned by the side
    the defender faces; marks 4 to 6 turned by `vector` (the record's, mirrored when the attacker
    faces right: Spark.vector). A tech or a whiff, which the game doesn't mark, is design/Duel.tsx's
    spark: eight rays growing and fading."""
    if kind in ('hit', 'guard'):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import hit_marks
        if e < hit_marks.frames(kind, mark):
            hit_marks.put(f, x, y, kind, e, mark, scale, face_right, vector=vector)
        return
    layer = Image.new('RGBA', f.size)
    d = ImageDraw.Draw(layer)
    r, a = (6 + e * 2.2) * scale, round(255 * (1 - e / n))
    col = SPARK.get(kind, SPARK['whiff']) + (a,)
    w = max(1, round(2.2 * scale))
    for q in range(8):
        an = q * math.pi / 4
        d.line((x + math.cos(an) * r * .4, y + math.sin(an) * r * .4, x + math.cos(an) * r, y + math.sin(an) * r),
               fill=col, width=w)
    f.alpha_composite(layer)


# ---- animations, stages and tracks: pieces played on a canvas over time ------------------------

def ef_line(col, col_cnt=1):
    """The file palette that ef_color_set(w, no, col, cnt) copies into line `no` of the
    character's window: the effect lines come after the 48 colour lines and the 8 status sets of
    col_cnt lines (pl_char.c; col_cnt is 1 for Mega Man and Roll). Mega Man's wins set line 7 to
    col 57 + 87 x colour: {7: ef_line(57 + 87 * colour)}."""
    return 48 + 8 * col_cnt + col


class Anim:
    """Animation G/I of a character's file as pl_char.c steps it: its frames, then the animation
    each goes on to, until one repeats (the loop); held on its last frame when nothing follows.

    frames: the frames before the loop, loop: the frames that repeat (empty when it holds). A
    frame is (duration, sprite, cg_prm, cg_type, zoom record, cg_se); a frame of duration 0 never
    shows. cg_se is the sound the frame asks for when it starts (tools/sounds.py cg_sound)."""

    def __init__(self, who, g, i):
        self.C = who if isinstance(who, Char) else char(who)
        d = self.C.d
        self.g, self.i = g, i
        off = d['groups'][g][i] if g < len(d['groups']) and d['groups'][g] and i < len(d['groups'][g]) else 0
        if not off or str(off) not in d['anims']:
            raise ValueError(f'{self.C.name} has no animation {g}/{i}')
        seq, seen, cur = [], {}, off
        while cur and str(cur) in d['anims'] and cur not in seen:
            seen[cur] = len(seq)
            fr, cur = d['anims'][str(cur)]
            for f in fr:
                h = f[2]
                seq.append((f[0], f[1] & 0x7FFF, int(h[0:2], 16), int(h[2:4], 16), int(h[26:28] or '0', 16),
                            int(h[24:26] or '0', 16)))
        start = seen.get(cur)
        self.frames, self.loop = (seq[:start], seq[start:]) if start is not None else (seq, [])

    def __len__(self):
        """Game frames of the first pass: the frames before the loop and the loop once."""
        return sum(f[0] for f in self.frames + self.loop)

    def frame(self, t):
        """The frame shown t game frames after it starts."""
        for f in self.frames:
            if t < f[0]:
                return f
            t -= f[0]
        if not self.loop:
            return ([f for f in self.frames if f[0]] or self.frames)[-1]
        t %= sum(f[0] for f in self.loop)
        for f in self.loop:
            if t < f[0]:
                return f
            t -= f[0]

    def sprite(self, t):
        return self.frame(t)[1]

    def marks(self):
        """Game frames of the first pass whose frame carries a cg_type mark (what effects and the
        code wait for)."""
        out, t = [], 0
        for f in self.frames + self.loop:
            if f[3] and f[0]:
                out.append(t)
            t += f[0]
        return out

    def layer(self, t, x=0, y=0, add=0, lines=None, kind='particle', name=None):
        """A plan layer of its frame at t (for draw_layers)."""
        f = self.frame(t)
        return dict(spr=f[1], z=f[4], x=x, y=y, pal=add, sx=1, sy=1, kind=kind,
                    name=name or f'{self.g}/{self.i}', lines=lines)


def anim(who, g, i):
    return Anim(who, g, i)


def uses(who, spr):
    """[(G, I)] of the animations that show sprite `spr`: a picture's animations."""
    d = char(who).d if not isinstance(who, Char) else who.d
    return [(g, i) for g, L in enumerate(d['groups']) if L for i, o in enumerate(L)
            if o and str(o) in d['anims'] and any(f[1] & 0x7FFF == spr for f in d['anims'][str(o)][0])]


def group_sheet(who, g, scale=2, colour=0, add=0, lines=None, most=12, bg='#0b080d'):
    """Each animation of group G in a row, labelled G/I: its first pass, up to `most` frames, each
    sprite at the same height. For finding an animation by what it shows."""
    C = who if isinstance(who, Char) else char(who)
    rows = []
    for i, off in enumerate(C.d['groups'][g] if g < len(C.d['groups']) and C.d['groups'][g] else []):
        if not off:
            continue
        try:
            A = Anim(C, g, i)
        except ValueError:
            continue
        ims = [C.sprite(f[1], colour, add, lines) for f in (A.frames + A.loop)[:most] if f[0]]
        ims = [s[0].resize((s[0].width * scale, s[0].height * scale), Image.NEAREST) for s in ims if s]
        h = max([im.height for im in ims] + [16])
        row = Image.new('RGBA', (70 + sum(im.width + 6 for im in ims), h + 6), (0, 0, 0, 0))
        ImageDraw.Draw(row).text((4, 4), f'{g}/{i}', fill=(220, 212, 230, 255))
        x = 70
        for im in ims:
            row.alpha_composite(im, (x, h - im.height + 3))
            x += im.width + 6
        rows.append(row)
    rgb = tuple(int(bg.lstrip('#')[k:k + 2], 16) for k in (0, 2, 4))
    out = Image.new('RGB', (max([r.width for r in rows] + [1]), max(1, sum(r.height for r in rows))), rgb)
    y = 0
    for r in rows:
        out.paste(r, (0, y), r)
        y += r.height
    return out


def motion(x0, y0, vx=0.0, vy=0.0, ax=0.0, ay=0.0, floor=None):
    """t -> (x, y): a piece moved as the game moves a work each frame (pos += spd, then
    spd += acc), in dots, y up. floor: it stops falling there."""
    def at(t):
        x = x0 + vx * t + ax * t * (t - 1) / 2
        y = y0 + vy * t + ay * t * (t - 1) / 2
        if floor is not None and y < floor:
            y = floor
        return x, y
    return at


def keyframes(points):
    """t -> (x, y) along [(t, x, y), ...] in straight lines, held before the first and after the
    last."""
    pts = sorted(points)

    def at(t):
        if t <= pts[0][0]:
            return pts[0][1], pts[0][2]
        for (t0, x0, y0), (t1, x1, y1) in zip(pts, pts[1:]):
            if t <= t1:
                k = (t - t0) / (t1 - t0) if t1 > t0 else 1
                return x0 + (x1 - x0) * k, y0 + (y1 - y0) * k
        return pts[-1][1], pts[-1][2]
    return at


class Track:
    """One piece on a Stage: what it plays and where, a game frame at a time.

    who:    the character whose file holds the animations (a helper's or an item's too: they
            come from their maker's file).
    plays:  [(t, G, I), ...]: the animation it starts at its own frame t, as pl_char_set does;
            (G, I) alone plays from 0.
    path:   t -> (x, y) in dots, x from the stage's left edge, y up from the floor (motion(),
            keyframes()); a fixed (x, y) also does.
    start, end: the stage frames it shows on (end None: to the end). Its own t counts from start.
    path_from: the stage frame its path's t counts from (None: start). Give two tracks one path
            and one path_from, a walk and the stand that follows it, and the second carries on
            where the first stops (keyframes() holds at its last point).
    body:   True draws it through the move viewer's plan (a 'clip' pick), so a character's
            overlays and effects come with it; False draws the animation's sprite alone (helpers,
            items and pictures, which have no overlays).
    face:   'right' or 'left'; colour: 0-5 or 'LP'...; add: palette lines added; lines:
            {line: file palette} for recoloured lines (ef_line()); None, for an animation
            nothing plays, takes the lines the game's code gives its pictures (anim_lines()).
    shadow: the width in dots of a soft shadow on the floor under it, shown while it is within
            48 dots of the floor; 0 for none.
    alpha:  0 to 1, or t -> alpha. show: t -> False on frames it is hidden (the game's flickers).
    z:      drawing order on the stage: higher is in front; the same z keeps the order added.
    pick:   in place of plays, any move the viewer can show (a move list name, 'G/I', or a pick
            dict, as plan() and find() take; variant picks a variant): drawn through its plan, with
            its effects, from its frame 0.
    kinds:  which layer kinds of it to draw ('body', 'particle', 'projectile', ...; None: all the
            stage draws): {'particle', 'projectile'} draws a move's effects without the body.
    clock:  own t -> the time to show in what it plays (hold a frame, slow down, start part-way);
            None is t itself.
    adjust: (layer, own t) -> the layer changed, or None to leave it out: for anything the
            arguments above don't cover (stretch(): a beam made longer)."""

    def __init__(self, who, plays=None, path=(0, 0), start=0, end=None, body=False, face='right', colour=0,
                 add=0, lines=None, kind=None, shadow=0, alpha=1.0, show=None, z=0, name=None,
                 pick=None, variant=None, kinds=None, clock=None, adjust=None, path_from=None):
        self.C = who if isinstance(who, Char) else char(who)
        if pick is not None:
            self.pick = find(self.C.id, pick, variant)
            plays = (0, 0)
        else:
            self.pick = None
        self.kinds, self.clock, self.adjust = (set(kinds) if kinds else None), clock, adjust
        self.path_from = path_from
        self.plays = sorted([(0,) + tuple(plays)] if len(plays) == 2 and not isinstance(plays[0], (tuple, list))
                            else [tuple(p) for p in plays])
        self.path = path if callable(path) else (lambda t, p=tuple(path): p)
        self.start, self.end, self.body = start, end, body
        self.face_right = face == 'right'
        self.colour = COLOURS.get(colour, colour) if isinstance(colour, str) else colour
        self.add, self.lines, self.shadow, self.alpha, self.show, self.z = add, lines, shadow, alpha, show, z
        if lines is None and self.pick is None and len(self.plays) == 1:
            # an animation nothing plays: the lines the game's code gives its pictures (anim_lines)
            self.lines = anim_lines(self.C.id, *self.plays[0][1:], self.colour) or None
        self.kind = kind or ('body' if body else 'particle')
        self.name = name or self.C.name
        self._anims, self._plans = {}, {}

    def on(self, t):
        return t >= self.start and (self.end is None or t < self.end)

    def _play(self, k):
        """(G, I, frames since it started, frames it plays for) at own frame k."""
        cur = None
        for n, p in enumerate(self.plays):
            if p[0] <= k:
                cur = n
        if cur is None:
            return None
        t0, g, i = self.plays[cur]
        if cur + 1 < len(self.plays):
            n = self.plays[cur + 1][0] - t0
        elif self.end is not None:
            n = self.end - self.start - t0
        else:                                    # open-ended: plan it in blocks of 600 frames
            n = ((k - t0) // 600 + 1) * 600
        return g, i, k - t0, max(n, k - t0 + 1)

    def length(self):
        """The stage frame after its last: its end, or the end of its last animation's first pass
        (of its pick's plan)."""
        if self.end is not None:
            return self.end
        if self.pick is not None:
            return self.start + len(self._pick_frames())
        t0, g, i = self.plays[-1]
        if (g, i) not in self._anims:
            self._anims[(g, i)] = Anim(self.C, g, i)
        return self.start + t0 + len(self._anims[(g, i)])

    def layers(self, t):
        """Its layers at stage frame t, in dots from its feet, facing right, y up."""
        if not self.on(t):
            return []
        k = t - self.start
        if self.show and not self.show(k):
            return []
        if self.clock is not None:
            k = int(self.clock(k))
            if k < 0:
                return []
        if self.pick is not None:
            fr = self._pick_frames()
            return self._own([dict(L) for L in fr[min(k, len(fr) - 1)]['layers']], k=k)
        p = self._play(k)
        if not p:
            return []
        g, i, kk, n = p
        if self.body:
            key = (g, i, n)
            if key not in self._plans:
                self._plans[key] = plan(self.C.id, {'t': 'clip', 'gr': g, 'ix': i, 'n': n})['frames']
            fr = self._plans[key]
            return self._own([dict(L) for L in fr[min(kk, len(fr) - 1)]['layers']], k=k)
        if (g, i) not in self._anims:
            self._anims[(g, i)] = Anim(self.C, g, i)
        return self._own([self._anims[(g, i)].layer(kk, add=self.add, lines=self.lines, kind=self.kind, name=self.name)],
                         recolour=False, k=k)

    def _pick_frames(self):
        if 'pick' not in self._plans:
            self._plans['pick'] = plan(self.C.id, self.pick)['frames']
        return self._plans['pick']

    def _own(self, ls, recolour=True, k=0):
        """Its lines, palette add, kinds and adjust applied to plan layers."""
        if recolour:
            for L in ls:
                if self.lines:
                    L['lines'] = self.lines
                if self.add:
                    L['pal'] = (L.get('pal') or 0) + self.add
        if self.kinds is not None:
            ls = [L for L in ls if L.get('kind') in self.kinds]
        if self.adjust is not None:
            ls = [m for m in (self.adjust(L, k) for L in ls) if m is not None]
        return ls

    def where(self, t):
        return self.path(t - (self.start if self.path_from is None else self.path_from))

    def opacity(self, t):
        a = self.alpha(t - self.start) if callable(self.alpha) else self.alpha
        return max(0.0, min(1.0, a))

def stretch(factor, x0=0, kinds=('particle', 'projectile')):
    """A Track adjust that makes layers of these kinds `factor` times as long forward of x0 dots
    (from the feet): each moves out from x0 and is drawn that much wider, so a beam made of parts
    stays joined and reaches further."""
    def f(L, k):
        if L.get('kind') in kinds and L['x'] >= x0:
            L['x'] = x0 + (L['x'] - x0) * factor
            L['sx'] = L.get('sx', 1) * factor
        return L
    return f


class Stage:
    """A canvas that tracks play on, a game frame (60 a second) at a time.

    width, height: the canvas in pixels; floor: the canvas row of the floor (y = 0); scale:
    pixels a dot (a whole number keeps pixels sharp). x counts dots from the canvas's left edge, y
    dots up from the floor. line: a colour for a floor line, or None. kinds: which layers to draw."""

    def __init__(self, width, height, floor, scale=2, line=None, kinds=KINDS):
        self.width, self.height, self.floor, self.scale = width, height, floor, scale
        self.line, self.kinds, self.tracks = line, kinds, []
        self.cues = []

    def cue(self, t, sound, db=0.0, pan=0.0):
        """A sound (tools/sounds.py Sound, or float samples at its RATE) from stage frame t, db
        louder or quieter, panned -1..1 (sounds.screen_pan(x, width) pans as the game does)."""
        self.cues.append((t, sound, db, pan))
        return self

    def mix(self, t0=0, t1=None):
        """Its cues from stage frame t0 to t1, as a tools/sounds.py Mix that starts at t0."""
        import sounds
        t1 = len(self) if t1 is None else t1
        m = sounds.Mix((t1 - t0) / 60)
        for t, snd, db, pan in self.cues:
            if t0 <= t < t1:
                m.add((t - t0) / 60, snd, db=db, pan=pan)
        return m

    def add(self, *tracks):
        self.tracks.extend(tracks)
        return tracks[0] if len(tracks) == 1 else tracks

    def __len__(self):
        """The last frame any track shows on, plus one (an open-ended track: to the end of its last
        animation's first pass)."""
        return max([T.length() for T in self.tracks] + [0])

    def px(self, x, y):
        """A point in dots -> canvas pixels."""
        return x * self.scale, self.floor - y * self.scale

    def _shadow(self, T, t):
        x, y = T.where(t)
        if not T.shadow or y > 48:
            return None
        a = T.opacity(t) * (1 - max(0.0, y) / 48)
        s = self.scale
        cx, cy = self.px(x, 0)
        rx, ry = T.shadow * s / 2, 2.8 * s
        sh = Image.new('L', (self.width, self.height), 0)
        ImageDraw.Draw(sh).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=round(120 * a))
        return sh.filter(ImageFilter.GaussianBlur(1.6 * s))

    def frame(self, t, bg=None):
        """Stage frame t as an RGBA picture (transparent unless bg)."""
        rgb = (tuple(int(bg.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)) if isinstance(bg, str) else tuple(bg)) if bg else None
        f = Image.new('RGBA', (self.width, self.height), rgb + (255,) if rgb else (0, 0, 0, 0))
        if self.line:
            ImageDraw.Draw(f).line([(0, self.floor + 1), (self.width, self.floor + 1)], fill=self.line, width=2)
        live = [T for T in self.tracks if T.on(t)]
        sh = [m for m in (self._shadow(T, t) for T in live) if m]
        if sh:
            m = sh[0]
            for o in sh[1:]:
                m = ImageChops.lighter(m, o)
            black = Image.new('RGBA', f.size, (0, 0, 0, 255))
            black.putalpha(m)
            f.alpha_composite(black)
        for T in sorted(live, key=lambda T: T.z):
            ls = T.layers(t)
            if not ls:
                continue
            x, y = T.where(t)
            ox, oy = self.px(x, y)
            a = T.opacity(t)
            for im, (l, tp) in draw_layers(T.C, ls, T.colour, self.scale, T.face_right, self.kinds):
                if a < 1:
                    im = im.copy()
                    im.putalpha(im.getchannel('A').point(lambda v: round(v * a)))
                _paste(f, im, round(ox + l), round(oy + tp))
        return f

    def frames(self, t0=0, t1=None, step=2, bg=None):
        """Every `step`-th stage frame from t0 to t1 (2: 30 a second)."""
        for t in range(t0, len(self) if t1 is None else t1, step):
            yield self.frame(t, bg)

    def save(self, path, t0=0, t1=None, step=2, bg=None, audio=None):
        """By extension: .mp4 (needs ffmpeg; over bg, black by default), .gif, .png (one frame,
        t0), or a folder of PNGs 0000.png on (transparent unless bg), at 60/step a second. audio
        (an .mp4 only): a WAV or a tools/sounds.py Mix, from t0, put under the picture; without
        it, the stage's own cues (cue()) are."""
        path = Path(path)
        fps = 60 / step
        if audio is None and self.cues and path.suffix.lower() == '.mp4':
            audio = self.mix(t0, len(self) if t1 is None else t1)      # its own cues
        if audio is not None and path.suffix.lower() == '.mp4':
            import sounds
            pic = path.with_name(path.stem + '.picture.mp4')
            self.save(pic, t0, t1, step, bg)
            sounds.mux(pic, audio, path)
            pic.unlink()
            return
        if path.suffix.lower() == '.png':
            self.frame(t0, bg).save(path)
        elif path.suffix.lower() == '.mp4':
            ff = shutil.which('ffmpeg')
            if not ff:
                raise SystemExit('ffmpeg is needed for .mp4')
            p = subprocess.Popen([ff, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba',
                                  '-s', f'{self.width}x{self.height}', '-r', f'{fps:g}', '-i', '-',
                                  '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2', '-pix_fmt', 'yuv420p', '-c:v', 'libx264',
                                  '-crf', '16', str(path)], stdin=subprocess.PIPE)
            for f in self.frames(t0, t1, step, bg or '#000000'):
                p.stdin.write(f.tobytes())
            p.stdin.close()
            p.wait()
        elif path.suffix.lower() == '.gif':
            fr = list(self.frames(t0, t1, step, bg))
            fr[0].save(path, save_all=True, append_images=fr[1:], duration=round(1000 / fps), loop=0, disposal=2)
        else:
            path.mkdir(parents=True, exist_ok=True)
            for n, f in enumerate(self.frames(t0, t1, step, bg)):
                f.save(path / f'{n:04d}.png')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('character', nargs='?')
    ap.add_argument('move', nargs='?', help="a move list name (part of it will do), 'catalogue: NAME', "
                                            "'showcase: NAME', or G/I")
    ap.add_argument('--anim', help='animation G/I (instead of a move name)')
    ap.add_argument('--variant', help="a move's variant, by label or number")
    ap.add_argument('--list', action='store_true', help='list what can be picked')
    ap.add_argument('--group', type=int, help="a sheet of every animation in group G (-o the PNG), to find one by what it shows")
    ap.add_argument('--scene', nargs=2, metavar=('ATTACK', 'DEFENCE'),
                    help="a wake-up explorer scene, Magneto's attack against Ryu's defence (ids or names: --scenes)")
    ap.add_argument('--scenes', action='store_true', help="list the explorer's attacks and defences")
    ap.add_argument('--no-tr', action='store_true', help='a scene without True Reversals (the original game)')
    ap.add_argument('-o', '--out', help='.gif .webp .mp4 .png (a sheet, or one frame with --frame) or a folder')
    ap.add_argument('--sheet', help='a PNG sheet of the frames')
    ap.add_argument('--every', type=int, default=1, help='every N-th game frame (sheets, GIFs)')
    ap.add_argument('--frame', type=int, help='one game frame only')
    ap.add_argument('--colour', '--color', default='LP', help='LP LK HP HK A1 A2 or 0-5')
    ap.add_argument('--scale', type=float, default=2)
    ap.add_argument('--face', choices=('right', 'left'), default='right')
    ap.add_argument('--no-projectiles', action='store_true')
    ap.add_argument('--no-particles', action='store_true')
    ap.add_argument('--body-only', action='store_true', help='the body sprite alone, no overlays or effects: NOT what the game draws')
    ap.add_argument('--bounds', default=','.join(map(str, STAGE)),
                    help="the window: back,up,forward,down in dots from the feet, or 'all'")
    ap.add_argument('--bg', default='#0b080d', help="background for GIF/MP4/sheets, or 'none'")
    a = ap.parse_args()
    for f in (sys.stdout, sys.stderr):          # the inputs' arrows, the assists' α β γ
        if hasattr(f, 'reconfigure'):
            f.reconfigure(encoding='utf-8', errors='replace')
    if a.scenes:
        S = scenes()
        print('attacks (Magneto):')
        for o in S['attacks']:
            print(f'  {o["id"]:8} {o["name"]}')
        print('defences (Ryu):')
        for o in S['defences']:
            print(f'  {o["id"]:8} {o["name"]}')
        return
    bg = None if a.bg == 'none' else a.bg
    if a.scene:
        kinds = tuple(k for k in KINDS if not ((k == 'projectile' and a.no_projectiles) or (k == 'particle' and a.no_particles)))
        clip = scene(*a.scene, tr=not a.no_tr, scale=a.scale, kinds=kinds, bg=bg or '#0b080d')
        print(f'{clip.plan["name"]}: {clip.plan["verdict"]}; {len(clip)} game frames, Ryu free from frame '
              f'{clip.plan["free"]}, {clip.frames[0].width}x{clip.frames[0].height}')
        if a.frame is not None:
            clip.frames[a.frame].save(a.out or f'scene_{a.frame}.png')
            return
        if a.sheet:
            clip.sheet(every=a.every, bg=bg or '#0b080d').save(a.sheet)
        if a.out:
            clip.save(a.out, bg=bg, every=a.every)
        return
    if not a.character:
        ap.error('name a character (or --scene, --scenes)')
    cid = char_id(a.character)
    if a.list:
        L = moves(cid)
        print(f'{L["name"]} (id {cid}, 0x{cid:02X})')
        for m in L['moves']:
            v = f'  variants: {", ".join(m["variants"])}' if m['variants'] else ''
            print(f'  {m["section"]:18} {m["name"]}  [{m["input"] or ""}]{v}')
        for g in L['groups']:
            print(f'  catalogue: {g["name"]}: ' + '; '.join(it['name'] for it in g['items']))
        for s in L['showcases']:
            print(f'  showcase: {s["name"]}')
        return
    if a.group is not None:
        col = COLOURS.get(a.colour.upper(), None) if not a.colour.isdigit() else int(a.colour)
        out = a.out or f'{cid:02X}_group{a.group}.png'
        group_sheet(cid, a.group, scale=max(1, int(a.scale)), colour=col or 0, bg=a.bg if a.bg != 'none' else '#0b080d').save(out)
        print('wrote', out)
        return
    move = a.anim or a.move
    if not move:
        ap.error('name a move, or --anim G/I, or --list')
    kinds = ('body',) if a.body_only else tuple(k for k in KINDS if not (
        (k == 'projectile' and a.no_projectiles) or (k == 'particle' and a.no_particles)))
    bounds = None if a.bounds == 'all' else tuple(float(v) for v in a.bounds.split(','))
    clip = render(cid, move, a.variant, a.colour, a.scale, a.face, kinds, overlays=not a.body_only, bounds=bounds)
    bg = None if a.bg == 'none' else a.bg
    print(f'{clip.plan["name"]}: {len(clip)} game frames, {clip.frames[0].width}x{clip.frames[0].height}, '
          f'feet at {clip.feet}')
    if a.frame is not None:
        f = clip.frames[a.frame]
        if bg:
            f = clip.on(bg)[a.frame]
        f.save(a.out or f'{cid:02X}_{a.frame}.png')
        return
    if a.sheet:
        clip.sheet(every=a.every, bg=bg or '#0b080d').save(a.sheet)
    if a.out:
        clip.save(a.out, bg=bg, every=a.every)


if __name__ == '__main__':
    main()
