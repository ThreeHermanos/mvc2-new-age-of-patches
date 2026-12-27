"""Holds test_pair_call.py's results against the same cells without the call (call_cells.json, the explorer's):
what lands before the assist does (frame 23) should be what lands without him.

  python tests/autotest/call_check.py [attacker_defender ...]

Lists each cell whose first exchange differs, and each cell not played. A difference isn't an error by itself: the
push block's LP+HP from frame 1 does something else with the call, a cell without the call may be theory (Sentinel's),
and a reversal may start a frame later. Each needs a look at its trace."""
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import call_measured as CM  # noqa: E402

CELLS = json.loads((HERE / 'call_cells.json').read_text(encoding='utf-8'))
KIND = {'hitR': 'def hit', 'thrR': 'def thrown', 'hitM': 'att hit', 'thrM': 'att thrown', 'blk': 'def guard', 'tech': 'tech', 'trade': 'trade', 'hitPsy': 'psy hit', 'arm': 'def armour'}


def first(cs):
    pre = [c for c in cs if c[1] != 'c' and c[2] != 'c' and c[0] < CM.LAND]
    if not pre:
        return None, None
    f = pre[0][0]
    now = {(c[2], c[3]) for c in pre if c[0] == f}
    if {w for w, k in now if k != 'guard'} >= {'r', 'm'}:
        return 'trade', f
    w, k = pre[0][2], pre[0][3]
    return ('tech' if k == 'tech' else f"{ {'r': 'def', 'm': 'att', 'p': 'psy'}[w]} { {'throw': 'thrown'}.get(k, k)}"), f


def main(only):
    n, diff, gone = collections.Counter(), collections.defaultdict(list), []
    for key, doc in CELLS.items():
        name = key.replace('|', '_')
        if only and name not in only or not (CM.SIM / name).exists():
            continue
        for c in doc['cells']:
            p = CM.SIM / name / f"trace_{c['a']}_{c['d']}{'_tr' if c['tr'] else ''}.json"
            if not p.exists():
                gone.append(f"{name} {c['a']}|{c['d']}|{int(c['tr'])}")
                continue
            t, ev = json.loads(p.read_text(encoding='utf-8')), c['ev']
            got, at = first(CM.read(t)[0])
            want, f = ('att guard', ev['blocked']) if ev.get('blocked') else (KIND.get(ev['k']), ev.get('at'))
            if ev['k'] == 'punish' and not ev.get('blocked') or f is not None and f >= CM.LAND:
                want, f = None, None
            if got == want and (at == f or want is None):
                n['same'] += 1
            elif got == want:
                n['another frame'] += 1
                diff[f"{c['basis']:8} {c['a']:8} {c['d'] if not c['d'].startswith('up_') else 'up_'}{' TR' if c['tr'] else ''}: {want} on another frame"].append(f'{name}/{c["d"]} {f}->{at}')
            else:
                n['different'] += 1
                diff[f"{c['basis']:8} {c['a']:8} {c['d'] if not c['d'].startswith('up_') else 'up_'}{' TR' if c['tr'] else ''}: {want} -> {got}"].append(f'{name}/{c["d"]} {f}->{at}')
    print(dict(n), len(gone), 'not played')
    for k, l in sorted(diff.items(), key=lambda q: -len(q[1])):
        print(f'{len(l):4} {k}   {"; ".join(l[:4])}')
    for g in gone[:30]:
        print('  not played:', g)


if __name__ == '__main__':
    main(sys.argv[1:])
