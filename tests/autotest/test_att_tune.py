"""Every setup of an attacker on every defender from the real knockdown (real_kd.py), against the defence that shows
whether it lands, in the variants its timing may need: build/sim/tune/<attacker>_<defender>.json's lines are read by
att_tune.py, which keeps the variant that lands on frame 1 (att_tune.json).

  PAIR_ATT=magneto python tools/autotest/run.py --file att_tune --jobs 3
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import dsl  # noqa: E402
from dsl import test  # noqa: E402
_n = len(dsl.REGISTRY)
_att, os.environ['PAIR_ATT'] = os.environ.get('PAIR_ATT', ''), ''
import test_pair_att as P  # noqa: E402
os.environ['PAIR_ATT'] = _att
del dsl.REGISTRY[_n:]
WA, R = P.WA, P.R
OUT = Path(os.environ.get('TUNE_OUT') or P.ROOT / 'build' / 'sim' / 'tune')      # (TUNE_OUT: a try-out's plays, kept apart)
ROUND = os.environ.get('TUNE_ROUND', '1')
SHOWS = {'slp': 'sg', 'thr4': 'sg', 'thr1': 'sg', 'dashpsy': 'sg', 'shk': 'sg', 'jx': 'sg', 'bait': None}     # the defence that shows it; else a crouching guard
sj = lambda f, d: [f, 'seq', [[2, [], 2], [d, [], 3], [5, [], 1]]]
ad = lambda f: [f, 'seq', [[3, ['LP', 'HP'], 2], [5, [], 1]]]
btn = lambda f, d, b: [f, 'seq', [[d, [b], 2], [5, [], 1]]]


def magneto(d, a, n, gap=None, slp=1):
    """-> [(name, tune)]"""
    if a == 'tjx':
        out = []
        for j in ((-24,) if n['free'] <= -23 else (-23, -22)):
            out += [(f'j{j}d{x}p{p}', {'ev': [sj(j, 9), ad(x), btn(p, 5, 'HK')]}) for x in (-11, -10, -9) for p in (-5, -6, -7, -8)]
        return out
    if a == 'tjf':
        return [('', {})] + [(f'j{j}d{x}p{p}', {'ev': [sj(j, 8), ad(x), btn(p, 2, 'LK')]}) for j, x, p in ((-18, -8, -6), (-17, -8, -6), (-17, -8, -5), (-17, -7, -4), (-18, -8, -5))]
    if a == 'ji':
        return [(f'u{u}p{p}', {'gap': 100, 'ev': [[u, 'seq', [[9, [], 3], [5, [], 1]]], btn(p, 5, 'HK')]}) for u in (-24, -23, -22, -21) for p in (-5,)]
    if a == 'ioh2' and not any(o['id'] == a for o in P.MAG_OWN.get(d, [])):      # a jump straight up, ↓+LK as he leaves the ground
        return [('', {'gap': gap, 'ev': [[-5, 'seq', [[8, [], 2], [5, [], 1]]], btn(-1, 2, 'LK')]})]
    if a == 'slp' and slp is None:
        return [('', {'gap': gap, 'ev': [btn(-1, 5, 'LP')]})]
    return [('', {})]


def others(att, own):
    """a jump-in's jump earlier with the button where it is (so that he is low enough for a crouch), the rest moved whole"""
    def f(d, a, n):
        o = own.get(a)
        if a == 'ji' and o and o.get('up') is not None:
            b = o['btn'] or {'stick': 5, 'btns': ['HK']}
            return [(f'u{k}', {'gap': o['gap'], 'ev': [[o['up'] + k, 'seq', [[9, [], 3], [5, [], 1]]], [o['press'], 'seq', [[b['stick'] if b['stick'] != 2 else 5, b['btns'], 2], [5, [], 1]]]]})
                    for k in (0, -3, -6, -9, -12, -15) if o['up'] + k > n['free']]
        if a in ('proj', 'flyhi', 'flylo', 'dive', 'air0'):
            back = o and o.get('first') is not None and o['first'] - 3 + 0 < n['free'] - 1
            return [('', {}), ('sg', {'show': 'sg'})] + [(f's{k}', {'shift': k}) for k in ((1, 2) if back else (-3, -2, -1, 1, 2))]
        if a == 'shk':
            return [('', {})] + [(f's{k}', {'shift': k}) for k in (-1, -2, -3)]
        return [('', {})]
    return f


def cable(d, a, n):
    """his beam's timing; an instant overhead's by the frame, from where he stands or from the page's spacing; and the jump-in: he is free
    on -37 and his jump is long, so up to the jump is held through his sweep's recovery, straight up or forward over him, with j.HK or j.LK"""
    if a == 'proj':                      # (over the smallest crouches: shown against a standing guard too)
        return [(f's{s}{sh}', {'shift': s, **({'show': sh} if sh else {})}) for s in (-14, -13, -12) for sh in ('', 'sg')]
    if a == 'jx':                        # the forward jump over him, j.HK on the way: only the two tallest are hit by it from behind
        return [(f'u{u}p-11_{sh}', {'show': sh, 'ev': [[u, 'seq', [[9, [], 3], [5, [], 1]]], btn(-11, 5, 'HK')]}) for u in (-30, -29, -28, -27) for sh in ('sg', 'xg', 'cg')]
    if a == 'ji':
        out = []
        for w in (8, 9):
            for u in (-36, -33, -30, -27):
                go = [u, 'hold', w] if u == -36 else [u, 'seq', [[w, [], 3], [5, [], 1]]]
                out += [(f'w{w}u{u}{b}{p}', {'ev': [go, btn(p, 5, b)]}) for b, p in (('HK', -13), ('HK', -11), ('LK', -5)) if b == 'HK' or u == -36]
        return out
    if a == 'ioh':
        if d not in ('sentinel', 'thanos', 'juggernaut', 'hulk', 'colossus', 'cable'):       # (the tallest crouches; it passes over the others)
            return [('', {})]
        return [('', {})] + [(f'g{g}s{s}', {'shift': s, 'gap': g}) for g in (78, 85) for s in (0, 1, 2)] + [(f's{s}', {'shift': s}) for s in (1, 2)]
    return others('cable', {})(d, a, n)


FLY = [[2, [], 1], [1, [], 1], [4, [], 1], [4, ['LK', 'HK'], 2], [5, [], 1]]       # the kicks 3 frames in, 11 frames up, then he flies (137 units high)


def iron_man(d, a, n, own=None):
    """the flight from his first free frames: down to him with ↘, or the flight off and the low as he lands; the air dash
    out of a super jump down to him with ↓+HP; the beam sooner"""
    if a == 'flyhi':
        return [(f'm{m}k{k}p-11', {'ev': [[m, 'seq', FLY], [m + 14, 'seq', [[3, [], k], [5, [], 1]]], btn(-11, 5, 'HK')]}) for m, k in ((-36, 6), (-36, 8), (-38, 10), (-38, 12))]
    if a == 'flylo':
        return [(f'm{m}u{u}', {'show': 'sg', 'ev': [[m, 'seq', FLY], [m + u, 'seq', FLY], btn(-2, 2, 'LK')]}) for m, u in ((-38, 10), (-37, 12))]
    if a == 'air0':
        return [(f'j{j}', {'ev': [sj(j, 8), [j + 10, 'seq', [[2, ['LP', 'HP'], 2], [5, [], 1]]], btn(-7, 2, 'HP')]}) for j in (-24, -25, -26, -28)]
    if a == 'proj':
        return [(f's{k}', {'shift': k, 'show': 'sg'}) for k in (-10, -11, -12, -13, -14, -15)]
    if a == 'tjf':
        return [('', {})] + [(f'j{j}s{s}p{p}', {'ev': [sj(j, s), ad(j + 10), btn(p, 5, 'LK')]}) for j, s in ((-25, 8), (-25, 7), (-26, 8), (-28, 7)) for p in (-2,)]
    if a == 'tjx':
        return [(f'j{j}d{j + k}', {'show': 'sg', 'ev': [sj(j, 9), ad(j + k), btn(-2, 5, 'LK')]}) for j, k in ((-26, 10), (-28, 10), (-28, 13), (-31, 10), (-31, 13), (-31, 16), (-34, 10), (-34, 13), (-34, 16))]
    if a == 'ji':
        o = own['ji']
        return [(f'u{u}', {'gap': o['gap'], 'ev': [[u, 'seq', [[9, [], 3], [5, [], 1]]], btn(-11, 5, 'HK')]}) for u in (-37, -36, -35)]
    return others('iron_man', own)(d, a, n)


def storm(d, a, n, own={}):
    """her tri-jumps: the cross-up's j.LK is pressed once she is past him, so that it turns her to him"""
    if a == 'tjx':
        return [(f'd{x}p{p}', {'ev': [sj(-27, 9), ad(x), btn(p, 5, 'LK')]}) for x in (-16, -15, -14, -13) for p in (-4, -3, -2)]
    if a == 'tjf':
        return [('', {})] + [(f'j{j}d{x}p{p}', {'ev': [sj(j, 8), ad(x), btn(p, 5, 'LK')]}) for j, x, p in ((-16, -6, -2), (-17, -7, -3), (-18, -8, -2), (-18, -8, -3), (-19, -9, -3))]
    if a == 'la':
        return [('', {})] + [(f'p{p}', {'ev': [[-27, 'seq', [[9, [], 3], [5, [], 1]]], [p, 'seq', [[3, ['LK', 'HP'], 2], [5, [], 1]]]]}) for p in (-17, -15)]
    if a == 'dashpsy':
        return [('', {})] + [(f'd{x}', {'ev': [[-26, 'seq', [[5, ['A1'], 2]]], [-22, 'seq', [[9, [], 3], [5, [], 1]]], [x, 'seq', [[6, ['LP', 'HP'], 2], [5, [], 1]]]]}) for x in (-11, -9)]
    if a == 'proj':
        return [('', {})] + [(f's{k}', {'shift': k}) for k in (-1, 1)]
    return others('storm', own)(d, a, n)


dash = lambda f: [f, 'seq', [[6, [], 1], [5, [], 1], [6, [], 2], [5, [], 1]]]
CLOSE = ('shk', 'meaty', 'slp', 'late', 'bait', 'thr4', 'thr1', 'ioh')


def sentinel(d, a, n, own={}):
    """his sweep leaves them 260 to 305 units apart, too far to walk: he dashes in (forward twice: on his first free frame LP+HP is
    a normal), 13 units a frame, and the attack or ↓ ends the dash. No throw comes out of a dash, so ↓ stops it first"""
    if a not in CLOSE:
        return others('sentinel', own)(d, a, n)
    low = lambda f: [f - 1, 'seq', [[2, [], 2], [2, ['LK'], 2], [5, [], 1]]]
    back = [[-5, 'hold', 4], [60, 'release']]
    if a == 'shk':
        return [(f'd{t}', {'show': 'cg', 'ev': [dash(t), btn(-11, 5, 'HK')]}) for t in (-21, -20, -19, -18)]
    if a == 'meaty':
        return [(f'd{t}', {'show': 'cg', 'ev': [dash(t), low(-8)]}) for t in (-21, -19, -18, -17)]
    if a == 'slp':
        return [(f'd{t}', {'show': 'sg', 'ev': [dash(t), btn(-7, 5, 'LP')]}) for t in (-21, -19, -18, -17)]
    if a == 'late':
        return [(f'd-21s{c}', {'show': 'cg', 'ev': [dash(-21), [c, 'hold', 2], low(4)]}) for c in (-16, -14, -12)]
    if a == 'bait':
        return [(f'd-21s{c}', {'show': 'cg', 'ev': [dash(-21), [c, 'hold', 2], *back]}) for c in (-8, -11, -13, -15, -17)]
    if a == 'thr4':
        return [(f'd-21s{c}p{p}', {'show': 'sg', 'ev': [dash(-21), [c, 'hold', 2], btn(p, 6, 'HP')]}) for c in (-8, -5) for p in (3, 4)]
    if a == 'thr1':
        return [('d-21s-8', {'show': 'sg', 'ev': [dash(-21), [-8, 'hold', 2], btn(1, 6, 'HP')]})]
    return [(f'd{t}', {'show': 'cg', 'ev': [dash(t), [-13, 'seq', [[8, [], 2], [5, [], 1]]], btn(-9, 5, 'HK')]}) for t in (-21, -20)]


VARIANTS = {'magneto': magneto, 'cable': cable, 'iron_man': iron_man, 'storm': storm, 'sentinel': sentinel}          # (an attacker's own function for the setups that need more)


def add(att, d, a, name, tune, doc, A, D, kd=None):
    show = tune.get('show') or SHOWS.get(a, 'cg')
    pair = dict(doc['pair'], de=d, own={o['id']: o for o in P.own_of(att, d, doc)})
    kd = kd or P.kd_of(att, d, a)
    title = f'tune {att} {d}: {a} {name}'.strip()

    def body(s):
        s.watch('sim', **P.ST_fields(s))

        def events(a_, c, p):
            gap, ev = P.tuned(a_, c, p, tune)
            last = max((e[0] + (sum(x[2] for x in e[3]) if e[2] == 'seq' else 0) for e in ev if e[2] != 'release'), default=0)
            return gap, [e for e in ev if e[2] != 'release'] + [(max(20, last + 2), 2, 'guard', 1)]
        WA.attacker_events = events
        try:
            P.real_setup(s, a, show, A, D, pair, False, None, window=30, kd=kd)
        finally:
            WA.attacker_events = P._events
        s.unwatch('sim')

        def save(r):
            o = WA.observe(r) or {}
            f1 = o.get('f1')
            if f1 is None:
                return r.true(False, 'frame 1', 'seen', None)
            at = {}
            cur = {}
            path = []
            for v, _, x in r.watches.get('w', []):
                cur = {**cur, **x}
                f = v - f1 + 1
                path.append([f, cur.get('a_act'), round(cur['a_x'] - cur['d_x']), round(cur['a_y']), cur.get('d_act')])
                if f in (-3, 0, 1, 2, 4):
                    at[f] = [round(cur['a_x'] - cur['d_x']), round(cur['a_y'])]
            # (what both do, a line a change: frame, his act and routine, the defender's, units between them, both heights, his animation)
            track, u, v0 = [], {}, None
            for v, _, x in sorted(r.watches.get('w', []) + r.watches.get('sim', []), key=lambda q: q[0]):
                if v != v0 and u.get('m_g') is not None and v0 is not None and v0 - f1 + 1 <= 60:
                    line = [u['a_act'], u['a_r1'], u['d_act'], u['d_r1'], round(u['a_x'] - u['d_x'], 1), round(u['a_y'], 1), round(u['d_y'], 1), u['m_g'], u['m_i']]
                    if not track or track[-1][1:] != line:
                        track.append([v0 - f1 + 1, *line])
                u, v0 = {**u, **x}, v
            p = OUT / f'{att}_{d}' / f'{a}_{ROUND}_{name}.json'
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({'att': att, 'def': d, 'a': a, 'name': name, 'kd': kd, 'tune': tune, 'show': show, 'rel0': o.get('rel0'), 'cal': o.get('cal'), 'at': at, 'track': track, **({'path': path} if os.environ.get('TUNE_OUT') else {}),
                                     'events': [[x, k] for x, k in o['events']]}), encoding='utf-8')
            return True
        s.check('played', save)
    test('att_tune', title, features=[], p1=WA.team(d), p2=P.team_of(att), timeout=900)(body)


for att in [x for x in _att.split(',') if x]:
    cells = P._f(HERE / 'att_cells' / f'{att}.json')
    doc_ = {p.stem: P._f(p)['character'] for p in WA.WAKE.glob('*.json') if p.stem != 'index'}
    todo = P._f(HERE.parents[1] / 'build' / 'sim' / f'tune_{att}_{ROUND}.json') if ROUND != '1' else None
    for key, doc in cells.items():
        d = key.split('|')[1]
        if todo is not None:
            for a, name, tune, *kd in todo.get(d, []):
                add(att, d, a, name, tune, doc, doc_[att], doc_[d], *kd)
            continue
        has = {c['a'] for c in doc['cells']} | set({'magneto': ('slp', 'ioh', 'ioh2', 'tjx', 'dashpsy', 'ji'), 'iron_man': ('slp', 'ioh', 'tjx'), 'sentinel': CLOSE}.get(att, ('slp', 'ioh')))
        for a in sorted(has - ({'bait'} if att != 'sentinel' else set())):
            try:
                n = R.nat(att, d, P.kd_of(att, d, a))
                for name, tune in (VARIANTS.get(att) or others(att, {o['id']: o for o in doc['own']}))(d, a, n, *(({o['id']: o for o in doc['own']},) if att == 'iron_man' else ()), *((doc['pair']['gCrhp'], doc['pair']['gSlp']) if att == 'magneto' else ())):
                    pair = dict(doc['pair'], de=d, own={o['id']: o for o in P.own_of(att, d, doc)})
                    if P.tuned(a, doc_[att], pair, tune)[0] is None:
                        continue
                    add(att, d, a, name, tune, doc, doc_[att], doc_[d])
            except (WA.Skip, KeyError, TypeError) as e:
                dsl.manual('att_tune', f'tune {att} {d}: {a}', f'not playable: {type(e).__name__} {e}')
