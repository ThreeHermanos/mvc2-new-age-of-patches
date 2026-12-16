"""Write tests/autotest/sentinel_approach.json from a run of test_sentinel.py's approach probes:
for each side and way of closing in (walk, dash, flight, jump and air dash), the distance covered
n vblanks after its first input is sent (index n), as test_sentinel.py's approach follow-ups use it.

  python tests/autotest/sentinel_approach.py build/autotest_sentinel/report.json
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEC = json.JSONDecoder()


def main(path):
    report = json.loads(Path(path).read_text(encoding='utf-8'))
    out, notes = {}, {}
    for r in report:
        detail = r.get('detail') or ''
        i = detail.find('APPROACH ')
        if i < 0:
            continue
        a, _ = DEC.raw_decode(detail[i + len('APPROACH '):])
        rows = {n: (dx, y, act) for n, dx, y, act in a['rows']}
        last, D, peak = (0.0, 0.0, None), [], 0.0
        for n in range(0, max(rows, default=0) + 1):
            last = rows.get(n, last)
            # (the most it has covered so far: a dash's stop or a fall never takes distance back)
            peak = max(peak, last[0])
            D.append(round(peak, 1))
        out.setdefault(a['who'], {})[a['kind']] = D
        moved = next((n for n, d in enumerate(D) if d > 0.5), None)
        notes.setdefault(a['who'], {})[a['kind']] = {'first_move': moved, 'at_10': D[min(10, len(D) - 1)],
                                                    'at_20': D[min(20, len(D) - 1)], 'at_30': D[min(30, len(D) - 1)]}
    if not out:
        sys.exit('no APPROACH lines in ' + str(path))
    f = HERE / 'sentinel_approach.json'
    f.write_text(json.dumps({'note': 'Measured by test_sentinel.py\'s approach probes; written by sentinel_approach.py. '
                                     'Distance (units) covered n vblanks after the first input is sent.',
                             **out}, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(notes, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
