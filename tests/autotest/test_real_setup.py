"""An attacker's wake-up setups as a match has them: a real knockdown, nobody placed and nobody held
down, each setup from where the knockdown leaves the two.

test_wakeup_all.py holds the defender down and places both at a cell's spacing, so that every option
meets the same situation. These tests show the setup itself is there for that defender:

  probe   the knockdown alone: where it leaves both, frame by frame, to the defender's frame 1
  slam    Magneto's air-combo slam at other heights and air-dash delays, for the defenders the
          usual one drops on

  python tools/autotest/run.py --file real_setup -k "probe"
Written to build/sim/real/<kind>/<attacker>_<defender>....json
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
import test_wakeup_all as WA  # noqa: E402
del dsl.REGISTRY[_n:]

OUT = HERE.parents[1] / 'build' / 'sim' / 'real'
CHARS = {p.stem: json.loads(p.read_text(encoding='utf-8'))['character'] for p in sorted(WA.WAKE.glob('*.json')) if p.stem != 'index'}
ATTACKERS = os.environ.get('REAL_ATT', 'magneto').replace(',', ' ').split()
pt, DEF, ATT = WA.pt, WA.DEF, WA.ATT


class Whole:
    """the script object without its checkpoint: the test plays from the fight's start"""

    def __init__(self, s):
        object.__setattr__(self, '_s', s)

    def __getattr__(self, k):
        if k == 'checkpoint':
            raise AttributeError(k)
        return getattr(self._s, k)


def watch(s):
    """test_wakeup_all.py's own watch (observe() reads it), from the fight's start on"""
    d, a, p = s.c[DEF], s.c[ATT], s.c[WA.PSY]
    s.watch('w', d_act=d.act, d_r1=pt(s, DEF, WA.R1), d_hp=d.health, d_gb=pt(s, DEF, WA.GUARD_BACK, 's8'), d_x=d.x, d_y=d.y, d_hs=pt(s, DEF, 0x1A0),
            a_act=a.act, a_r1=pt(s, ATT, WA.R1), a_hp=a.health, a_gb=pt(s, ATT, WA.GUARD_BACK, 's8'), a_x=a.x, a_y=a.y, a_hs=pt(s, ATT, 0x1A0),
            p_be=p.be, p_act=p.act, p_r1=pt(s, WA.PSY, WA.R1), p_hp=p.health, p_x=p.x,
            d_dir=pt(s, DEF, 0x1D2), d_disp=pt(s, DEF, 0x130, 's16'), d_fb=pt(s, DEF, 0x1C0, 'u32'), a_dir=pt(s, ATT, 0x1D2), a_disp=pt(s, ATT, 0x130, 's16'),
            d_gt=d.guard_timer, a_gt=a.guard_timer)


def save(s, name, **extra):
    def f(r):
        rows = [[v, g, d] for v, g, d in r.watches.get('w', [])]
        p = OUT / f'{name}.json'
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({**extra, 'anchor': r.marks.get('anchor', (None,))[0], 'rows': rows}, separators=(',', ':')), encoding='utf-8')
        return r.true(bool(rows), 'the log', 'rows', f'{len(rows)} rows')
    s.check('log written', f)


def team_of(att):
    return WA.team(att, *([] if att == 'psylocke' else ['psylocke']), 'storm' if att != 'storm' else 'cable')


def slam(s, y=60, dash=1, first='LK', x=None):
    """WA.knockdown_slam with its numbers open"""
    keep = WA.COMBO_Y, WA.COMBO_DASH
    WA.COMBO_Y, WA.COMBO_DASH = y, dash
    try:
        WA.knockdown_slam(Whole(s))
    finally:
        WA.COMBO_Y, WA.COMBO_DASH = keep


def start(s):
    s.pin(WA.SPEED_RATE, 8, 0)
    s.neutral()
    watch(s)


def probe(att, d, kd):
    def body(s):
        start(s)
        slam(s) if kd == 'slam' else WA.knockdown(Whole(s), CHARS[att])
        s.wait(170)
        s.unwatch('w')
        save(s, f'probe/{att}_{d}_{kd}')
    test('real_setup', f'probe {att} {kd} {d}', features=[], p1=WA.team(d), p2=team_of(att), timeout=900)(body)


for _a in ATTACKERS:
    for _d in CHARS:
        probe(_a, _d, 'sweep')
        if _a == 'magneto':
            probe(_a, _d, 'slam')

NO_SLAM = [d for d in CHARS if not WA.KD['slam'].get(d)]
for _d in NO_SLAM:
    for _y in (30, 45, 75, 100, 130):
        for _k in (1, 4, 8):
            def _body(s, d=_d, y=_y, k=_k):
                start(s)
                slam(s, y, k)
                s.wait(130)
                s.unwatch('w')
                save(s, f'slam/{d}_{y}_{k}')
            test('real_setup', f'slam {_d} y{_y} dash{_k}', features=[], p1=WA.team(_d), p2=team_of('magneto'), timeout=900)(_body)


# ---- the setups, each from where the knockdown leaves the two -------------------------------------------
import test_pair_own as PO  # noqa: E402
del dsl.REGISTRY[[i for i, t in enumerate(dsl.REGISTRY) if t.feature == 'pair_own'][0]:]

NAT = OUT / 'nat.json'                  # where each knockdown leaves them (the probes, read)
DIAG = {'slp': 'sg', 'thr4': 'sg', 'thr1': 'sg', 'dashpsy': 'sg'}       # the defence that shows the setup met him; else a crouching guard
CELLS = json.loads((HERE / 'call_cells.json').read_text(encoding='utf-8'))
OWN = json.loads(PO.SETUPS.read_text(encoding='utf-8'))


def play(s, att, d, kd, a, ev, gap, dfn, nat, walk, combo=None):
    """the knockdown; from his first free frame he walks to `gap` units; then ev, and dfn's inputs"""
    D = CHARS[d]
    cal = D['getUp'] + WA.rise_extra(att, kd)
    free = nat['free'] + 1
    first = min([e[0] for e in ev], default=0)
    out = [((max(e[0], free),) + tuple(e[1:])) if e[2] == 'hold' else e for e in ev]
    if gap is not None:
        n = min(round(abs(abs(nat['d0']) - gap) / walk), first - 2 - free)
        if n > 0:
            out = [(free, 2, 'hold', 6 if abs(nat['d0']) > gap else 4), (free + n, 2, 'release')] + out
    last = max(e[0] + (sum(x[2] for x in e[3]) if e[2] == 'seq' else 0) for e in ev)
    out.append((max(14, last + 2), 2, 'guard', 1))
    if kd == 'slam':
        slam(s, *(combo or (60, 1)))
    else:
        WA.knockdown(Whole(s), CHARS[att])
    s.until(f'{s.c[DEF].act}=={WA.ACT_GET_UP}', 400, 'gets up as the game lets him')
    s.mark('anchor')
    s.poke(WA.GAME_TIMER, 32, WA.ANCHOR_TIMER + (WA.rise_extra(att, kd) if kd != 'slam' else 1))
    WA.emit(s, out + WA.defender_events(dfn, D, False), cal, 60)


def real(att, d, kd, a, tag='', events=None, gap=None, dfn=None, combo=None, free=None):
    nat = json.loads(NAT.read_text(encoding='utf-8')).get(f'{d}|{kd}') if NAT.exists() else None
    if not nat:
        return
    if free is not None:
        nat = {**nat, **free}
    doc = CELLS[f'{att}|{d}']
    pair = dict(doc['pair'], de=d, own={o['id']: o for o in (OWN.get(d, []) if att == 'magneto' else doc['own'])})
    if events is None:
        gap, events = WA.attacker_events(a, CHARS[att], pair)
        if gap is None:
            return
        gap = None if a in ('tjf', 'tjx', 'dashpsy', 'ji', 'thr4', 'thr1') else gap * WA.U
    dfn = dfn or DIAG.get(a, 'cg')

    def body(s):
        start(s)
        play(s, att, d, kd, a, events, gap, dfn, nat, doc['magOnDef']['walk'], combo)
        s.unwatch('w')

        def f(r):
            o = WA.observe(r) or {}
            rows = [[v, g, x] for v, g, x in r.watches.get('w', []) if v >= (r.marks.get('anchor') or (0,))[0]]
            p = OUT / 'setup' / f'{att}_{d}_{kd}_{a}{tag}.json'
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({'att': att, 'def': d, 'kd': kd, 'a': a, 'tag': tag, 'dfn': dfn, 'gap': gap, 'f1': o.get('f1'), 'rel0': o.get('rel0'),
                                     'events': [[x, k] for x, k in o.get('events', [])], 'rows': rows}, separators=(',', ':')), encoding='utf-8')
            return r.true(o.get('f1') is not None, 'frame 1', 'seen', o.get('f1'))
        s.check('played', f)
    test('real_setup', f'real {att} {d} {kd} {a}{tag}', features=[], p1=WA.team(d), p2=team_of(att), timeout=900)(body)


for _d in CHARS:
    _own = [o['id'] for o in OWN.get(_d, [])]
    _p = CELLS[f'magneto|{_d}']['pair']
    for _kd in ('sweep', 'slam'):
        for _a in ['meaty', 'crhp', 'slp', 'tjf', 'thr4', 'thr1', 'late', 'proj', 'ioh'] + (['tjx', 'dashpsy'] if _kd == 'slam' else []) + [x for x in _own if x in ('ioh2', 'ji') and (x != 'ji' or _kd == 'slam')]:
            real('magneto', _d, _kd, _a)
