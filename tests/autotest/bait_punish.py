"""Magneto's best punish after his shimmy blocks the defender's option: tests/autotest/bait_punish.json, which
test_wakeup_all.py act_out presses and cast_measured.py names.

  python tests/autotest/bait_punish.py [--show]

Reads one run of test_pair_trace.py's shimmy cells per normal tried, each pressed on Magneto's first free frame
with the defender guarding as soon as he can:
  BAIT_TRY='s.HP' PAIR_OUT=build/sim/tries/s.HP python tools/autotest/run.py --file pair_trace -k "vs bait"
('dash s.LP' in the folder dash_s.LP). A hit counts only on a defender still in his move: one who is free could have
guarded, and is only hit because of what his option still holds. For each cell, 'defender|defence|tr': the
normal that hits first and its frame, or null where nothing does."""
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRIES = HERE.parents[1] / 'build' / 'sim' / 'tries'
OUT = HERE / 'bait_punish.json'
FREE = (0, 1, 2, 3, 4, 5)               # standing, walking, crouching, guarding: he can guard


def punish_at(t):
    """the frame Magneto's follow-up hits the defender in his own move's recovery, or None"""
    if t.get('f1') is None:
        return None
    rows, fo = {r[0] - t['f1'] + 1: r[2] for r in t['rows']}, t.get('follow') or 999
    hit = next((f for f, k in t['events'] if k in ('def_hit', 'def_dmg') and f >= fo), None)
    was = rows.get(hit - 1) if hit else None
    return hit if was and not (was['r_g'] in FREE and was['r_y'] == 0) else None


def main():
    seen = collections.defaultdict(dict)
    for p in TRIES.glob('*/magneto_*/trace_bait_*.json'):
        t = json.loads(p.read_text(encoding='utf-8'))
        c, fo = t['cell'], t.get('follow') or 999
        at = punish_at(t)
        if any(k == 'att_hit' and f < (at or 999) for f, k in t['events']):
            at = None                                  # he is hit first
        seen[f"{c['def']}|{c['d']}|{int(c['tr'])}"][p.parts[-3].replace('_', ' ')] = at
    out = {}
    for k, x in sorted(seen.items()):
        real = sorted((f, n) for n, f in x.items() if f)
        out[k] = {'move': real[0][1], 'at': real[0][0]} if real else None
        if '--show' in sys.argv:
            print(k, out[k], x)
    OUT.write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(len(out), 'cells,', sum(1 for v in out.values() if v), 'punished;', dict(collections.Counter(v['move'] for v in out.values() if v)))


if __name__ == '__main__':
    main()
