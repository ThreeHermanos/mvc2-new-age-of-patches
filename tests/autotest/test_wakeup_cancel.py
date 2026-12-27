"""The second step after a punished heavy: Magneto vs Ryu, Ryu calling Captain Commando.

Where Ryu blocks Magneto's heavy (the meaty cr.HP; the s.HP that the throw becomes when it finds
nothing, test_wakeup.py's thr1 and thr4) and the Corridor then hits Magneto in its recovery, the
main cell is Ryu's: Magneto is punished unless he cancels the heavy. This step is that choice,
taken at the contact (the cancel is read in the hit stop and starts as it ends):

  - em: the EM Disruptor, a special (←↙↓↘→ + P);
  - shock: the Magnetic Shockwave, the ground hyper (↓↘→ + LP+HP, one bar);
  - flight: Flight, a special (↓↙← + LK+HK), then up;
  - none: no cancel; he guards once he can.

Magneto's frames never set the no-cancel flag (0x20, CG_ATCK_NG), and the special and hyper checks
(sp_ok_ck, sp_ok_hyper_ck) don't read hit_flag: each cancels his heavy on any frame, blocked or
not. A Variable Counter (←↙↓ + assist) needs him in guard stun, which his own recovery is not
(vcounter_ck reads act_st == N_GUARD and guard_timer): it has no runs here, and the explorer shows
it as unavailable. Code: the shared notes' magneto-cancel-rules.md, from the decomp.

Ryu's answers are test_wakeup_hit's (hryu): the guards, the mash, the throw, the Shoryuken.

  python tools/autotest/run.py --file wakeup_cancel -k "cancel probe"   the cancel's frame
  python tools/autotest/run.py --file wakeup_cancel -k "cancel2:"       the second step
  (HIT_SIM=1: each pair also writes build/sim/trace_hit2_<state>_<m>_<r>.json, test_wakeup_hit's
  frame-by-frame trace with the hyper stop)
  python tests/autotest/wakeup_hit_results.py --cancel REPORT ...       -> wakeup2.json
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dsl  # noqa: E402
from dsl import test  # noqa: E402

_n = len(dsl.REGISTRY)
import test_wakeup as W  # noqa: E402
import test_wakeup2 as T2  # noqa: E402
import test_wakeup_hit as H  # noqa: E402
del dsl.REGISTRY[_n:]

# id: (attack, Ryu's first-step defence played, the contact (Ryu blocks), the explorer cells it
# stands for). All with the call: the Corridor is the punish
CANCEL = {
    'crhp_sblk': ('crhp', 'sg', 1, ['sg', 'ub']),
    'crhp_cblk': ('crhp', 'cg', 1, ['cg']),
    'thr1_sblk': ('thr1', 'sg', 6, ['sg', 'ub']),
    'thr1_cblk': ('thr1', 'cg', 6, ['cg']),
    'thr1_jblk': ('thr1', 'cnj', 6, ['cnj', 'cfj']),
    'thr4_sblk': ('thr4', 'ub', 12, ['ub']),
    'thr4_jblk': ('thr4', 'cnj', 12, ['cnj', 'cfj']),
}
CMAG = {
    'em': 'cancel into the EM Disruptor',
    'shock': 'cancel into the Magnetic Shockwave',
    'flight': 'cancel into Flight',
    'none': 'no cancel',
}
# the Magnetic Shockwave cancel is measured but kept out of the explorer's cancel step (its rows,
# its sub-game and the cells' colours) while CANCEL_SHOCK is false: the user judged it unreliable.
# The hit follow-ups' Shockwave (test_wakeup_hit.py) is unaffected
CANCEL_SHOCK = False
# the EM Disruptor cancel is left out of the explorer for now too (still measured)
SHOWN = [m for m in CMAG if (CANCEL_SHOCK or m != 'shock') and m != 'em']
# the explorer's row with no runs: why it can't be done here
UNAVAILABLE = {'counter': ('Variable Counter', 'needs Magneto in guard stun (vcounter_ck: act_st N_GUARD, guard_timer); '
                                               'his own heavy\'s recovery is not, and he can\'t guard in it')}
CRYU = ['cg', 'sg', 'ub', 'mash', 'thr', 'fb']
FREE_FILE = HERE / 'wakeup_cancel_free.json'
FREE = json.loads(FREE_FILE.read_text(encoding='utf-8')) if FREE_FILE.exists() else {}
# the cancel's button: frames after the contact (the probes' earliest that comes out)
AT_FILE = HERE / 'wakeup_cancel_at.json'
CANCEL_AT = json.loads(AT_FILE.read_text(encoding='utf-8')) if AT_FILE.exists() else {}
PROBE_AT = (1, 5)

STATES = {}
for k, (a, d, c, _cov) in CANCEL.items():
    f = FREE.get(k + '+call', {'ryu': c + 18, 'magneto': c + 40})
    # (attack, defence, contact, Ryu free, Magneto free, on hit: no); the first step cut at the contact
    STATES[k + '+call'] = (a, d, c, f['ryu'], f['magneto'], False)
T2.STATES.update(STATES)
T2.CUT.update(STATES)

EM = [(4, [], 1), (1, [], 1), (2, [], 1), (3, [], 1), (6, ['LP'], 2), (5, [], 1)]
SHOCK = [(2, [], 1), (3, [], 1), (6, ['LP', 'HP'], 2), (5, [], 1)]
FLY = [(2, [], 1), (1, [], 1), (4, ['LK', 'HK'], 2), (5, [], 1)]


def cmag(opt, st, dk=None):
    """Magneto's inputs: the motion, its button dk frames after the contact (the motion's frames
    before it: they fall in his heavy, which reads them)"""
    a, _, c, rf, mf, *_ = T2.STATES[st]
    b = c + (CANCEL_AT.get(f'{st} {opt}', PROBE_AT[0]) if dk is None else dk)
    if opt == 'none':
        return [(c + 1, 2, 'thold', 1)]
    mo = {'em': EM, 'shock': SHOCK, 'flight': FLY}[opt]
    t = b - (len(mo) - 2)            # the button is the motion's last step but one
    ev = [(t, 2, 'seq', mo)]
    if opt == 'flight':
        # up, away from the Corridor's line
        ev += [(b + 3, 2, 'hold', 8), (b + 40, 2, 'release')]
    else:
        ev += [(b + 40, 2, 'thold', 1)]
    return ev


def players():
    return dict(p1=W.P1_ASSIST, p2=W.P2)


for st in STATES:
    for m in CMAG:
        for r in CRYU:
            title = f'cancel2: {st} {m} vs {r}'

            def body(s, st=st, m=m, r=r, title=title):
                H.watch_who(s)
                if H.SIM:
                    s.watch('sim', **H.ST.fields(s))
                T2.play(s, st, cmag(m, st), H.hryu(r, st), W.slug(title), after_cp=H.bar1)
                if H.SIM:
                    s.unwatch('sim')
                s.check('the second step, measured', T2.judge(st, m, r))
                s.check('trace', H.trace(st))
                if H.SIM:
                    s.check('sim trace', H.sim_trace(st, m, r, title))

            test('wakeup_cancel', title, features=[], timeout=2400, **players())(body)

# the cancel's frame: each cancel with its button on PROBE_AT frames after the contact, and the
# free frames with no cancel, against Ryu's stand guard
for st in STATES:
    for m in CMAG:
        for dk in (PROBE_AT if m != 'none' else (0,)):
            title = f'cancel probe: {st} {m} +{dk} vs sg'

            def pbody(s, st=st, m=m, dk=dk, title=title):
                H.watch_who(s)
                T2.play(s, st, cmag(m, st, dk), H.hryu('sg', st), W.slug(title), after_cp=H.bar1)
                s.check('measured', T2.judge(st, m, 'sg'))
                s.check('trace', H.trace(st))

            test('wakeup_cancel', title, features=[], timeout=2400, **players())(pbody)
