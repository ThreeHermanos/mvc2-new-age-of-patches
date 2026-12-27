"""Magneto's own setups (web/src/design/ownsets.ts: flight, the ↓+LK out of a jump, the EM Disruptor,
the instant overhead and the jump-in) against every defender, played and traced as test_pair_trace.py
does the shared ones: the same knockdown, placing, defences and checks, Magneto's inputs from
pair_own_setups.json (made by pair_own_setups.ts, from the scenes the explorer draws). Traces in
build/sim/pairs/magneto_<defender>/trace_<setup>_<defence>[_tr].json.

  python tools/autotest/run.py --file pair_own --jobs 3
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dsl  # noqa: E402

_n = len(dsl.REGISTRY)
import test_wakeup_all as WA  # noqa: E402
import test_pair_trace as PT  # noqa: E402
del dsl.REGISTRY[_n:]

SETUPS = HERE / 'pair_own_setups.json'
ROLLS = HERE / 'pair_rolls.json'                 # his slam's roll cells of the shared columns
OWN = ('flyhi', 'air0', 'proj', 'ioh2', 'ji')
_events = WA.attacker_events


def events(a, c, pair):
    """test_wakeup_all.py attacker_events, with Magneto's own setups (frames as the matrix counts them)."""
    o = (pair.get('own') or {}).get(a)
    if not o:
        return _events(a, c, pair)
    p, up = o['press'], o['up']
    seq = lambda f, *steps: (f, 2, 'seq', list(steps) + [(5, [], 1)])
    if o['kind'] == 'flyhi':
        # ↓↙← + 2K, the take-off cut by a button on its 9th frame, the j.HK three frames later
        ev = [seq(p - 15, (2, [], 2), (1, [], 2), (4, ['LK', 'HK'], 2)), seq(p - 3, (5, ['HK'], 1)), seq(p, (5, ['HK'], 2))]
    elif o['kind'] == 'proj':
        ev = [seq(p - 8, (4, [], 2), (1, [], 2), (2, [], 2), (3, [], 2), (6, ['LP'], 2))]
    else:
        btn = (5, ['HK'], 2) if o['kind'] == 'ji' else (2, ['LK'], 2)
        ev = [seq(up, (8 if o['kind'] == 'ioh2' else 9, [], 2)), seq(p, btn)]
    return o['gap'], ev


WA.attacker_events = events
# in the air by frame 0: only the side he is on is checked; the EM Disruptor's place is
WA.SPACE_RULE.update({'flyhi': ('front', 0), 'air0': ('front', 0), 'ioh2': ('gap', 8), 'ji': ('front', 0), 'proj': ('gap', 8)})

if SETUPS.exists():
    _all, _mag = json.loads(SETUPS.read_text(encoding='utf-8')), None
    _m = len(dsl.REGISTRY)
    for slug, own in _all.items():
        f = WA.WAKE / f'{slug}.json'
        if not f.exists():
            continue
        doc = json.loads(f.read_text(encoding='utf-8'))
        _mag = _mag or json.loads((WA.WAKE / 'magneto.json').read_text(encoding='utf-8'))['character']
        half = dict(doc['asDefender'], cells=[c for o in own for c in o['cells']],
                    pair=dict(doc['asDefender']['pair'], own={o['id']: o for o in own}))
        half['tables'] = {'M': doc['punish']['magOnDef'], 'R': doc['punish']['defOnMag']}
        WA.register('def', slug, half, _mag, doc['character'], WA.team(slug), WA.team('magneto', 'psylocke', 'storm'))
        rolls = json.loads(ROLLS.read_text(encoding='utf-8')).get(slug, [])
        WA.register('def', slug, dict(half, cells=rolls), _mag, doc['character'], WA.team(slug), WA.team('magneto', 'psylocke', 'storm'))
    _mine = [t for t in dsl.REGISTRY[_m:] if t.feature == 'wakeup_all']
    del dsl.REGISTRY[_m:]
    PT.trace_tests(_mine, 'pair_own', 'own')
