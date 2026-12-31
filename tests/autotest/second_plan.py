"""What test_pair_second.py plays: the states Magneto's setups leave from the real knockdown, his follow-ups from each, and the
defender's answers.

  python tests/autotest/second_plan.py states            -> build/second/states.json, from the first pass's recordings
  python tests/autotest/second_plan.py probe|tune|matrix [defenders] -> build/second/<round>.json
"""
import collections
import gzip
import json
import os
import re
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'tools' / 'autotest')]
import att_measured as M  # noqa: E402
import cast_scenes as C  # noqa: E402

ROOT = HERE.parents[1]
ATT = os.environ.get('SEC_ATT', 'magneto')    # (the others' follow-ups are second_any.py's)
DIR, SIM = (ROOT / 'build' / x / ('' if ATT == 'magneto' else ATT) for x in ('second', 'sim/second'))
SRC = Path(os.environ.get('SEC_SRC') or ROOT / 'build' / 'sim' / 'att')      # the first step's recordings
STUN, CAUGHT = 3, 2
LATEST = 14                                  # a setup's own contact comes by here; later is a punish
LIGHT = ('meaty', 'late', 'slp')             # his light, which chains
BEHIND = ('tjx', 'dashpsy', 'jx')
LANDS = ('tjf', 'tjx', 'ioh', 'ioh2', 'ji')  # an air normal: he lands first
REP = ['sg', 'cg', 'xg', 'ub', 'pb', 'mash', 'nj', 'fj', 'tech', 'srk', 'roll']
tap = lambda f, d, *b, n=1: [f, 'seq', [[d, list(b), n], [5, [], 1]]]


# ---------- the states ----------
def contact(p):
    t = json.loads(p.read_text(encoding='utf-8'))
    q = t['cell']
    if q['d'] == 'tag' or q['a'] == 'bait':
        return None
    ev = [(f, k) for f, k in t['events'] if f >= -2 and k in ('def_block', 'def_dmg', 'def_hit', 'def_thrown')]
    back = [f for f, k in t['events'] if f >= -2 and k in ('att_dmg', 'att_hit', 'att_thrown')]
    if not ev or ev[0][0] > LATEST or back and back[0] <= ev[0][0] + 4:
        return None
    fr = C.frames_of(t)
    at, kind = ev[0]
    # the setup's last hit: those that follow on it in the same stun
    last = at
    for f, _ in ev[1:]:
        if all(fr[g]['r_r1'] in (STUN, CAUGHT) or fr[g]['r_act'] == M.GUARD for g in range(at + 1, f) if g in fr):
            last = f
        else:
            break
    b = fr.get(at + 4) or fr[at]
    mf = next((f for f in sorted(fr) if f > at and M.able(fr[f], 'm')), None)
    rf = next((f for f in sorted(fr) if f > last and M.able(fr[f], 'r')), None)
    out = next((f for f in sorted(fr) if f > last + 1 and fr[f]['r_r1'] == 0 and fr[f]['r_act'] != M.GUARD), None)
    k = 'block' if kind == 'def_block' else 'throw' if kind == 'def_thrown' else 'hit' if b['r_r1'] == STUN else 'armour'
    return {'def': q['def'], 'a': q['a'], 'd': q['d'], 'tr': q['tr'], 'at': at, 'last': last, 'k': k, 'crouch': fr[at]['r_st'] == 1, 'air': b['r_y'] > 4 or fr[at]['r_y'] > 0,
            'anim': [b['r_g'], b['r_i']], 'gap': round(b['m_x'] - b['r_x'], 1), 'mf': mf, 'rf': rf, 'out': out}


def states():
    fs = sorted(SRC.glob(f'{ATT}_*/trace_*.json'))
    with ProcessPoolExecutor(4) as ex:
        cs = [x for x in ex.map(contact, fs, chunksize=40) if x]
    g = collections.defaultdict(list)
    for x in cs:
        # (a block is one state a posture; a hit one a reaction)
        g[x['def'], x['a'], x['at'], x['k'], x['air'], x['crouch'] if x['k'] == 'block' else tuple(x['anim']), round(x['gap'] / 15)].append(x)
    rank = lambda x: (x['tr'], REP.index(x['d']) if x['d'] in REP else 99, x['d'])
    out, n = {}, collections.Counter()
    for k, l in sorted(g.items(), key=str):
        rep = min(l, key=rank)
        n[k[0], k[1], k[3]] += 1
        key = f"{k[1]}_{k[3]}{n[k[0], k[1], k[3]]}"
        out.setdefault(k[0], {})[key] = {**{q: rep[q] for q in ('a', 'd', 'tr', 'at', 'last', 'k', 'air', 'crouch', 'gap', 'mf', 'rf', 'out')}, 'covers': sorted(f"{x['d']}|{int(x['tr'])}" for x in l)}
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / 'states.json').write_text(json.dumps(out), encoding='utf-8')
    print(sum(map(len, out.values())), 'states;', dict(collections.Counter(f"{s['a']} {s['k']}" for o in out.values() for s in o.values())))


# ---------- Magneto's follow-ups ----------
GUARD_AT = lambda f: [f, 'guard', 1]


def ground(s):
    return s['mf'] + (2 if s['a'] == 'tjf' else 0)          # (after the front tri-jump he is free in the air first, and a press there is an air normal)


def chain(s, btn, call=False, n=6):
    """the chain from his light, or a cr.LK as he can act and then the chain: ↓ held, pressed every other frame"""
    if s['a'] in LIGHT:
        f0 = s['at'] + 1
        first = [[f0, 'hold', 2]] + ([[f0, 'seq', [[2, ['A1', btn], 2], [2, [], 1]]]] if call else [])
        f = f0 + (3 if call else 0)
    else:
        f0 = ground(s)
        first = [[f0, 'hold', 2], [f0, 'seq', [[2, (['A1'] if call else []) + ['LK'], 2], [2, [], 1]]]]
        f = f0 + 3
        n = 8
    return first + [[f + 2 * k, 'seq', [[2, [btn], 1], [2, [], 1]]] for k in range(n)], f + 2 * n


def psy(s):
    ev, end = chain(s, 'LK', True)
    return ev + [GUARD_AT(end + 40)]


def heavy(s, btn, then=None):
    """the heavy chained to his light, or pressed as he can act; then: the air combo after the launcher, (way, height)"""
    if s['a'] in LIGHT:
        f0 = s['at'] + 1
        ev, end = [[f0, 'hold', 2]] + [[f0 + 2 * k, 'seq', [[2, [btn], 1], [2, [], 1]]] for k in range(6)], f0 + 12
    else:
        f0 = ground(s)
        ev, end = [[f0, 'hold', 2]] + [[f, 'seq', [[2, [btn], 2]]] for f in (f0, f0 + 2, f0 + 4)], f0 + 6
    return ev + ([[then[2], 'air', then[:2]]] if then else [GUARD_AT(end + 40)])


def dash_low(s, k, wait=0):
    """a dash and the cr.LK out of it, as the defender comes down from the blade"""
    f = ground(s) + wait
    return [[f - 1, 'seq', [[6, [], 1], [5, [], 1], [6, [], 2], [5, [], 1]]], [f + k, 'seq', [[2, ['LK'], 2], [5, [], 1]]], GUARD_AT(f + k + 30)]


def tri(s, wait=None, delay=10):
    j = ground(s) + (wait if wait is not None else {'tjf': 3, 'tjx': 12, 'dashpsy': 12}.get(s['a'], 0))
    dd = 2 if s['a'] in BEHIND else 3
    return [[j, 'seq', [[2, [], 2], [8, [], 3], [5, [], 1]]], [j + delay, 'seq', [[dd, ['LP', 'HP'], 2], [5, [], 1]]], [j + delay + 5, 'seq', [[5, ['LK'], 2], [5, [], 1]]], GUARD_AT(j + delay + 40)]


def shimmy(s):
    stop = max(ground(s), s['rf'] or 0)
    return ([[ground(s), 'guard', 4]] if stop > ground(s) else []) + [[stop, 'guard', 1]]


def throw(s, k):
    f = ground(s)
    return [[f, 'walk', 6], [f + k, 'seq', [[6, ['HP'], 2], [5, [], 1]]], GUARD_AT(f + k + 2)]


# ---------- the defender's answers ----------
def answer(r, s, window, rev=None):
    c = s['at'] + 1
    rf = s['rf'] or c + 22
    if r in ('cg', 'sg', 'ub'):
        return [[c, 'guard', {'cg': 1, 'sg': 4, 'ub': 7}[r]]]
    if r == 'mash':
        return [[c, 'guard', 2]] + [tap(f, 5, 'LP') for f in range(c, window - 10, 2)]
    if r == 'thr':
        return [[c, 'guard', 4]] + [tap(f, 5, 'HP') for f in range(max(c, rf - 2), window - 10, 2)]
    if r == 'pb':
        return [[c, 'guard', 1]] + [tap(f, 5, 'LP', 'HP') for f in range(c, c + 24, 2)]
    if r == 'srk':
        return [[c, 'guard', 1]] + [[f, 'rev', rev, f == c + 1] for f in range(c + 1, max(rf, c) + 50)]
    raise KeyError(r)


def reversal(slug):
    """his reversal's motion as a buffer: the button on its last step and once more two frames on; None where he has none, or it is charged"""
    import test_wakeup_all as WA
    c = json.loads((WA.WAKE / f'{slug}.json').read_text(encoding='utf-8'))['character']
    if not c['reversal'] or WA.charge_of(c['reversal']):
        return None
    try:
        seq, last = WA.motion_of(c['reversal'])
    except WA.Skip:
        return None
    b = seq[-1][1]
    return [*seq[:-1], (last, b, 1), (last, [], 1), (last, b, 1), (5, [], 1)]


NAT = json.loads((HERE / 'real_nat.json').read_text(encoding='utf-8'))
AIR = {d: NAT[f'magneto|{d}|slam']['slam'] if NAT.get(f'magneto|{d}|slam') else ['dash', 60] for d in [k.split('|')[1] for k in NAT if k.startswith('magneto|')]}


def job(d, key, s, m, mag, r='cg', dfn=None, window=None):
    w = window or s['last'] + 110
    return {'id': f'{key}_{m}_{r}'.replace(' ', ''), 'state': key, 'def': d, 'a': s['a'], 'd': s['d'], 'tr': s['tr'], 'cut': s['at'], 'last': s['last'], 'm': m, 'r': r, 'mag': mag, 'dfn': dfn or answer(r, s, w), 'window': w}


def loose(o):
    """one state for a setup's hits that differ only in the reaction or a little in the distance: to time a follow-up on"""
    seen = {}
    for k, s in o.items():
        seen.setdefault((s['a'], s['k'], s['air'], round(s['gap'] / 40)), k)
    return {k: o[k] for k in seen.values()}


def probe(S, only):
    """what each kind of hit gives: Psylocke's chain, the heavies, the launcher's air combo"""
    out = []
    for d, o in S.items():
        if only and d not in only:
            continue
        for k, s in loose({k: s for k, s in o.items() if s['k'] == 'hit' and s['mf']}).items():
            if s['a'] != 'dashpsy':
                out.append(job(d, k, s, 'psy', psy(s)))
            if s['a'] not in ('tjf', 'tjx', 'dashpsy', 'crhp'):
                out.append(job(d, k, s, 'crhp', heavy(s, 'HP')))
                out.append(job(d, k, s, 'crhk', heavy(s, 'HK')))
            if s['a'] == 'crhp':
                out.append(job(d, k, s, 'air', [[s['at'] + 1, 'air', AIR[d]]], window=s['at'] + 200))
    return out


DASH_AT = (16, 20)
THROW_AT = {'meaty': (7, 10, 13, 16), 'slp': (7, 10, 13, 16), 'tjf': (9, 12, 15, 18), 'tjx': (9, 12, 15, 18)}
BLOCKS = ('meaty', 'slp', 'tjf', 'tjx')      # the blocked setups that leave both a choice: his lights and the tri-jumps


def follow(s, r, k):
    """after Psylocke's blade launched him: a super jump after him and j.LK, k frames after Magneto is free (r: the probe's read)"""
    f = r['free']['m']
    ev, _ = chain(s, 'LK', True)
    return ev + [[f - 6, 'release'], [f, 'seq', [[2, [], 2], [9, [], 3], [5, [], 1]]], [f + k, 'seq', [[5, ['LK'], 1], [5, [], 1]]], GUARD_AT(f + 60)]


def blade_air(s, r, d, y, dash=0, w=1, way=None):
    """after the blade: the super jump, j.LK at height y, the air dash and the slam (the same air combo as the launcher's)"""
    f = r['free']['m']
    ev, _ = chain(s, 'LK', True)
    if dash:                  # (a dash in first: the launch leaves him about 200 units away)
        ev, g = ev + [[f - 6, 'release'], [f, 'seq', [[6, [], 2], [5, [], 1], [6, [], 2], [5, [], 1]]]], f + 3 + dash
    else:
        ev, g = ev + [[f - 6, 'release']], f
    return ev + [[g, 'seq', [[2, [], 2], [9, [], 2]]], [g + 4, 'air', [way or AIR[d][0], y, w]]]


def probed(name='probe'):
    """{(defender, state): {follow-up: its read}}"""
    import second_read as RD
    out = collections.defaultdict(dict)
    fs = sorted((SIM / name).glob('*/*.gz'))
    with ProcessPoolExecutor(4) as ex:
        for (d, st, m, r), v in ex.map(RD.one, fs, chunksize=30):
            out[d, st][m if r == 'cg' else f'{m}|{r}'] = v
    return out


def tune(S, only):
    """the follow-ups that need their own timing: the j.LK after the blade, the air combo out of the chained launcher, the dash after
    a blade of the setup's own, and off a block the throw and the next tri-jump"""
    out, P = [], probed()
    for d, o in S.items():
        if only and d not in only:
            continue
        for k, s in loose({k: s for k, s in o.items() if s['k'] == 'hit' and s['mf']}).items():
            r = P.get((d, k), {})
            q = r.get('psy')
            if q and q['combo'] and q['y'] > 100 and q['free']['m']:
                out.append(job(d, k, s, 'psj8', follow(s, q, 8), window=q['free']['m'] + 90))
                out += [job(d, k, s, f'pslam{n}', up_slam(s, q, d, n), window=q['free']['m'] + 160) for n in SLAM_AT]
            q = r.get('crhp')
            if q and q['combo'] and q['y'] > 100:
                for y in sorted({AIR[d][1], 30, 60}) if AIR[d][0] == 'dash' else [AIR[d][1]]:
                    out.append(job(d, k, s, f'launch{y}', heavy(s, 'HP', [AIR[d][0], y, q['at'] + 1]), window=q['at'] + 200))
            if s['a'] == 'dashpsy':
                out += [job(d, k, s, f'pfu{n}', dash_low(s, n)) for n in DASH_AT]
        seen = set()
        for k, s in o.items():
            if s['k'] != 'block' or s['a'] not in BLOCKS or s['a'] in seen or not s['mf']:
                continue
            seen.add(s['a'])
            out += [job(d, k, s, f'throw{n}', throw(s, n)) for n in THROW_AT[s['a']]]
            w = {'tjf': 3, 'tjx': 12}.get(s['a'], 0)
            out += [job(d, k, s, f'tj{w + x}d{y}', tri(s, w + x, y)) for x, y in ((0, 10), (0, 12), (3, 10))]
    return out


SLAM_AT = (5, 301, 804, 807, 1301, 1304, 1307)


def up_slam(s, r, d, n):
    """the blade's air combo by its number: height * 10 + the frames in the air dash before j.LK; under 100, a dash on the ground of n frames
    and the launcher's own air combo"""
    return blade_air(s, r, d, 60, n) if n < 100 else blade_air(s, r, d, n // 10, 0, n % 10, 'early')


def lab(S, only):
    """ways up after the blade, on a few defenders"""
    out, P = [], probed()
    for d in only:
        for k in ('meaty_hit1', 'tjf_hit1', 'tjx_hit1'):
            q = P.get((d, k), {}).get('psy')
            if not q or not q['combo']:
                continue
            for y in (30, 80, 130):
                for w in (1, 4, 7):
                    out.append(job(d, k, S[d][k], f'pe{y}w{w}', blade_air(S[d][k], q, d, y, 0, w, 'early'), window=q['free']['m'] + 150))
            for dash in (5, 9):
                out.append(job(d, k, S[d][k], f'pd{dash}y60w1', blade_air(S[d][k], q, d, 60, dash), window=q['free']['m'] + 170))
    return out


def near(s):
    return s['a'], s['k'], s['air'], round(s['gap'] / 40)


def picks(S):
    """{(defender, near state): {follow-up: its variant}}: of a follow-up's timings, the one that combos for the most damage; off a block,
    the one that lands (a throw that takes him, a tri-jump that hits soonest)"""
    P, T, out = probed(), probed('tune'), collections.defaultdict(dict)
    for (d, k), r in T.items():
        by = collections.defaultdict(list)
        for m, q in r.items():
            n = m if m.startswith('tj') else m.rstrip('0123456789')
            by['tj' if m.startswith('tj') else n].append((m, q))
        for n, l in by.items():
            if n in ('throw', 'tj'):
                ok = [(q['at'], m) for m, q in l if q['side'] == 'M' and (n == 'tj' or q['k'] == 'throw')] or [(min(q['blocks'], default=99), m) for m, q in l if n == 'tj' and q['blocks']]
                best = min(ok, default=(0, None))[1]
            else:
                best = max(((q['cdmg'], m) for m, q in l if q['combo']), default=(0, None))[1]
            if best:
                out[d, near(S[d][k])][n] = best
    for (d, k), r in P.items():
        for m, q in r.items():
            if q['combo']:
                out[d, near(S[d][k])].setdefault(m, m)
    return out, P


def play(d, s, m, P, k0):
    """a follow-up's inputs by its variant's name -> (inputs, how long)"""
    n = int(re.sub(r'.*?(\d*)$', r'\1', m) or 0)
    q = P.get((d, k0), {})
    late = lambda r: {**r, 'free': {**r['free'], 'm': r['free']['m'] and r['free']['m'] + s['at'] - s0(d, k0)['at']}, 'at': (r['at'] or 0) + s['at'] - s0(d, k0)['at']}
    if m == 'psy':
        return psy(s), s['last'] + 110
    if m in ('crhp', 'crhk'):
        return heavy(s, m[2:].upper()), s['last'] + 110
    if m == 'air':
        return [[s['at'] + 1, 'air', AIR[d]]], s['at'] + 200
    if m.startswith('psj'):
        r = late(q['psy'])
        return follow(s, r, n), r['free']['m'] + 90
    if m.startswith('pslam'):
        r = late(q['psy'])
        return up_slam(s, r, d, n), r['free']['m'] + 160
    if m.startswith('launch'):
        r = late(q['crhp'])
        return heavy(s, 'HP', [AIR[d][0], n, r['at'] + 1]), r['at'] + 200
    if m.startswith('pfu'):
        return dash_low(s, n), s['last'] + 110
    if m.startswith('throw'):
        return throw(s, n), s['last'] + 110
    if m.startswith('tj'):
        w, y = map(int, m[2:].split('d'))
        return tri(s, w, y), s['last'] + 110
    if m == 'shimmy':
        return shimmy(s), s['last'] + 110
    if m == 'crmk':
        return psy(s), s['last'] + 110
    raise KeyError(m)


ALL_S = {}
s0 = lambda d, k: ALL_S[d][k]


def matrix(S, only):
    """the round the page shows: every hit state with each follow-up that combos on its like, once; every blocked light and tri-jump
    with every follow-up against every answer"""
    ALL_S.update(S)
    best, P = picks(S)
    out, shown = [], {d: dict(o) for d, o in S.items()}
    for d, o in S.items():
        if only and d not in only:
            continue
        rev = reversal(d)
        for k, s in o.items():
            if not s['mf']:
                continue
            b, k0 = best.get((d, near(s)), {}), next((q for q in loose(o) if near(o[q]) == near(s)), k)
            if s['k'] == 'hit':
                for m in b.values():
                    ev, w = play(d, s, m, P, k0)
                    out.append(job(d, k, s, m, ev, window=w))
            elif s['k'] in ('block', 'armour') and s['a'] in BLOCKS:
                # (armour takes the hit without a stun, as a guard does: one state a setup, where the runs differ in nothing that lasts)
                if s['k'] == 'armour':
                    like = [q for q in o if near(o[q]) == near(s)]
                    if like[0] != k:
                        continue
                    shown[d][k] = {**s, 'covers': sorted({x for q in like for x in o[q]['covers']})}
                b = next((v for (dd, n), v in best.items() if dd == d and n[0] == s['a'] and n[1] == 'block'), {})
                for m in ['crmk', 'crhk', *(['crhp'] if s['a'] in LIGHT else []), 'shimmy', *(b[n] for n in ('throw', 'tj') if n in b)]:
                    ev, w = play(d, s, m, P, k0)
                    for r in ('cg', 'sg', 'ub', 'mash', 'thr', 'pb', *(['srk'] if rev else [])):
                        out.append(job(d, k, s, m, ev, r, dfn=answer(r, s, w, rev), window=w))
    (DIR / 'shown.json').write_text(json.dumps(shown), encoding='utf-8')
    return out


def retune(S, only):
    """the hits where the blade's air combo gave less than on the same setup's other hits (it lands later or farther off there): its timings
    again, from this hit's own launch"""
    P, out, top = probed('matrix'), [], collections.defaultdict(int)
    gain = lambda r: max((q['cdmg'] for m, q in r.items() if m.startswith('pslam') and q['combo']), default=0)
    for (d, k), r in P.items():
        if S[d][k]['k'] == 'hit':
            top[d, S[d][k]['a']] = max(top[d, S[d][k]['a']], gain(r))
    for (d, k), r in P.items():
        s, q = S[d][k], r.get('psy')
        if (only and d not in only) or s['k'] != 'hit' or not q or not q['combo'] or q['y'] <= 100 or not q['free']['m'] or gain(r) >= top[d, s['a']]:
            continue
        out += [job(d, k, s, f'pslam{n}', up_slam(s, q, d, n), window=q['free']['m'] + 160) for n in (*SLAM_AT, 1001, 1004, 1007, 1601)]
    return out


LOW = {'tjx': ('chun_li', 'dhalsim', 'gambit', 'captain_america'), 'tjf': ('gambit', 'cammy', 'captain_america', 'dhalsim', 'psylocke', 'spider_man', 'chun_li'),
       **{a: ('venom', 'dhalsim', 'rogue', 'shuma_gorath', 'spider_man', 'thanos', 'hayato', 'magneto', 'strider') for a in ('meaty', 'slp', 'late')},
       'crhp': ('blackheart', 'cammy', 'psylocke', 'spider_man', 'roll')}
HIGH = (801, 804, 807, 1001, 1004, 1007, 1301, 1307, 1601, 1604, 1607, 1901, 1904, 1907, 2201, 2204, 2207)
UP = {'air': (['dash', 30], ['dash', 45], ['dash', 90], ['dash', 120], ['magic', 60], ['magic', 100], ['magic', 150]), 'launch': (['magic', 100], ['magic', 150], ['dash', 90])}


def low(S):
    """the setups whose best air combo is short for the defender's defence, next to the rest of the cast: more timings of it"""
    P, tried, out = probed('matrix'), probed('low') if (SIM / 'low').exists() else {}, []
    for (d, k), r in P.items():
        s, q, h = S[d][k], r.get('psy'), r.get('crhp')
        if s['k'] != 'hit':
            continue
        had = {*r, *tried.get((d, k), {})}
        if s['a'] == 'crhp' and d in LOW['crhp']:
            out += [job(d, k, s, f'air{i}', [[s['at'] + 1, 'air', w]], window=s['at'] + 200) for i, w in enumerate(UP['air']) if f'air{i}' not in had]
        elif s['a'] in ('meaty', 'slp', 'late') and d in LOW['crhp'] and h and h['combo'] and h['y'] > 100:
            out += [job(d, k, s, f'launch{900 + i}', heavy(s, 'HP', [*w, h['at'] + 1]), window=h['at'] + 200) for i, w in enumerate(UP['launch'])]
        if d in LOW.get(s['a'], ()) and s['a'] != 'crhp' and q and q['combo'] and q['y'] > 100 and q['free']['m']:
            out += [job(d, k, s, f'pslam{n}', up_slam(s, q, d, n), window=q['free']['m'] + 160) for n in HIGH if f'pslam{n}' not in had]
    return out


def keep(name):
    """a retuned air combo that does more takes the place of the matrix's own"""
    new, old, n = probed(name), probed('matrix'), 0
    a, b = SIM / name, SIM / 'matrix'
    for (d, k), r in new.items():
        for kind in ('air', 'pslam', 'launch'):
            g, m = max(((q['cdmg'], m) for m, q in r.items() if q['combo'] and m.startswith(kind)), default=(0, None))
            had = max((q['cdmg'] for x, q in old[d, k].items() if x.startswith(kind) and q['combo']), default=0)
            if g > had:
                print(d, k, had, '->', g, m)
                for f in (b / d).glob(f'{k}_{kind}*'):
                    f.unlink()
                shutil.copy(a / d / f'{k}_{m}_cg.json.gz', b / d)
                n += 1
    print(n, 'kept')


def main():
    if sys.argv[1] == 'retune':
        out = retune(json.loads((DIR / 'states.json').read_text(encoding='utf-8')), sys.argv[2:])
        (DIR / 'retune.json').write_text(json.dumps(out), encoding='utf-8')
        return print(len(out), 'jobs', sorted({(x['def'], x['state']) for x in out}))
    if sys.argv[1] == 'keep':
        return keep(sys.argv[2])
    if sys.argv[1] == 'low':
        out = low(json.loads((DIR / 'states.json').read_text(encoding='utf-8')))
        (DIR / 'low2.json').write_text(json.dumps(out), encoding='utf-8')
        return print(len(out), 'jobs')
    if sys.argv[1] == 'matrix':
        out = matrix(json.loads((DIR / 'states.json').read_text(encoding='utf-8')), sys.argv[2:])
        (DIR / 'matrix.json').write_text(json.dumps(out), encoding='utf-8')
        return print(len(out), 'jobs', dict(collections.Counter(x['m'].rstrip('0123456789d') for x in out)))
    if sys.argv[1] == 'lab':
        out = lab(json.loads((DIR / 'states.json').read_text(encoding='utf-8')), sys.argv[2:])
        (DIR / 'lab.json').write_text(json.dumps(out), encoding='utf-8')
        return print(len(out), 'jobs')
    if sys.argv[1] == 'tune':
        out = tune(json.loads((DIR / 'states.json').read_text(encoding='utf-8')), sys.argv[2:])
        (DIR / 'tune.json').write_text(json.dumps(out), encoding='utf-8')
        return print(len(out), 'jobs', dict(collections.Counter(x['m'].rstrip('0123456789') for x in out)))
    if sys.argv[1] == 'states':
        return states()
    S = json.loads((DIR / 'states.json').read_text(encoding='utf-8'))
    if sys.argv[1] == 'probe':
        out = probe(S, sys.argv[2:])
        (DIR / 'probe.json').write_text(json.dumps(out), encoding='utf-8')
        print(len(out), 'jobs', dict(collections.Counter(x['m'] for x in out)))


if __name__ == '__main__':
    main()
