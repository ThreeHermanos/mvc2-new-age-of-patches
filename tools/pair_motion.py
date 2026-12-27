"""The motion of the other characters' moves, measured from the any-pair wake-up traces
(tests/autotest/test_pair_trace.py, build/sim/pairs/*/trace_*.json): web/src/design/pair_motion.json,
which web/src/design/measured.ts plays in the any-pair scenes beside Ryu's and Magneto's own
(measured_motion.json).

  python tools/pair_motion.py            (after the traces: run.py --file pair_trace)

- paths: {character: {'g/i': [[dx, dy], ...]}}: an attack's animation that moves its fighter by itself
  (groups 7 to 12 and 20 to 22), by its game frame, the hit stops' frames left out: dx along his facing,
  dy up, in dots, from its first frame. The median of the runs, as far as a third of them go;
- next: {character: {'g/i': 'g/i'}}: the animation such a move goes on to (a Somersault Shell's fall, then
  its landing), where nearly every run agrees.
- len: {character: {'g/i': n}}: how long the moves with a next last, hit stops left out;
- turn: {character: ['15/1', ...]}: the throws he turns round for as he grabs (→+HP in Akuma's and
  Captain America's: their catch set-up flips pl_dir);
- grab: {character: 'g/i'}: the animation his ground throw (→+HP) grabs with, as he throws first in the
  late-throw cells;
- fling: {character: {'15/1': [[g, i, dx, dy], ...]}}: the other fighter from the frame the throw lets go
  until he lies on the floor or is on his feet, along the thrower's facing from where he was last held, dy
  from the floor.
Only what differs from standing still is kept."""
import collections
import glob
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'web' / 'src' / 'design' / 'pair_motion.json'
DOT_X, DOT_Y = 0.6, 7 / 15
MOVES = {7, 8, 9, 10, 11, 12, 15, 20, 21, 22}
SIDES = {'r': 'defender', 'm': 'attacker'}


def states(path, side):
    """side's state on every frame: (g, i, x, y, facing, hit stop), dots"""
    t = json.loads(Path(path).read_text(encoding='utf-8'))
    rows, i, cur, out = t['rows'], 0, {}, []
    if t.get('f1') is None:
        return out, 0
    for v in range(rows[0][0], rows[-1][0] + 1):
        while i < len(rows) and rows[i][0] <= v:
            cur.update(rows[i][2])
            i += 1
        out.append(None if cur.get(side + '_x') is None else (
            cur.get(side + '_g'), cur.get(side + '_i'), cur[side + '_x'] * DOT_X, cur.get(side + '_y', 0) * DOT_Y,
            1 if cur.get(side + '_dd') else -1, cur.get(side + '_hs', 0) or 0))
    return out, t['f1'] - rows[0][0]


def main():
    ids = {s['slug']: str(s['id']) for s in json.loads((ROOT / 'web/src/design/profiles.json').read_text(encoding='utf-8'))['chars']}
    turn, fling, grab = collections.defaultdict(collections.Counter), {}, {}
    lens = collections.defaultdict(list)
    runs, after = collections.defaultdict(list), collections.defaultdict(collections.Counter)
    for p in glob.glob(str(ROOT / 'build/sim/pairs/*_*/trace_*.json')):
        att, dfn = Path(p).parent.name.split('_', 1)
        for side, slug in (('r', dfn), ('m', att)):
            if slug in ('ryu', 'magneto') or slug not in ids:
                continue
            S, f1 = states(p, side)
            t = max(1, f1)
            foe = states(p, 'm' if side == 'r' else 'r')[0]
            for t0 in range(t, min(len(S), len(foe)) - 1):
                s, b, v, w = S[t0], S[t0 - 1], foe[t0], foe[t0 - 1]
                if side == 'r' and Path(p).stem == 'trace_late_tech' and s and v and w and v[0] == 16 and w[0] != 16:
                    grab.setdefault(ids[slug], f'{s[0]}/{s[1]}')
                if s and b and s[0] == 15 and b[0] != 15:
                    turn[ids[slug]][f'{s[0]}/{s[1]}', s[4] != b[4]] += 1
                if s and v and w and w[0] == 16 and v[0] == 13 and b and b[0] == 15:
                    rows, k = [], t0
                    while k < len(foe) and foe[k] and (foe[k][0] == 13 and foe[k][1] != 26 or foe[k][3] > 0.5):
                        q = foe[k]
                        rows.append([q[0], q[1], round((q[2] - w[2]) * b[4], 2), round(q[3], 2)])
                        k += 1
                    key = f'{b[0]}/{b[1]}'
                    if len(rows) > len(fling.get(ids[slug], {}).get(key, [])):
                        fling.setdefault(ids[slug], {})[key] = rows
            while t < len(S):
                s, b = S[t], S[t - 1]
                if not s or s[0] not in MOVES or (b and b[:2] == s[:2]):
                    t += 1
                    continue
                u = t
                while u < len(S) and S[u] and S[u][:2] == s[:2]:
                    u += 1
                same = [q for q in S[t:u] if not q[5]]
                # (a hit his armour took slides him under his own move: the hit's motion, not the move's)
                struck = s[0] < 15 and any(q and q[5] for q in foe[max(0, t - 30):u])
                if len(same) > 3 and not struck:
                    key = (ids[slug], f'{s[0]}/{s[1]}')
                    if u < len(S):
                        lens[key].append(len(same))
                    f = same[0][4]
                    # (its first frame has its first step in it already)
                    x0, y0 = (b[2], b[3]) if b and s[0] >= 20 and abs(b[2] - s[2]) < 30 else (same[0][2], same[0][3])
                    runs[key].append([((q[2] - x0) * f, q[3] - y0) for q in same])
                    if u < len(S) and S[u] and s[0] >= 20:
                        n = S[u][:2]
                        after[key][f'{n[0]}/{n[1]}' if n[0] in MOVES else ''] += 1
                t = u
    paths, nxt = {}, {}
    for (cid, key), rs in sorted(runs.items(), key=lambda q: (int(q[0][0]), q[0][1])):
        rows = []
        for k in range(max(map(len, rs))):
            at = [r[k] for r in rs if len(r) > k]
            if len(at) * 3 < len(rs):
                break
            rows.append([round(statistics.median(a[0] for a in at), 2), round(statistics.median(a[1] for a in at), 2)])
        if max(abs(x) for x, _ in rows) > 3 or max(abs(y) for _, y in rows) > 3:
            paths.setdefault(cid, {})[key] = rows
        if after[cid, key]:
            n, c = after[cid, key].most_common(1)[0]
            if n and c * 3 >= 2 * sum(after[cid, key].values()):
                nxt.setdefault(cid, {})[key] = n
    OUT.write_text(json.dumps({'note': 'tools/pair_motion.py, from the any-pair traces: dots a game frame', 'paths': paths, 'next': nxt,
                               'len': {c: {k: round(statistics.median(lens[c, k])) for k in q} for c, q in nxt.items()},
                               'turn': {c: sorted(k for (k, f), n in q.items() if f and n > q.get((k, False), 0)) for c, q in sorted(turn.items()) if any(f for _, f in q)},
                               'grab': dict(sorted(grab.items(), key=lambda q: int(q[0]))), 'fling': fling},
                              separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    print(f'{OUT.name}: {sum(map(len, paths.values()))} moving moves of {len(paths)} characters, {OUT.stat().st_size} bytes')
    for cid in nxt:
        print(cid, nxt[cid], end='; ')
    print()


if __name__ == '__main__':
    main()
