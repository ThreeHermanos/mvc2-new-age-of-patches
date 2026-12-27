"""Probe of the tracked guard (Pad.guard / hold(track=True)): a wake-up cell played
twice, once with the attacker's guards all plain holds (back as he faced when each
began) and once all tracked (back = away from the defender on every frame).
test_wakeup_all.py itself tracks only its 'guard' events (the losing side's guard).
No suite: run it with --file guard_track."""
import importlib.util
from pathlib import Path

from dsl import REGISTRY, test

_f = Path(__file__).with_name('test_wakeup_all.py')
_spec = importlib.util.spec_from_file_location('autotest_test_wakeup_all_for_guard', _f)
wa = importlib.util.module_from_spec(_spec)
_n = len(REGISTRY)
_spec.loader.exec_module(wa)
_cells = REGISTRY[_n:]
del REGISTRY[_n:]                 # its own cells are run from test_wakeup_all.py, not from here

CELLS = ['att akuma: fj vs thr1']
_emit = wa.emit


def _plain(s, events, cal, window=wa.WINDOW):
    """As emit, with the attacker's tracked guards ('guard') plain holds."""
    return _emit(s, [(f, port, 'hold' if op == 'guard' and port == 2 else op, *rest)
                     for f, port, op, *rest in events], cal, window)


def _tracked_emit(s, events, cal, window=wa.WINDOW):
    """As emit, with the attacker's held guards (↙ / ←) tracked."""
    ev = [e for e in events if not (e[2] == 'hold' and e[1] == 2 and e[3] in (1, 4))]
    guards = [e for e in events if e not in ev]
    if not guards:
        return _emit(s, events, cal, window)
    orig = type(s.p2).hold

    def hold(self, d=5, *b, track=False):
        return orig(self, d, *b, track=track or (self is s.p2 and d in (1, 4)))
    type(s.p2).hold = hold
    try:
        return _emit(s, events, cal, window)
    finally:
        type(s.p2).hold = orig


for _title in CELLS:
    _t = next(t for t in _cells if t.title == _title and t.feature == 'wakeup_all')
    for _mode in ('plain', 'tracked'):
        @test('guard_track', f'{_mode} guard: {_title}', features=_t.features, p1=_t.p1, p2=_t.p2, timeout=2600)
        def _(s, fn=_t.fn, mode=_mode):
            wa.emit = _tracked_emit if mode == 'tracked' else _plain
            try:
                fn(s)
            finally:
                wa.emit = _emit


# The cross-over itself: Akuma's thr1 (walk in for a throw) against Ryu's forward jump, with
# Ryu following up as on an escape cell (follow_up's 'R' plan: his best normal from frame 6)
# and Akuma guarding from there. Ryu lands behind Akuma, so a plain held ↙ (back as Akuma
# faced) is forward from where Ryu stands; a tracked one is away from Ryu.
import json as _json
_doc = _json.loads((wa.WAKE / 'akuma.json').read_text(encoding='utf-8'))
_ryu = _json.loads((wa.WAKE / 'ryu.json').read_text(encoding='utf-8'))['character']
_half = _doc['asAttacker']
_pair = dict(_half['pair'], de='ryu')
_follow = ('R', 6, {'port': 1, 'side': wa.DEF, 'other': wa.ATT, 'table': _doc['punish']['ryuOnAtt'],
                    'pose': None, 'by': wa.WINDOW})


def _crossed(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    if not rows:
        return r.true(False, 'the watch', 'rows', None)
    side0 = rows[0]['d_x'] < rows[0]['a_x']
    cross = next((i for i, d in enumerate(rows) if (d['d_x'] < d['a_x']) != side0), None)
    hp0 = rows[0]['a_hp']
    hit = next((i for i, d in enumerate(rows) if d['a_hp'] < hp0), None)
    guard = [i for i, d in enumerate(rows) if d['a_gt'] > 0]
    tr, last = [], None
    for i, d in enumerate(rows):
        k = (d['d_act'], d['a_act'], d['a_dir'], d['d_y'] > 0)
        if k != last:
            tr.append(f"{i}:R{d['d_act']}{'^' if d['d_y'] > 0 else ''} A{d['a_act']}/{d['a_dir']} dx{d['d_x'] - d['a_x']:.0f}")
            last = k
    r.say(' '.join(tr[:60]))
    r.say(f"Ryu crosses over Akuma at row {cross}; Akuma hit at row {hit} (health {hp0} -> "
          f"{rows[-1]['a_hp']}); Akuma guarding on {len(guard)} rows, first {guard[:1]}")
    return cross, hit, guard


for _mode in ('plain', 'tracked'):
    @test('guard_track', f'{_mode} guard: Akuma thr1 vs Ryu fj, Ryu follows up from behind',
          features=[], p1=wa.team('ryu', 'ken', 'akuma'), p2=wa.team('akuma', 'psylocke'), timeout=2600)
    def _(s, mode=_mode):
        wa.emit = _tracked_emit if mode == 'tracked' else _plain
        try:
            wa.setup(s, 'thr1', 'fj', _doc['character'], _ryu, _pair, False, _follow)
        finally:
            wa.emit = _emit

        def check(r):
            cross, hit, guard = _crossed(r)
            if mode == 'plain':
                return r.true(cross is not None and hit is not None, 'Akuma, holding down-back as he faced',
                              'Ryu crosses over and his follow-up hits', (cross, hit))
            return r.true(cross is not None and hit is None and bool(guard), 'Akuma, guard tracked',
                          'Ryu crosses over and Akuma blocks the follow-up', (cross, hit, len(guard)))
        s.check('cross-over', check)
