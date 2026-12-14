"""Collect test_wakeup2.py's measured second steps into web/src/design/wakeup2.json.

    python tests/autotest/wakeup2_results.py build/autotest/report.json [more reports]

Each RESULT line is one pair of second choices after one blocked light (test_wakeup2.STATES):
a light that hits decides its cell, so it has no second step and RESULT lines of other states
are left out.
A later report's line replaces an earlier one for the same pair. Lines whose first step did
not happen as planned ("pass": false) are kept out, and listed.

For each first step the file has:
  - cells[m][r]: what happened (k: hitR Ryu hit, thrR Ryu thrown, hitM Magneto hit, thrM
    Magneto thrown, tech, blocked, mblocked Magneto blocked, none), the frame, the damage to
    each, combo (a hit before Ryu was free again), who is free first afterwards (adv > 0:
    Magneto), and the score: +1 Magneto gains (a hit or throw on Ryu), -1 Ryu gains, 0 neither;
  - game: the sub-game solved as a zero-sum game on those scores. value is what Magneto can
    count on with his best mix whatever Ryu does (from -1 to +1), mag and ryu the mixes that get
    it, and for each side the options that win against everything the other can do (dominant).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / 'tools' / 'autotest'))
OUT = HERE.parent.parent / 'web' / 'src' / 'design' / 'wakeup2.json'
DEC = json.JSONDecoder()


def results(report):
    """RESULT records in a run.py report.json"""
    out = []
    # the checks' detail strings: every 'RESULT {', and the object after it
    data = json.loads(Path(report).read_text(encoding='utf-8'))

    def walk(x):
        if isinstance(x, str):
            j = 0
            while True:
                j = x.find('RESULT {', j)
                if j < 0:
                    return
                try:
                    obj, end = DEC.raw_decode(x, j + 7)
                    if isinstance(obj, dict) and 'state' in obj:
                        out.append(obj)
                    j = end
                except ValueError:
                    j += 7
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return out


def score(res):
    return {'M': 1, 'R': -1}.get(res.get('side'), 0)


def solve(A, iters=20000):
    """Zero-sum game value by fictitious play: A[i][j] row player's (Magneto's) payoff.
    -> (value, row mix, column mix)"""
    n, m = len(A), len(A[0])
    rc, cc = [0] * n, [0] * m
    rs, cs = [0.0] * n, [0.0] * m          # payoff of each row against the columns' counts, and back
    i = 0
    for _ in range(iters):
        rc[i] += 1
        for j in range(m):
            cs[j] += A[i][j]
        j = min(range(m), key=lambda q: cs[q])
        cc[j] += 1
        for q in range(n):
            rs[q] += A[q][j]
        i = max(range(n), key=lambda q: rs[q])
    lo = min(cs) / iters
    hi = max(rs) / iters
    tot_r, tot_c = sum(rc), sum(cc)
    return round((lo + hi) / 2, 3), [round(x / tot_r, 3) for x in rc], [round(x / tot_c, 3) for x in cc]


# the Corridor, from the frame it starts: active 14 frames later (on 37 after a start on 23), for
# 8 frames (a push block's slide puts Magneto in reach a few frames late)
CORRIDOR_ACTIVE, CORRIDOR_N = 14, 8
# a snapback's flash stops the game for 55 frames: after a ground light it comes before Captain
# starts, and his Corridor starts on 78, not 23; after a tri-jump it comes in the Corridor's
# start-up, and the Corridor is active 55 frames late, on 92 (measured)
SNAP_FREEZE = 55


def corridor_fate(ev, start, m):
    """What Captain Commando's Corridor did, from a call cell's events:
      leave    it never started: Ryu was hit or thrown before Captain landed, and he left
      stopped  Captain was hit after starting it and before it was active (an assist can't guard)
      hit      Magneto took damage while it was active
      block    Magneto guarded while it was active
      whiff    it was active and touched no one
    with the frame (the hit, the block, or Captain's hit; for a whiff its first active frame)."""
    if start is None:
        return {'start': None, 'fate': 'leave', 'at': None}
    act = start + CORRIDOR_ACTIVE
    at = lambda kind, lo, hi: next((e[0] for e in ev if e[1] == kind and lo <= e[0] <= hi), None)
    stop = at('cap_hit', start, act - 1)
    if stop is not None:
        return {'start': start, 'fate': 'stopped', 'at': stop}
    acts = [act] + ([act + SNAP_FREEZE] if m == 'snap' else [])
    for kind, fate in (('mag_dmg', 'hit'), ('mag_block', 'block')):
        for a in acts:
            f = at(kind, a, a + CORRIDOR_N - 1)
            if f is not None:
                return {'start': start, 'fate': fate, 'at': f}
    return {'start': start, 'fate': 'whiff', 'at': act}


def main(reports):
    import test_wakeup2 as T
    recs = {}
    bad = []
    for rep in reports:
        for r in results(rep):
            key = (r['state'], r['m'], r['r'])
            if r['state'] not in T.STATES or r['m'] not in T.mags(r['state']) or r['r'] not in T.RYU2:
                continue
            if not r['pass']:
                bad.append(key + (r.get('why'),))
                recs.pop(key, None)
                continue
            recs[key] = r
    out = {'note': 'Measured in Flycast by tests/autotest/test_wakeup2.py; written by wakeup2_results.py.',
           'mag': {k: {'name': v[0], 'height': v[1], 'strength': v[2]} for k, v in {**T.MAG2, **T.MAG2_CALL}.items()},
           'ryu': T.RYU2, 'states': {}}
    for st, (a, d, c, rf, mf, _hit) in T.STATES.items():
        cells = {}
        MS = T.mags(st)
        for m in MS:
            for r in T.RYU2:
                rec = recs.get((st, m, r))
                if not rec:
                    continue
                res = rec['res']
                dmg = rec.get('damage') or {}
                cells.setdefault(m, {})[r] = {
                    'k': res['k'], 'side': res['side'], 'at': res.get('at'), 'combo': res.get('combo'),
                    'adv': res.get('adv'), 'free': res.get('free'), 'blocks': res.get('blocks'),
                    'dmg': {'ryu': dmg.get('ryu', 0), 'magneto': dmg.get('magneto', 0)},
                    'score': score(res)}
                if T.CALLED(st):
                    cells[m][r]['corridor'] = res.get('corridor')
                    cells[m][r]['dmg']['captain'] = res.get('cap_dmg') or 0
                    cells[m][r]['cap'] = corridor_fate(rec.get('events') or [], res.get('corridor'), m)
        full = all(m in cells and all(r in cells[m] for r in T.RYU2) for m in MS)
        game = None
        if full:
            A = [[cells[m][r]['score'] for r in T.RYU2] for m in MS]
            v, pm, pr = solve(A)
            game = {'value': v,
                    'mag': {m: p for m, p in zip(MS, pm) if p > 0.01},
                    'ryu': {r: p for r, p in zip(T.RYU2, pr) if p > 0.01},
                    'mag_dominant': [m for m, row in zip(MS, A) if min(row) > 0],
                    'ryu_dominant': [r for j, r in enumerate(T.RYU2) if max(A[i][j] for i in range(len(A))) < 0],
                    'ryu_safe': [r for j, r in enumerate(T.RYU2) if max(A[i][j] for i in range(len(A))) <= 0]}
        if not cells:
            continue
        out['states'][st] = {'a': a, 'd': d, 'call': T.CALLED(st), 'mags': MS, 'contact': c, 'free': {'ryu': rf, 'magneto': mf},
                             'cells': cells, 'complete': full, 'game': game}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{OUT}: {len(recs)} pairs; {len(bad)} did not count')
    for b in bad:
        print('  did not count:', *b)


if __name__ == '__main__':
    main(sys.argv[1:])
