"""Measures, from the wake-up explorer's Flycast traces (tests/autotest/test_sim_trace.py,
build/sim/trace_*.json), the motion web/src/design/measured.ts plays in the explorer's main
scenes, and writes web/src/design/measured_motion.json (numbers only: animations, game frames,
places in dots).

  python tools/measure_motion.py            (after the traces: run.py --file sim_trace)

- paths: every animation that moves its fighter by itself (specials, jumps, dashes, an assist's
  moves; not reactions, holds or walks), each fighter's, by its game frame (a hit stop's frames left
  out): from its start until he leaves it (dx along his facing, dy up, dots), frame by frame the
  median of every run, as far as a quarter of them go; a jump's flight the runs leave in the air
  goes on by its own speeds and gravity until the feet are down;
- airHit: a fighter hit in the air, by the attacking move and the one hit (cid/g/i/defender cid):
  rows from his air reaction's first frame until he stands again (or the trace ends) ([g, i, e,
  dx, dy], dx away from the attacker from where he was hit, dy from that height); a launch out of a hit on the
  ground under the same key and '/g' (dx backwards from the way he faces, dy from the floor), with
  the ground reaction it comes out of (from) and its frame in it (after), a point's launcher (13/17,
  13/18: the cr.HP, the s.HP) included; a fighter launched by an
  assist's ground hit (the Corridor's on Magneto) under '/launch' ('/launch/c' crouching), from the
  contact on, hit stop included (dx away from the attacker, y from the floor);
- thrown: Ryu thrown, by the thrower's throw animation: from the catch until he lies on the floor
  or the trace ends, the longest seen ([g, i, e, dx, dy, f], dx along the thrower's facing from the
  thrower, dy from the floor, f 1 when Ryu faces the thrower's way);
- pushBlock: a push block's push, from the guard's contact: the attacker's distance back and the
  defender's a frame;
- walk: Ryu's walking speeds after a guard or a ground hit (0/2 forwards, 0/3 back), or the
  landing of a guard in the air, and the defences after which he walks on (the arrow still held),
  with the way he goes on the screen ('back' where it is always back from the way he faces);
- pace: each fighter's walking speed (0/2, 0/3), the median of every walking frame;
- apart: the farthest apart the two points get (dots): two walking away from each other stop there.
"""
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import simulate as M  # noqa: E402

OUT = HERE.parent / 'web' / 'src' / 'design' / 'measured_motion.json'
RYU, MAG = 0x00, 0x2C
# the groups whose animations carry a fighter: jumps, dashes, specials, the air dash (and 24/2,
# an assist's hop out)
MOVING = {1, 2, 20, 21, 22, 26}
ASSISTS = ('Psylocke', 'Captain Commando')
NAMES = {'Ryu': 0x00, 'Magneto': 0x2C, 'Psylocke': 0x08, 'Captain Commando': 0x38}


def traces():
    for c in M.cells():
        p = M.trace_path(*c)
        b = M.TRACES / 'before' / f'scene_{M.stem(*c)}.json'
        if p.exists() and b.exists():
            yield c, M.from_trace(p, M.load(b), anchor='frame1')


# the points' push boxes touch nearer than this (dots apart, standing: 54)
CLEAR = 56


def clear_of(foe, s, t):
    """the walker (state s on frame t) is clear of the other point's push box"""
    return not foe or t >= len(foe) or foe[t] is None or abs(s['x'] - foe[t]['x']) > CLEAR


def col(T, name):
    k = T.actor(name)
    return T.states[k] if k is not None else []


def runs(states, pred):
    out, cur = [], []
    for T, st in enumerate(states):
        if st is not None and pred(st):
            cur.append((T, st))
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def pushblocks():
    """The push block (pb against a blocked ground attack): from the guard's contact (Ryu's first
    guard frame), each frame's distance the attacker has gone back and the defender back, until
    both stop: {'att': [...], 'def': [...]}, dots. The longest of the pb cells."""
    best = None
    for c in M.cells():
        if c[1] != 'pb' or c[3] or not M.trace_path(*c).exists():
            continue
        T = M.from_trace(M.trace_path(*c), M.load(M.TRACES / 'before' / f'scene_{M.stem(*c)}.json'), anchor='frame1')
        R, Mg = col(T, 'Ryu'), col(T, 'Magneto')
        tc = next((t for t, s in enumerate(R) if s and s['g'] == 5 and s['hs'] > 0), None)
        if tc is None or Mg[tc] is None or Mg[tc]['g'] == 5:
            continue
        away = -Mg[tc]['face']
        att, dfn, still = [], [], 0
        for t in range(tc, len(R)):
            if Mg[t] is None or R[t] is None:
                break
            att.append(round((Mg[t]['x'] - Mg[tc]['x']) * away, 2))
            dfn.append(round((R[t]['x'] - R[tc]['x']) * -away, 2))
            still = still + 1 if len(att) > 1 and att[-1] == att[-2] and att[-1] > 0 else 0
            if still >= 3:
                break
        if att and max(att) > 50 and (best is None or max(att) > max(best['att'])):
            best = {'att': att, 'def': dfn}
    return best or {}


def main():
    paths, air, thrown, speeds, walk, guarded, runs_seen, pace, apart = {}, {}, {}, {}, {}, {}, {}, {}, 0
    backs = {}
    for (a, d, tr, call), T in traces():
        R, Mg = col(T, 'Ryu'), col(T, 'Magneto')
        # walking speeds, each fighter's: the median dots a frame of every 0/2 and 0/3 frame; and how
        # far apart the two points get
        # (only the frames clear of the other point: a walk into him pushes them both, half each,
        # pl_push's push_both, and that is the push's, playPush)
        for name, cid in NAMES.items():
            foe = Mg if name == 'Ryu' else R if name == 'Magneto' else None
            for r in runs(col(T, name), lambda s: (s['g'], s['i']) in ((0, 2), (0, 3))):
                pace.setdefault((str(cid), f"0/{r[0][1]['i']}"), []).extend(
                    abs(r[j + 1][1]['x'] - r[j][1]['x']) for j in range(len(r) - 1) if clear_of(foe, r[j][1], r[j][0]) and clear_of(foe, r[j + 1][1], r[j + 1][0]))
        apart = max([apart] + [abs(r['x'] - m['x']) for r, m in zip(R, Mg) if r and m])
        # paths: every animation that moves its fighter by itself (not a reaction, a hold or a
        # walk), from its first frame with no hit stop
        for name, cid in NAMES.items():
            for r in runs(col(T, name), lambda s: s['g'] in MOVING or (s['g'], s['i']) == (24, 2)):
                # each animation in the run on its own (a Psy-Blade's rise, then its fall)
                parts = []
                for t, s in r:
                    if not parts or (s['g'], s['i']) != (parts[-1][0]['g'], parts[-1][0]['i']):
                        parts.append([])
                    parts[-1].append(s)
                for part in parts:
                    # by the animation's own frames: a hit stop's frames left out
                    same = [s for s in part if not s['hs']]
                    if not same or same[0]['e'] != 0 or len(same) < 4:
                        continue
                    x0, y0, f = same[0]['x'], same[0]['y'], same[0]['face']
                    rows = [[round((s['x'] - x0) * f, 2), round(s['y'] - y0, 2)] for s in same]
                    runs_seen.setdefault((str(cid), f"{same[0]['g']}/{same[0]['i']}"), []).append(rows)
        # a move out of a dash (LP+HP with a direction held is the dash, the button then its move):
        # the dash's slide goes on through the move, recorded as '<g>/<i>/dash' from the move's
        # first frame, and the dash's own frames before it as '2/<i>'
        for name, cid in NAMES.items():
            C = col(T, name)
            for t in range(1, len(C)):
                s, p = C[t], C[t - 1]
                if not s or not p or p['g'] != 2 or s['g'] in MOVING or s['g'] in (0, 5, 13):
                    continue
                u = t
                while u < len(C) and C[u] and (C[u]['g'], C[u]['i']) == (s['g'], s['i']):
                    u += 1
                same = [q for q in C[t:u] if not q['hs']]
                d0 = t
                while d0 > 0 and C[d0 - 1] and (C[d0 - 1]['g'], C[d0 - 1]['i']) == (2, p['i']):
                    d0 -= 1
                dash = [q for q in C[d0:t] if not q['hs']]
                if len(same) < 4 or same[0]['e'] != 0 or not dash or dash[0]['e'] != 0:
                    continue
                for key, qs in ((f"{s['g']}/{s['i']}/dash", same), (f"2/{p['i']}", dash)):
                    x0, y0, f = qs[0]['x'], qs[0]['y'], qs[0]['face']
                    runs_seen.setdefault((str(cid), key), []).append([[round((q['x'] - x0) * f, 2), round(q['y'] - y0, 2)] for q in qs])
        # hit in the air: from the air reaction's first frame until he is on his feet again, by the
        # attacking move (the nearest other fighter in an attack animation then) and the one hit;
        # launched out of a hit on the ground (a Psy-Blade's second hit on a standing Ryu), apart,
        # with the ground reaction it comes out of and how long after that reaction's start
        for dn, dcid in NAMES.items():
            D = col(T, dn)
            if not D:
                continue
            for r in runs(D, lambda s: s['g'] == 13 and 10 <= s['i'] <= 18):
                t0 = r[0][0]
                p = D[t0 - 1] if t0 else None
                if p and p['g'] == 13 and 10 <= p['i'] <= 18:
                    continue
                ground = p is not None and p['g'] == 13 and p['i'] < 10
                if D[t0]['y'] <= 0 and not ground:
                    continue
                who = [(n, col(T, n)[t0]) for n in NAMES if n != dn and col(T, n) and col(T, n)[t0]]
                who = [w for w in who if w[1]['g'] in (7, 8, 9, 10, 11, 12, 20, 21, 22)]
                if not who:
                    continue
                n, m = min(who, key=lambda w: abs(w[1]['x'] - D[t0]['x']))
                # 13/17 and 13/18 (a point's launcher) only from a point: an assist's launch is measured
                # from its contact on, below
                if D[t0]['i'] > 16 and n in ASSISTS:
                    continue
                seq, T1 = [], t0
                while T1 < len(D) and D[T1] is not None and (D[T1]['g'] == 13 or D[T1]['y'] > 0):
                    seq.append(D[T1])
                    T1 += 1
                # a trace that ends with him still in the air gives the part it has
                if (T1 >= len(D) or D[T1] is None) and len(seq) < 10:
                    continue
                seq += [s for s in D[T1:T1 + 4] if s is not None]
                key = f"{NAMES[n]}/{m['g']}/{m['i']}/{dcid}" + ('/g' if ground else '')
                # dx away from the attacker; launched out of a ground reaction, backwards from the way
                # he faces in it, and y from the floor
                x0, y0 = D[t0]['x'], D[t0]['y']
                f = 1 if x0 >= m['x'] else -1
                if ground:
                    f, y0 = -p['face'], 0
                rows = [[s['g'], s['i'], s['e'], round((s['x'] - x0) * f, 2), round(s['y'] - y0, 2)] for s in seq]
                entry = {'rows': rows}
                if ground:
                    t1 = t0 - 1
                    while t1 > 0 and D[t1 - 1] and (D[t1 - 1]['g'], D[t1 - 1]['i']) == (p['g'], p['i']):
                        t1 -= 1
                    entry.update({'from': [p['g'], p['i']], 'after': t0 - t1})
                if len(rows) > len(air.get(key, {}).get('rows', [])):
                    air[key] = entry
        # launched by an assist's ground hit (the Corridor's on Magneto): from the contact (his first reaction
        # frame, through the hit stop) until he is on the floor again or the trace ends, by the
        # attacking move and the one hit; dx away from the attacker, y from the floor
        for dn, dcid in NAMES.items():
            D = col(T, dn)
            for r in runs(D, lambda s: s['g'] == 13):
                t0 = r[0][0]
                if D[t0]['y'] > 0 or not any(s['y'] > 8 for _, s in r):
                    continue
                who = [(n, col(T, n)[t0]) for n in NAMES if n != dn and col(T, n) and col(T, n)[t0]]
                who = [w for w in who if w[1]['g'] in (7, 8, 9, 10, 11, 12, 20, 21, 22)]
                if not who:
                    continue
                n, m = min(who, key=lambda w: abs(w[1]['x'] - D[t0]['x']))
                if n not in ASSISTS:
                    continue
                seq, T1 = [], t0
                while T1 < len(D) and D[T1] is not None and (D[T1]['g'] == 13 or D[T1]['y'] > 0):
                    seq.append(D[T1])
                    T1 += 1
                seq += [s for s in D[T1:T1 + 4] if s is not None]
                x0, f = D[t0]['x'], (1 if D[t0]['x'] >= m['x'] else -1)
                key = f"{NAMES[n]}/{m['g']}/{m['i']}/{dcid}/launch" + ('/c' if D[t0]['i'] >= 6 else '')
                rows = [[s['g'], s['i'], s['e'], round((s['x'] - x0) * f, 2), round(s['y'], 2)] for s in seq]
                if len(rows) > len(air.get(key, {}).get('rows', [])):
                    air[key] = {'rows': rows}
        # thrown: from the catch (Ryu's first frame in 16), against the thrower
        for r in runs(R, lambda s: s['g'] == 16):
            t0 = r[0][0]
            m = Mg[t0] if t0 < len(Mg) else None
            if m is None or m['g'] != 15:
                continue
            seq, T1 = [], t0
            while T1 < len(R) and R[T1] is not None and Mg[T1] is not None and not (R[T1]['g'] == 13 and R[T1]['i'] >= 26):
                seq.append((R[T1], Mg[T1]))
                T1 += 1
            key = f"{MAG}/{m['g']}/{m['i']}"
            f = m['face']
            rows = [[s['g'], s['i'], s['e'], round((s['x'] - m['x']) * f, 2), round(s['y'], 2), 1 if s['face'] == f else -1]
                    for s, _ in seq]
            if len(rows) > len(thrown.get(key, [])):
                thrown[key] = rows
        # the walk after a guard or a ground hit, with the arrow still held: its direction on the
        # screen (-1 left) and its speed by animation
        # (or after the landing, 1/x, of a guard in the air, 6/x: a chicken guard's)
        def after_guard(T):
            p = R[T - 1] if T else None
            if p is None:
                return False
            if p['g'] == 5 or p['g'] == 13 and p['i'] <= 8:
                return True
            k = T - 1
            while k > 0 and R[k] is not None and R[k]['g'] == 1:
                k -= 1
            return p['g'] == 1 and R[k] is not None and R[k]['g'] == 6
        for r in runs(R, lambda s: (s['g'], s['i']) in ((0, 2), (0, 3))):
            if after_guard(r[0][0]) and len(r) > 2:
                way = 1 if r[-1][1]['x'] > r[0][1]['x'] else -1
                walk.setdefault(d, []).append(way)
                backs.setdefault(d, []).append(r[0][1]['i'] == 3)
                speeds.setdefault(f"{r[0][1]['g']}/{r[0][1]['i']}", []).extend(
                    abs(r[j + 1][1]['x'] - r[j][1]['x']) for j in range(len(r) - 1) if clear_of(Mg, r[j][1], r[j][0]) and clear_of(Mg, r[j + 1][1], r[j + 1][0]))
        if any(s is not None and (s['g'] in (5, 6) or s['g'] == 13 and s['i'] <= 8) for s in R):
            guarded.setdefault(d, set()).add((a, tr, call))
    # each path: frame by frame, the median of the runs that reach that frame (so one run the game
    # cut into or pushed doesn't set it), as far as at least a quarter of them (and two) go
    for (cid, key), rs in runs_seen.items():
        rows = []
        for e in range(max(len(r) for r in rs)):
            have = [r[e] for r in rs if len(r) > e]
            if len(rs) > 1 and len(have) < max(2, len(rs) / 4):
                break
            rows.append([round(statistics.median(h[0] for h in have), 2), round(statistics.median(h[1] for h in have), 2)])
        # an animation that doesn't move its fighter by itself (its runs that move were pushed) has
        # no path: every run counts towards the median, the still ones too
        if max(abs(v) for row in rows for v in row) < 5:
            continue
        # a jump's flight (1/0, 1/1, 1/2) the runs leave in the air (cut by a guard or a hit) goes
        # on by its own speeds until the feet are down: across as on its last frame, up less the
        # jump's gravity each frame (pl_jump_move, move_pos_spd), the last three frames' fall
        if key in ('1/0', '1/1', '1/2') and len(rows) >= 3 and rows[-1][1] > 0:
            vx = rows[-1][0] - rows[-2][0]
            vy = rows[-1][1] - rows[-2][1]
            g = (rows[-2][1] - rows[-3][1]) - vy
            while g > 0 and len(rows) < 200:
                vy -= g
                x, y = rows[-1][0] + vx, rows[-1][1] + vy
                if y <= 0:
                    break
                rows.append([round(x, 2), round(y, 2)])
        paths.setdefault(cid, {})[key] = rows
    pushblock = pushblocks()
    # a defence walks if at least half its cells where Ryu recovers on his feet show the walk, all
    # the same way
    # ('back': every walk back from the way he faces, whichever way that is on the screen: the
    # chicken guards, the arrow held back after a cross-up too)
    defences = {d: w[0] if len(set(w)) == 1 else 'back' for d, w in walk.items()
                if len(w) * 2 >= len(guarded.get(d, ())) and (len(set(w)) == 1 or all(backs[d]))}
    out = {
        'note': 'Measured in Flycast by tools/measure_motion.py from build/sim/trace_*.json. Places in dots.',
        'paths': paths,
        'airHit': air,
        'thrown': thrown,
        'pushBlock': pushblock,
        'walk': {str(RYU): {'speed': {k: round(statistics.median(v), 2) for k, v in speeds.items()},
                            'defences': defences}} if speeds else {},
        'pace': {cid: {k: round(statistics.median(v), 2) for (c, k), v in pace.items() if c == cid and v}
                 for cid in sorted({c for c, _ in pace})},
        'apart': round(apart, 1),
    }
    OUT.write_text(json.dumps(out, separators=(',', ':')) + '\n', encoding='utf-8')
    print(OUT, {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in out.items() if k != 'note'},
          'walk:', out['walk'])


if __name__ == '__main__':
    main()
