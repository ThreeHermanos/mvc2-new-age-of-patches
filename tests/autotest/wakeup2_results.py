"""Collect test_wakeup2.py's measured second steps into web/src/design/wakeup2.json.

    python tests/autotest/wakeup2_results.py build/autotest/report.json [more reports]
    python tests/autotest/wakeup2_results.py --rescore     the scores and sub-games again, from wakeup2.json
    python tests/autotest/wakeup2_results.py --merge build/autotest/report.json [more]
                                                         only the pairs these reports measured, replaced

Each RESULT line is one pair of second choices after one blocked light or one jump out of the
meaty (test_wakeup2.STATES): a light that hits decides its cell, so it has no second step and
RESULT lines of other states are left out. A state none of the reports covers keeps what
wakeup2.json had.
A later report's line replaces an earlier one for the same pair. Lines whose first step did
not happen as planned ("pass": false) are kept out, and listed.

For each first step the file has:
  - cells[m][r]: what happened (k: hitR Ryu hit, thrR Ryu thrown, hitM Magneto hit, thrM
    Magneto thrown, tech, blocked, mblocked Magneto blocked, none), the frame, the damage to
    each, combo (a hit before Ryu was free again), who is free first afterwards (adv > 0:
    Magneto), the side ahead and the score: +1 Magneto hits or throws Ryu, -1 Ryu hits or throws
    Magneto, 0 with nothing landing (neutral: blocks only, with who is free first as a note, or
    nothing at all);
  - game: the sub-game solved as a zero-sum game on those scores. value is what Magneto can
    count on with his best mix whatever Ryu does (from -1 to +1), mag and ryu the mixes that get
    it, for each side the options that win against everything the other can do (dominant), and
    Ryu's answers that nothing of Magneto's gets ahead of (safe);
  - names: the column names of the state where they differ from mag's (test_wakeup2.mag_name).
Each cell also keeps the moves each side started after the first contact (moves: {mag, ryu},
[frame, act, attack number]), for tests/autotest/anim_check.ts to hold its scene to.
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
            if str(x.get('test', '')).startswith('wakeup2 probe'):
                return                         # a probe's timing is not the cell's
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return out




def psy_birthday(cell):
    """A happy birthday after Psylocke's call: her blade and Magneto's chain hit both Ryu and Captain
    Commando, and Magneto is free while Ryu is still in hit stun from it: close, and free to go on
    into the combo that hits both (the snapback's own happy birthday is test_wakeup_hit's hb)"""
    mf = (cell.get('free') or {}).get('magneto')
    if cell.get('k') != 'hitR' or not cell.get('cap_damage') or mf is None:
        return None
    run = next((s for s in cell.get('stun') or [] if s[0] <= mf <= s[1]), None)
    if not run or not run[0] <= (cell.get('cap_at') or 0) <= run[1]:
        return None
    return {'at': cell['cap_at'], 'ryu_hit': cell.get('at'), 'cap_damage': cell['cap_damage'], 'by': 'psy', 'free': mf}


def score(cell):
    """(side, score) of a cell: a hit or a throw counts whole for the side that lands it; with
    nothing landing (blocks only, or nothing at all) the cell is neutral, whoever is free first
    (adv, a note on the cell). A double snapback (hb: the snapback hits Ryu and Captain Commando in
    one combo, test_wakeup_hit's) is Magneto's too, on a side of its own (H), and counts double where he
    can go on hitting the assist after it (fu). Damage counts for nothing"""
    if cell.get('hb'):
        return 'H', 2 if cell['hb'].get('fu') else 1
    if cell['k'] in ('hitR', 'thrR', 'hitC'):
        return 'M', 1
    if cell['k'] in ('hitM', 'thrM'):
        return 'R', -1
    return 'N', 0


def game_of(cells, MS, RS, rows=False):
    """the sub-game of a complete state's cells, or None. rows: each row has its own answers (a hit
    state's, where Ryu is in the air for some): an answer a row hasn't is scored as that row's worst
    for Magneto, so it changes nothing"""
    if rows:
        if not all(cells.get(m) for m in MS):
            return None
        A = [[cells[m][r]['score'] if r in cells[m] else min(c['score'] for c in cells[m].values()) for r in RS] for m in MS]
    elif not all(m in cells and all(r in cells[m] for r in RS) for m in MS):
        return None
    else:
        A = [[cells[m][r]['score'] for r in RS] for m in MS]
    v, pm, pr = solve(A)
    return {'value': v,
            'mag': {m: p for m, p in zip(MS, pm) if p > 0.01},
            'ryu': {r: p for r, p in zip(RS, pr) if p > 0.01},
            'mag_dominant': [m for m, row in zip(MS, A) if min(row) > 0],
            'ryu_dominant': [r for j, r in enumerate(RS) if max(A[i][j] for i in range(len(A))) < 0],
            'ryu_safe': [r for j, r in enumerate(RS) if max(A[i][j] for i in range(len(A))) <= 0]}


def rescore():
    """the sides, scores and sub-games of wakeup2.json again, from its measured cells"""
    out = json.loads(OUT.read_text(encoding='utf-8'))
    for st, S in out['states'].items():
        for m, row in S['cells'].items():
            for c in row.values():
                if m == 'psy' and st.endswith('+call') and not (c.get('hb') or {}).get('by') == 'snap':
                    hb = psy_birthday(c)
                    if hb:
                        c['hb'] = hb
                    else:
                        c.pop('hb', None)
                c['side'], c['score'] = score(c)
        MS = S.get('mags') or [m for m in out['mag'] if m in S['cells']]
        RS = S.get('ryus') or [r for r in out['ryu'] if any(r in row for row in S['cells'].values())]
        S['game'] = game_of(S['cells'], MS, RS, rows=S.get('kind') == 'hit')
        S['complete'] = S['game'] is not None
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{OUT}: rescored {len(out["states"])} states')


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


CORRIDOR_DMG = 23     # the Corridor's damage on Magneto (measured), told apart from Ryu's moves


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
    # a hyper's flash stops the game, the Corridor with it: its hit comes later, with its own damage
    late = next((e[0] for e in ev if e[1] == 'mag_dmg' and e[2] == CORRIDOR_DMG and e[0] >= act), None)
    if late is not None:
        return {'start': start, 'fate': 'hit', 'at': late}
    return {'start': start, 'fate': 'whiff', 'at': act}


def moves_of(rec, c):
    """each side's moves started after the first contact: [frame, act, attack number]"""
    ev = rec.get('events') or []
    return {w: [[e[0], e[2], e[3]] for e in ev if e[1] == w + '_atk' and e[0] > c] for w in ('mag', 'ryu')}


def cell_of(T, st, m, rec):
    """a measured pair's cell"""
    a, d, c0, rf, mf, _hit = T.STATES[st]
    res = rec['res']
    dmg = rec.get('damage') or {}
    c = {'k': res['k'], 'side': res['side'], 'at': res.get('at'), 'combo': res.get('combo'),
         'adv': res.get('adv'), 'free': res.get('free'), 'blocks': res.get('blocks'),
         'dmg': {'ryu': dmg.get('ryu', 0), 'magneto': dmg.get('magneto', 0)}}
    if T.JUMPED(st):
        c['land'] = res.get('land')
    if T.JUMPED(st) or res.get('mag_blocks'):
        c['mblocks'] = res.get('mag_blocks')
    if res.get('psy'):
        c['psy'] = res['psy']
    c['side'], c['score'] = score(c)
    if T.CALLED(st):
        c['corridor'] = res.get('corridor')
        c['dmg']['captain'] = res.get('cap_dmg') or 0
        c['cap'] = corridor_fate(rec.get('events') or [], res.get('corridor'), m)
    c['moves'] = moves_of(rec, c0)
    return c


def records(T, reports):
    """the reports' pairs that count (a later report's replaces an earlier one's), and those that don't"""
    recs, bad = {}, []
    for rep in reports:
        for r in results(rep):
            key = (r['state'], r['m'], r['r'])
            if r['state'] not in T.STATES or r['m'] not in T.mags(r['state']) or r['r'] not in T.ryus(r['state']):
                continue
            if not r['pass']:
                bad.append(key + (r.get('why'),))
                recs.pop(key, None)
                continue
            recs[key] = r
    return recs, bad


def names_of(T, st):
    """the state's column names, where they differ from the shared ones"""
    return {m: T.mag_name(st, m) for m in T.mags(st) if T.mag_name(st, m) != {**T.MAG2, **T.MAG2_CALL, **T.JMAG2}[m][0]}


def merge(reports):
    """only the pairs the reports measured: their cells replaced, every other cell kept"""
    import test_wakeup2 as T
    recs, bad = records(T, reports)
    out = json.loads(OUT.read_text(encoding='utf-8'))
    # the blocked states' names updated; the hit and cancel steps' own (wakeup_hit_results) kept
    out['mag'].update({k: {'name': v[0], 'height': v[1], 'strength': v[2]} for k, v in {**T.MAG2, **T.MAG2_CALL, **T.JMAG2}.items()})
    for (st, m, r), rec in recs.items():
        out['states'][st]['cells'].setdefault(m, {})[r] = cell_of(T, st, m, rec)
    for st, S in out['states'].items():
        if st not in T.STATES or S.get('kind') in ('hit', 'cancel'):
            continue
        S['contact'] = T.STATES[st][2]
        S['names'] = names_of(T, st)
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{OUT}: {len(recs)} pairs replaced; {len(bad)} did not count')
    for b in bad:
        print('  did not count:', *b)
    rescore()


def main(reports):
    import test_wakeup2 as T
    recs, bad = records(T, reports)
    out = {'note': 'Measured in Flycast by tests/autotest/test_wakeup2.py; written by wakeup2_results.py.',
           'mag': {k: {'name': v[0], 'height': v[1], 'strength': v[2]} for k, v in {**T.MAG2, **T.MAG2_CALL, **T.JMAG2}.items()},
           'ryu': {**T.RYU2, **T.JRYU2}, 'states': {}}
    old = json.loads(OUT.read_text(encoding='utf-8'))['states'] if OUT.exists() else {}
    for st, (a, d, c, rf, mf, _hit) in T.STATES.items():
        cells = {}
        MS = T.mags(st)
        for m in MS:
            for r in T.ryus(st):
                rec = recs.get((st, m, r))
                if rec:
                    cells.setdefault(m, {})[r] = cell_of(T, st, m, rec)
        game = game_of(cells, MS, T.ryus(st))
        full = game is not None
        if not cells:
            # a state these reports don't cover keeps what the file had
            if st in old:
                out['states'][st] = old[st]
            continue
        out['states'][st] = {'a': a, 'd': d, 'call': T.CALLED(st), 'mags': MS, 'ryus': T.ryus(st), 'contact': c, 'names': names_of(T, st),
                             'free': {'ryu': rf, 'magneto': mf}, 'cells': cells, 'complete': full, 'game': game}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{OUT}: {len(recs)} pairs; {len(bad)} did not count')
    for b in bad:
        print('  did not count:', *b)


if __name__ == '__main__':
    if sys.argv[1:] == ['--rescore']:
        rescore()
    elif sys.argv[1:2] == ['--merge']:
        merge(sys.argv[2:])
    else:
        main(sys.argv[1:])
