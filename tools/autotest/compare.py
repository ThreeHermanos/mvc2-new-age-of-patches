"""Compare two autotest reports: are the runs deterministic?

    python tools/autotest/compare.py A/report.json B/report.json

Every test in both reports must have the same result and the same detail (the
measured values the checks print). Prints each difference and exits 1 if there
is any. run.py --suite regression --repeat 2 does a second run and this
comparison itself.
"""
import json
import sys
from pathlib import Path


def load(p):
    return {e['id']: (e['result'], e['detail']) for e in json.loads(Path(p).read_text(encoding='utf-8'))}


def diff(a, b):
    """[(test id, what differs)] between two {id: (result, detail)}."""
    out = []
    for k in sorted(set(a) | set(b)):
        if k not in a or k not in b:
            out.append((k, 'only in ' + ('the first' if k in a else 'the second')))
        elif a[k] != b[k]:
            (ra, da), (rb, db) = a[k], b[k]
            out.append((k, f'{ra} vs {rb}' if ra != rb else f'detail: {da[:200]} | vs | {db[:200]}'))
    return out


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    d = diff(load(sys.argv[1]), load(sys.argv[2]))
    for k, w in d:
        print(f'DIFF {k}\n     {w}')
    print(f'{len(d)} difference(s)')
    sys.exit(1 if d else 0)


if __name__ == '__main__':
    main()
