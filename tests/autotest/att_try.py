"""The punishes the second pass's own choice missed, with every normal of the gainer tried (test_pair_att.py, ATT_TRY=1): the
cells to try, and the earliest hit of each put in the second pass's place.

  python tests/autotest/att_try.py magneto --list [M] > build/try.json     the cells where a planned punish landed nothing (M: the attacker's only)
  ATT_TRY=1 ATT_PASS=2 ATT_ONLY=build/try.json PAIR_ATT=magneto python tools/autotest/run.py --file pair_att --jobs 2
  python tests/autotest/att_try.py magneto --keep
"""
import collections
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import att_measured as M  # noqa: E402

TRIES = M.ROOT / 'build' / 'sim' / 'att_try'
name = lambda d, a, x, t: f'trace_{a}_{x}' + ('_tr' if t == '1' else '') + '.json'


def landed(t, t2):
    """the frame the punish hits the loser, still in his move, the attacker untouched before it"""
    if t2.get('follow') is None or M.strays(t, t2) or M.upset(t, t2):
        return None
    y = 'r' if t2['plan']['gainer'] == 'M' else 'm'
    late = [c for c in M.exchange(t2)[1] if c[0] >= t2['follow'] and c[3] in ('hit', 'throw')]       # (one the armour takes is no punish)
    # (still in his move: one who was free and only didn't guard is no punish)
    return late[0][0] if late and late[0][2] == y and M.stuck(t2, late[0][0], y) else None


def main():
    att, only = sys.argv[1], 'M' in sys.argv[2:]
    if '--list' in sys.argv:
        plans, out = json.loads((HERE / 'att_plans' / f'{att}.json').read_text(encoding='utf-8')), []
        for k, p in plans.items():
            if p.get('keeps') or only and p['gainer'] != 'M':
                continue
            d, rest = k.split('|')[0], k.split('|')
            one, two = (r / f'{att}_{d}' / name(*rest) for r in (M.ONE, M.TWO))
            if not two.exists() or landed(*(json.loads(f.read_text(encoding='utf-8')) for f in (one, two))) is None:
                out.append(k)
        print(json.dumps(out))
        return
    best, clean, seen = {}, {}, collections.Counter()
    for f in sorted(TRIES.glob(f'*/{att}_*/trace_*.json')):
        t2, key = json.loads(f.read_text(encoding='utf-8')), (f.parent.name, f.name)
        t = json.loads((M.ONE / f.parent.name / f.name).read_text(encoding='utf-8'))
        at = landed(t, t2)
        if at is None and key not in clean and t2.get('follow') is not None and not M.strays(t, t2) and not M.upset(t, t2):
            clean[key] = f
        seen[key] += 1
        if at is not None and (key not in best or at < best[key][0]):
            best[key] = (at, f, t2['plan']['bait'])
    for (d, n), (at, f, _) in best.items():
        (M.TWO / d).mkdir(parents=True, exist_ok=True)
        shutil.copy(f, M.TWO / d / n)
    # (nothing lands: a try that went right stands for the cell where the second pass's own went wrong)
    for (d, n), f in clean.items():
        two = M.TWO / d / n
        if (d, n) in best or not two.exists():
            continue
        t, t2 = (json.loads(q.read_text(encoding='utf-8')) for q in (M.ONE / d / n, two))
        if M.strays(t, t2) or M.upset(t, t2):
            shutil.copy(f, two)
    print(len(seen), 'cells,', sum(seen.values()), 'plays;', len(best), 'punished:', dict(collections.Counter(b[2] for b in best.values())))


if __name__ == '__main__':
    main()
