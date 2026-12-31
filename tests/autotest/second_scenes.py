"""The second step for every defender, as the explorer shows it: test_pair_second.py's plays of the round 'matrix' read
(second_read.py), scored and solved as Ryu's are (wakeup2_results.py), with their scenes, into docs/wakeup/magneto_<defender>_2.js.

With --call: the plays with the defender's assist called (second_call.py), into docs/wakeup/magneto_<defender>_2_call.js. A state there
is a hit, a block, or 'cor': the assist hits Magneto and nothing of either point character's has.
The snapback is a follow-up of its own in both: of its routes, one that catches both the defender and the assist, else the one that works on
the most defenders, and only where one combo runs through to its hit and the defender leaves the screen. A double snapback's play goes on
into Magneto launching the assist over and over until he is KO'd (second_call.py launch).

  python tests/autotest/second_scenes.py [--round matrix] [--call] [defender ...]
  SEC_ATT=storm python tests/autotest/second_scenes.py [--call] [defender ...]      an attacker's but Magneto's (second_any.py's rounds): what follows his hits
"""
import collections
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'tools' / 'autotest')]
import cast_scenes as C  # noqa: E402
import second_call as SC  # noqa: E402
import second_read as RD  # noqa: E402
from wakeup2_results import game_of, score  # noqa: E402

DIR, SIM = SC.DIR, SC.SIM
C.MOST = 360                                 # (the air combos and the snapbacks end later than a first step does, and the relaunch after a double snapback later still)
ORDER = ['pslam', 'launch', 'air', 'psj', 'psy', 'crmk', 'crhk', 'crhp', 'pfu', 'throw', 'shimmy', 'tj', 'capmk', 'flight', 'none', 'snap']
ANSWERS = ['cg', 'sg', 'ub', 'mash', 'thr', 'pb', 'srk', 'pun']
SNAPS = ('snap', 'snapb', 'snapf', 'snapg', 'snaph')
LOOPS = ('call_launch', 'call_launch1')
SHOWN = 2                                    # the launchers a scene shows of the relaunch: it ends as the assist falls to the next, and loops
FOLLOWS = 'a dash in, cr.LK as the assist lands, chained to the cr.HP launcher, then the cr.HP again each time the assist falls. The assist is never knocked down, and launcher {n} is the KO'
#: the same off another attacker's double snapback, by how second_any.py's ways() gets him up the first time
FOLLOWS_ANY = {'d': 'a dash in, {b} as the assist lands', 'm': 'a dash in, cr.LK as the assist lands, chained to {b}', 'x': 'a dash in, cr.LK as the assist lands, a second dash into {b}'}
AGAIN_ANY = ', then {b} again each time the assist falls. The assist is never knocked down, and launcher {n} is the KO'


def plain(m):
    return 'tj' if m.startswith('tj') else re.sub(r'y?\d.*', '', m)      # (its timing, and a relaunch's height and timing: y18320)


def cell(v):
    """a read as the page's cell: what lands first, on which frame, the damage each takes in all"""
    k = {('M', 'hit'): 'hitR', ('M', 'throw'): 'thrR', ('R', 'hit'): 'hitM', ('R', 'throw'): 'thrM'}.get((v['side'], v['k'])) or ('tech' if v['k'] == 'tech' else 'blocked' if v['blocks'] else 'mblocked' if v['mblocks'] else 'none')
    c = {'k': k, 'at': v['at'], 'dmg': {'ryu': v['cdmg'] if v['combo'] else v['dmg'][0], 'magneto': v['dmg'][1]}, 'combo': v['combo'],
         **({'conf': v['conf']} if v['combo'] else {}), **({'blocks': v['blocks']} if v['blocks'] else {})}
    c['side'], c['score'] = score(c)
    return c


class Play:
    """a gzipped trace, given to cast_scenes as its own files are"""
    def __init__(self, p, name):
        self.p, self.stem, self.parent = p, 'trace_' + name, p.parent

    def read_text(self, encoding=None):
        import gzip
        return gzip.decompress(self.p.read_bytes()).decode()


def snap_cell(v, m):
    """the snapback's cell: its route by name, its own hit's frame, who it caught, and when each left the screen"""
    return {**cell(v), 'snap': plain(m), 'gone': v['gone']}


def best_snap(slug, rounds, S, N):
    """{state: (the snapback route's cell, its play)} of the routes that combo through to it and send the defender out"""
    got = {}
    for rnd in rounds:
        for p in sorted((SIM / rnd / slug).glob('*.json.gz')) if (SIM / rnd / slug).exists() else ():
            (_, st, m, r), v = RD.one(p)
            if st in S and S[st]['k'] == 'hit' and v['combo'] and v['snapped'] and v['gone']['r']:
                w = bool((v.get('fu') or {}).get('up')), rnd in LOOPS, *SC.worth(v, S[st]['a'], re.sub(r'y\d+$', '', m), N)
                if st not in got or w > got[st][0]:
                    got[st] = w, v, m, p
    return {st: (v, m, p) for st, (_, v, m, p) in got.items()}


def follows(v, m):
    """the relaunch in words"""
    if SC.Q.ATT == 'magneto':
        return FOLLOWS.format(n=v['fu']['n'])
    way = {'b': 'd', 'q': 'm'}.get(w := m.rsplit('_', 1)[1][0], w)
    return (FOLLOWS_ANY[way] + AGAIN_ANY).format(b='s.HK', n=v['fu']['n'])


def called_cell(v, m):
    """a cell with the assist called: cell()'s, with what he did and what he took, who hit Magneto first, and a happy birthday"""
    c = snap_cell(v, m) if 'snap' in m else cell(v)
    k = v['cap']
    c['cap'] = {'fate': k['fate'], 'at': k['at']}
    c['dmg']['captain'] = k['dmg']
    if v.get('by') and c['side'] == 'R':
        c['by'] = v['by']
    if v.get('hb'):
        # (played only where his follow-up was: second_call.py launch)
        c['hb'] = {**v['hb'], **({'fu': follows(v, m) if v['fu']['up'] else False} if v['followed'] else {})}
    if c['k'] in ('none', 'blocked', 'mblocked') and k['dmg']:
        c.update({'k': 'hitC', 'at': k['hits'][0][0]})
    c['side'], c['score'] = score(c)
    return c


def one_called(q):
    """a defender's second steps with the assist called"""
    slug, S, N = q
    reads, plays, ends = collections.defaultdict(lambda: collections.defaultdict(dict)), [], {}

    def put(st, m, r, v, p, name=None):
        if st not in S:                    # (played for a first step since recorded again)
            return
        c = called_cell(v, name or m)
        key = f'{st}|{plain(m)}|{r}'
        reads[st][plain(m)][r] = c
        plays.append(Play(p, key))
        a = v['mrun']['last'] if c['side'] == 'R' and v.get('mrun') else v['last'] if v['combo'] else c['at']
        # (to the hit that settles it, the assist's attack or, off a snapback, the defender off the screen)
        ends[key] = v['fu']['launchers'][SHOWN] - 2 if v['followed'] and len(v['fu']['launchers']) > SHOWN else v['fu']['hits'][-1] + 40 if v.get('hb') and v['fu']['hits'] else v['gone']['r'] + 6 if c.get('gone', {}).get('r') else max((a or 0) + (45 if 'thr' in c['k'] else 30), (v['cap']['at'] or 0) + 34, S[st]['last'] + 40)
    every = lambda rnd: [(p, k, {**v, 'followed': rnd in LOOPS}) for p in sorted((SIM / rnd / slug).glob('*.json.gz')) for k, v in [RD.one(p)]] if (SIM / rnd / slug).exists() else []
    top = {}
    for rnd in ('call_probe', 'call_probeb'):
        for p, (_, st, m, r), v in every(rnd):
            if v['combo'] and v['side'] == 'M' and (n := (st, plain(m))) not in top or v['combo'] and v['side'] == 'M' and v['conf'] and not top[n][0]:
                top[st, plain(m)] = v['conf'], m, v, p
    for (st, n), (_, m, v, p) in top.items():
        put(st, m, 'cg', v, p)
    for st, (v, m, p) in best_snap(slug, ['call_' + x for x in SNAPS] + list(LOOPS), S, N).items():
        put(st, 'snap', 'cg', {**v, 'followed': p.parent.parent.name in LOOPS}, p, m)
    blocks = {}
    for rnd in ('call_block', *LOOPS):
        for p, (_, st, m, r), v in every(rnd):
            k = st, plain(m), r
            if st in S and S[st]['k'] in ('block', 'armour') and (rnd == 'call_block' or v.get('hb') and not (k in blocks and blocks[k][0]['followed'] and blocks[k][0]['fu']['up'])):
                blocks[k] = v, p
    for (st, m, r), (v, p) in blocks.items():
        put(st, m, r, v, p)
    pun = {}
    for rnd in ('call_cor', 'call_cor2'):
        for p, (_, st, m, r), v in every(rnd):
            if st not in S or S[st]['k'] != 'cor':
                continue
            if r in ANSWERS:
                put(st, m, r, v, p)
            else:
                pun[st, m, r] = v, p
    for st in {st for st, _, _ in pun}:
        # (the defender's own hit off the Corridor: the one that takes most, and the same against Flight)
        l = [(SC.struck(v), r) for (s0, m, r), (v, _) in pun.items() if s0 == st and m == 'none' and SC.struck(v)]
        if l:
            n, r = max(l)
            for m in ('none', 'flight'):
                if (st, m, r) in pun:
                    v, p = pun[st, m, r]
                    put(st, m, 'pun', v, p)
                    reads[st][m]['pun']['pun'] = r
                    if m == 'none':
                        reads[st][m]['pun']['dmg']['magneto'] = n
    out = {}
    for st, cells in reads.items():
        s = S[st]
        MS = [m for m in ORDER if m in cells]
        RS = [r for r in ANSWERS if any(r in cells[m] for m in MS)]
        k = {'hit': 'hit', 'cor': 'cor'}.get(s['k'], 'block')
        out[st] = {'a': s['a'], 'k': k, **({'armour': True} if s['k'] == 'armour' else {}), **({'cor': s['cor'], 'how': s['how']} if k == 'cor' else {}), 'at': s['at'], 'free': {'ryu': s['rf'], 'magneto': s['mf']},
                   'covers': s['covers'], 'mags': MS, 'ryus': RS, 'cells': cells, **({'game': game_of(cells, MS, RS, rows=k == 'cor')} if k != 'hit' else {})}
    # (a hit nothing combos from has its state too: the page says so)
    for st, s in S.items():
        if s['k'] == 'hit' and st not in out:
            out[st] = {'a': s['a'], 'k': 'hit', 'at': s['at'], 'free': {'ryu': s['rf'], 'magneto': s['mf']}, 'covers': s['covers'], 'mags': [], 'ryus': [], 'cells': {}}
    misses = []
    ids = {'r': C.IDS[slug], 'm': C.IDS['magneto'], 'p': 0x08, 'c': 0x00 if slug == 'captain_commando' else 0x38}
    table, cells = C.packed(plays, slug, ids, misses, ends=ends)
    return slug, len(plays), len(cells), write(f'magneto_{slug}_2_call', table, cells, out), sum(1 for s in out.values() if s['k'] != 'hit' and not s['game']), misses


def one_any(q):
    """a defender's second steps against an attacker but Magneto: what follows his hits, from second_any.py's rounds"""
    slug, S, call, W = q
    import second_any as A
    att, plays, ends, out, own = A.ATT, [], {}, {}, {}
    R = A.reads(call, slug)
    for st, s in S.items():
        if s['k'] != 'hit':
            continue
        cells = {}
        for n, m, k, v, rnd, say in A.shown(s, R.get((slug, st), {}), W, (slug, st)):
            v = {**v, 'followed': 'relaunch' in rnd}
            c = called_cell(v, m) if call else snap_cell(v, m) if n == 'snap' else cell(v)
            if c.get('hb') and 'fu' not in c['hb'] and any(q.startswith(m + '_') for q in R[slug, st]):      # (relaunches were tried, and none reaches the KO)
                c['hb']['fu'] = False
            p = SIM / rnd / slug / f'{st}_{m}_cg.json.gz'
            c['say'] = say
            cells[n] = {'cg': c}
            key = f'{st}|{n}|cg'
            plays.append(Play(p, key))
            own[key] = p, [h[0] for h in v['hits'] if h[1] == 'r' and s['at'] <= h[0] <= (v['last'] or 0)]
            hb = v.get('hb') and v.get('fu')
            ends[key] = (v['fu']['launchers'][SHOWN] - 2 if hb and v['followed'] and len(v['fu']['launchers']) > SHOWN else v['fu']['hits'][-1] + 40 if hb and v['fu']['hits'] else v['gone']['r'] + 6) if n == 'snap' else (v['last'] or s['last']) + 30
        out[st] = {'a': s['a'], 'k': 'hit', 'at': s['at'], 'free': {'ryu': s['rf'], 'magneto': s['mf']}, 'covers': s['covers'], 'mags': list(cells), 'ryus': ['cg'] if cells else [], 'cells': cells}
    misses = []
    ids = {'r': C.IDS[slug], 'm': C.IDS[att], 'p': 0x08, 'c': 0x00 if slug == 'captain_commando' else 0x38}
    table, cells = C.packed(plays, slug, ids, misses, ends=ends)
    for key, (p, hits) in own.items():
        # (a hit whose stop is what the one before it had left shows in the damage alone)
        lost = [h for h in hits if not any(x[2] == 'r' and abs(x[0] - h) <= 1 for x in cells[key]['c'])]
        if lost:
            fr = C.frames_of(RD.load(p))
            cells[key]['c'] = sorted([*cells[key]['c'], *([h, 'p' if fr[h].get('p_be') and fr[h]['p_act'] in (20, 21) else 'm', 'r', 'hit', int(fr[h]['r_hs'])] for h in lost)], key=lambda x: x[0])
    return slug, len(plays), len(cells), write(f"{att}_{slug}_2{'_call' if call else ''}", table, cells, out), 0, misses


def write(name, table, cells, out):
    js = json.dumps({'runs': table, 'cells': cells, 'states': out}, separators=(',', ':'))
    (C.OUT / f'{name}.js').write_text('/* Made by tests/autotest/second_scenes.py from Flycast traces. Do not edit by hand. */\n'
                                     f'(window.MVC2_WAKEUP=window.MVC2_WAKEUP||{{}}).{name}={js};\n', encoding='utf-8', newline='\n')
    return len(js)


def one(q):
    rnd, slug, S, N = q
    reads, plays, until = collections.defaultdict(lambda: collections.defaultdict(dict)), [], {}
    for p in sorted((SIM / rnd / slug).glob('*.json.gz')):
        (_, st, m, r), v = RD.one(p)
        c, name = cell(v), f'{st}|{plain(m)}|{r}'
        reads[st][plain(m)][r] = c
        plays.append(Play(p, name))
        if v['side'] != 'N':
            until[name] = max(v['last'] or 0, v['at']) if v['side'] == 'M' else v['at']
    ends = {}
    for st, (v, m, p) in best_snap(slug, SNAPS, S, N).items():
        reads[st]['snap']['cg'] = snap_cell(v, m)
        plays.append(Play(p, f'{st}|snap|cg'))
        ends[f'{st}|snap|cg'] = v['gone']['r'] + 6
    # (after a hit only what combos stands: a follow-up the defender can guard is no guarantee, and a hit nothing combos from ends there)
    for st in [st for st in reads if S[st]['k'] == 'hit']:
        reads[st] = {m: row for m, row in reads[st].items() if all(c['combo'] for c in row.values())}
    # (Ryu's page has its own blocked steps, wakeup2.json: only what follows a hit is read from here, ryusecond.ts)
    reads = {st: cells for st, cells in reads.items() if cells and (slug != 'ryu' or S[st]['k'] == 'hit')}
    plays = [q for q in plays if (n := q.stem[6:].split('|'))[1] in reads.get(n[0], {})]
    out = {}
    for st, cells in reads.items():
        s = S[st]
        MS = [m for m in ORDER if m in cells]
        RS = [r for r in ANSWERS if any(r in cells[m] for m in MS)]
        out[st] = {'a': s['a'], 'k': 'hit' if s['k'] == 'hit' else 'block', **({'armour': True} if s['k'] == 'armour' else {}), 'at': s['at'], 'free': {'ryu': s['rf'], 'magneto': s['mf']}, 'covers': s['covers'], 'mags': MS, 'ryus': RS, 'cells': cells,
                   **({'game': game_of(cells, MS, RS)} if s['k'] != 'hit' else {})}
    misses = []
    ids = {'r': C.IDS[slug], 'm': C.IDS['magneto'], 'p': 0x08, 'c': 0}
    table, cells = C.packed(plays, slug, ids, misses, until=until, ends=ends)
    size = write(f'magneto_{slug}_2', table, cells, out)
    return slug, len(plays), len(cells), size, sum(1 for s in out.values() if s.get('k') == 'block' and not s['game']), misses


def main(argv):
    rnd = argv.pop(argv.index('--round') + 1) if '--round' in argv else 'matrix'
    call = '--call' in argv
    argv = [a for a in argv if a not in ('--round', '--call')]
    mag = SC.Q.ATT == 'magneto'
    S = json.loads((DIR / ('call_states.json' if call else 'shown.json' if mag else 'states.json')).read_text(encoding='utf-8'))
    C.OUT.mkdir(parents=True, exist_ok=True)
    if not mag:
        import second_any as A
        W = A.cover(S, A.reads(call))
        todo = [d for d in S if not argv or d in argv]
        for i in range(0, len(todo), 9):
            with ProcessPoolExecutor(4) as ex:
                for s, n, k, z, _, miss in ex.map(one_any, [(d, S[d], call, W) for d in todo[i:i + 9]]):
                    print(f'{s}: {n} plays, {k} scenes, {z // 1024} KB' + (f', {len(miss)} frames without a sprite' if miss else ''), flush=True)
        return
    N = SC.reach(SC.merged(*(('call_' if call else '') + x for x in SNAPS)), S)
    todo = [d for d in S if (not argv or d in argv) and (call or (SIM / rnd / d).exists())]
    # (each worker holds the sprites of the characters it draws, so a fresh pool every few defenders)
    for i in range(0, len(todo), 9):
        with ProcessPoolExecutor(3) as ex:
            part = todo[i:i + 9]
            for s, n, k, z, g, miss in ex.map(one_called, [(d, S[d], N) for d in part]) if call else ex.map(one, [(rnd, d, S[d], N) for d in part]):
                print(f'{s}: {n} plays, {k} scenes, {z // 1024} KB' + (f', {g} blocked states incomplete' if g else '') + (f', {len(miss)} frames without a sprite' if miss else ''), flush=True)


if __name__ == '__main__':
    main(sys.argv[1:])
