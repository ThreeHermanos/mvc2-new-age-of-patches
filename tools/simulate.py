"""Game situations as animations with sound: the wake-up explorer's scenes, played by the game's
contact rules (web/src/design/hitsim.ts, the same code the site runs), drawn with tools/sprites.py
and tools/hit_marks.py, given their sounds with tools/sounds.py, and scored frame by frame against
the game itself (a Flycast trace of the same cell). See docs/media-simulation.md.

  python tools/simulate.py meaty sg --no-tr -o meaty.mp4          a cell, drawn, with its sound
  python tools/simulate.py meaty sg --no-tr --call -o meaty.mp4   with Ryu's assist call
  python tools/simulate.py meaty sg --no-tr --score               scored against its trace
  python tools/simulate.py meaty sg --no-tr --side-by-side OUT.mp4 [--before DUMP]
  python tools/simulate.py --dump DIR                             every cell's scene, as JSON

As a library:

  import simulate as M
  G = M.explorer('meaty', 'sg', tr=False)             # the explorer's scene (the site's rules)
  B = M.load('build/sim/before/scene_meaty_sg.json')  # a scene dumped by --dump
  T = M.from_trace(M.trace_path('meaty', 'sg', False, False), G)   # the game, on G's frames
  M.compare(G, T)                                     # body sprite match and place error
  M.save(G, 'g.mp4')                                  # drawn, with its sound
  M.overlaps(G)                                       # bodies overlapping, which the game forbids

A scene's state, for each actor a frame (or None): the animation g/i, the game frame into it
(e), the body sprite shown, the feet's place in dots (x across from the middle of the floor, y
up) and the facing. A scene from the explorer also keeps its plan: each frame's layers, its
sparks (with the hit record's mark) and its contacts. Everything drawn or heard is the game's:
keep what this writes out of the repo.
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import sounds as A  # noqa: E402
import sprites as S  # noqa: E402
import hit_marks as HM  # noqa: E402

DOT_X, DOT_Y = 3 / 5, 7 / 15          # dots a game unit, across and up (docs/sprite-rendering.md)
# sound.c hit_se_tbl: a hit record's hit_se (byte 0x0D) -> the common sound dm_se_req asks for
# (read from 1ST_READ.BIN by tools/game_tables.py)
HIT_SE = json.loads((ROOT / 'web' / 'src' / 'design' / 'game_tables.json').read_text())['hit_se_tbl']
GUARD_SE = 37                          # pl_dmg.c guard_mark_set (38 for a metal character)
HIT_VOICES = (42, 43)                  # dm_se_req: voice_req( victim, 42 ), ( victim, 43 )
FOOTAGE_LAG = 1                        # a Flycast clip shows a game frame's state one frame later
MARK_DELAY = 1                         # a mark shows the frame after its contact (hitsim.ts MARK_DELAY)
TRACES = ROOT / 'build' / 'sim'
SIDE_KEYS = {'Ryu': 'r', 'Magneto': 'm', 'Psylocke': 'p', 'Captain Commando': 'c'}


@lru_cache(None)
def _anim(cid, g, i):
    return S.anim(cid, g, i)


def cells():
    """Every cell of the explorer's main matrix the traces cover: (attack, defence, tr, call)."""
    m = json.loads((ROOT / 'tests' / 'autotest' / 'wakeup_matrix.json').read_text(encoding='utf-8'))
    return [(c['a'], c['d'], c['tr'], bool(c.get('call'))) for c in m['cells'] if not (c['tr'] and c['d'] != 'srk')]


def stem(a, d, tr, call):
    return f'{a}_{d}' + ('_tr' if tr else '') + ('_call' if call else '')


def trace_path(a, d, tr, call):
    return TRACES / f'trace_{stem(a, d, tr, call)}.json'


# ---- scenes -----------------------------------------------------------------------------------

class Scene:
    """Actors ({id, name, colour, front}) with a state a frame each; free: the frame that is Ryu's
    frame 1; plan: the explorer's scene it came from (None for a trace); sounds: [(frame, Sound, x)]."""

    def __init__(self, name, actors, states, free, view, plan=None, sounds=()):
        self.name, self.actors, self.states, self.free, self.view = name, actors, states, free, view
        self.plan, self.sounds, self.notes = plan, list(sounds), []

    def __len__(self):
        return max(len(s) for s in self.states)

    def actor(self, name):
        return next((k for k, a in enumerate(self.actors) if a['name'].lower() == name.lower()), None)


def _from_plan(P):
    actors = [{k: a[k] for k in ('id', 'name', 'colour', 'front')} for a in P['actors']]
    states = []
    for k, a in enumerate(actors):
        col = []
        for t, pose in enumerate(P['poses'][k]):
            body = next((it for it in P['frames'][t] if it['a'] == k and it['kind'] == 'body'
                         and it['name'] == a['name']), None)
            if pose is None or body is None:
                col.append(None)
                continue
            g, i, e, x, y, face = pose
            col.append({'g': g, 'i': i, 'e': e, 'spr': body['spr'] & 0x7FFF, 'x': x, 'y': y, 'face': face})
        states.append(col)
    sc = Scene(P['name'], actors, states, P['free'], P['view'], P)
    sc.sounds = plan_sounds(sc)
    return sc


def explorer(attack, defence, tr=True, call=False):
    """The explorer's scene as the site plays it (engine.ts sceneOf, hitsim.ts's rules)."""
    q = {'a': S._scene_id('attacks', attack), 'd': S._scene_id('defences', defence), 'tr': bool(tr), 'call': bool(call)}
    return _from_plan(S._node('scene', json.dumps(q)))


def pair(att, defender, attack, defence, tr=False, own=False):
    """An any-pair cell as the site plays it (pairscene.ts, played by pairplay.ts): att sets up against
    defender (names or ids), attack and defence the matrix's column and row ids (allchars.ts: 'meaty',
    'tjf', ...; 'sg', 'cg', ...). own: attack is one of the attacker's own setups (ownsets.ts: 'flyhi',
    'proj', ...)."""
    q = {'att': S.char_id(att), 'def': S.char_id(defender), 'a': attack, 'd': defence, 'tr': bool(tr), 'own': bool(own)}
    return _from_plan(S._node('pair', json.dumps(q)))


def load(path):
    """A scene dumped by --dump (sprite_plan.ts's scene output)."""
    return _from_plan(json.loads(Path(path).read_text(encoding='utf-8')))


def second_cells():
    """[(state, Magneto's choice, Ryu's)]: every cell of every second step (wakeup2.json)"""
    W2 = json.loads((ROOT / 'web' / 'src' / 'design' / 'wakeup2.json').read_text(encoding='utf-8'))
    return [(st, m, r) for st, S in W2['states'].items() for m in S['mags'] for r in S['ryus'] if r in S['cells'].get(m, {})]


def second_scenes(which=None):
    """Yields ((state, m, r), scene JSON): the second step played by the simulation from the end of
    its first level (web/src/design/secondsim.ts), the two as one clip. which: a list of
    (state, m, r) or of dicts {st, m, r, d0, tr} (d0: the explorer cell's defence)"""
    todo = which or second_cells()
    S._bundle()
    for k in range(0, len(todo), 22):
        batch = todo[k:k + 22]
        qs = [q if isinstance(q, dict) else {'st': q[0], 'm': q[1], 'r': q[2]} for q in batch]
        r = subprocess.run(['node', str(S.PLAN_JS), str(S.DOCS), 'secondset', json.dumps(qs)], capture_output=True,
                           text=True, encoding='utf-8')
        if r.returncode:
            raise SystemExit(r.stderr.strip()[:2000])
        yield from zip(batch, json.loads(r.stdout))


def scenes(which=None, whole=False):
    """Yields (cell, scene JSON) for every cell (or those in which), as the explorer plays them;
    whole: played to the end, past the first decision (where a first-level scene stops).
    scenes('second', ...) is second_scenes(...)"""
    if which == 'second':
        yield from second_scenes(whole or None)
        return
    todo = which or cells()
    S._bundle()
    for k in range(0, len(todo), 22):
        batch = todo[k:k + 22]
        qs = [{'a': a, 'd': d, 'tr': tr, 'call': call, 'whole': whole} for a, d, tr, call in batch]
        r = subprocess.run(['node', str(S.PLAN_JS), str(S.DOCS), 'sceneset', json.dumps(qs)], capture_output=True,
                           text=True, encoding='utf-8')
        if r.returncode:
            raise SystemExit(r.stderr.strip()[:2000])
        yield from zip(batch, json.loads(r.stdout))


def dump(out, which=None):
    """Every cell's scene (or those in which) as JSON in out: scene_<cell>.json."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for c, P in scenes(which):
        (out / f'scene_{stem(*c)}.json').write_text(json.dumps(P), encoding='utf-8')


# ---- sounds -----------------------------------------------------------------------------------

def plan_sounds(sc):
    """A scene's sounds: each contact's (a hit's hit_se_tbl[hit_se] and the victim's voices 42 and
    43, a guard's sound 37) and each animation frame's own (cg_se) on the frame it starts."""
    out = []
    for ct in sc.plan.get('contacts', []):
        sp = next((s for s in sc.plan['sparks'] if s['at'] == ct['at'] + MARK_DELAY), None)
        x = sp['x'] if sp else 0
        if ct['kind'] == 'guard':
            out.append((ct['at'], A.se(GUARD_SE), x))
        elif ct['kind'] == 'hit' and ct['rec'] is not None:
            if ct['se'] < len(HIT_SE) and HIT_SE[ct['se']] != 0xff:
                out.append((ct['at'], A.se(HIT_SE[ct['se']]), x))
            for v in HIT_VOICES:
                try:
                    out.append((ct['at'], A.voice(sc.actors[ct['def']]['id'], v), x))
                except Exception:
                    pass
    for k, a in enumerate(sc.actors):
        prev = None
        for T, st in enumerate(sc.states[k]):
            if st is None:
                prev = None
                continue
            an = _anim(a['id'], st['g'], st['i'])
            chain = an.frames + an.loop
            t, idx = 0, None
            for n, f in enumerate(chain):
                if t == st['e'] and f[0]:
                    idx = n
                    break
                t += f[0]
                if t > st['e']:
                    break
            key = (st['g'], st['i'], st['e'])
            if idx is not None and key != prev and chain[idx][5]:
                s = A.cg_sound(a['id'], chain[idx][5])
                if s is not None:
                    out.append((T, s, st['x']))
            prev = key
    return out


# ---- the game, from a Flycast trace ----------------------------------------------------------

def _trace_frames(path):
    t = json.loads(Path(path).read_text(encoding='utf-8'))
    rows, f1 = t['rows'], t['f1']
    cur, out, i = {}, {}, 0
    vs = [r[0] for r in rows]
    for v in range(min(vs), max(vs) + 1):
        while i < len(rows) and rows[i][0] <= v:
            cur.update(rows[i][2])
            i += 1
        out[v - f1] = dict(cur)
    return t, out


def from_trace(path, like, total=None, anchor='start'):
    """A Flycast trace (tests/autotest/test_sim_trace.py) as a scene on `like`'s frames (its frame
    `free` is the trace's frame 1) and places, with `like`'s actors. One shift puts every fighter
    of the trace on `like`'s places: Ryu's feet where `like` has them on the first frame both show
    him (anchor 'start': before any contact or push, so a push later moves no one's score but the
    pushed fighter's), or on frame 1 (anchor 'frame1': the motion measurements, measure_motion.py).
    e is counted as the game counts it: on through every frame but the hit stop's, then set to the
    frame whose sprite the game shows."""
    t, fr = _trace_frames(path)
    ryu = like.actor('Ryu')
    T0 = like.free
    if anchor == 'start':
        T0 = next((T for T in range(len(like.states[ryu])) if like.states[ryu][T] is not None
                   and (fr.get(T - like.free) or {}).get('r_be', 1) and 'r_x' in (fr.get(T - like.free) or {})), like.free)
    x_off = like.states[ryu][T0]['x'] - fr[T0 - like.free]['r_x'] * DOT_X
    total = total or len(like)
    states, misses = [], 0
    for a in like.actors:
        p = SIDE_KEYS.get(a['name'])
        col, prev = [], None
        for T in range(total):
            d = fr.get(T - like.free)
            if p is None or d is None or not d.get(p + '_be', 1):
                col.append(None)
                prev = None
                continue
            g, i, spr, hs = d[p + '_g'], d[p + '_i'], d[p + '_spr'] & 0x7FFF, d[p + '_hs']
            try:
                an = _anim(a['id'], g, i)
            except ValueError:
                col.append(None)
                prev = None
                continue
            e = prev['e'] + (1 if hs == 0 or spr != prev['spr'] else 0) if prev and (prev['g'], prev['i']) == (g, i) else 0
            if an.sprite(e) != spr:
                cands = [k for k in range(len(an) + sum(f[0] for f in an.loop) * 2 + 1) if an.sprite(k) == spr]
                if cands:
                    e = min(cands, key=lambda k: (abs(k - e), -k))
                else:
                    misses += 1
            st = {'g': g, 'i': i, 'e': e, 'spr': spr, 'x': d[p + '_x'] * DOT_X + x_off, 'y': d[p + '_y'] * DOT_Y,
                  'face': 1 if d[p + '_dd'] else -1, 'hs': hs}
            col.append(st)
            prev = st
        states.append(col)
    sc = Scene('Flycast: ' + like.name, like.actors, states, like.free, like.view)
    sc.trace, sc.misses = t, misses
    return sc


# ---- scoring ------------------------------------------------------------------------------------

def compare(sc, truth, lo=None, hi=None):
    """Per actor: frames compared, body sprite match (%), mean and largest place error (dots),
    over the frames both show (lo..hi relative to frame 1 when given)."""
    out = {}
    for a in truth.actors:
        k, kt = sc.actor(a['name']), truth.actor(a['name'])
        if k is None:
            continue
        n = same = 0
        errs = []
        for T in range(min(len(sc), len(truth))):
            f = T - sc.free
            if lo is not None and f < lo or hi is not None and f > hi:
                continue
            s, g = sc.states[k][T] if T < len(sc.states[k]) else None, truth.states[kt][T]
            if s is None or g is None:
                continue
            n += 1
            same += s['spr'] == g['spr']
            errs.append(math.hypot(s['x'] - g['x'], s['y'] - g['y']))
        if n:
            out[a['name']] = {'frames': n, 'sprite': round(100 * same / n, 1),
                              'mean': round(sum(errs) / n, 1), 'max': round(max(errs), 1)}
    for name, bad in discontinuities(sc, truth, lo, hi).items():
        if name in out:
            out[name]['jumps'] = len(bad)
    return out


JUMP = 10      # dots between two frames beyond which a move is a jump
NEAR = 2       # frames either side in which the game's own jump or restart explains one


def _fastest():
    """Per animation (g, i), the most dots the game moves a fighter in one frame of it, from the
    measured paths (web/src/design/measured_motion.json): a move that fast is the game's own."""
    path = ROOT / 'web' / 'src' / 'design' / 'measured_motion.json'
    if not path.exists():
        return {}
    out = {}
    for table in json.loads(path.read_text(encoding='utf-8')).get('paths', {}).values():
        for key, rows in table.items():
            g, i = map(int, key.split('/')[:2])   # (a move's '/dash' path counts for the move)
            for r0, r1 in zip(rows, rows[1:]):
                out[g, i] = max(out.get((g, i), 0), math.hypot(r1[0] - r0[0], r1[1] - r0[1]))
    return out


FASTEST = _fastest()


def jumps(sc, limit=JUMP):
    """Per actor name, the frames where the actor's place jumps more than `limit` dots from the
    frame before (or than the game's fastest frame of that animation, FASTEST, and a dot), or its
    animation starts over (the same animation, an earlier frame): [(T, kind, dots)], kind 'move'
    or 'restart'."""
    out = {}
    for k, a in enumerate(sc.actors):
        js, prev = [], None
        for T, st in enumerate(sc.states[k]):
            if st is not None and prev is not None:
                d = math.hypot(st['x'] - prev['x'], st['y'] - prev['y'])
                if d > max(limit, FASTEST.get((st['g'], st['i']), 0) + 1):
                    js.append((T, 'move', round(d, 1)))
                if (st['g'], st['i']) == (prev['g'], prev['i']) and st['e'] < prev['e']:
                    js.append((T, 'restart', 0))
            prev = st
        out[a['name']] = js
    return out


def discontinuities(sc, truth, lo=None, hi=None, limit=JUMP):
    """The jumps and restarts of sc (jumps()) the game doesn't show: a move with no move of the same
    fighter in the trace within NEAR frames, a restart with no restart or change of animation there.
    Frames past the trace count too (the scene's ends and holds). {name: [(frame from 1, kind,
    dots)]}."""
    tj = jumps(truth, limit)
    out = {}
    for name, js in jumps(sc, limit).items():
        kt = truth.actor(name)
        why = set()
        if kt is not None:
            for T, kind, _ in tj.get(name, []):
                why |= {(T + j, kind) for j in range(-NEAR, NEAR + 1)}
            col = truth.states[kt]
            for T in range(1, len(col)):
                if col[T] and col[T - 1] and (col[T]['g'], col[T]['i']) != (col[T - 1]['g'], col[T - 1]['i']):
                    why |= {(T + j, 'restart') for j in range(-NEAR, NEAR + 1)}
        bad = [(T - sc.free + 1, kind, d) for T, kind, d in js if (T, kind) not in why
               and (lo is None or T - sc.free >= lo) and (hi is None or T - sc.free <= hi)]
        if bad:
            out[name] = bad
    return out


def score(sc, truth, lo=None, hi=None):
    """One figure pair for a scene: (body sprite match %, mean place error), over every actor's
    frames together."""
    c = compare(sc, truth, lo, hi)
    n = sum(v['frames'] for v in c.values())
    if not n:
        return None
    return (round(sum(v['sprite'] * v['frames'] for v in c.values()) / n, 1),
            round(sum(v['mean'] * v['frames'] for v in c.values()) / n, 1))


# ---- position rules ---------------------------------------------------------------------------

SIDES = {'Ryu': 0, 'Captain Commando': 0, 'Magneto': 1, 'Psylocke': 1}   # Ryu's side, Magneto's
STAND, CROUCH, AIR, DOWN = range(4)    # pl_stance; the push boxes come in this order (push.ts)


@lru_cache(None)
def push_boxes(cid):
    """A character's push boxes, standing, crouching, in the air, down: [centre x, half width,
    centre y, half height] each, dots, y up (hit_box_tbl[PUSH_BOX + pl_stance])."""
    return S._node(cid, 'pushboxes')


def stance(g, i, y):
    """The stance a pose stands for (push.ts stanceOf)."""
    if y > 0.5 or g in (6, 12):
        return AIR
    if g == 13 and 26 <= i <= 31:
        return DOWN
    if g in (3, 9, 10) or g == 5 and i >= 4 or g == 13 and 6 <= i <= 8:
        return CROUCH
    return STAND


def push_box(cid, st):
    """A state's push box: (centre x, half width, centre y, half height), dots, y up, or None."""
    b = push_boxes(cid)[stance(st['g'], st['i'], st['y'])]
    if not b:
        return None
    cx, w, cy, h = b
    return (st['x'] - cx if st['face'] > 0 else st['x'] + cx, w, st['y'] + cy, h)


def overlaps(sc, lo=None, hi=None, slack=0.5):
    """Frames where two fighters of opposite sides overlap their push boxes, which the game never
    lets them do (pl_push, push.ts) unless one throws or is thrown (15/x, 16/x), an assist hops off
    the screen (24/2), or both are in a hit stop: [(frame from 1, name, name, dots of overlap)]. For a scene
    from the explorer, a trace, or anything with states."""
    out = []
    for T in range(len(sc)):
        f = T - sc.free + 1
        if lo is not None and f < lo or hi is not None and f > hi:
            continue
        here = []
        for k, a in enumerate(sc.actors):
            st = sc.states[k][T] if T < len(sc.states[k]) else None
            side = SIDES.get(a['name'])
            if st is None or side is None or st['g'] in (15, 16) or (st['g'], st['i']) == (24, 2):
                continue
            b = push_box(a['id'], st)
            if b:
                here.append((a['name'], side, b, st.get('hs', 0)))
        for n, (na, sa, ba, ha) in enumerate(here):
            for nb, sb, bb, hb in here[n + 1:]:
                if sa == sb or ha and hb:
                    continue
                ov = ba[1] + bb[1] - abs(ba[0] - bb[0])
                if ov > slack and abs(ba[2] - bb[2]) <= ba[3] + bb[3]:
                    out.append((f, na, nb, round(ov, 1)))
    return out


# ---- drawing ------------------------------------------------------------------------------------

@lru_cache(None)
def _clip(cid, g, i, n, hold):
    return S.plan(cid, {'t': 'clip', 'gr': g, 'ix': i, 'n': n, 'hold': hold})['frames']


def _floor(sc, scale, bg, size=None, floor=None, band=True, half=False, shift=(0, 0)):
    """The canvas: the scene's view (or `size` (w, h) pixels with the middle of the floor at the
    centre and the floor on row `floor`), filled with bg (None: transparent), with the floor band
    unless band is False; half: at half brightness (a hyper combo's stop). -> (picture, x of the
    floor's middle, row of the floor)."""
    V = sc.view
    if size:
        W, H = size
        ox, oy = W / 2, floor if floor is not None else H - 40
    else:
        W, H = round((V['x1'] - V['x0']) * scale), round((V['y1'] - V['y0']) * scale)
        ox, oy = -V['x0'] * scale, -V['y0'] * scale
    # the view follows the game's camera: shift, in dots (across, up; sprites.view_shift)
    ox, oy = ox - shift[0] * scale, oy + shift[1] * scale
    h = (lambda c: tuple(v >> 1 for v in c)) if half else (lambda c: c)
    fill = (0, 0, 0, 0) if bg is None else h(tuple(int(bg.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4))) + (255,)
    f = Image.new('RGBA', (W, H), fill)
    if band:
        d = ImageDraw.Draw(f)
        # (the camera risen far enough leaves the floor below the view)
        if oy + 2 * scale < H:
            d.rectangle((0, oy + 2 * scale, W, H), fill=h((26, 20, 32)))
        if oy < H:
            d.rectangle((0, oy, W, min(H, oy + 2 * scale - 1)), fill=h((42, 33, 51)))
    return f, ox, oy


def frame(sc, T, scale=2, bg='#0b080d', size=None, floor=None, band=True):
    """Frame T of a scene: an explorer scene as its plan draws it (sprites.scene), a trace by its
    states, each body with its overlays. bg None is transparent; size, floor and band as _floor
    takes them (the how-to cards: size (1920, 1080), floor 1040, scale 3, band False)."""
    # a hyper combo's stop (the plan's dim): the stage at half brightness, the other side dim
    f, ox, oy = _floor(sc, scale, bg, size, floor, band, sc.plan is not None and S.stopped(sc.plan, T),
                       S.view_shift(sc.plan, T) if sc.plan is not None else (0, 0))
    if sc.plan is not None:
        # past its end a scene holds its last frame
        if sc.plan['frames']:
            for it in sc.plan['frames'][min(T, len(sc.plan['frames']) - 1)]:
                a = sc.actors[it['a']]
                for im, (x, y) in S.draw_layers(S.char(a['id']), [it], a['colour'], scale, it['face'] > 0):
                    if it['white']:
                        im = Image.merge('RGBA', (*Image.new('RGB', im.size, (255, 255, 255)).split(), im.getchannel('A')))
                    elif it.get('dim'):
                        im = S.dim(im)
                    px, py = round(ox + it['fx'] * scale) + x, round(oy - it['fy'] * scale) + y
                    if it['glow']:
                        g = Image.merge('RGBA', (*Image.new('RGB', im.size, (125, 207, 255)).split(),
                                                 im.getchannel('A').filter(ImageFilter.GaussianBlur(5 * scale / 2))))
                        S._paste(f, g, px, py)
                    S._paste(f, im, px, py)
        for sp in sc.plan['sparks']:
            e = T - sp['at']
            n = HM.frames(sp['kind'], sp.get('mark', 0)) if sp['kind'] in ('hit', 'guard') else sp['n']
            if 0 <= e < n:
                S._spark(f, ox + sp['x'] * scale, oy - sp['y'] * scale, e, n, sp['kind'], scale,
                         sp.get('mark', 0), _defender_faces_right(sc, sp))
        return f
    order = sorted(range(len(sc.actors)), key=lambda k: bool(sc.actors[k].get('front')))
    for k in order:
        st = sc.states[k][T] if T < len(sc.states[k]) else None
        if st is None:
            continue
        a = sc.actors[k]
        fr = _clip(a['id'], st['g'], st['i'], st['e'] + 1, False)
        for im, (x, y) in S.draw_layers(S.char(a['id']), fr[st['e']]['layers'], a['colour'], scale, st['face'] > 0):
            S._paste(f, im, round(ox + st['x'] * scale) + x, round(oy - st['y'] * scale) + y)
    return f


def _defender_faces_right(sc, sp):
    """The side the fighter a spark lands on faces (it turns the guard mark): the contact's
    defender, else the fighter nearest the spark in hit or guard stun, as design/marks.ts picks."""
    ct = next((c for c in sc.plan.get('contacts', []) if c['at'] == sp['at'] - MARK_DELAY and c['kind'] == sp['kind']), None)
    ks = [ct['def']] if ct else sorted(range(len(sc.actors)), key=lambda k: abs((sc.states[k][sp['at']] or {'x': 1e9})['x'] - sp['x'])
                                       if sp['at'] < len(sc.states[k]) else 1e9)
    for k in ks:
        st = sc.states[k][sp['at']] if sp['at'] < len(sc.states[k]) else None
        if st is not None and (ct or st['g'] in (5, 13)):
            return st['face'] > 0
    return True


def mix(sc, seconds=None, start=0):
    m = A.Mix(seconds if seconds is not None else (len(sc) - start) / 60 + 1)
    for T, s, x in sc.sounds:
        m.at_frame(T - start, s, db=-6, pan=A.screen_pan(320 + x))
    return m


def save(sc, out, scale=2, sound=True):
    clip = S.Clip([frame(sc, T, scale) for T in range(len(sc))], (0, 0), None, scale)
    out = Path(out)
    if not sound or not sc.sounds:
        clip.save(out)
        return out
    tmp = out.with_suffix('.picture.mp4')
    clip.save(tmp)
    _mux(tmp, mix(sc, len(sc) / 60), out)
    return out


# ---- audio and files ----------------------------------------------------------------------------

CEILING_DB = -1.0           # the loudest a mix's (4x oversampled) peak may be, dBTP
LOUDNESS_LUFS = -17.6       # the house target, integrated, for videos with music


def true_peak(samples):
    """A stereo mix's peak, 4x oversampled (dBTP)."""
    x = np.asarray(samples, np.float64)
    if not len(x):
        return -120.0
    n = len(x)
    up = np.fft.irfft(np.fft.rfft(x, axis=0), n=4 * n, axis=0) * 4      # band-limited, 4x
    return 20 * math.log10(max(1e-6, float(max(np.abs(up).max(), np.abs(x).max()))))


def master(m, ceiling=CEILING_DB):
    """A sounds.Mix brought down, as a whole, so its true peak is at most `ceiling` dBTP (a mix
    already under it is left as it is)."""
    tp = true_peak(m.samples)
    if tp > ceiling:
        m.samples *= 10 ** ((ceiling - tp) / 20)
    return m


def loudness(path):
    """A file's integrated loudness (LUFS) and true peak (dBTP), by ffmpeg's EBU R128 meter."""
    r = subprocess.run([shutil.which('ffmpeg'), '-hide_banner', '-nostats', '-i', str(path), '-filter_complex',
                        'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True, encoding='utf-8')
    tail = r.stderr[r.stderr.rfind('Summary:'):]
    num = lambda key: float(tail.split(key)[1].split()[0])  # noqa: E731
    return {'lufs': num('I:'), 'true_peak': num('Peak:')}


GENERIC_TAGS = {'major_brand', 'minor_version', 'compatible_brands', 'encoder', 'handler_name', 'vendor_id',
                'language'}


def clean(path):
    """A video's container tags cut to the generic ones (no titles, comments or paths): remuxed in
    place, the streams copied."""
    path = Path(path)
    tmp = path.with_name(path.stem + '.clean' + path.suffix)
    subprocess.run([shutil.which('ffmpeg'), '-v', 'error', '-y', '-i', str(path), '-map', '0', '-c', 'copy',
                    '-map_metadata', '-1', '-map_chapters', '-1', '-movflags', '+faststart', str(tmp)], check=True)
    tmp.replace(path)
    return path


def tags(path):
    """Every container and stream tag of a file, by ffprobe: {name: value}; extra(path) lists those
    that aren't generic."""
    r = subprocess.run([shutil.which('ffprobe'), '-v', 'error', '-show_entries', 'format_tags:stream_tags', '-of',
                        'json', str(path)], capture_output=True, text=True, check=True)
    j = json.loads(r.stdout)
    out = dict(j.get('format', {}).get('tags', {}))
    for st in j.get('streams', []):
        out.update(st.get('tags', {}))
    return out


def extra_tags(path):
    return {k: v for k, v in tags(path).items() if k.lower() not in GENERIC_TAGS}


def _mux(picture, m, out):
    """A picture-only MP4 and a Mix (mastered to CEILING_DB) into out, the tags cut to generic
    ones; the temporary files removed."""
    out = Path(out)
    A.mux(picture, master(m), out)
    Path(picture).unlink()
    out.with_suffix('.audio.wav').unlink(missing_ok=True)
    return clean(out)


def _footage(path, count, start):
    """Frames start .. start+count-1 of a Flycast clip (black outside it), RGB 640x480."""
    r = subprocess.run([shutil.which('ffmpeg'), '-v', 'error', '-i', str(path), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                       capture_output=True, check=True)
    raw = np.frombuffer(r.stdout, np.uint8).reshape(-1, 480, 640, 3)
    return [Image.fromarray(raw[j]) if 0 <= j < len(raw) else Image.new('RGB', (640, 480)) for j in range(start, start + count)]


def clip_path(truth):
    """The Flycast clip of a trace's cell."""
    slug = truth.trace.get('slug') or f"{truth.trace['cell']['d']}-vs-{truth.trace['cell']['a']}"
    return ROOT / 'build' / 'autotest' / 'clips' / 'sim_trace' / slug / 'fixed.mp4'


def side_by_side(before, after, truth, out, scale=2, title=None, lo=-30, hi=None):
    """Three panels a frame, lined up on Ryu's frame 1: the game's footage, the explorer as it was
    (before) and as it plays now (after), with the after panel's sound; frames lo..hi from frame 1."""
    tr = truth.trace
    hi = hi if hi is not None else len(after) - after.free - 1
    Ts = range(after.free + lo, min(len(after), after.free + hi + 1))
    pw, ph = round((after.view['x1'] - after.view['x0']) * scale), round((after.view['y1'] - after.view['y0']) * scale)
    foot = _footage(clip_path(truth), len(Ts), tr['f1'] - tr['clip']['start_vbl'] + Ts[0] - after.free + FOOTAGE_LAG)
    font = ImageFont.truetype(r'C:\Windows\Fonts\segoeuib.ttf', 22)
    small = ImageFont.truetype(r'C:\Windows\Fonts\segoeui.ttf', 20)
    fw = round(640 * ph / 480)
    lab = 36
    frames = []
    for n, T in enumerate(Ts):
        canvas = Image.new('RGB', (fw + 2 * pw, ph + lab + (30 if title else 0)), (11, 8, 13))
        d = ImageDraw.Draw(canvas)
        y0 = 30 if title else 0
        if title:
            d.text((12, 4), title, font=small, fill=(180, 170, 184))
        canvas.paste(foot[n].resize((fw, ph), Image.LANCZOS), (0, y0 + lab))
        for j, (sc, name) in enumerate(((None, 'The game (Flycast)'), (before, 'Before (the explorer)'),
                                        (after, 'After (the game\'s rules)'))):
            x0 = 0 if j == 0 else fw + (j - 1) * pw
            d.text((x0 + 12, y0 + 6), name, font=font, fill=(255, 209, 102) if j == 2 else (243, 238, 232))
            if sc is not None:
                canvas.paste(frame(sc, T, scale).convert('RGB'), (x0, y0 + lab))
        d.text((canvas.width - 130, y0 + 8), f'frame {T - after.free + 1:+d}', font=small, fill=(180, 170, 184))
        frames.append(canvas.convert('RGBA'))
    clip = S.Clip(frames, (0, 0), None, scale)
    out = Path(out)
    tmp = out.with_suffix('.picture.mp4')
    clip.save(tmp)
    m = A.Mix(len(Ts) / 60 + 0.5)
    for T, s, x in after.sounds:
        if Ts[0] <= T < Ts[-1] + 1:
            m.at_frame(T - Ts[0], s, db=-6, pan=A.screen_pan(320 + x))
    _mux(tmp, m, out)
    return out


# ---- scripted scenes ----------------------------------------------------------------------------

class Actor:
    """One fighter of a Script: its segments, each an animation from a stage frame, at a place
    that holds where the last one stopped. Build with walk(), play() and stand(); each returns the
    frame it ends on (a play's, the animation's own length, n not given)."""

    def __init__(self, script, who, x, face='right', colour=0, shadow=36, z=5, name=None, y=0):
        self.script, self.C = script, S.char(who)
        self.colour, self.shadow, self.z = colour, shadow, z
        self.name = name or self.C.name
        self.segs = []                       # (t0, g, i, x0, x1, t1 of the motion, face, clock, kinds)
        self._x, self._y, self._face = x, y, face

    def _add(self, t, g, i, x1=None, n=None, face=None, clock=None, kinds=None):
        x0 = self.x(t)
        if face is not None:
            self._face = face
        self.segs = [s for s in self.segs if s[0] < t]
        self.segs.append((t, g, i, x0, x0 if x1 is None else x1, t + (n or 0), self._face, clock, kinds))
        return self

    def walk(self, t, x1, speed=None, frames=None, anim=(0, 2), then=(0, 0)):
        """From where he is at t to x1, `speed` dots a frame (or over `frames`), in `anim`; then
        `then` held at x1, where he stays (nothing wraps or goes back)."""
        x0 = self.x(t)
        n = frames if frames is not None else max(1, round(abs(x1 - x0) / (speed or 2.0)))
        way = 'right' if x1 > x0 else 'left' if x1 < x0 else None
        back = {'right': 'left', 'left': 'right'}
        # forwards (0/2) faces the way he goes, back (0/3) away from it; anything else keeps his facing
        face = way if anim == (0, 2) else back.get(way) if anim == (0, 3) else None
        self._add(t, *anim, x1=x1, n=n, face=face or self._face)
        self._add(t + n, *then)
        return t + n

    def play(self, t, g, i, n=None, face=None, clock=None, kinds=None):
        """Animation g/i from frame t where he is, its last frame held once it ends (or until the
        next segment); clock: own t -> the animation's frame shown; kinds: the layer kinds drawn."""
        self._add(t, g, i, face=face, clock=clock, kinds=kinds)
        return t + (n if n is not None else len(S.anim(self.C.id, g, i)))

    def stand(self, t, face=None):
        self._add(t, 0, 0, face=face)
        return t

    def x(self, t):
        """His place at stage frame t: a walk moves him from its start to its end, and every frame
        after holds where it stopped."""
        x = self._x
        for t0, g, i, x0, x1, t1, *_ in self.segs:
            if t0 > t:
                break
            x = x1 if t >= t1 or t1 == t0 else x0 + (x1 - x0) * (t - t0) / (t1 - t0)
        return x

    def face(self, t):
        f = self._face if not self.segs else self.segs[0][6]
        for s in self.segs:
            if s[0] <= t:
                f = s[6]
        return f

    def front(self, t, reach=14):
        """The x of his front: `reach` dots ahead of his feet (pls1c_05_box_ck's 14 for Mega Man)."""
        return self.x(t) + (reach if self.face(t) == 'right' else -reach)

    def tracks(self, end):
        """His segments as sprites.Track pieces, one path for all (each carries on from the last)."""
        out = []
        for k, (t0, g, i, x0, x1, t1, face, clock, kinds) in enumerate(self.segs):
            stop = self.segs[k + 1][0] if k + 1 < len(self.segs) else end
            out.append(S.Track(self.C, (g, i), path=lambda t: (self.x(t), self._y), path_from=0, start=t0, end=stop,
                               body=True, face=face, colour=self.colour, shadow=self.shadow, z=self.z,
                               clock=clock, kinds=kinds, name=self.name))
        return out

    def state(self, t):
        """{g, i, e, spr, x, y, face} at stage frame t, as Scene states are."""
        seg = None
        for s in self.segs:
            if s[0] <= t:
                seg = s
        if seg is None:
            return None
        t0, g, i, *_, clock, _k = seg
        e = int(clock(t - t0)) if clock else t - t0
        an = _anim(self.C.id, g, i)
        return {'g': g, 'i': i, 'e': e, 'spr': an.sprite(e), 'x': self.x(t), 'y': self._y,
                'face': 1 if self.face(t) == 'right' else -1}


class Script:
    """A scene from a script rather than the explorer: actors (walk, play, stand), props (a
    helper's or an item's animation as its sprite alone), pickups, borrowed move effects, marks
    and sounds, played on a tools/sprites.py Stage (each piece a Track), so frames are drawn as
    every other clip's are.

    width, height, floor, scale: the canvas (pixels; floor: its row of the floor; x counts dots
    from the left edge). length: its frames (None: the last piece's end)."""

    def __init__(self, width=920, height=428, floor=388, scale=2, length=None, line=None, kinds=S.KINDS):
        self.stage = S.Stage(width, height, floor, scale, line, kinds)
        self.length, self.actors, self.props, self.marks = length, [], [], []

    @property
    def dots(self):
        return self.stage.width / self.stage.scale

    def actor(self, who, x, face='right', **kw):
        a = Actor(self, who, x, face, **kw)
        self.actors.append(a)
        return a

    def prop(self, who, anim, path, start=0, end=None, face='right', **kw):
        """A helper's or an item's animation (g, i) drawn as its sprite alone, on a path (t from
        start -> (x, y), or a fixed (x, y)): Track's alpha, add, lines, z, shadow, show apply."""
        T = S.Track(who, anim, path=path, start=start, end=end, face=face, **kw)
        self.props.append(T)
        return T

    def pickup(self, prop, actor, name_anim, reach=14, back=10, hold=32, se=42, db=0.0, name_z=9):
        """prop ends when actor's front reaches its back (pls1c_05_box_ck: his front `reach` ahead
        of his feet, its back `back` behind its middle). Then common sound `se` plays where it was,
        and its name (name_anim, 27/13 to 27/15) shows there `hold` frames before flying off to the
        right, 2 dots a frame faster each frame (pls1c_00_t7). -> the frame it is taken."""
        t = prop.start
        horizon = (self.length or 6000)
        while t < horizon:
            x = prop.where(t)[0]
            if (actor.front(t, reach) >= x - back) if actor.face(t) == 'right' else (actor.front(t, reach) <= x + back):
                break
            t += 1
        prop.end = t
        x, y = prop.where(t)
        self.prop(prop.C, name_anim, start=t, end=t + hold + 40, z=name_z, face='left', name='name',
                  path=lambda k, x=x, y=y: (x + (0 if k < hold else 2.0 * (k - hold + 1) * (k - hold + 2) / 2), y))
        self.cue(t, A.se(se), x=x, db=db)
        return t

    def effect(self, actor, who, pick, at, offset=(0, 0), variant=None, kinds=('particle', 'projectile'),
               to_edge=False, stretch=None, sounds=(), clock=None, z=6, length=None):
        """Another character's move effects on an actor (Ryu's Shinkuu Hadouken beam from Mega
        Man's buster): the move's plan from frame `at`, its layers of `kinds`, placed `offset` (dx
        along the actor's facing, dy up) from the actor's feet and facing his way. stretch:
        (factor, x0) as sprites.stretch(); to_edge: made long enough to reach the canvas edge it
        faces, from x0 (to_edge=x0). sounds: [(its frame, common sound or Sound)], played on the
        stage at the actor's place."""
        face = actor.face(at)
        sgn = 1 if face == 'right' else -1
        x0 = actor.x(at) + sgn * offset[0]
        adjust = S.stretch(*stretch) if stretch else None
        T = S.Track(who, pick=pick, variant=variant, path=(x0, offset[1]), face=face, start=at, kinds=set(kinds),
                    clock=clock, z=z, name='effect', end=None if length is None else at + length)
        if to_edge is not False:
            reach = self._reach(T)
            room = (self.dots - x0) if face == 'right' else x0
            base = to_edge or 0
            if reach > base:
                T.adjust = S.stretch(max(1.0, (room - base) / (reach - base)), base, tuple(kinds))
        elif adjust:
            T.adjust = adjust
        self.props.append(T)
        for k, snd in sounds:
            self.cue(at + k, A.se(snd) if isinstance(snd, int) else snd, x=x0)
        return T

    def _reach(self, T):
        """How far ahead of its feet a track's layers reach at their widest, in dots."""
        far = 0.0
        for k in range(T.start, T.length()):
            ls = T.layers(k)
            for im, (l, _t) in S.draw_layers(T.C, ls, 0, 1, True, self.stage.kinds):
                far = max(far, l + im.width)
        return far

    def mark(self, t, x, y, kind='hyper', no=0, face='right'):
        """A hit_marks.py mark from frame t at (x, y) dots: 'hit' (no: the record's hit_mark),
        'guard', or 'hyper' (a hyper combo's start: 13 sparks, then the ring and the glow)."""
        self.marks.append((t, x, y, kind, no, face == 'right'))
        return self

    def hyper(self, t, actor, dy=60):
        """The hyper combo flash at an actor's chest."""
        return self.mark(t, actor.x(t), dy, 'hyper', face=actor.face(t))

    def cue(self, t, sound, x=None, db=0.0, pan=None):
        """A sound from frame t, panned by x as the game pans by screen place (or pan -1..1)."""
        p = pan if pan is not None else (A.screen_pan(x * 640 / self.dots) if x is not None else 0.0)
        self.stage.cue(t, sound, db, p)
        return self

    def build(self):
        """The stage, every actor's segments and every prop and effect on it."""
        self.stage.tracks = []
        end = self.length
        for a in self.actors:
            self.stage.add(*a.tracks(end))
        for T in self.props:
            self.stage.add(T)
        return self.stage

    def __len__(self):
        return self.length or len(self.build())

    def states(self):
        """{actor name: [state or None a frame]}."""
        return {a.name: [a.state(t) for t in range(len(self))] for a in self.actors}

    def frame(self, t, bg=None):
        """Frame t as an RGBA picture (transparent unless bg), marks included."""
        f = self.build().frame(t, bg)
        if self.marks:
            import hit_marks
            sc = self.stage.scale
            for t0, x, y, kind, no, right in self.marks:
                e = t - t0
                if 0 <= e < hit_marks.frames(kind, no):
                    hit_marks.put(f, x * sc, self.stage.floor - y * sc, kind, e, no, sc, right)
        return f

    def save(self, path, t0=0, t1=None, step=2, bg='#000000'):
        """An MP4 at 60/step a second with its sounds (mastered to CEILING_DB, generic tags only),
        or a .png of frame t0, or a folder of transparent PNGs (bg None)."""
        path = Path(path)
        t1 = len(self) if t1 is None else t1
        if path.suffix.lower() == '.png':
            self.frame(t0, bg).save(path)
            return path
        if path.suffix.lower() != '.mp4':
            path.mkdir(parents=True, exist_ok=True)
            for n, t in enumerate(range(t0, t1, step)):
                self.frame(t, bg).save(path / f'{n:04d}.png')
            return path
        frames = [self.frame(t, bg) for t in range(t0, t1, step)]
        pic = path.with_name(path.stem + '.picture.mp4')
        _write_mp4(frames, pic, 60 / step)
        if self.stage.cues:
            return _mux(pic, self.stage.mix(t0, t1), path)
        pic.replace(path)
        return clean(path)


def _write_mp4(frames, out, fps):
    ff = shutil.which('ffmpeg')
    w, h = frames[0].size
    p = subprocess.Popen([ff, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{w}x{h}', '-r', f'{fps:g}',
                          '-i', '-', '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2', '-pix_fmt', 'yuv420p', '-c:v', 'libx264',
                          '-crf', '16', str(out)], stdin=subprocess.PIPE)
    for f in frames:
        bg = Image.new('RGBA', f.size, (0, 0, 0, 255))
        bg.alpha_composite(f)
        p.stdin.write(bg.tobytes())
    p.stdin.close()
    p.wait()
    return out


# ---- previews -----------------------------------------------------------------------------------

def preview(sc, out_dir, name, key=None, scale=1, step=2):
    """A cheap look before a full render: a small MP4 (every `step`-th frame, no sound) and stills
    at the key frame (the first contact a few frames on, or `key`) and at the last frame (its
    hold). Works for an explorer or trace Scene and for a Script. -> the three paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if isinstance(sc, Script):
        n = len(sc)
        draw = lambda t: sc.frame(t, '#0b080d')  # noqa: E731
        k = key if key is not None else n // 2
    else:
        n = len(sc)
        draw = lambda t: frame(sc, t, scale)  # noqa: E731
        cs = (sc.plan or {}).get('contacts') or []
        k = key if key is not None else (cs[0]['at'] + 4 if cs else sc.free + 8)
    paths = (out_dir / f'{name}.preview.mp4', out_dir / f'{name}.key.png', out_dir / f'{name}.last.png')
    _write_mp4([draw(t) for t in range(0, n, step)], paths[0], 60 / step)
    clean(paths[0])
    draw(min(k, n - 1)).save(paths[1])
    draw(n - 1).save(paths[2])
    return paths


# ---- regression ---------------------------------------------------------------------------------

REGRESS = ROOT / 'tests' / 'autotest' / 'sim_hashes.json'
REGRESS_CELLS = [('meaty', 'sg', False, False), ('crhp', 'sg', False, False), ('tjx', 'sg', False, False),
                 ('thr4', 'cg', False, False), ('bait', 'srk', False, False)]


def _walk_stand():
    """The regression script: a walk that stops and holds (0/2 to x 300, then 0/0 there), a turn,
    and a walk back (0/3, facing left, to x 380) that holds where it stops, on a small canvas."""
    sc = Script(460, 214, 194, 1, length=240)
    a = sc.actor('ryu', 60)
    t = a.walk(5, 300, speed=2.0)
    a.stand(t + 20, face='left')
    a.walk(t + 40, 380, speed=3.0, anim=(0, 3))
    return sc


def regression_frames(only=None):
    """{name: [md5 of frame PNG bytes]}: the five matrix cells (every 4th frame) and the walk and
    stand script (every 5th), plus the script's places a frame; and every cell's scene (its poses,
    places and contacts), one md5 each. only: just these cells' entries (stems), no script"""
    import hashlib
    out = {}
    for c, P in scenes([c for c in cells() if stem(*c) in only] if only else None):
        out['scene ' + stem(*c)] = hashlib.md5(json.dumps([P['total'], P['poses'], P['push'], P['contacts']],
                                                          sort_keys=True).encode()).hexdigest()[:12]
    for c in REGRESS_CELLS:
        if only and stem(*c) not in only:
            continue
        G = explorer(c[0], c[1], tr=c[2], call=c[3])
        out['cell ' + stem(*c)] = [hashlib.md5(frame(G, T, 1).tobytes()).hexdigest()[:12] for T in range(0, len(G), 4)]
    if only:
        return out
    sc = _walk_stand()
    out['script walk-stand'] = [hashlib.md5(sc.frame(t).tobytes()).hexdigest()[:12] for t in range(0, len(sc), 5)]
    out['script walk-stand places'] = [round(st['x'], 2) for st in sc.states()['Ryu'] if st]
    return out


def regress(update=False, only=None):
    """Checks the regression set against tests/autotest/sim_hashes.json (update: writes it).
    Also checks the walk and stand script holds: no place jumps, no animation restarts.
    only: just these cells (stems), while iterating; it can't update"""
    if only and update:
        sys.exit('--cells checks part of the set: it can\'t --update it')
    now = regression_frames(only)
    xs = now.get('script walk-stand places', [])
    bad = [k for k in range(1, len(xs)) if abs(xs[k] - xs[k - 1]) > 3.0]
    if bad:
        print('the walk and stand script jumps at', bad)
    if update:
        REGRESS.write_text(json.dumps(now, indent=0) + '\n', encoding='utf-8')
        print('wrote', REGRESS)
        return not bad
    old = json.loads(REGRESS.read_text(encoding='utf-8'))
    diff = [k for k in (set(now) if only else set(old) | set(now)) if old.get(k) != now.get(k)]
    for k in diff:
        print('differs:', k)
    print('regression' + (f' ({len(now)} entries of {len(old)})' if only else '') + ':',
          'same' if not diff and not bad else f'{len(diff)} differ')
    return not diff and not bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('attack', nargs='?')
    ap.add_argument('defence', nargs='?')
    ap.add_argument('--no-tr', action='store_true', help='without True Reversals')
    ap.add_argument('--call', action='store_true', help="with Ryu's assist call")
    ap.add_argument('-o', '--out')
    ap.add_argument('--score', action='store_true', help='score it against its trace')
    ap.add_argument('--side-by-side', metavar='OUT')
    ap.add_argument('--before', metavar='DUMP', help='the before panel: a scene dumped by --dump')
    ap.add_argument('--dump', metavar='DIR', help="write every cell's scene to DIR")
    ap.add_argument('--scale', type=int, default=2)
    ap.add_argument('--preview', metavar='DIR', help='a small MP4 and stills at the key and last frames')
    ap.add_argument('--regress', action='store_true', help='check the hash regression set')
    ap.add_argument('--update', action='store_true', help='with --regress: write it')
    ap.add_argument('--cells', help='with --regress: only these cells (stems a_d[_tr][_call], comma-separated), '
                                    'while iterating')
    a = ap.parse_args()
    if a.regress:
        sys.exit(0 if regress(a.update, set(a.cells.split(',')) if a.cells else None) else 1)
    if a.dump:
        dump(a.dump)
        return
    G = explorer(a.attack, a.defence, tr=not a.no_tr, call=a.call)
    if a.preview:
        print(*preview(G, a.preview, stem(a.attack, a.defence, not a.no_tr, a.call)), sep='\n')
    if a.out:
        print(save(G, a.out, a.scale))
    if a.score or a.side_by_side:
        T = from_trace(trace_path(a.attack, a.defence, not a.no_tr, a.call), G)
        print(json.dumps(compare(G, T)))
        print('discontinuities the game does not show:', json.dumps(discontinuities(G, T)))
        if a.side_by_side:
            B = load(a.before) if a.before else G
            print(side_by_side(B, G, T, a.side_by_side, a.scale))


if __name__ == '__main__':
    main()
