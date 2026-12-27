"""Ryu's raw tag on wake-up, played in the game against each of Magneto's setups (test_wakeup.py's
knockdown and spacings): LP+LK on the same frame sends Ryu out and brings in Captain Commando, his
second slot.

pl_change_ck (src/pl_com.c) refuses it in the get-up (sp_ok_ck), in the air, and while a partner is on
screen (be_cnt > 1), so never after an assist call. It is read in the command check, before the
specials: True Reversals keeps the press from the get-up for it as for them.

  tag: <setup> guard|wait [(True Reversals)] - LP+LK mashed from -4; what Magneto does once his setup is
                                       over: guards, or nothing (to see the raw exchange)
  tag on 1: <setup> (True Reversals) - LP+LK pressed on exactly frame 1
  tag press <frame> [(True Reversals)] - LP+LK once, on that frame, nobody attacking: when it starts
  tag held: ...                      - the buttons held through the get-up: nothing
  tag punish: <setup> <move>         - Magneto's punish of Captain Commando after the kick
  tag called: ...                    - the same press with Captain Commando called: refused
Each prints a RESULT line: when the tag starts, when he is in, what lands. The guard tests in the
original game and the 'on 1' ones are the explorer's Raw tag row (engine.ts, wakeup_matrix.json) and
are checked against its cells; their traces are its scenes (wakeup_tag_scenes.py).

  python tools/autotest/run.py --file wakeup_tag
"""
import json
import sys
from pathlib import Path

from dsl import test

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dsl
_n = len(dsl.REGISTRY)
import test_wakeup as W
import test_sim_trace as T             # its every-frame log: animation, sprite, place, facing
del dsl.REGISTRY[_n:]                  # the cells those files register are theirs to run

P1 = 'ryu+captain_commando:b+akuma'
ACT_CHANGE = 0x1C                     # N_CHANGE: going out, or coming in
TAG = ['LP', 'LK']
FIRST, LAST = -4, 10                  # the mash: every other frame, on the even ones (2 is the first that counts)
WINDOW = 150
COLS = [f'{w}_{k}' for w in 'rcmp' for k in ('be', 'g', 'i', 'spr', 'x', 'y', 'dd', 'hs')] + ['cam_x', 'cam_y']   # the trace's columns, a fighter at a time, then the camera's eye


def mash(first=FIRST, last=LAST):
    return [(f, 1, 'seq', W.press(*TAG, n=1)) for f in range(first, last + 1, 2)]


def watch(s):
    c, m, r = s.c[W.CAP], s.c[W.MAG], s.c[W.RYU]
    s.watch('tag', c_be=c.be, c_act=c.act, c_r1=W.pt(s, W.CAP, W.R1), c_x=c.x, c_y=c.y, c_hp=c.health,
            c_gt=c.guard_timer, c_gb=W.pt(s, W.CAP, W.GUARD_BACK, 's8'),
            r_be=r.be, r_act=r.act, r_r1=W.pt(s, W.RYU, W.R1), r_x=r.x, r_hp=r.health, r_dm=W.pt(s, W.RYU, 0x19D),
            m_act=m.act, m_r1=W.pt(s, W.MAG, W.R1), m_hp=m.health, m_x=m.x, m_y=m.y, m_gt=m.guard_timer,
            m_gb=W.pt(s, W.MAG, W.GUARD_BACK, 's8'))


def read(r, title):
    """-> the exchange in the explorer's frames"""
    o = W.observe(r)
    if not o or o.get('f1') is None:
        return None
    f1, log = o['f1'], [(v, d) for v, _, d in r.watches.get('tag', [])]
    fr = lambda v: v - f1 + 1
    out = {'gap0': round(o['gap0'], 1), 'events': o['events'], 'damage': o.get('damage')}
    first = lambda p, a=-3: next((fr(v) for v, d in log if fr(v) >= a and p(d)), None)
    out['tag'] = first(lambda d: d['r_act'] == ACT_CHANGE)
    out['in'] = first(lambda d: d['c_be'], 1)
    out['ryu_gone'] = first(lambda d: not d['r_be'], 1)
    # each hit and block on each of them, by the reaction's or the guard's start
    seen, prev = [], None
    for v, d in log:
        if prev is not None and fr(v) >= -3:
            for who, p in (('ryu', 'r_'), ('commando', 'c_'), ('magneto', 'm_')):
                if d[p + 'hp'] < prev[p + 'hp']:
                    seen.append([fr(v), f'{who} -{prev[p + "hp"] - d[p + "hp"]}'])
                if d[p + 'r1'] == W.PL_CAUGHT != prev[p + 'r1']:
                    seen.append([fr(v), f'{who} thrown'])
                if p != 'r_' and d[p + 'gb'] == 20 != prev[p + 'gb']:
                    seen.append([fr(v), f'{who} blocks'])
        prev = d
    out['seen'] = seen
    after = max([f for f, _ in seen] + [out['in'] or 1])
    free = lambda p, a: first(lambda d: d[p + 'r1'] == 0 and (d[p + 'act'] in W.FREE_ACTS or d[p + 'act'] == W.ACT_GUARD and d[p + 'gt'] == 0), a + 1)
    out['free'] = {'commando': free('c_', after), 'magneto': free('m_', after)}
    out['kick'] = [[fr(v), d['c_act'], round(d['c_x'] - d['m_x']), round(d['c_y'])] for v, d in log
                   if out['in'] and out['in'] <= fr(v) <= out['in'] + 40][::3]
    if r.watches.get('sim'):
        T.OUT.mkdir(parents=True, exist_ok=True)
        rows = [[fr(v)] + [d.get(c) for c in COLS] for v, _, d in r.watches['sim'] if fr(v) >= -42]
        (T.OUT / f'tag_{W.slug(title)}.json').write_text(json.dumps({'title': title, 'cols': ['t'] + COLS, 'rows': rows}), encoding='utf-8')
    out['end'] = {'gap': None if not log else round(abs(log[-1][1]['c_x'] - log[-1][1]['m_x']))}
    return out


CELLS = {(c['a'], c['tr']): c for c in W.MATRIX['cells'] if c['d'] == 'tag'}


def as_explorer(r, o, cell):
    """the exchange against the explorer's cell: the tag's start, the partner's first frame, and what
    his kick (or Magneto's attack) does and when"""
    ev, dmg = cell['ev'], o.get('damage') or {}
    r.say(f"explorer: {W.asc(cell['short'])}: {W.asc(cell['title'])}")
    if ev['k'] == 'hitR':
        got = next((f for f, k in o['events'] if k == 'ryu_hit'), None)
        return all([r.true(got == ev['at'], 'Ryu is hit', ev['at'], got), r.true(o['tag'] is None, 'the tag', 'never starts', o['tag'])])
    want = {'hit': 'mag_hit', 'block': 'mag_block', 'psy': 'psy_hit'}
    seen = {k: f for f, k in reversed(o['events']) if k in want.values()}
    return all([r.true(o['tag'] == ev['start'], 'the tag starts', ev['start'], o['tag']),
                r.true(o['in'] == ev['in'], 'Captain Commando comes in', ev['in'], o['in']),
                r.true(seen == {want[ev['how']]: ev['at']}, 'his kick', {want[ev['how']]: ev['at']}, seen),
                r.true(not dmg.get('ryu'), 'damage to Ryu', 0, dmg.get('ryu'))])


def check(title, cell=None):
    def chk(r):
        o = read(r, title)
        if o is None:
            return r.true(False, 'frame 1', 'seen', None)
        r.say('RESULT ' + json.dumps({'test': title, **o}))
        return as_explorer(r, o, cell) if cell else r.true(True, 'measured', 'a log', 'ok')
    return chk


def add(title, a, p1ev, magev=None, tr=False, cell=None):
    def body(s):
        watch(s)
        s.watch('sim', **T.fields(s))
        _, mev = W.magneto(a)
        W.setup(s, a, 'tag', mag_ev=mev, follow=list(p1ev) + list(magev or []) + [(WINDOW - 60, 1, 'hold', 5)],
                cell_id=W.slug(title))
        s.check('the tag', check(title, cell))
    test('wakeup_tag', title, features=['true_reversal'] if tr else [], p1=P1, p2=W.P2, timeout=2400)(body)


def guards(a, how):
    """what Magneto holds once his setup's inputs are over"""
    if how == 'wait':
        return []
    last = max(e[0] for e in W.magneto(a)[1] if e[2] != 'release')
    return [(max(12, last + 4), 2, 'hold', 4)]


for tr in (False, True):
    t = ' (True Reversals)' if tr else ''
    for f in (-6, -3, 0, 1, 2, 3):
        add(f'tag press {f}{t}', 'bait', [(f, 1, 'seq', W.press(*TAG, n=1))], tr=tr)
    for a in ('meaty', 'crhp', 'slp', 'tjf', 'tjx', 'thr4', 'bait', 'dashpsy', 'late', 'thr1'):
        for how in ('guard', 'wait'):
            add(f'tag: {a} {how}{t}', a, mash(), guards(a, how), tr=tr, cell=None if tr or how == 'wait' else CELLS.get((a, False)))
# LP+LK held from the get-up on: nothing, with True Reversals or without. sw_now_ck wants both down and
# one of them new, and the piece's buffer only turns +0x34C, which sw_now_ck doesn't read
HOLD = [(-6, 1, 'seq', W.press(*TAG, n=12))]
add('tag held: bait', 'bait', HOLD, guards('bait', 'guard'))
add('tag held: bait (True Reversals)', 'bait', HOLD, guards('bait', 'guard'), tr=True)
# but the piece runs the command check again on the get-up's last frame, so a press new on that one
# frame (named 1) goes through there, and the tag starts on frame 1
for a in ('meaty', 'crhp', 'slp', 'tjf', 'tjx', 'thr4', 'bait', 'dashpsy', 'late', 'thr1'):
    add(f'tag on 1: {a} (True Reversals)', a, [(1, 1, 'seq', W.press(*TAG, n=1))], guards(a, 'guard'), tr=True, cell=CELLS.get((a, True)))

# Magneto's punish of the partner, who lands from his attack on 50 and is free on 89: from the frame
# Magneto is free (59 to 61 after the block; the Dash+A never meets him)
PUNISH = {'slp': lambda f: W.press('LP'), 'shp': lambda f: W.press('HP'), 'shk': lambda f: W.press('HK'),
          'dlk': lambda f: [(6, [], 1), (5, [], 1), (6, [], 6), (2, ['LK'], 2), (5, [], 1)],
          'dhp': lambda f: [(6, [], 1), (5, [], 1), (6, [], 6), (2, ['HP'], 2), (5, [], 1)]}
for a, f0 in (('bait', 62), ('late', 60), ('dashpsy', 52)):
    for p, inp in PUNISH.items():
        add(f'tag punish: {a} {p}', a, mash(), guards(a, 'guard') + [(f0 - 1, 2, 'release'), (f0, 2, 'seq', inp(f0))])
add('tag called: bait', 'bait', W.CALL + mash())
add('tag called: bait (True Reversals)', 'bait', W.CALL + mash(), tr=True)
