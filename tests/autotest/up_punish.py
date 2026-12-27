"""Magneto's punish after he blocks an "up on frame 1, then a move" row, or it misses him: tests/autotest/up_punish.json,
which test_wakeup_all.py follow_up presses and cast_measured.py names.

  python tests/autotest/up_punish.py open [cell list]     from the cells played with no punish: when each side is free
  python tests/autotest/up_punish.py pick                 from the tries: the punish that hits first

A try is one run of those cells with a normal, pressed as soon as Magneto can act, or ('@land') timed to be active
just after the defender comes down:
  UP_TRY='s.HP@land' PAIR_OUT=build/sim/uptries/s.HP@land python tools/autotest/run.py --file pair_trace --ids <cell list>
A hit counts only on a defender still in his move: once free he could have guarded."""
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SIM, TRIES, OUT = ROOT / 'build' / 'sim' / 'pairs', ROOT / 'build' / 'sim' / 'uptries', HERE / 'up_punish.json'
ROWS = json.loads((ROOT / 'web' / 'src' / 'design' / 'truelow.json').read_text(encoding='utf-8'))['rows']
SPECIAL, FREE, GUARD = (21, 28, 29, 30), (0, 1, 4, 5, 6, 7, 8, 9), (18, 19)
EARLY = 5        # a normal pressed as his guard stun ends hits up to 5 frames before he stands free
STOPS = ('def_hit', 'def_thrown', 'att_hit', 'att_thrown', 'psy_hit')


def frames(t):
    """{frame: every field}"""
    cur, out, i, rows = {}, {}, 0, t['rows']
    for v in range(rows[0][0], rows[-1][0] + 1):
        while i < len(rows) and rows[i][0] <= v:
            cur = {**cur, **rows[i][2]}
            i += 1
        out[v - t['f1'] + 1] = cur
    return out


def events(t):
    return [(f, k.replace('ryu_', 'def_').replace('mag_', 'att_')) for f, k in t['events'] if f >= 1]


def frees(t, fr, last):
    return next((f for f in range(last + 1, max(fr) + 1) if is_free(fr[f], 'm')), None)


def is_free(u, w):
    return u[f'{w}_act'] in FREE and u[f'{w}_y'] <= 0 and u[f'{w}_r1'] == 0


def timing(t):
    """the frames Magneto blocks on, the defender's landing and first free frame, Magneto's; None where someone is hit first"""
    ev, fr = events(t), frames(t)
    last, stop = max(fr), min((f for f, k in ev if k in STOPS), default=999)
    # (a hyper's flash leaves the other side 10 frames of hit stop as it ends: no block. A projectile's block may leave him none)
    blocks = {f for f in range(2, last + 1) if fr[f]['m_act'] in GUARD and fr[f]['m_hs'] > fr[f - 1]['m_hs'] and not fr[f]['stop']}
    first = next((f for f, k in ev if k == 'att_block'), None)
    blocks = sorted(blocks | ({first} if first and not any(abs(b - first) <= 1 for b in blocks) else set()))
    if stop <= (blocks[0] if blocks else 998):
        return None
    began = next((f for f in range(1, last + 1) if fr[f]['r_act'] in SPECIAL), 1)
    free = next((f for f in range(began + 1, last + 1) if is_free(fr[f], 'r')), None)
    blocks = [f for f in blocks if free is None or f < free]
    air = [f for f in range(began, free or last) if fr[f]['r_y'] > 1]
    mag = frees(t, fr, blocks[-1] if blocks else 1)
    # (stop: the last frame of a hyper's flash)
    return {'stop': max((f for f in range(1, free or last) if fr[f]['stop']), default=0), 'blocks': blocks, 'free': free, 'land': air[-1] + 1 if air and free and air[-1] + 1 < free else None, 'mag': mag}


def cells():
    for slug, l in ROWS.items():
        for r in l:
            for p in sorted((SIM / f'magneto_{slug}').glob(f"trace_*_{r['id']}.json")):
                yield slug, r, json.loads(p.read_text(encoding='utf-8'))


def punish_at(t):
    """the frame Magneto's follow-up hits the defender in his own move, or None"""
    ev, fr, fo = events(t), frames(t), t.get('follow') or 999
    hit = next((f for f, k in ev if k in ('def_hit', 'def_dmg') and f >= fo), None)
    if hit is None or any(k in ('att_hit', 'att_thrown') and f <= hit for f, k in ev):
        return None
    began = next((f for f in range(1, hit) if fr[f]['r_act'] in SPECIAL), None)
    if began is None or any(is_free(fr[f], 'r') or fr[f]['r_act'] in GUARD for f in range(began + 1, hit)):
        return None
    return hit


def main():
    if sys.argv[1] == 'open':
        old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
        out, ids, late = {}, [], []
        for slug, r, t in cells():
            if t.get('follow') is not None:              # (recorded with its punish: what is known stays)
                k = f"{slug}|{t['cell']['a']}|{r['id']}"
                if k in old:
                    out[k] = old[k]
                continue
            q = timing(t)
            if q is None:
                continue
            c, key = t['cell'], f"{slug}|{t['cell']['a']}|{r['id']}"
            if q['free'] is None:
                late.append(key)
                continue
            b = q['blocks']
            o = {'start': min(b[0] + 4, 60) if b else max(20 if c['a'] == 'dashpsy' else 12, q['stop'] + 4), 'hold': b[-1] + 1 if b else max(12, q['free'] - 40, q['stop'] + 1),
                 **{k: q[k] for k in ('blocks', 'free', 'land', 'mag') if q[k]}}
            out[key] = o
            if q['mag'] is not None and q['mag'] - EARLY < q['free'] and slug != 'ryu':
                ids.append(('pair_own::own' if c['a'] in ('proj', 'ji', 'ioh2') else 'pair_trace::pair') + f" {slug}: {r['id']} vs {c['a']}")
        OUT.write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')
        if len(sys.argv) > 2:
            Path(sys.argv[2]).write_text(json.dumps(ids), encoding='utf-8')
        print(len(out), 'cells where nobody is hit first,', len(ids), 'to try; not over in the log:', late)
        return
    out, seen = json.loads(OUT.read_text(encoding='utf-8')), collections.defaultdict(dict)
    for p in TRIES.glob('*/magneto_*/trace_*_up_*.json'):
        t = json.loads(p.read_text(encoding='utf-8'))
        seen[f"{t['cell']['def']}|{t['cell']['a']}|{t['cell']['d']}"][p.parts[-3].replace('_', ' ')] = punish_at(t)
    for k, o in out.items():
        real = sorted((f, '@' in n, n) for n, f in seen.get(k, {}).items() if f)
        for x in ('move', 'at'):
            o.pop(x, None)
        if real:
            o.update(move=real[0][2], at=real[0][0])
        if '--show' in sys.argv:
            print(k, o.get('move'), o.get('at'), f"free {o.get('mag')} against {o['free']}", {n: f for n, f in seen.get(k, {}).items() if f})
    OUT.write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(len(out), 'cells,', sum('move' in o for o in out.values()), 'punished;', dict(collections.Counter(o['move'] for o in out.values() if 'move' in o)))


if __name__ == '__main__':
    main()
