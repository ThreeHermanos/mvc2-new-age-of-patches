"""The second step of the attackers but Magneto (Storm, Iron Man, Sentinel): the follow-ups from each kind of setup that hit, a pool of them
from the moves he has, tried on a few defenders first and then on all of them. second_plan.py and second_call.py have the states and the
defender's answers, test_pair_second.py plays the rounds, second_read.py reads them.

  SEC_ATT=storm SEC_SRC=<the first step's recordings> python tests/autotest/second_plan.py states
  SEC_ATT=storm python tests/autotest/second_any.py lab [--call] [defenders]    -> build/second/storm/[call_]lab.json: every follow-up, a few defenders
  SEC_ATT=storm python tests/autotest/second_any.py more <round> [--call]       the same for the follow-ups added to the pool since
  SEC_ATT=storm python tests/autotest/second_any.py show [--call]               what the rounds so far give, by setup
  SEC_ATT=storm python tests/autotest/second_any.py relaunch relaunch1 few|all --call     the assist launched over and over after a double snapback
  SEC_ATT=storm python tests/autotest/second_any.py next <round> [--call] [n]   the next n best follow-ups for the states without one of a kind yet

A follow-up is stages of (what he waits for, the most frames, what he does then): test_pair_second.py do().
"""
import collections
import json
import re
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'tools' / 'autotest')]
import second_plan as Q  # noqa: E402

ATT, DIR, SIM = Q.ATT, Q.DIR, Q.SIM
FEW = ('ryu', 'sentinel', 'servbot')
LIGHT = ('meaty', 'late', 'slp', 'flylo')
#: the setups whose hit is another's (the cr.LK): what works on one is tried on the other
LIKE = {'late': 'meaty', 'flylo': 'meaty'}
LANDS = ('tjf', 'tjx', 'ioh', 'la', 'air0', 'flyhi', 'flk')
HEAVY = ('thr1', 'thr4')
SPECIAL = {'storm': ('proj',), 'iron_man': ('proj',), 'sentinel': ('proj', 'swp')}
#: his launchers: by press, the words for it
LAUNCH = {'storm': {'5HK': 's.HK', '2HP': 'cr.HP', '2HK': 'cr.HK'}, 'iron_man': {'5HK': 's.HK'}, 'sentinel': {'5HK': 's.HK'}}
MID = {'2LK': 'cr.MK', '2LP': 'cr.MP', '5LK': 's.MK', '5LP': 's.MP'}
HARD = {'2HP': 'cr.HP', '5HP': 's.HP', '2HK': 'cr.HK', '5HK': 's.HK'}
#: the hypers a special (Sentinel's sweep too) is cancelled into: the motion's buttons, the name
HYPER = {'storm': [('263', ('LP', 'HP'), 'Lightning Storm'), ('214', ('LP', 'HP'), 'Hail Storm')], 'iron_man': [('236', ('LP', 'HP'), 'Proton Cannon')], 'sentinel': [('236', ('LK', 'HK'), 'Hyper Sentinel Force'), ('236', ('LP', 'HP'), 'Plasma Storm')]}
HYPER['storm'][0] = ('41236', ('LP', 'HP'), 'Lightning Storm')
#: the hypers that come out in the air
AIR_HYPER = {'storm': HYPER['storm'], 'iron_man': [], 'sentinel': [('236', ('LP', 'HP'), 'Hard Drive')]}


# ---------- the pieces ----------
def btn(p):
    return int(p[0]), p[1:]


def mash(p, n=6, *more):
    """the button every other frame, its direction held: it comes out as soon as the chain or his recovery lets it"""
    d, b = btn(p)
    return [x for k in range(n) for x in ([d, [b, *(more if k == 0 else ())], 1], [d, [], 1])]


def motion(m, b, times=1):
    return ([[int(c), [], 1 if len(m) > 3 else 2] for c in m[:-1]] + [[int(m[-1]), list(b), 2], [5, [], 1]]) * times


SNAP = motion('236', ('A1',), 2)
SJ = [[2, [], 2], [9, [], 4]]
SERIES = {'magic': [x for b in ('LP', 'LK', 'LP', 'LK') for x in ([5, [b], 2], [5, [], 4])] + [x for _ in range(12) for x in ([5, ['HP'], 1], [5, [], 1])],
          'short': [x for b in ('LP', 'LK') for x in ([5, [b], 2], [5, [], 5])] + [x for _ in range(12) for x in ([5, ['HP'], 1], [5, [], 1])]}
END = ['now', 0, [['seq', [[5, [], 2]]], ['guard', 1]]]


def up(y, series='magic', after='hit'):
    """after him from the launcher's hit on (↗ held through its hit stop: a super jump), and an air chain from this height"""
    return [[after, 40, [['hold', 9]]], [f'up:{y}', 70, [['seq', SERIES[series]]]], END]


def jump(y, series='magic'):
    """a super jump of his own, and the air chain"""
    return [['now', 0, [['seq', SJ]]], [f'up:{y}', 70, [['seq', SERIES[series]]]], END]


def dash(*then):
    return [[6, [], 1], [5, [], 1], [6, [], 2], [5, [], 1], *then]


# ---------- the pool, by the kind of setup ----------
def pool(a, k='hit'):
    """{follow-up: {ev: its stages, say: its name and its short one, bars, hyper}}"""
    out = {}

    def put(kind, text, short, ev, **o):
        out[f'{kind}{zlib.crc32(json.dumps([text, ev]).encode()) % 10 ** 6:06d}'] = {'ev': ev, 'say': [text, short], **o}

    def from_light(pre, said, call_now=True):
        """from a light that just hit (pre: how he gets to it)"""
        say = lambda t: f'{said}{t}'
        A = 'Psylocke (A1)'
        for p, n in MID.items():
            first = [*pre, ['now', 0, [['seq', mash(p, 6, 'A1')]]]]
            put('psy', say(f'{n}, {A}'), 'Psylocke', [*first, END])
            for y in (60, 110):
                put('pslam', say(f'{n}, {A}, super jump, air chain'), 'Psylocke → air', [*first, ['high:40', 60, []], ['free', 40, []], *jump(y)])
            for w in (0, 5):
                put('psysnap', say(f'{n}, {A}, snapback (1 bar)'), 'Psylocke snap', [*first, ['high:25', 60, []], *([[f'wait:{w}', 0, []]] if w else []), ['now', 0, [['seq', SNAP]]], END], bars=1)
            for w in (0, 4, 8):
                put('msnap', say(f'{n}, snapback (1 bar)'), 'chain → snap', [*pre, ['now', 0, [['seq', mash(p)]]], ['hit', 24, []], *([[f'wait:{w}', 0, []]] if w else []), ['now', 0, [['seq', SNAP]]], END], bars=1)
            # (Psylocke called just before the snapback: she hits the assist after it has sent him up, and he is in the air for longer)
            for w, g in ((0, 1), (0, 5), (5, 1), (5, 5), (10, 1)) if ATT != 'storm' else ():
                put('psysnap', say(f'{n}, {A} into the snapback (1 bar)'), 'Psylocke snap', [*pre, ['now', 0, [['seq', mash(p)]]], ['hit', 24, []], *([[f'wait:{w}', 0, []]] if w else []),
                                                                                     ['now', 0, [['seq', [[5, ['A1'], 2], [5, [], g], *SNAP]]]], END], bars=1)
            # (her button pressed on the way to the snapback's own: as late as she can be called, and the snapback as early as the chain lets it)
            for w in (4, 6, 8, 10) if ATT == 'iron_man' and p == '2LP' else ():
                put('psysnap', say(f'{n}, {A} into the snapback (1 bar)'), 'Psylocke snap', [*pre, ['now', 0, [['seq', mash(p)]]], ['hit', 24, []], [f'wait:{w}', 0, []],
                                                                                     ['now', 0, [['seq', [[2, [], 2], [3, ['A1'], 1], [3, [], 1], [6, ['A1'], 2], [5, [], 1], *motion('236', ('A1',))]]]], END], bars=1)
        for p, n in LAUNCH[ATT].items():
            for q, m in (None, None), *MID.items():
                mid = [['now', 0, [['seq', mash(q)]]], ['hit', 24, []]] if q else []
                put('launch', say(f'{m + " → " if m else ""}{n} launcher, air chain'), f'{n} → air', [*pre, *mid, ['now', 0, [['seq', mash(p)]]], *up(40)])
            put('launch', say(f'{n} launcher, air chain'), f'{n} → air', [*pre, ['now', 0, [['seq', mash(p)]]], *up(80, 'short')])
        for p, n in HARD.items():
            for w in (0, 3, 6):
                put('hsnap', say(f'{n}, snapback (1 bar)'), f'{n} → snap', [*pre, ['now', 0, [['seq', mash(p)]]], ['hit', 30, []], *([[f'wait:{w}', 0, []]] if w else []), ['now', 0, [['seq', SNAP]]], END], bars=1)
        put('snap', say('snapback (1 bar)'), 'Snapback', [*pre, ['now', 0, [['seq', SNAP]]], END], bars=1)
        if ATT == 'storm':
            both(pre, say, A)

    def both(pre, say, A):
        """Storm's ways to catch the assist too. He lands beside her on frame 23 and pushes her back, and a medium chained at once has sent the defender just out
        of the snapback's reach by then: it is cancelled later, or the punch comes later, or meets them both"""
        snap = lambda w=0: [*([[f'wait:{w}', 0, []]] if w else []), ['now', 0, [['seq', SNAP]]], END]
        for w in (1, 2, 3, 4, 5, 6, 7, 8, 10, 12):
            put('snap', say('snapback (1 bar)'), 'Snapback', [*pre, *snap(w)], bars=1)
        for p, n in MID.items():
            for d in (4, 8, 12):
                for w in (0, 5):
                    put('msnap', say(f'{n}, snapback (1 bar)'), 'chain → snap', [*pre, [f'wait:{d}', 0, []], ['now', 0, [['seq', mash(p, 3)]]], ['hit', 20, []], *snap(w)], bars=1)
            for y in (150, 110, 70):
                put('psysnap', say(f'{n}, {A}, snapback (1 bar)'), 'Psylocke snap', [*pre, ['now', 0, [['seq', mash(p, 6, 'A1')]]], ['high:25', 60, []], [f'fall:{y}', 80, [['seq', SNAP]]], END], bars=1)
        for p, n, q, m in (('2LP', 'cr.MP', '2LK', 'cr.MK'), ('5LP', 's.MP', '2LK', 'cr.MK'), ('5LP', 's.MP', '5LK', 's.MK')):
            for w in (0, 5):
                put('msnap', say(f'{n} → {m}, snapback (1 bar)'), 'chain → snap', [*pre, ['now', 0, [['seq', mash(p)]]], ['hit', 24, []], ['now', 0, [['seq', mash(q)]]], ['hit', 24, []], *snap(w)], bars=1)
        for p, n in (('2LP', 'cr.LP'), ('5LP', 's.LP'), ('2LK', 'cr.LK')):
            for w in (0, 5):
                put('msnap', say(f'link {n}, snapback (1 bar)'), 'link → snap', [*pre, ['free', 40, [['seq', mash(p, 3)]]], ['hit', 14, []], *snap(w)], bars=1)

    if a in LIGHT:
        from_light([], {'slp': 's.LP → '}.get(a, 'cr.LK → '))
    elif a in LANDS:
        low = [['free', 70, [['seq', mash('2LK', 3)]]], ['hit', 14, []]]
        from_light(low, 'land, cr.LK → ')
        if ATT == 'iron_man' and a in ('tjf', 'tjx'):
            # (he lands too late for a cr.LK off the first j.LK: the j.MK chained to it holds the defender for longer)
            low2, t2 = [['now', 0, [['seq', mash('5LK', 4)]]], ['free', 70, [['seq', mash('2LK', 3)]]], ['hit', 14, []]], 'j.MK, land, cr.LK → '
            put('launch', f'{t2}s.HK launcher, air chain', 's.HK → air', [*low2, ['now', 0, [['seq', mash('5HK')]]], *up(40)])
            for p, n in MID.items():
                first = [*low2, ['now', 0, [['seq', mash(p)]]], ['hit', 24, []]]
                put('launch', f'{t2}{n} → s.HK launcher, air chain', 's.HK → air', [*first, ['now', 0, [['seq', mash('5HK')]]], *up(40)])
                put('pslam', f'{t2}{n}, Psylocke (A1), super jump, air chain', 'Psylocke → air', [*low2, ['now', 0, [['seq', mash(p, 6, 'A1')]]], ['high:40', 60, []], ['free', 40, []], *jump(60)])
                for w in (0, 4):
                    put('msnap', f'{t2}{n}, snapback (1 bar)', 'chain → snap', [*first, *([[f'wait:{w}', 0, []]] if w else []), ['now', 0, [['seq', SNAP]]], END], bars=1)
                for w in (5, 10):
                    put('psysnap', f'{t2}{n}, Psylocke (A1) into the snapback (1 bar)', 'Psylocke snap', [*first, [f'wait:{w}', 0, []], ['now', 0, [['seq', [[5, ['A1'], 2], [5, [], 1], *SNAP]]]], END], bars=1)
        called = [['now', 0, [['seq', [[5, ['A1'], 2], [5, [], 1]]]]]]
        # (Psylocke called as the air normal hits)
        for q, m in (None, None), ('5LK', 'j.MK'):
            pre = [['now', 0, [['seq', mash(q, 4, 'A1')]]]] if q else called
            t = f'{m + ", " if m else ""}Psylocke (A1) on the hit'
            put('psy', t, 'Psylocke', [*pre, END])
            put('psy', f'{t}, land, cr.LK → cr.MK', 'Psylocke', [*pre, *low, ['now', 0, [['seq', mash('2LK')]]], END])
            put('psy', f'{t}, land, cr.LK', 'Psylocke', [*pre, *low, END])
            put('pslam', f'{t}, land, super jump, air chain', 'Psylocke → air', [*pre, ['high:60', 80, []], ['free', 40, []], *jump(60)])
            for w in (0, 5):
                put('psysnap', f'{t}, land, snapback (1 bar)', 'Psylocke snap', [*pre, ['high:25', 80, []], ['free', 40, []], *([[f'wait:{w}', 0, []]] if w else []), ['now', 0, [['seq', SNAP]]], END], bars=1)
        for p, n in LAUNCH[ATT].items():
            put('launch', f'land, {n} launcher, air chain', f'{n} → air', [['free', 70, [['seq', mash(p, 4)]]], *up(40)])
            put('launch', f'land, dash, {n} launcher, air chain', f'dash {n} → air', [['free', 70, [['seq', dash([5, [], 3], *mash(p, 4))]]], *up(40)])
            put('launch', f'j.MK, land, {n} launcher, air chain', f'{n} → air', [['now', 0, [['seq', mash('5LK', 4)]]], ['free', 70, [['seq', mash(p, 4)]]], *up(40)])
        put('snap', 'land, snapback (1 bar)', 'Snapback', [['free', 70, [['seq', SNAP]]], END], bars=1)
        if a == 'la':
            again = lambda *ds: [x for i, d in enumerate(ds) for x in ([['wait:8', 0, []]] if i else []) + [['now', 0, [['seq', [[d, [], 1], [d, ['HP', 'LK'], 2], [d, [], 1]] * 5]]]]]
            for ds in ((6,), (3,), (9,), (6, 6), (3, 3), (9, 6)):
                t = 'Lightning Attack again' + (', twice' if len(ds) > 1 else '')
                put('air', t, 'L. Attack again', [*again(*ds), END])
                put('hyper', f'{t}, Lightning Storm (1 bar)', 'Lightning Storm', [*again(*ds), ['now', 0, [['seq', motion('41236', ('LP', 'HP'), 3)]]], END], bars=1, hyper=True)
        for m, b, n in AIR_HYPER[ATT]:
            for w in (0, 6, 14):
                put('hyper', f'cancelled into {n} (1 bar)', n, [[f'wait:{w}', 0, []] if w else ['now', 0, []], ['now', 0, [['seq', motion(m, b, 2)]]], END], bars=1, hyper=True)
        if ATT == 'sentinel':
            for b in ('LP', 'HP'):
                put('air', 'cancelled into Rocket Punch', 'Rocket Punch', [['now', 0, [['seq', motion('236', (b,), 2)]]], END])
        if a in ('flyhi', 'flk', 'air0'):
            off = motion('214', ('LK', 'HK'))
            for p, n in [*LAUNCH[ATT].items(), ('2LK', 'cr.LK')]:
                put('launch', f'out of Flight, land, {n}', f'unfly {n}', [['now', 0, [['seq', off]]], ['ground', 60, []], ['free', 30, [['seq', mash(p, 4)]]], *up(40)])
            for q in ('5LP', '5LK', '5HP'):
                put('air', f'the air chain on: j.{q[1:]}', 'air chain', [['now', 0, [['seq', mash(q, 8)]]], END])
    elif a == 'shk':
        for y in (20, 50, 90):
            for s in SERIES:
                put('air', 'super jump, air chain', 'air chain', up(y, s, 'now'))
        for w in (0, 2, 5, 9):
            put('snap', 's.HK, snapback (1 bar)', 's.HK → snap', [[f'wait:{w}', 0, []] if w else ['now', 0, []], ['now', 0, [['seq', SNAP]]], END], bars=1)
        for y in (140, 90, 50):
            put('psysnap', 'Psylocke (A1), snapback as the defender falls (1 bar)', 'Psylocke snap', [['now', 0, [['seq', [[5, ['A1'], 2], [5, [], 1]]]]], ['hit', 60, []], [f'fall:{y}', 80, [['seq', SNAP]]], END], bars=1)
            put('psy', 'Psylocke (A1), super jump, air chain', 'Psylocke → air', [['now', 0, [['seq', [[5, ['A1'], 2], [5, [], 1]]]]], ['hit', 60, []], ['free', 60, []], *jump(y)])
            for p, n in LAUNCH[ATT].items():
                put('launch', f'the {n} again as the defender falls, air chain', f'{n} again', [['free', 80, []], [f'fall:{y}', 60, [['seq', mash(p, 4)]]], *up(40)])
    elif a in HEAVY:
        for p, n in LAUNCH[ATT].items():
            put('launch', f's.HP → {n} launcher, air chain', f'{n} → air', [['now', 0, [['seq', mash(p)]]], *up(40)])
            put('launch', f's.HP, link {n} launcher, air chain', f'{n} → air', [['free', 60, [['seq', mash(p, 4)]]], *up(40)])
        for w in (0, 3, 6):
            put('snap', 's.HP, snapback (1 bar)', 's.HP → snap', [[f'wait:{w}', 0, []] if w else ['now', 0, []], ['now', 0, [['seq', SNAP]]], END], bars=1)
        put('psy', 's.HP, link cr.LK → cr.MK, Psylocke (A1)', 'Psylocke', [['free', 60, [['seq', mash('2LK', 3)]]], ['hit', 14, []], ['now', 0, [['seq', mash('2LK', 6, 'A1')]]], END])
        put('snap', 's.HP, link cr.LK → cr.MK, snapback (1 bar)', 'chain → snap', [['free', 60, [['seq', mash('2LK', 3)]]], ['hit', 14, []], ['now', 0, [['seq', mash('2LK')]]], ['hit', 24, []], ['now', 0, [['seq', SNAP]]], END], bars=1)
        for m, b, n in HYPER[ATT]:
            for w in (0, 6):
                put('hyper', f's.HP, cancelled into {n} (1 bar)', n, [[f'wait:{w}', 0, []] if w else ['now', 0, []], ['now', 0, [['seq', motion(m, b, 2)]]], END], bars=1, hyper=True)
        put('psy', 's.HP, Psylocke (A1)', 'Psylocke', [['now', 0, [['seq', [[5, ['A1'], 2], [5, [], 1]]]]], END])
    elif a in SPECIAL[ATT]:
        for m, b, n in HYPER[ATT]:
            for w in (0, 6, 14):
                put('hyper', f'cancelled into {n} (1 bar)', n, [[f'wait:{w}', 0, []] if w else ['now', 0, []], ['now', 0, [['seq', motion(m, b, 2)]]], END], bars=1, hyper=True)
        put('psy', 'Psylocke (A1)', 'Psylocke', [['now', 0, [['seq', [[5, ['A1'], 2], [5, [], 1]]]]], END])
        for p, n in [*LAUNCH[ATT].items(), ('2LK', 'cr.LK')]:
            put('launch', f'dash in, {n}', f'dash {n}', [['free', 80, [['seq', dash([5, [], 6], *mash(p, 4))]]], *up(40)])
        for w in (0, 6):
            put('snap', 'snapback (1 bar)', 'Snapback', [[f'wait:{w}', 0, []] if w else ['now', 0, []], ['now', 0, [['seq', SNAP]]], END], bars=1)
            put('snap', 'dash in, snapback (1 bar)', 'dash → snap', [['free', 80, [['seq', dash([5, [], 1 + w], *SNAP)]]], END], bars=1)
    elif a == 'dashpsy':
        for p, n in [*LAUNCH[ATT].items(), ('2LK', 'cr.LK')]:
            for w in (3, 9, 15):
                put('launch' if n != 'cr.LK' else 'pfu', f'dash in, {n}{", air chain" if n != "cr.LK" else ""}', f'dash {n}', [['free', 60, [['seq', dash([5, [], w], *mash(p, 4))]]], *(up(40) if n != 'cr.LK' else [END])])
        for y in (60, 110):
            put('pslam', 'super jump, air chain', 'air chain', [['free', 60, []], *jump(y)])
            put('pslam', 'dash in, super jump, air chain', 'dash, air chain', [['free', 60, [['seq', dash([5, [], 2])]]], *jump(y)])
        for w in (0, 2, 4, 8):
            put('snap', 'dash in, snapback as the defender falls (1 bar)', 'dash → snap', [['free', 60, [['seq', dash([5, [], 1 + w], *SNAP)]]], END], bars=1)
        put('snap', 'snapback (1 bar)', 'Snapback', [['free', 60, [['seq', SNAP]]], END], bars=1)
    return out


def start(s):
    return s['last'] + 1


def job(d, k, s, m, v, call):
    o = Q.job(d, k, s, m, [[start(s), 'do', v['ev']]], 'cg', dfn=[[start(s), 'guard', 1]], window=s['last'] + 230)
    return {**o, 'say': v['say'], **({'call': True} if call else {}), **({'bars': 1} if v.get('bars') else {}), **({'hyper': True} if v.get('hyper') else {})}


def hits(o):
    """the states to go on from (the throw attempt on frame 1 isn't a column on the page)"""
    return {k: s for k, s in o.items() if s['k'] == 'hit' and s['a'] != 'thr1'}


def more(S, only, call):
    """lab(), but for what a round has played already"""
    R = reads(call)
    return [j for j in lab(S, only, call) if j['m'] not in R.get((j['def'], j['state']), {})]


def lab(S, only, call):
    return [job(d, k, s, m, v, call) for d in (only or FEW) for k, s in Q.loose(hits(S.get(d, {}))).items() if s['a'] not in LIKE for m, v in pool(s['a']).items()]


# ---------- what each gives ----------
def kind(v):
    """what a play came to: a double snapback, a snapback, a hit confirm, a combo nothing follows, or None"""
    if not v['combo'] or v['side'] != 'M':
        return None
    if 'gone' in v:                          # (a play that spends the bar on a snapback)
        return ('double' if v.get('hb') else 'snap') if v['snapped'] and v['gone']['r'] and v['snap_at'] <= v['last'] else None
    return 'confirm' if v['conf'] else 'hit'


GROUP = {'double': 'snap', 'snap': 'snap', 'confirm': 'go', 'hit': 'low'}


def reads(call, only=None):
    """{(defender, state): {follow-up: (kind, its read, the round)}} of every round played (only: one defender's). A read is kept beside its round
    (<round>.reads.json), so a play is read once, until it is played again or second_read.py changes"""
    out = collections.defaultdict(dict)
    for p in sorted(SIM.glob('*')) if SIM.exists() else ():
        if not p.is_dir() or p.name.endswith('.reads') or p.name.startswith('call_') != call:
            continue
        for q in p.glob('*') if only is None else [p / only]:
            keep, fs = SIM / f'{p.name}.reads' / f'{q.name}.json', sorted(q.glob('*.gz')) if q.exists() else []
            if not fs:
                continue
            old = json.loads(keep.read_text(encoding='utf-8')) if keep.exists() and keep.stat().st_mtime > (HERE / 'second_read.py').stat().st_mtime else {}
            new = [f for f in fs if old.get(f.name, [0, 0, 0])[2] != f.stat().st_mtime]
            if new:
                old.update((f.name, [*v, f.stat().st_mtime]) for f, v in zip(new, _all(new)))
                keep.parent.mkdir(exist_ok=True)
                keep.write_text(json.dumps(old), encoding='utf-8')
            for (d, k, m, r), v, _ in old.values():
                out[d, k][m] = kind(v), v, p.name
    return out


def _all(fs):
    import second_read as RD
    if len(fs) < 40:
        return [RD.one(f) for f in fs]
    with ProcessPoolExecutor(6) as ex:
        return list(ex.map(RD.one, fs, chunksize=20))


def cover(S, R):
    """{(setup, follow-up, what it comes to): how many states it does so on}"""
    c = collections.Counter()
    for (d, k), r in R.items():
        if k in S.get(d, {}):
            a = S[d][k]['a']
            c.update((LIKE.get(a, a), m, x) for m, (x, _, rnd) in r.items() if x and 'relaunch' not in rnd)
    return c


BEST = {'double': 4, 'confirm': 3, 'snap': 2, 'hit': 1}


GROUPS = {'s': (7, 8), 'cr': (9, 10), 'j': (11, 12)}
#: a normal as the traces name it: (m_g, m_i)
MOVE = {(GROUPS[p][b == 'K'], i): f'{p}.{s}{b}' for p in GROUPS for i, s in enumerate('LMH') for b in 'PK'}
NORMAL = re.compile(r'(?:cr|s|j)\.[LMH][PK]')


def moves(fr, a, b):
    """what the attacker does from a to b: [the frame it begins, its name (snapback, a hyper: snap; a special: None)]"""
    out, prev = [], None
    for f in range(a - 1, b + 1):
        u = fr.get(f)
        if u:
            k = (u['m_act'], u['m_g'], u['m_i']) if u['m_act'] in (20, 21, 29) else None
            if k and k != prev and f >= a:
                out.append([f, 'snap' if k[0] == 29 else MOVE.get(k[1:])])
            prev = k
    return out


def said(s, m, v, p):
    """a follow-up's words [long, short] as its recording has them, or None where what they name isn't there. The game picks the button's strength in a chain
    (after s.LP a light kick is s.LK, after cr.LK a medium), a launcher can miss, and the snapback's button can bring Psylocke too: the words are the
    moves that came out and hit in the combo"""
    import second_read as RD
    import cast_scenes as SC
    t = RD.load(p)
    fr, (text, short) = SC.frames_of(t), t['job']['say']
    last, own = v['last'] or 0, [h[0] for h in v['hits'] if h[1] == 'r' and h[0] <= (v['last'] or 0)]
    end = v['snap_at'] if 'snap' in m and v.get('snap_at') else last
    # (a setup off the air names what comes after it, one on the ground its own normal too)
    after = s['a'] in LANDS or s['a'] in ('proj', 'swp', 'dashpsy')
    did = [x for x in moves(fr, s['last'] + 1 if after else s['at'] - 14, end) if x[1]]
    hit = lambda i: any(did[i][0] <= f < (did[i + 1][0] if i + 1 < len(did) else end + 1) for f in own)
    i, swap = 0, []
    for w in NORMAL.finditer(text):
        k = next((j for j in range(i, len(did)) if did[j][1] == w[0] and hit(j)), None)
        if k is None:
            # (the same button at another strength, or from the other stance)
            alike = lambda x: x[-1] == w[0][-1] and (x[:-2] == w[0][:-2] or x[-2:] == w[0][-2:] and 'j.' not in x + w[0])
            other = lambda x: x[:-1] == w[0][:-1]      # (or the other button: a press of the move before it, still in the buffer)
            k = next((j for g in (alike, other) for j in range(i, len(did)) if g(did[j][1]) and hit(j)), None)
        if k is None:
            swap.append((w, None))
            if w[0] != 'j.MK':
                break
            continue
        swap.append((w, did[k][1]))
        i = k + 1
    for w, now in reversed(swap):
        if now:
            text = text[:w.start()] + now + text[w.end():]
            short = short.replace(w[0], now)
        elif w[0] == 'j.MK':
            text = text[:w.start()] + re.sub(r'^, ', '', text[w.end():])
        else:                               # (it ends before this one)
            text = re.sub(r'(?: → |, | |^)(?:land, |dash, |dash in, |link )?$', '', text[:w.start()])
            l = NORMAL.findall(text)
            short = l[-1] if l else ''
    if 'air chain' in text and not any(x[1].startswith('j.') and x[0] > s['last'] and hit(j) for j, x in enumerate(did)):
        text = re.sub(r'(?:, land)?(?:, super jump)?(?:, |^)air chain.*', '', text)
        short = short.replace(' → air', '')
    psy = any((fr.get(f) or {}).get('p_be') for f in range(s['last'] + 2, end + 1))
    if s['a'] != 'dashpsy':
        if 'Psylocke' in text and not psy:
            return None
        if psy and 'Psylocke' not in text:
            text, n = re.subn(r', snapback', ', Psylocke (A1) into the snapback', text)
            text += '' if n else ', Psylocke (A1)'
    if 'snapback' in text and 'snap' not in [x[1] for x in did]:
        return None
    first = {'slp': 's.LP', **dict.fromkeys(('meaty', 'late', 'flylo'), 'cr.LK'), 'thr4': 's.HP', 'shk': 's.HK'}.get(s['a'])
    return None if not text or text in (first, 'dash in', 'land') else [text, short]


def shown(s, r, C, at=None):
    """the follow-ups the page lists after a hit: of each sort (launch, pslam, ...) the one that comes to most, by way of what works on the most
    states; the ones nothing follows only where there is nothing better. at: the (defender, state). -> [(the page's name for it, follow-up, kind, read, round, its words)]"""
    a, by = LIKE.get(s['a'], s['a']), {}
    for m, (x, v, rnd) in r.items():
        # (a relaunch that loses the assist: the double snapback alone is what counts)
        if not x or 'relaunch' in rnd and not (v.get('fu') or {}).get('up'):
            continue
        n = 'snap' if x in ('double', 'snap') else m.rstrip('0123456789')
        # (Storm's chain straight into the snapback before one that spends Psylocke's call, where both go on to the KO: the others' brings her out anyway)
        up = bool((v.get('fu') or {}).get('up'))
        w = BEST[x], up, ATT == 'storm' and up and m.startswith('msnap'), C[a, m, x], m
        by.setdefault(n, []).append((w, m, x, v, rnd))
    for n, l in list(by.items()):
        for q in sorted(l, key=lambda q: q[0], reverse=True):
            say = said(s, q[1], q[3], SIM / q[4] / at[0] / f'{at[1]}_{q[1]}_cg.json.gz')
            if say:
                by[n] = (*q, say)
                break
        else:
            del by[n]
    l = sorted(by.items(), key=lambda q: q[1][0], reverse=True)
    go = [q for q in l if q[1][2] == 'confirm'][:3] or [q for q in l if q[1][2] == 'hit'][:2]
    return [(n, *q[1:]) for n, q in l if (n, q) in go or n == 'snap']


def show(S, call):
    R, c, n = reads(call), collections.defaultdict(collections.Counter), collections.Counter()
    P = {}
    for (d, k), r in R.items():
        s = S.get(d, {}).get(k)
        if not s:
            continue
        n[s['a']] += 1
        P.setdefault(s['a'], pool(s['a']))
        got = {x for x, _, _ in r.values() if x}
        for x in got or {'none'}:
            c[s['a']][x.upper()] += 1
        for m, (x, _, _) in r.items():
            if x:
                c[s['a']][m, x] += 1
    for a, x in c.items():
        print(f'\n## {ATT} {a}: {n[a]} states;', {k: v for k, v in x.items() if isinstance(k, str)})
        for g in ('double', 'snap', 'confirm', 'hit'):
            for (m, _), v in sorted(((k, v) for k, v in x.items() if k[1] == g), key=lambda q: -q[1])[:5]:
                print(f"   {g:8} {v:3} {m} {P[a].get(m, {}).get('say', ['?'])[0]}")


def following(S, only, call, n):
    """for every state without a hit confirm, or a snapback (with the call, one that catches both), the n follow-ups not played on it yet that
    gave one on the most states of its setup; where the setup has no hit confirm at all, one whose hits combo"""
    R, W = reads(call), collections.defaultdict(lambda: collections.defaultdict(set))
    for (d, k), r in R.items():
        if k in S.get(d, {}):
            for m, (x, _, _) in r.items():
                if x:
                    a = S[d][k]['a']
                    W[LIKE.get(a, a), x][m].add((d, k))
    if call:
        # (what follows the same setup without the call is worth a try with it: Commando may not be in the way yet)
        T = json.loads((DIR / 'states.json').read_text(encoding='utf-8'))
        for (d, k), r in reads(False).items():
            a = (T.get(d, {}).get(k) or {}).get('a')
            for m, (x, _, _) in r.items():
                if a and x in ('confirm', 'hit'):
                    W[LIKE.get(a, a), x][m].add((d, k, 'uncalled'))
    out = []
    for d, o in S.items():
        if only and d not in only:
            continue
        for k, s in hits(o).items():
            had, P, a = R.get((d, k), {}), pool(s['a']), LIKE.get(s['a'], s['a'])
            got, go = {x for x, _, _ in had.values()}, {}
            for want in (*(('confirm',) if W[a, 'confirm'] else ('hit',)), *(('double',) if call else ()), 'snap'):
                if want in got or want == 'snap' and 'double' in got or want == 'snap' and call and W[a, 'double']:
                    continue
                l = sorted(((-len(v), m) for m, v in W[a, want].items() if m not in had and m in P))
                go.update({m: P[m] for _, m in l[:n]})
            out += [job(d, k, s, m, v, call) for m, v in go.items()]
    return out


#: after a snapback that caught both, his launcher at the assist (test_pair_second.py relaunch): its button and how close he walks in
AGAIN = {'storm': ('5HK', 250), 'iron_man': ('5HK', 140), 'sentinel': ('5HK', 290)}


def ways():
    """how he gets the assist up the first time (he falls at the edge of the screen about 47 frames after the snapback's hit, and leaves 10 later): out
    of a dash the launcher (d), a cr.LK chained into it (m), or a cr.LK that pops him up and a second dash into it (x); and the loop: the launcher as he
    falls to a height (y), or mashed (h: Iron Man and Sentinel are free about as he lands)"""
    press, near = AGAIN[ATT]
    b, h = list(btn(press)), {'btn': list(btn(press)), 'mash': 90}
    y = lambda n: {'y': n, 'near': near, 'n': 18, 'btn': b}
    in_ = lambda w, *then: ['free', 70, [['seq', dash([5, [], 1 + w], *then)]]]
    d = lambda w: [in_(w, *mash(press, 5))]
    m = lambda w: [in_(w, *mash('2LK', 3), *mash(press, 8))]
    # (b: the dash buffered with two punches through the snapback's recovery, a frame or two sooner)
    quick = lambda w, *then: ['now', 0, [['press', 'dashing', [6, ['LP', 'HP']], 50], ['seq', [[5, [], 1 + w], *then]]]]
    b_ = lambda w: [quick(w, *mash(press, 6))]
    q = lambda w: [quick(w, *mash('2LK', 3), *mash(press, 8))]
    x = lambda w: [in_(0, *mash('2LK', 3)), ['hit', 1, []], in_(w, *mash(press, 6))]
    if ATT == 'storm':
        return {**{f'd{w}y{n}': {**y(n), 'first': d(w)} for w in (0, 5) for n in (450, 400)}, 'd0h': {**h, 'first': d(0)}, 'm0y450': {**y(450), 'first': m(0)}, 'm5y450': {**y(450), 'first': m(5)},
                **{f'b{w}y450': {**y(450), 'first': b_(w)} for w in (0, 3, 6)}}
    return {**{f'd{w}h': {**h, 'first': d(w)} for w in (0, 3, 6)}, **{f'm{w}h': {**h, 'first': m(w)} for w in (0, 5, 10)}, **{f'x{w}h': {**h, 'first': x(w)} for w in (2, 6)},
            **{f'b{w}h': {**h, 'first': b_(w)} for w in (0, 3, 6, 10)}, **{f'q{w}h': {**h, 'first': q(w)} for w in (0, 4, 8)}}


def relaunch(S, only, few, routes=2, most=99, by=()):
    """every state with a double snapback, by its two best routes: the assist launched over and over after it to the KO, by each of ways(). few: one state
    of each setup only, to see which work; then only by those that did, the best first and the others where it didn't"""
    R, out, seen, W = reads(True), [], collections.Counter(), ways()
    C = cover(S, R)
    won = collections.defaultdict(collections.Counter)      # (by setup and route, by setup, and in all)
    for (d, k), r in R.items():
        for m, (_, v, rnd) in r.items():
            if 'relaunch' in rnd and (v.get('fu') or {}).get('up') and k in S.get(d, {}):
                b, n = m.rsplit('_', 1)
                a = LIKE.get(S[d][k]['a'], S[d][k]['a'])
                for q in ((a, b), a, 'all'):
                    won[q][n] += 1
    for d, o in S.items():
        if only and d not in only or few and d not in FEW:
            continue
        for k, s in hits(o).items():
            r, a = R.get((d, k), {}), LIKE.get(s['a'], s['a'])
            if any('relaunch' in rnd and (v.get('fu') or {}).get('up') for _, v, rnd in r.values()):
                continue
            l = sorted(((C[a, m, 'double'], m) for m, (x, _, rnd) in r.items() if x == 'double' and 'relaunch' not in rnd and (not by or m in by)), reverse=True)[:routes]
            if few and l and (seen[a, d] or seen.update([(a, d)])):
                continue
            for _, m in l:
                _, v, rnd = r[m]
                j = _load(SIM / rnd / d / f'{k}_{m}_cg.json.gz')['job']
                t = v['hb']['at']
                first = lambda n: tuple(-won[q][n] for q in ((a, m), a, 'all'))
                for n in W if few else [n for n in sorted(W, key=first) if won['all'][n] and f'{m}_{n}' not in r][:most]:
                    if (q := f'{m}_{n}') not in r:
                        mag = [[j['mag'][0][0], 'do', j['mag'][0][2][:-1]], [t + 8, 'relaunch', W[n]]]
                        out.append({**j, 'id': f'{k}_{q}_cg', 'm': q, 'mag': mag, 'window': t + 200})
    return out


def _load(p):
    import second_read as RD
    return RD.load(p)


def main(argv):
    call = '--call' in argv
    by = [m for x in argv if x.startswith('by=') for m in x[3:].split(',')]
    argv = [x for x in argv if x != '--call' and not x.startswith('by=')]
    S = json.loads((DIR / f"{'call_' if call else ''}states.json").read_text(encoding='utf-8'))
    if argv[0] == 'show':
        return show(S, call)
    if argv[0] == 'lab':
        name, out = 'lab', lab(S, argv[1:], call)
    elif argv[0] == 'more':
        name, out = argv[1], more(S, argv[2:], call)
    elif argv[0] == 'relaunch':
        name = argv[1]
        # (all, or all:1:2 for one route and its two best ways a state)
        kind, *n = argv[2].split(':')
        out = relaunch(S, argv[3:], kind == 'few', *map(int, n), **({'by': by} if by else {}))
    elif argv[0] == 'play':
        # (these follow-ups on every state of their setups: play <round> by=<follow-up>,...)
        name, R = argv[1], reads(call)
        out = [job(d, k, s, m, P[m], call) for d, o in S.items() if not argv[2:] or d in argv[2:] for k, s in hits(o).items() for P in [pool(s['a'])] for m in by if m in P and m not in R.get((d, k), {})]
    else:
        name, n = argv[1], int(argv[2]) if len(argv) > 2 else 2
        out = following(S, argv[3:], call, n)
    name = ('call_' if call else '') + name
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / f'{name}.json').write_text(json.dumps(out), encoding='utf-8')
    print(ATT, name, len(out), 'plays', dict(collections.Counter(f"{x['a']}" for x in out)))


if __name__ == '__main__':
    main(sys.argv[1:])
