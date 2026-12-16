"""The cells where one side is free first and nothing acted it out: the next run tries the punish.

A cell whose verdict is even, or whose gainer ends behind, but where one side is free first after the
last contact, has to show that the lead can't be used (Magneto vs Ryu's standard: the consequence is
acted out, not inferred). This reads a run's report(s) and writes wakeup_ahead.json, one entry per such
cell; test_wakeup_all.py then gives that side a follow-up (act_out, s.punish over its normals) from its
free frame, due before the other side is free. The record says what landed, or what was tried and why
it didn't (out of reach or too slow, blocked, missed).

    python tests/autotest/wakeup_ahead.py build/autotest_allchars/reports/chunk*.json

With --prune it drops stored records whose cell the matrix no longer has. With --measured it writes wakeup_measured.json instead, from the stored results (wakeup_results/): each
cell whose record changed the verdict (the punish landed) or carries a measured why, for the explorer
(allchars.ts withMeasured; wakeup_all.ts bundles it into profiles.json).
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / 'wakeup_ahead.json'
DEC = json.JSONDecoder()


def main(paths):
    old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    cells = dict(old.get('cells', {}))
    added = 0
    for p in paths:
        for e in json.loads(Path(p).read_text(encoding='utf-8')):
            m = re.search(r'RESULT ', e.get('detail', ''))
            if not m:
                continue
            r, _ = DEC.raw_decode(e['detail'][m.end():])
            if r.get('consequence') or not r.get('adv'):
                continue
            side, adv, fr = r['explorer']['side'], r['adv'], r.get('free') or {}
            if side != 'N' and (side == 'M') == (adv > 0):
                continue                          # the gainer is ahead: his gain is the verdict's
            g = 'M' if adv > 0 else 'R'
            mine, other = (fr.get('attacker'), fr.get('defender')) if g == 'M' else (fr.get('defender'), fr.get('attacker'))
            if mine is None or other is None:
                continue
            cells[e['test']] = {'gainer': g, 'start': mine, 'by': other, 'adv': adv}
            added += 1
    OUT.write_text(json.dumps({'note': 'Made by tests/autotest/wakeup_ahead.py: cells where a side is free first and '
                                       'nothing acted it out (test name -> the side ahead, its free frame, the '
                                       'other side\'s free frame). test_wakeup_all.py tries the punish.',
                               'cells': dict(sorted(cells.items()))}, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{added} cells from {len(paths)} report(s); {len(cells)} in {OUT.name}')


def measured():
    out = {}
    for f in sorted((HERE / 'wakeup_results').glob('*.json')):
        if f.name == 'magneto_ryu.json':
            continue                     # test_wakeup.py's, keyed by its own matrix (the _allpairs copy is read)
        for c in json.loads(f.read_text(encoding='utf-8')).get('cells', []):
            x = c.get('explorer') or {}
            why = (x.get('ev') or {}).get('why') or ''
            if not c.get('pass') or not ('matrix' in c or why.startswith('measured')):
                continue
            out.setdefault(f"{c['attacker']}|{c['defender']}", {})[f"{c['a']}|{c['d']}|{1 if c['tr'] else 0}"] = {
                'side': x['side'], 'short': x['short'], 'ev': x['ev']}
    (HERE / 'wakeup_measured.json').write_text(json.dumps({
        'note': 'Made by tests/autotest/wakeup_ahead.py --measured from wakeup_results/: verdicts the all-pairs '
                'tests changed by acting out a lead, and measured whys. Read by allchars.ts withMeasured.',
        'cells': out}, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f"{sum(len(v) for v in out.values())} measured cells over {len(out)} pairs -> wakeup_measured.json")


def prune():
    """Drops stored all-pairs records whose cell the matrix no longer has (a setup now n/a after the
    knockdown, a defence or option dropped). magneto_ryu.json is test_wakeup.py's: left alone."""
    have = {}
    for f in sorted((HERE / 'wakeup').glob('*.json')):
        if f.name == 'index.json':
            continue
        doc = json.loads(f.read_text(encoding='utf-8'))
        for half in (doc['asAttacker'], doc['asDefender']):
            key = f"{half['attacker']}_{half['defender']}"
            have[key] = {(c['a'], c['d'], c['tr']) for c in half['cells']}
    gone = 0
    for f in sorted((HERE / 'wakeup_results').glob('*.json')):
        if f.name == 'magneto_ryu.json':
            continue
        key = f.stem.replace('_allpairs', '')
        if key not in have:
            continue
        d = json.loads(f.read_text(encoding='utf-8'))
        keep = [c for c in d['cells'] if (c['a'], c['d'], c['tr']) in have[key]]
        if len(keep) != len(d['cells']):
            gone += len(d['cells']) - len(keep)
            d['cells'] = keep
            f.write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{gone} records dropped: their cells are no longer in the matrix')


if __name__ == '__main__':
    a = sys.argv[1:]
    measured() if a == ['--measured'] else prune() if a == ['--prune'] else main(a)
