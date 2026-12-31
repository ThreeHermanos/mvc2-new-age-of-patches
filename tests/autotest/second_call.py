"""What test_pair_second.py plays with the defender's assist called (Captain Commando's Corridor), second_plan.py's own rounds
beside it: the states each setup leaves with the call, Magneto's follow-ups from them, his snapbacks (a happy birthday where they
hit the defender and Captain Commando both), and what each side has where the Corridor hits Magneto.

  python tests/autotest/second_call.py states                 -> build/second/call_states.json, from test_pair_call.py's CALL_REAL traces
  python tests/autotest/second_call.py probe|tune|block|cor|cor2 [defenders] -> build/second/call_<round>.json
"""
import collections
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'tools' / 'autotest')]
import att_measured as M  # noqa: E402
import cast_scenes as C  # noqa: E402
import second_plan as Q  # noqa: E402

DIR, SIM = Q.DIR, Q.SIM
REAL = Path(os.environ.get('SEC_CALL_SRC') or Q.ROOT / 'build' / 'sim' / 'call_real')
CORRIDOR = 28                               # the assist's attack comes no sooner (Ryu's Shoryuken 28, the Corridor 37)
# the heavies: a normal is cancelled into Flight on any frame; a special (the EM Disruptor) into no other special
CANCELS = ('crhp', 'thr1', 'thr4', 'ioh', 'ioh2', 'ji')


# ---------- the states ----------
def corridor(p):
    """a cell where the assist hits Magneto and nothing of the defender's or his own has landed: when, and what came before"""
    t = json.loads(p.read_text(encoding='utf-8'))
    q = t['cell']
    hp = [h for h in t['hp'] if h[0] >= -1]
    fr = C.frames_of(t)
    # (a hit: his stun after it; a block's chip is none)
    at = next((f for f, k, n in hp if k == 'a' and any((fr.get(g) or {}).get('m_r1') == Q.STUN for g in (f, f + 1, f + 2))), None)
    if at is None or at < CORRIDOR or not fr.get(at, {}).get('c_be') or fr[at]['c_act'] != 0x15:
        return None
    if any(k == 'd' and f < at and n > 1 and fr[min(f + 4, max(fr))]['r_r1'] in (Q.STUN, Q.CAUGHT) and q['a'] not in ('ioh', 'ioh2') for f, k, n in hp):
        return None
    on = next((f for f, k in t['events'] if f >= -2 and k in ('def_block', 'def_dmg', 'def_hit')), None)
    cut = on if on is not None and on <= Q.LATEST else {'crhp': 1, 'thr1': 6, 'thr4': 12, 'proj': 1, 'ioh': 1, 'ioh2': 1}.get(q['a'], 1)
    b = fr.get(cut + 4)
    rf = M.free_on(fr, 'r', cut) if on is not None and on <= Q.LATEST else next((f for f in sorted(fr) if f > cut and M.able(fr[f], 'r')), None)
    return {'def': q['def'], 'a': q['a'], 'd': q['d'], 'tr': q['tr'], 'at': cut, 'last': cut, 'k': 'cor', 'how': 'block' if on is not None and on <= Q.LATEST else 'miss', 'cor': at,
            'crouch': fr[cut]['r_st'] == 1, 'air': b['r_y'] > 4, 'gap': round(b['m_x'] - b['r_x'], 1), 'mf': at, 'rf': rf, 'out': rf, 'anim': [b['r_g'], b['r_i']]}


def seen(p):
    return Q.contact(p), corridor(p)


def states():
    fs = sorted(p for p in REAL.glob(f'{Q.ATT}_*/trace_*.json'))
    with ProcessPoolExecutor(6) as ex:
        got = list(ex.map(seen, fs, chunksize=40))
    g = collections.defaultdict(list)
    for x, c in got:
        # (where the assist then hits him off his own hit or a block, that is the state: what follows is about it)
        x = c or x
        if x:
            g[x['def'], x['a'], x['at'], x['k'], x['air'], x['crouch'] if x['k'] in ('block', 'cor') else tuple(x['anim']), round(x['gap'] / (15 if x['k'] != 'cor' else 60))].append(x)
    rank = lambda x: (x['tr'], Q.REP.index(x['d']) if x['d'] in Q.REP else 99, x['d'])
    out, n = {}, collections.Counter()
    for k, l in sorted(g.items(), key=str):
        rep = min(l, key=rank)
        n[k[0], k[1], k[3]] += 1
        out.setdefault(k[0], {})[f"{k[1]}_{k[3]}{n[k[0], k[1], k[3]]}"] = {**{q: rep[q] for q in ('a', 'd', 'tr', 'at', 'last', 'k', 'air', 'crouch', 'gap', 'mf', 'rf', 'out', *(('cor', 'how') if k[3] == 'cor' else ()))},
                                                                          'covers': sorted(f"{x['d']}|{int(x['tr'])}" for x in l)}
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / 'call_states.json').write_text(json.dumps(out), encoding='utf-8')
    print(sum(map(len, out.values())), 'states;', dict(collections.Counter(f"{s['a']} {s['k']}" for o in out.values() for s in o.values())))


# ---------- Magneto's snapbacks ----------
SNAP = [[2, [], 2], [3, [], 2], [6, ['A1'], 2], [5, [], 1]]


def snap(s, dk=0):
    f = (s['at'] + 1 if s['a'] in Q.LIGHT else Q.ground(s)) + dk
    return [[f + 6 * i, 'seq', SNAP] for i in range(3)] + [Q.GUARD_AT(f + 60)]


def psy_snap(s, r, k=0):
    """Psylocke's blade with the chain, then the snapback on the frame after her last hit (r: the probe's read)"""
    f = r['last'] - 11 + k
    return [e for e in Q.chain(s, 'LK', True)[0] if e[0] < f] + [[f + 4 * i, 'seq', SNAP] for i in range(3)] + [Q.GUARD_AT(f + 70)]


def job(d, k, s, m, ev, r='cg', bars=0, **o):
    return {**Q.job(d, k, s, m, ev, r, **o), 'call': True, **({'bars': bars} if bars else {})}


CHAINS = {'mpsnap': 'LP', 'mksnap': 'LK', 'hpsnap': 'HP', 'hksnap': 'HK'}


def chain_snap(s, name, wait):
    """a normal chained to his light (off a tri-jump, to a cr.LK as he lands), and the snapback cancelling it, held back `wait` frames"""
    light = s['a'] in Q.LIGHT
    press = ([] if light else [[2, ['LK'], 2], [2, [], 1]]) + [[2, [CHAINS[name]], 1], [2, [], 1]] * 8
    return [[s['at'] + 4 if light else Q.ground(s), 'snaphit', 1 if light else 2, press, wait]]          # (sent 3 frames sooner: past the hit itself)


def direct(s, x):
    """the setup's own attack cancelled into the snapback, x frames after it hit"""
    f = s['at'] + 1 + x
    return [[f, 'seq', SNAP], [f + 60, 'guard', 1]]


def tight(s, x):
    """a dash in from his first free frame and the snapback out of it, x frames later than it can go: the defender is falling"""
    return [[Q.ground(s) - 1, 'seq', [[6, [], 1], [5, [], 1], [6, [], 2 + x], [2, [], 2], [3, [], 2], [6, ['A1'], 2], [5, [], 1]]], [Q.ground(s) + 60, 'guard', 1]]


def blade_snap(s, x):
    """Psylocke called as the cr.HP hits (the button alone: the snapback doesn't cancel it), and the snapback, pressed x frames after the hit, on
    the defender as he falls from her blade"""
    f = s['at'] + x
    return [[s['at'] + 1, 'seq', [[5, ['A1'], 2], [5, [], 1]]], [f, 'seq', SNAP], [f + 90, 'guard', 1]]


def heavies(S, only):
    """the snapback after the cr.HP, by way of Psylocke's blade, at the timings each weight falls at. Only without the call: with it her blade
    meets the assist. (After the s.HP throws she comes down 160 units or more short of the defender.)"""
    return [{q: v for q, v in job(d, k, s, f'blsnap{x}', blade_snap(s, x), bars=1, window=s['last'] + 230).items() if q != 'call'} for d, o in S.items() if not only or d in only
            for k, s in Q.loose({k: s for k, s in o.items() if s['k'] == 'hit' and s['mf'] and s['a'] == 'crhp'}).items() for x in (56, 60, 62, 64, 66, 68)]


def routes(s, r=None, late=False):
    """the ways into the snapback from a hit, by name (the digits: frames held back). r: the read of Psylocke's chain from this hit.
    late: the ones for where her blade gives none"""
    a, out = s['a'], {}
    chains = a in Q.LIGHT or a in ('tjf', 'tjx')
    blade = bool(r and r['combo'] and r['y'] > 100 and r.get('last'))
    if chains and blade and not late:
        out['psysnap1'] = psy_snap(s, r)
    if chains and (late or not blade):
        out.update({f'{n}{w}': chain_snap(s, n, w) for n, l in (('hpsnap', (0, 3, 6)), ('mksnap', (0, 4)), ('mpsnap', (0, 4, 8)), ('hksnap', (3, 6))) for w in l})
        if a in Q.LIGHT:
            out['snap0'] = snap(s)
    if a in ('crhp', 'thr1', 'thr4'):
        out.update({f'snap{x}': direct(s, x) for x in ((0,) if not late else (1, 3) if a == 'crhp' else ())})
    if a == 'dashpsy' and s['mf']:
        out.update({'snap90': snap(s), 'dsnap0': tight(s, 0)} if not late else {'dsnap2': tight(s, 2), 'dsnap4': tight(s, 4)})
    if not late and a in ('ioh', 'ioh2', 'ji') and s['mf']:
        out['snap90'] = snap(s)
    return out


FEW = ('ryu', 'sentinel', 'servbot')
_load = lambda n: json.loads((DIR / f'{n}.json').read_text(encoding='utf-8'))


def chosen():
    """the follow-ups the page shows without the call: {(defender, near state): {follow-up: its variant}}, {defender: {near state: its state}}"""
    N, best = _load('states'), collections.defaultdict(dict)
    for p in (SIM / 'matrix').glob('*/*.gz'):
        st, m, r = p.name[:-8].rsplit('_', 2)
        s = N[p.parent.name][st]
        if s['k'] == 'hit':
            best[p.parent.name, Q.near(s)].setdefault(m, st)
    return N, best


def nearest(N, best, d, s):
    """the no-call follow-ups of the like state, else of the same setup's nearest"""
    if (d, Q.near(s)) in best:
        return best[d, Q.near(s)]
    l = [(abs(k[1][3] * 40 - s['gap']) + 200 * (k[1][2] != s['air']), v) for k, v in best.items() if k[0] == d and k[1][0] == s['a']]
    return min(l, key=lambda x: x[0], default=(0, {}))[1]


def played(p):
    """a kept play's own inputs"""
    import gzip
    j = json.loads(gzip.decompress(p.read_bytes()))['job']
    # (the first plays' snaphit had an empty place before its wait)
    return {**j, 'mag': [[*e[:4], e[5]] if e[1] == "snaphit" and len(e) > 5 else e for e in j['mag']]}


SLAMS, REST = ('pslam', 'launch', 'air', 'pfu'), ('psj', 'psy', 'crhp', 'crhk')


def probe(S, only, ms=SLAMS):
    """every hit with the follow-ups that combo without the call, with the inputs they have there: the ones he goes on from. probeb: the lesser
    ones, where none of those does"""
    had = {k for k, r in Q.probed('call_probe').items() if any(x['combo'] and x['conf'] for x in r.values())} if ms is REST else set()
    N, best = chosen()
    jobs, out = {}, []
    for d, o in S.items():
        if only and d not in only:
            continue
        for k, s in o.items():
            if s['k'] != 'hit' or not s['mf'] or (d, k) in had:
                continue
            for m, st in nearest(N, best, d, s).items():
                if m.rstrip('0123456789') not in ms:
                    continue
                q = SIM / 'matrix' / d / f'{st}_{m}_cg.json.gz'
                if q not in jobs:
                    jobs[q] = played(q)
                j = jobs[q]
                dt = s['at'] - N[d][st]['at']
                out.append(job(d, k, s, m, [[e[0] + dt, *e[1:]] for e in j['mag']], window=j['window'] + dt))
    return out


# ---------- where the Corridor hits Magneto: his Flight, and the defender's own hit with it ----------
def flight(s, dk=1):
    """the heavy cancelled into Flight on its contact, then up (test_wakeup_cancel.py cmag)"""
    b = s['at'] + dk
    return [[b - 2, 'seq', [[2, [], 1], [1, [], 1], [4, ['LK', 'HK'], 2], [5, [], 1]]], [b + 3, 'hold', 8], [b + 40, 'release']]


HIT = {'dchp': (2, 'HP'), 'dshp': (5, 'HP'), 'dchk': (2, 'HK')}


def defends(s, m):
    """the defender's own attack on Magneto as the Corridor takes him, by its name: d<normal><press>, a dash in from his first free frame and the
    normal this many frames on; sj<button><start><press>: a super jump after him, from this many frames past the Corridor's hit, and the button"""
    guard, n = [s['at'] + 1, 'guard', 1], int(m[4:])
    f = s['rf'] + 1
    if m[0] == 'd':
        d, b = HIT[m[:4]]
        return [guard, [f - 2, 'release'], [f, 'seq', [[5, [], 1], [6, [], 2], [5, [], 2], [6, [], 2], [5, [], 1]]], [f + 6 + n, 'seq', [[d, [b], 2], [5, [], 1]]], [f + n + 50, 'guard', 1]]
    n, x = divmod(n, 100)
    f = s['cor'] + n - 6
    return [guard, [f - 3, 'release'], [f, 'seq', [[2, [], 2], [9, [], 4], [5, [], 1]]], [f + x, 'seq', [[5, [m[2:4].upper()], 2], [5, [], 1]]]]


PUNISH = [f'{b}{x}' for b in HIT for x in (2, 5, 8, 12)] + [f'sjhp{n}{x}' for n in (0, 8) for x in (12, 17, 22, 28)]


def cor(S, only):
    """the defender's own hit off the Corridor, on one state of each distance"""
    out = []
    for d, o in S.items():
        if only and d not in only:
            continue
        seen = set()
        for k, s in o.items():
            if s['k'] != 'cor' or s['how'] != 'block' or s['air'] or not s['rf'] or s['rf'] >= s['cor'] - 3 or (q := (s['a'], round(s['gap'] / 120))) in seen or s['a'] not in ('crhp', 'proj'):
                continue
            seen.add(q)
            for m in PUNISH:
                out.append(job(d, k, s, 'none', [Q.GUARD_AT(s['at'] + 1)], m, dfn=defends(s, m), window=s['cor'] + 90))
    return out


# ---------- off a block: both choose again, the assist on his way ----------
def cap_low(s):
    """his cr.MK on the assist as he can first be hit (33): chained to the light, or a cr.LK there and the chain (test_wakeup2.py capmk)"""
    if s['a'] == 'meaty':
        f = max(s['mf'], 24)
        return [[g, 'seq', [[2, [], 1], [2, ['LK'], 2], [2, [], 1]]] for g in (f - 1, f + 1)] + [Q.GUARD_AT(f + 40)]
    f = max(31, Q.ground(s) + 1)
    return [[f - 1, 'hold', 2]] + [[g, 'seq', [[2, ['LK'], 2], [2, [], 1]]] for g in [f - 1, f + 1, *range(f + 4, f + 20, 2)]] + [Q.GUARD_AT(f + 40)]


def blocks(S, only):
    """every blocked light and tri-jump: the no-call follow-ups, the assist hit as he lands and the snapback, against every answer"""
    Q.ALL_S.update(N := _load('states'))
    best, P = Q.picks(N)
    out = []
    for d, o in S.items():
        if only and d not in only:
            continue
        rev, seen = Q.reversal(d), set()
        for k, s in o.items():
            if s['k'] not in ('block', 'armour') or s['a'] not in Q.BLOCKS or not s['mf']:
                continue
            if s['k'] == 'armour':
                if Q.near(s) in seen:
                    continue
                seen.add(Q.near(s))
            b = next((v for (dd, n), v in best.items() if dd == d and n[0] == s['a'] and n[1] == 'block'), {})
            for m in ['crmk', 'crhk', *(['crhp'] if s['a'] in Q.LIGHT else []), 'shimmy', *(b[n] for n in ('throw', 'tj') if n in b), 'capmk', 'snap0']:
                ev, w = (cap_low(s), s['last'] + 110) if m == 'capmk' else (snap(s), s['last'] + 130) if m == 'snap0' else Q.play(d, s, m, P, None)
                for r in ('cg', 'sg', 'ub', 'mash', 'thr', 'pb', *(['srk'] if rev else [])):
                    out.append(job(d, k, s, m, ev, r, bars=1 if m == 'snap0' else 0, dfn=Q.answer(r, s, w, rev), window=w))
    return out


def out_on(r):
    """whether a play's combo runs through to the snapback on the defender, and it sent him off"""
    return bool(r['combo'] and r['snapped'])


def snaps(S, only, call=True, late=None):
    """the routes into the snapback from every kind of hit: call_snap with the assist, snap without. late: the first pass's reads, for the kinds
    of hit none of its routes combo from"""
    reads, out = Q.probed('call_probe') if call else Q.probed(), []
    for d, o in S.items():
        if only and d not in only:
            continue
        hits = {k: s for k, s in o.items() if s['k'] == 'hit' and s['mf']}
        for k, s in Q.loose(hits).items():
            # (with the call, one that catches the assist too is looked for)
            if late is not None and any(out_on(r) and (r.get('hb') or not call) for r in late.get((d, k), {}).values()):
                continue
            for m, ev in routes(s, reads.get((d, k), {}).get('psy'), late is not None).items():
                if late is not None and m in late.get((d, k), {}):
                    continue
                j = job(d, k, s, m, ev, bars=1, window=s['last'] + 230)
                if not call:
                    j.pop('call')
                out.append(j)
    return out


def reach(R, S):
    """how many defenders a route into the snapback works on, by setup: {(setup, route): n}, and by whether it catches both"""
    c = collections.defaultdict(set)
    for (d, k), r in R.items():
        for m, v in r.items():
            if out_on(v) and k in S.get(d, {}):
                c[S[d][k]['a'], m, bool(v.get('hb'))].add(d)
    return {k: len(v) for k, v in c.items()}


def worth(r, a, m, N):
    """which of the routes is the one to show: one that catches both first, then the one that does so on the most defenders"""
    return bool(r.get('hb')), N.get((a, m, bool(r.get('hb'))), 0)


FREE = 31                                    # he is free this many frames after the snapback's hit, and the assist lands 47 to 51 after it


LOOP = {'y': 320, 'near': 120, 'n': 18}      # the launcher again as the assist falls to this height, Magneto walked in to this distance


def follow(t, w=18, loop=LOOP):
    """after a snapback that caught both (on frame t): a dash in, cr.LK as the assist comes down, chained to the launcher, and the launcher again
    each time he falls (test_pair_second.py relaunch), until he is KO'd or gets away. Never a combo that knocks him down: he leaves the stage off it"""
    f = t + FREE
    low = [[2, ['LK'], 2], [2, [], 1]] + [[2, ['LK'], 1], [2, [], 1]] * 3 + [[2, ['HP'], 1], [2, [], 1]] * 6
    return [[f - 10, 'release'], [f - 1, 'seq', [[6, [], 1], [5, [], 1], [6, [], 2], [6, [], 1]]], [f + w, 'seq', low], [f + w + 27, 'relaunch', loop]]


DOUBLES = ('call_double', 'call_double1', 'call_double2')


def launch(S, only, w=0):
    """every double snapback (double's rounds), its own inputs to the snapback, then the assist launched over and over: the route shown where a hit
    has more than one. w: the ones that lose him, with the other heights and the cr.LK sooner and later"""
    R, out = merged(*DOUBLES), []
    N = reach(merged('call_snap', 'call_snapb', 'call_snapf', 'call_snapg', *DOUBLES), S)
    done = {k: [m for m, v in r.items() if (v.get('fu') or {}).get('ko')] for k, r in merged('call_launch').items()} if w else {}
    for (d, k), r in R.items():
        if only and d not in only or k not in S.get(d, {}):
            continue
        s = S[d][k]
        got = {m: v for m, v in r.items() if v.get('hb') and (s['k'] != 'hit' or v['combo'] and v['snapped'] and v['gone']['r'])}
        if s['k'] == 'hit' and got:
            ok = sorted(got, key=lambda m: (bool((got[m].get('fu') or {}).get('up')), *worth(got[m], s['a'], m, N), m), reverse=True)
            got = {m: got[m] for m in ok[:3 if w else 1]}
        if done.get((d, k)) and (s['k'] == 'hit' or len(done[d, k]) == len(got)):
            continue
        for m, v in got.items():
            p = next(q for q in (SIM / v['round'] / d / f"{k}_{m.replace('|', '_') if '|' in m else m + '_cg'}.json.gz",) if q.exists())
            j, t = played(p), v['hb']['at']
            for x, y in ((18, 320),) if not w else ((18, 280), (18, 370), (15, 320), (21, 320)):
                out.append({**j, 'mag': [e for e in j['mag'] if e[0] < t] + follow(t, x, {**LOOP, 'y': y}), 'window': t + 96, **({'m': f"{j['m']}y{x}{y}", 'id': j['id'].replace(j['m'], f"{j['m']}y{x}{y}")} if w else {})})
    return out


def double(S, only, w=0):
    """every hit whose like gives a snapback that catches both: that route, and what he goes on with on the assist. w 1: the ones that missed,
    with up to four other routes; w 2: those left, with the cr.LK sooner and later"""
    R = merged('call_snap', 'call_snapb', 'call_snapf', 'call_snapg')
    N, out = reach(R, S), []
    past = merged('call_double', 'call_double1', 'call_double2') if w else {}
    had = {k for k, v in past.items() if any(x.get('fu') and x['fu']['up'] for x in v.values())}
    for d, o in S.items():
        if only and d not in only:
            continue
        hits = {k: s for k, s in o.items() if s['k'] == 'hit' and s['mf']}
        for k, s in hits.items():
            if (d, k) in had:
                continue
            k0 = like(hits, s)
            both = lambda q: {m: (q, r) for m, r in R.get((d, q), {}).items() if out_on(r) and r.get('hb')}
            if not w:
                src = both(k) or both(k0)
            else:
                # (its own, its like's, then any hit's of the same setup)
                src = {m: v for q in (*(q for q in hits if hits[q]['a'] == s['a']), k0, k) for m, v in both(q).items()}
            ok = sorted(((worth(r, s['a'], m, N), m, q, r) for m, (q, r) in src.items()), key=lambda x: x[:2], reverse=True)
            tried = past.get((d, k), {})
            if w == 1:
                ok = [x for x in ok if x[1] not in tried][:4]
            elif w == 2:
                ok = [x for x in ok if tried.get(x[1], {}).get('hb')][:2]
            for _, m, q, r in ok if w else ok[:1]:
                j, dt, t = played(SIM / r['round'] / d / f'{q}_{m}_cg.json.gz'), s['at'] - o[q]['at'], r['hb']['at']
                for x in (18,) if w < 2 else (14, 22, 28):
                    ev = [e for e in j['mag'] if e[0] < t] + follow(t, x)
                    out.append(job(d, k, s, m + (f'w{x}' if w == 2 else ''), [[e[0] + dt, *e[1:]] for e in ev], bars=1, window=t + dt + 260))
    # (and the ones off a block, against the answer they catch)
    for (d, k), r in Q.probed('call_block').items():
        if only and d not in only or k not in S.get(d, {}):
            continue
        for m, v in r.items():
            if v.get('hb') and not w:
                p = SIM / 'call_block' / d / f"{k}_{m.replace('|', '_') if '|' in m else m + '_cg'}.json.gz"
                j, t = played(p), v['hb']['at']
                out.append({**j, 'mag': [e for e in j['mag'] if e[0] < t] + follow(t), 'window': t + 260})
    return out


def like(o, s):
    """the state of the same kind that stands for s (second_plan.py loose)"""
    return next(q for q in Q.loose(o) if (o[q]['a'], o[q]['k'], o[q]['air'], round(o[q]['gap'] / 40)) == (s['a'], s['k'], s['air'], round(s['gap'] / 40)))


def merged(*names):
    out = collections.defaultdict(dict)
    for n in names:
        if (SIM / n).exists():
            for k, r in Q.probed(n).items():
                for m, v in r.items():
                    out[k][m] = {**v, 'round': n}
    return out


def final(S, only, call=True, again=False):
    """every hit with the snapback that gives most on its like; again: the ones it missed, with that like's other routes"""
    names = [f'{"call_" if call else ""}snap{x}' for x in ('', 'b', 'f', 'g', 'h')]
    R, out = merged(*names), []
    N = reach(R, S)
    # (with the call, a hit that has its double snapback is done)
    had = {k for r in ('call_double', 'call_double1', 'call_double2') for k, v in Q.probed(r).items() if any(out_on(x) and x.get('hb') for x in v.values())} if call else set()
    for d, o in S.items():
        if only and d not in only:
            continue
        hits = {k: s for k, s in o.items() if s['k'] == 'hit' and s['mf']}
        for k, s in hits.items():
            if (d, k) in had or any(out_on(r) for r in R.get((d, k), {}).values()):
                continue
            k0 = like(hits, s)
            ok = sorted(((worth(r, s['a'], m, N), m, r['round']) for m, r in R.get((d, k0), {}).items() if out_on(r) and m not in R.get((d, k), {})), reverse=True)
            for _, m, rnd in ok if again else ok[:1]:
                j = played(SIM / rnd / d / f'{k0}_{m}_cg.json.gz')
                dt = s['at'] - o[k0]['at']
                x = job(d, k, s, m, [[e[0] + dt, *e[1:]] for e in j['mag']], bars=1, window=s['last'] + 230)
                if not call:
                    x.pop('call')
                out.append(x)
    return out


def struck(r):
    """the life the defender's side takes in one combo from the Corridor on, where the defender's own hit is in it"""
    m = r.get('mrun') or {}
    return m['dmg'] if m.get('by', '')[:1] == 'c' and 'r' in m['by'] else 0


def cor2(S, only):
    """every state the Corridor hits him from: the defender's own hits that combo on the like of it, and his Flight against the defender's answers"""
    R, out = Q.probed('call_cor'), []
    by = collections.defaultdict(list)
    for (d, k), r in R.items():
        for m, v in r.items():
            if m.startswith('none|') and struck(v):
                by[d].append((struck(v), m[5:], S[d][k]))
    for d, o in S.items():
        if only and d not in only:
            continue
        for k, s in o.items():
            if s['k'] != 'cor' or not s['rf']:
                continue
            own = R.get((d, k), {})
            l = sorted(((abs(x['gap'] - s['gap']) > 60, x['a'] != s['a'], -n, m) for n, m, x in by[d]))
            pun = list(dict.fromkeys(m for *_, m in l))[:3] if s['rf'] < s['cor'] - 3 and not s['air'] else []
            w = s['cor'] + 90
            answers = [(r, Q.answer(r, s, w)) for r in ('cg', 'ub', 'mash', 'thr')]
            out.append(job(d, k, s, 'none', [Q.GUARD_AT(s['at'] + 1)], 'cg', dfn=answers[0][1], window=w))
            for m in pun:
                if f'none|{m}' not in own:
                    out.append(job(d, k, s, 'none', [Q.GUARD_AT(s['at'] + 1)], m, dfn=defends(s, m), window=w))
            if s['a'] in CANCELS:
                out += [job(d, k, s, 'flight', flight(s), r, dfn=e, window=w) for r, e in answers + [(m, defends(s, m)) for m in pun]]
    return out


ROUNDS = {'launch': launch, 'launch1': lambda S, only: launch(S, only, 1), 'double': double, 'double1': lambda S, only: double(S, only, 1), 'double2': lambda S, only: double(S, only, 2), 'probeb': lambda S, only: probe(S, only, REST), 'cor2': cor2, 'snapf': final, 'snapg': lambda S, only: final(S, only, again=True), 'probe': probe, 'cor': cor, 'block': blocks, 'snap': snaps, 'snapb': lambda S, only: snaps(S, only, True, Q.probed('call_snap'))}


def main():
    if sys.argv[1] == 'states':
        return states()
    if sys.argv[1].startswith('snap0'):               # (without the call: snap0, snap0b, snap0f, snap0g, snap0h, second_plan.py's own states)
        x, S = sys.argv[1][5:], _load('states')
        out = heavies(S, sys.argv[2:]) if x == 'h' else final(S, sys.argv[2:], False, x == 'g') if x in ('f', 'g') else snaps(S, sys.argv[2:], False, Q.probed('snap') if x == 'b' else None)
        (DIR / f'snap{x}.json').write_text(json.dumps(out), encoding='utf-8')
        return print(len(out), 'jobs', dict(collections.Counter(re.sub(r'\d.*', '', x['m']) for x in out)))
    out = ROUNDS[sys.argv[1]](_load('call_states'), sys.argv[2:])
    (DIR / f'call_{sys.argv[1]}.json').write_text(json.dumps(out), encoding='utf-8')
    print(len(out), 'jobs', dict(collections.Counter(re.sub(r'\d.*', '', x['m']) for x in out)))


if __name__ == '__main__':
    main()
