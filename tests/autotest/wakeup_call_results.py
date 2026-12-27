"""Collects the 'call:' cells of test_wakeup_assist.py (Ryu calls Captain Commando on waking up,
with every defence) into web/src/design/wakeup_call.json, which the explorer's call switch reads
(engine.ts judgeCall). A later report wins for a cell it repeats.

  python tools/autotest/run.py --file wakeup_assist -k "call:"
  python tests/autotest/wakeup_call_results.py build/autotest/report.json [more reports]

Each cell: what Captain Commando did (fate), from the events:
  leave  the Corridor never started: Ryu was hit or thrown when Captain landed (frame 23)
  hit    the Corridor hit Magneto on frame 37
  block  Magneto blocked it on frame 37
  whiff  it started but neither hit nor was blocked: Magneto was down, thrown or out of reach
and the frames of any hit on Ryu between Captain's landing and the Corridor (ryu_hit), and of a
hit on Magneto after it (mag_hit_after).
"""
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / 'web/src/design/wakeup_call.json'


def cells(report):
    for t in json.loads(Path(report).read_text(encoding='utf-8')):
        name = t['test']
        if not name.startswith('call: '):
            continue
        d = t['detail']
        i = d.find('RESULT ')
        if i < 0:
            continue
        j = json.JSONDecoder().raw_decode(d[i + 7:])[0]
        tr = '(True Reversals)' in name
        ev = [(f, k) for f, k in j['events']]
        at37 = {k for f, k in ev if f == 37}
        # the Corridor's own contact (cor_at) where the run logged it: it also sees a hit inside a
        # combo, which Magneto's events don't
        if j.get('cor_at') is not None:
            at37 |= {'mag_block' if j['cor_guard'] else 'mag_hit'}
        fate = ('leave' if j['corridor'] is None else 'hit' if 'mag_hit' in at37
                else 'block' if 'mag_block' in at37 else 'whiff')
        c = {'fate': fate, 'pass': t['result'] == 'PASS', 'damage': j.get('damage'),
             'events': [[f, k] for f, k in ev if f <= 80]}
        rh = next((f for f, k in ev if 23 < f < 37 and k == 'ryu_hit'), None)
        if rh is not None:
            c['ryu_hit'] = rh
        mh = next((f for f, k in ev if f > 37 and k == 'mag_hit'), None)
        if mh is not None:
            c['mag_hit_after'] = mh
        yield f"{j['a']}.{j['d']}{'.tr' if tr else ''}", c


def main(paths):
    out = {}
    for p in paths:
        out.update(dict(cells(p)))
    # only the explorer's attacks and defences (wakeup_matrix.json): a report's cells of a column
    # since replaced are left out
    M = json.loads((Path(__file__).resolve().parent / 'wakeup_matrix.json').read_text(encoding='utf-8'))
    A, D = {a['id'] for a in M['attacks']}, {d['id'] for d in M['defences']}
    out = {k: c for k, c in out.items() if k.split('.')[0] in A and k.split('.')[1] in D}
    doc = {'note': 'Made by tests/autotest/wakeup_call_results.py from test_wakeup_assist.py\'s "call:" cells. Do not edit by hand.',
           'cells': dict(sorted(out.items()))}
    OUT.write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8')
    bad = [k for k, c in out.items() if not c['pass']]
    print(f'{len(out)} cells -> {OUT.name}' + (f'; did not count: {bad}' if bad else ''))


if __name__ == '__main__':
    main(sys.argv[1:] or ['build/autotest/report.json'])
