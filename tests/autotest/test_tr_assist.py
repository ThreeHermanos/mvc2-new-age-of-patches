"""True Reversals with an assist call on wake-up: Ryu buffers a Shoryuken in the get-up and
calls Captain Commando (β), against Magneto holding back (the explorer's bait setup).

  python tools/autotest/run.py --file tr_assist

An assist press starts a 16-frame count (pl_com.c partner_ck, assist_timer +0x24A) and the
call goes through on the first frame the point may act, frame 1: in the original game on the
get-up's second pass (pl_stand_ret's pl_act_set runs the frame again), with True Reversals in
the command check the wrapper runs as the get-up ends. Every character's command check tries
pl_assist_ck before its specials and returns when a call goes through, so after a call in that
check (delay_change_flag +0x29C set) the wrapper runs the check again to read the special.

Each case logs Ryu's act, assist count and buttons per frame and checks the frame the
Shoryuken starts on and the frame Captain Commando comes in on:
  - True Reversals: the Shoryuken on frame 1 whenever its press is buffered, and Captain on
    frame 1 when the count still runs then (pressed on -13 or later);
  - the original game (the explorer's frame-2 Shoryuken): Captain on frame 1 (pressed on -13
    or later; on -14 the count runs out on frame 1's second pass), the Shoryuken on frame 2.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dsl  # noqa: E402
from dsl import test  # noqa: E402

_n = len(dsl.REGISTRY)
import test_wakeup as W  # noqa: E402
del dsl.REGISTRY[_n:]


def a1(f):
    return [(f, 1, 'seq', [(5, ['A1'], 2)])]


def srk_a1():
    """the Shoryuken motion of test_wakeup.ryu('srk') with A1 pressed together with LP (-4, -3)"""
    return [(-8, 1, 'seq', [(6, [], 2), (2, [], 2), (3, ['LP', 'A1'], 2)]), (-2, 1, 'hold', 3),
            (W.WINDOW, 1, 'release')]


# (name, True Reversals, Ryu's option, the call's events, Shoryuken frame, Captain's frame)
CASES = [
    ('A1 on -12', True, 'srk', a1(-12), 1, 1),           # the explorer's call cells
    ('A1 on -13', True, 'srk', a1(-13), 1, 1),
    ('A1 on -14', True, 'srk', a1(-14), 1, None),        # the count runs out on frame 1
    ('A1 with LP', True, 'srk_a1', [], 1, 1),
    ('A1 on -13, original', False, 'srk_f2', a1(-13), 2, 1),
    ('A1 on -14, original', False, 'srk_f2', a1(-14), 2, None),
]


def judge(want_sp, want_cap):
    def chk(r):
        o = W.observe(r)
        f1 = o.get('f1') if o else None
        if f1 is None:
            return r.true(False, 'frame 1', 'seen', None)
        rows = r.watches.get('p', [])
        for v, _, d in rows:
            f = v - f1 + 1
            if -14 <= f <= 3:
                r.say(f"f{f}: act {d['act']} assist count {d['at0']} held {d['swn']:#06x} "
                      f"held before {d['swo']:#06x} Captain act {d['c_act']}")
        sp = next((v - f1 + 1 for v, _, d in rows if v >= f1 - 2 and d['act'] == W.ACT_SPECIAL), None)
        cap = next((v - f1 + 1 for v, _, d in rows if v >= f1 - 2 and d['c_be']), None)
        ok = r.true(sp == want_sp, 'the Shoryuken (act 21) on frame', want_sp, sp)
        return r.true(cap == want_cap, 'Captain Commando in on frame', want_cap, cap) and ok
    return chk


for name, tr, d, call, want_sp, want_cap in CASES:
    title = f'true reversal and assist call: {name}'

    def body(s, d=d, call=call, title=title, want_sp=want_sp, want_cap=want_cap):
        R = s.c[W.RYU]
        s.watch('p', act=R.act, at0=W.pt(s, W.RYU, 0x24A, 's8'), swn=W.pt(s, W.RYU, 0x34A, 'u16'),
                swo=W.pt(s, W.RYU, 0x34C, 'u16'), c_act=s.c[W.CAP].act, c_be=s.c[W.CAP].be)
        follow = [(max(20, max(e[0] for e in W.magneto('bait')[1]) + 2), 2, 'hold', 1)] + call
        ryu = W.ryu
        if d == 'srk_a1':
            W.ryu = lambda _d: srk_a1()
        try:
            W.setup(s, 'bait', d, follow=follow, cell_id=W.slug(title), cap=True)
        finally:
            W.ryu = ryu
        s.check('the Shoryuken and the call', judge(want_sp, want_cap))

    test('tr_assist', title, features=['true_reversal'] if tr else [], p1=W.P1_ASSIST, p2=W.P2,
         timeout=2400)(body)
