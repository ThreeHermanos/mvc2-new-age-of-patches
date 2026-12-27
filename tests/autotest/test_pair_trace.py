"""Traces of the any-character wake-up cells, Magneto setting up against every defender, for the
media simulation (tools/simulate.py pair scenes, web/src/design/pairscene.ts).

Each test plays one cell of wakeup/<defender>.json's asDefender half exactly as test_wakeup_all.py
does (the knockdown, the placing, both sides' options, the follow-up) and logs every frame, from
the anchor (the get-up's first frame) on, what each side shows and where: test_sim_trace.py's
fields, for the defender (r), Magneto (m) and Psylocke (p). The checks are test_wakeup_all.py's
(the spacing, the attacker free, the verdict and its frame), so a trace says whether its cell was
set up right and whether the matrix's verdict held. Written to
build/sim/pairs/<attacker>_<defender>/trace_<attack>_<defence>[_tr].json.

  python tools/autotest/run.py --file pair_trace --jobs 3            every defender (about 5,000 cells)
  python tools/autotest/run.py --file pair_trace -k "pair zangief:"  one defender
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dsl  # noqa: E402
from dsl import test  # noqa: E402

# importing these registers their own tests: taken back out
_n = len(dsl.REGISTRY)
import test_wakeup_all as WA  # noqa: E402
import test_sim_trace as ST  # noqa: E402
_mine = [t for t in dsl.REGISTRY[_n:] if getattr(t, 'feature', None) == 'wakeup_all' and (str(getattr(t, 'title', '')).startswith('def ') or ': up_' in str(getattr(t, 'title', '')))]
del dsl.REGISTRY[_n:]

OUT = Path(os.environ.get('PAIR_OUT') or HERE.parents[1] / 'build' / 'sim' / 'pairs')      # (PAIR_OUT: a try's traces elsewhere)
SIDES = {'r': WA.DEF, 'm': WA.ATT, 'p': WA.PSY}


def fields(s):
    was, ST.SIDES = ST.SIDES, SIDES
    try:
        return ST.fields(s)
    finally:
        ST.SIDES = was


class _Traced:
    """The script object test_wakeup_all.py's cells are written on, with the per-frame log started
    on the anchor."""

    def __init__(self, s):
        object.__setattr__(self, '_s', s)

    def __getattr__(self, k):
        return getattr(self._s, k)

    def __setattr__(self, k, v):
        setattr(self._s, k, v)

    def mark(self, name, *a, **kw):
        out = self._s.mark(name, *a, **kw)
        if name == 'anchor':
            self._s.watch('sim', **fields(self._s))
        return out


def trace_tests(tests, feature, tag):
    """test_wakeup_all.py's tests, each played with the per-frame log on and its trace written."""
    for t in tests:
        _trace(t, feature, tag)


def _trace(t, feature, tag):
    # ("att <character>": his setups against Ryu's "up, then a move" rows, in <character>_ryu)
    away, (slug, rest) = t.title.startswith('att '), t.title[4:].split(': ', 1)
    if away:
        tag += ' att'
    who, whom = (slug, 'ryu') if away else ('magneto', slug)
    tr = rest.endswith(' (True Reversals)')
    d, a = rest.replace(' (True Reversals)', '').split(' vs ')
    title = f'{tag} {slug}: {d} vs {a}' + (' (True Reversals)' if tr else '')
    if t.manual or not t.fn:
        dsl.manual(feature, title, t.manual or 'not playable', features=t.features)
        return

    def body(s, fn=t.fn, slug=slug, a=a, d=d, tr=tr, title=title):
        fn(_Traced(s))
        s.unwatch('sim')

        def save(r):
            o = WA.observe(r)
            rows = [[v, g, dd] for v, g, dd in r.watches.get('sim', [])]
            f1 = o and o.get('f1')
            p = OUT / f'{who}_{whom}' / (f'trace_{a}_{d}' + ('_tr' if tr else '') + '.json')
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({
                'cell': {'att': who, 'def': whom, 'a': a, 'd': d, 'tr': tr}, 'title': title,
                'anchor': r.marks.get('anchor', (None,))[0], 'f1': f1,
                # the frame the gainer's follow-up presses from (test_wakeup_all.py act_out), if one is played
                'follow': (r.marks['follow'][0] - f1 + 1) if f1 is not None and r.marks.get('follow') else None,
                'events': [[f, k] for f, k in (o or {}).get('events', [])], 'rows': rows},
                separators=(',', ':')), encoding='utf-8')
            return r.true(bool(rows) and f1 is not None, 'the trace', 'a log with frame 1', f'{len(rows)} rows')
        s.check('trace written', save)

    test(feature, title, features=t.features, p1=t.p1, p2=t.p2, timeout=t.timeout)(body)


trace_tests(_mine, 'pair_trace', 'pair')
