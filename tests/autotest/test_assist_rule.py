"""When an assist called on wake-up attacks, and when it leaves without attacking (probes).

The rule (pl_main.c act_change_assist_move): the partner flies in (act_change_assist, act 0x1C)
and checks its point once, on the frame it lands: if the point's routine_1 (+0x005) is PL_CAUGHT
(2, being thrown or held) or PL_DAMAGE (3, hit: hit stun, a launch, a knockdown) it stands
(N_STAND) and leaves; otherwise it starts its assist move (pl_tbl[TBL_SP_ASSIST]). Nothing checks
the point again: once started, the move plays out whatever happens to the point. Guarding is
routine_1 0, so a point that blocks gets the attack.

Each probe has Ryu call Captain Commando (beta, the Captain Corridor) on frames -12 and -11
(test_wakeup.CALL: he flies in on frame 1 and lands on 23) and logs, frame by frame, Ryu's
routine_1 and act and Captain's act, and reports: the landing frame, Ryu's routine_1 there, and
whether the Corridor started or Captain left.

  python tools/autotest/run.py --file assist_rule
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
import test_wakeup_assist as A  # noqa: E402
del dsl.REGISTRY[_n:]

CAP = A.CAP
ACT_ASSIST_IN = 0x1C          # act_change: the partner flying in (and leaving)


def btn(f, b, d=5, n=2):
    return A.btn(f, b, d, n)


def walk_hit(f, t, b, d=5):
    """Magneto walks in from f and presses b (d: 2 crouching) on t"""
    return [(f, 2, 'hold', 6), (t - 1, 2, 'seq', [(d, [], 1), (d, [b], 2), (d, [], 1)]), (t + 3, 2, 'release')]


# name: (Magneto's setup, Ryu's defence, extra events, features)
PROBES = {
    # Ryu hit or thrown before Captain Commando lands (23)
    'light hit on 1, free by the landing': ('meaty', 'roll', [], []),
    'light hit on 1, True Reversals': ('meaty', 'roll', [], ['true_reversal']),
    'hit on 1, chained: still in hit stun': ('meaty', 'roll', btn(6, 'LK', 2) + btn(8, 'LK', 2), []),
    'hit on 1, swept: knocked down': ('meaty', 'roll', btn(6, 'HK', 2) + btn(8, 'HK', 2), []),
    'launched on 1': ('crhp', 'roll', [], []),
    'thrown on 4': ('thr4', 'roll', [], []),
    # Ryu blocks
    'blocks the meaty': ('meaty', 'cg', [], []),
    # after the landing: Ryu hit (Magneto walks in, s.HP), or Captain hit (cr.LK)
    'Ryu hit after the landing': ('meaty', 'cg', [(18, 1, 'release')] + walk_hit(24, 27, 'HP'), []),
    'Captain hit before the Corridor is active': ('meaty', 'cg', [(18, 1, 'release')] + walk_hit(24, 29, 'LK', 2), []),
    'Captain hit a frame before the Corridor reaches Magneto': ('meaty', 'cg', [(30, 1, 'release')] + btn(35, 'LK', 2), []),
}


def check(title):
    def chk(r):
        o = W.observe(r)
        if not o or o.get('f1') is None:
            return r.true(False, 'frame 1', 'seen', None)
        f1 = o['f1']
        rows = [(v - f1 + 1, x) for v, _, x in r.watches.get('k', [])]
        first = lambda pred, after=-99: next((f for f, x in rows if f >= after and pred(x)), None)
        cap_in = first(lambda x: x['c_be'] == 1)
        land = first(lambda x: x['c_act'] != ACT_ASSIST_IN, (cap_in or 0) + 1)
        at = dict(rows).get(land) if land is not None else None
        prev = dict(rows).get(land - 1) if land is not None else None
        corridor = first(lambda x: x['c_act'] == W.ACT_SPECIAL)
        leaves = first(lambda x: x['c_act'] == ACT_ASSIST_IN, (land or 0) + 1)
        hit = first(lambda x: x['r_r1'] in (W.PL_CAUGHT, W.PL_DAMAGE), -5)
        rec = {'t': title, 'cap_in': cap_in, 'land': land,
               'ryu_r1_at_land': prev and prev['r_r1'], 'ryu_act_at_land': prev and prev['r_act'],
               'ryu_r1_after': at and at['r_r1'], 'corridor': corridor, 'leaves': leaves, 'ryu_first_hurt': hit,
               'ryu_r1_frames': [[f, x['r_r1'], x['r_act']] for f, x in rows if -2 <= f <= 45],
               'cap_hit': first(lambda x: x['c_r1'] == W.PL_DAMAGE), 'events': o['events']}
        r.say('RESULT ' + json.dumps(rec))
        return r.true(land is not None, 'Captain landed', 'yes', land)
    return chk


for name, (a, d, ev, feats) in PROBES.items():
    title = f'assist rule: {name}'

    def body(s, a=a, d=d, ev=ev, title=title):
        A.watch_kill(s)
        W.setup(s, a, d, follow=W.CALL + ev, cell_id=W.slug(title))
        s.check('measured', check(title))

    test('assist_rule', title, features=feats, p1=A.TEAM, p2=W.P2, timeout=2400)(body)
