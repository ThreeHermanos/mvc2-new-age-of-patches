"""s.punish in a real cell: Magneto vs Ryu, Ryu techs (→+HP mashed) against Magneto's bait.

test_wakeup.py measured this cell: Magneto blocks Ryu's stepping punch (→+HP), is free on
frame 71 and Ryu on 77, and Magneto's s.LP (3 frames) hits Ryu's recovery on 74, from about
264 units; his s.HP (6 frames) would come out on 77, when Ryu is free, and his cr.LK is too
short. Its follow-up is written out by hand (s.LP mashed from 68). Here the same cell is played
with the follow-up chosen by the runner from Magneto's normals: it has to come to the s.LP on
74 by itself.

The candidates' reach is the data's (web/src/design/allchars.ts reachOf, from the disc data):
each move's hit boxes against Ryu's hurt boxes on the →+HP's last frames (31-50: the arm's box
reaches 97 dots in front of him), with the boxes' heights, in sprite dots × 5/3 for game units.
`left` is Ryu's free frame (77, measured) less this frame.
"""
import importlib.util
from pathlib import Path

import dsl
from dsl import test

# test_wakeup.py's set-up, without registering its tests a second time
_n = len(dsl.REGISTRY)
_spec = importlib.util.spec_from_file_location('autotest_punish_wakeup', Path(__file__).with_name('test_wakeup.py'))
tw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tw)
del dsl.REGISTRY[_n:]

U = tw.U
RYU_FREE = 77                  # Ryu's first free frame after the blocked →+HP (test_wakeup.py, measured)
MAG_FREE = 71                  # Magneto's: his guard timer reads 0, and he can guard
ATTACK = 72                    # the first frame a press starts a move: the guard action ends first
                               # (in test_wakeup.py's run his s.LP starts on 72 and hits on 74)
STOP = 68                      # test_wakeup.py's follow-up starts here: Magneto lets go of ←


def press(stick, btn):
    return [(stick, [btn], 2), (5, [], 1)]


# name, numpad, button, startup (frames), reach into Ryu's →+HP recovery (dots, reachOf)
CANDIDATES = [('cr.LK', 2, 'LK', 2, 131), ('s.LP', 5, 'LP', 3, 184), ('cr.LP', 2, 'LP', 4, 198),
              ('s.HP', 5, 'HP', 6, 222), ('s.HK', 5, 'HK', 7, 180)]


def cands():
    return [{'name': n, 'seq': press(st, b), 'startup': su, 'reach': round(r * U, 1)}
            for n, st, b, su, r in CANDIDATES]


def emit_choose(s, events, window=tw.WINDOW):
    """test_wakeup.emit up to frame STOP, then the runner's choice on the frame that sends a
    press for the first frame Magneto can attack on (ATTACK; `lag` tw.LAG before it)."""
    cur = 0
    for f, port, op, *rest in sorted(events, key=lambda e: e[0]):
        if f > STOP:
            continue
        t = max(0, tw.CAL + f - 1 - tw.LAG)
        if t > cur:
            s.wait(t - cur)
            cur = t
        pad = s.p1 if port == 1 else s.p2
        if op == 'seq':
            pad.seq(rest[0], wait=False)
        elif op == 'hold':
            pad.hold(rest[0])
        elif op == 'release':
            pad.release()
    m = s.c[tw.MAG]
    # LAG frames before he can attack: his guard stun's timer counts down one a frame (turbo
    # off), reads 0 on MAG_FREE, and a move can start the frame after
    s.until(f'{m.act}=={tw.ACT_GUARD} and {m.guard_timer}<={tw.LAG - (ATTACK - MAG_FREE)}', 60,
            'Magneto 2 frames before he can attack')
    s.mark('choose')
    s.watch('p', held=s.pt[1].held, act=m.act, gt=m.guard_timer, r1=s.c[tw.MAG].field(tw.R1))
    ryu_free_vbl = f'(MARKS.anchor + {tw.CAL} + {RYU_FREE - 1})'
    s.punish(s.p2, cands(), left=f'{ryu_free_vbl} - VBL()', lag=tw.LAG, wait=False,
             fallback=lambda s: s.p2.seq([(6, ['LP'], 1), (6, [], 1)] * 20, wait=False))
    s.wait(16)
    s.unwatch('p')
    s.wait(24)
    s.p1.release()
    s.p2.release()


@test('wakeup', 's.punish: Magneto picks his s.LP on 74 against Ryu\'s blocked stepping punch',
      features=[], p1=tw.P1, p2=tw.P2, timeout=2400)
def _(s):
    real = tw.emit
    tw.emit = emit_choose
    try:
        tw.setup(s, 'bait', 'tech', follow=[(STOP, 2, 'release')], cell_id='punish:tech-vs-bait')
    finally:
        tw.emit = real

    def verdict(r):
        o = tw.observe(r)
        if not o or o.get('f1') is None:
            return r.true(False, 'the cell', 'Ryu gets up and the log has frame 1', None)
        name = CANDIDATES[r['choice.index'] - 1][0] if r['choice.index'] else 'the fallback'
        choose = r.marks.get('choose', (None,))[0]
        at = choose - o['f1'] + 1 if choose is not None else None
        hit = tw.hit_after(o, 'r_', ATTACK)
        r.say(f"cal {o['cal']} (CAL {tw.CAL}); chose {name} on frame {at} at distance "
              f"{r['choice.dist']} with {r['choice.left']} frames left; Ryu hit on {hit}; "
              f"Magneto attacks on {next((f for f, k in o['events'] if k == 'mag_attacks' and f >= ATTACK - 2), None)}")
        return all([r.eq(o['cal'], tw.CAL, 'frame 1 after the slam (the left sum assumes it)'),
                    r.eq(at, ATTACK - tw.LAG, 'the frame the choice is made'),
                    r.eq(name, 's.LP', 'the move chosen'),
                    r.eq(hit, 74, "the frame Ryu's recovery is hit")])
    s.check('s.LP hits on 74', verdict)


@test('framework', 'calibration: which struct bytes tell a standing guard from a crouching one', features=[],
      timeout=900)
def _(s):
    offs = list(range(0x004, 0x008)) + list(range(0x1C0, 0x200))
    for d in (4, 1):
        s.neutral(60)
        s.close_in(90)
        s.p1.hold(d)
        s.wait(4)
        s.watch(f'g{d}', act=s.pt[0].act, **{f'o{o:03x}': s.pt[0].field(o) for o in offs})
        s.p2.seq([(5, ['LP'], 2), (5, [], 1)])
        s.wait(20)
        s.unwatch(f'g{d}')
        s.p1.release()

    def diff(r):
        def guard_rows(d):
            return [x for _, _, x in r.watches.get(f'g{d}', []) if x['act'] == 0x12]
        st, cr = guard_rows(4), guard_rows(1)
        if not st or not cr:
            return r.true(False, 'guard rows', 'both postures guarded', (len(st), len(cr)))
        keys = [k for k in st[0] if k != 'act']
        out = {k: (sorted({x[k] for x in st}), sorted({x[k] for x in cr})) for k in keys
               if not set(x[k] for x in st) & set(x[k] for x in cr)}
        return r.say(f'bytes that never agree, standing vs crouching guard: {out}')
    s.check('posture', diff)


@test('framework', "calibration: Magneto's walk speed (game units a frame, the turbo off)", features=[],
      p1=tw.P1, p2=tw.P2, timeout=900)
def _(s):
    s.pin(tw.SPEED_RATE, 8, 0)
    s.neutral(60)
    s.place(100.0, 400.0)
    s.wait(10)
    s.watch('walk', x=s.pt[1].x, act=s.pt[1].act)
    s.p2.hold(6)
    s.wait(40)
    s.p2.release()
    s.unwatch('walk')
    s.unpin(tw.SPEED_RATE)

    def speed(r):
        xs = [x['x'] for _, _, x in r.watches.get('walk', []) if x['act'] == 1]
        steps = [abs(b - a) for a, b in zip(xs, xs[1:]) if b != a]
        return r.say(f'walk steps: {sorted(set(round(v, 3) for v in steps))}; '
                     f'mean {sum(steps) / len(steps) if steps else None}')
    s.check('speed', speed)


# --- the guard-beating cells ---------------------------------------------------------
# Game Mechanics' hand-written follow-ups (test_wakeup.py CONSEQ), played again with the
# choice left to s.punish. Magneto's normals, from the disc data (allchars.ts reachOf against
# Ryu's standing and crouching hurt boxes, dots; guard: the move record's): a stance with no
# reach is one the move's boxes miss (the s.LP passes over a crouching Ryu).
MAG_NORMALS = [  # name, numpad, button, startup, {stance: reach in dots}, guard
    ('cr.LK', 2, 'LK', 2, {'stand': 92, 'crouch': 94}, 'low'),
    ('s.LP', 5, 'LP', 3, {'stand': 126}, 'mid'),
    ('cr.LP', 2, 'LP', 4, {'stand': 131, 'crouch': 133}, 'mid'),
    ('s.HK', 5, 'HK', 7, {'stand': 110, 'crouch': 115}, 'mid'),
    ('cr.HK', 2, 'HK', 7, {'stand': 108, 'crouch': 110}, 'low'),
]
BEATS = {'low': ['stand'], 'overhead': ['crouch'], 'mid': []}
# Magneto's dash (→ →), as the hand-written follow-ups use it: the move's first press 8 frames
# after the dash's first input, by when the dash and the mashed lows have carried him 147 units
# (sg vs psy: 267 to 120, measured); his walk: 5 units a frame (calibration test above)
DASH = {'kind': 'dash', 'seq': [(6, [], 1), (5, [], 1), (6, [], 3)], 'frames': 8, 'dist': 147}
WALK = {'kind': 'walk', 'speed': 5.0, 'timeout': 90}


def mag_candidates():
    out = []
    for name, st, b, su, reach, guard in MAG_NORMALS:
        mash = [(st, [b], 1), (st, [], 1)] * 16          # as test_wakeup.py's crmash: every 2 frames
        base = {'name': name, 'seq': mash, 'startup': su,
                'reach': {k: round(v * U, 1) for k, v in reach.items()}, 'beats': BEATS[guard]}
        out.append(base)
        if guard == 'low':                               # a low can be carried in to a guard it beats
            out.append({**base, 'approach': DASH})
            out.append({**base, 'approach': WALK})
    return out


# cell: (Ryu's option, Magneto's setup, the hand-written follow-up's first frame, the move it
# lands, its approach, the frame Ryu is hit). Three come out as the hand-written ones. In mash vs
# bait the runner finds a quicker punish than the dash and cr.LK (hit on 35): Ryu crouches as he
# mashes his jab, and Magneto's cr.LP reaches a crouching Ryu from 133 dots (222 units; he is 195
# away), so it hits with no dash. Ryu's jab reaches 70 dots (117 units): no trade. Its input
# starts on 27, Magneto's first attack frame (his guard timer reads 0 on 26; a move starts the
# frame after), so the cr.LP hits on 30, as Game Mechanics' re-recorded cell does; started on 26,
# the hand-written dash's frame, the mash's first press was spent in the guard and it hit on 33.
CELLS = [('sg', 'tjf', 12, 'cr.LK', None, 15),
         ('xg', 'tjx', 16, 'cr.LK', None, 19),
         ('sg', 'psy', 3, 'cr.LK', 'dash', 28),
         ('mash', 'bait', 27, 'cr.LP', None, 30)]


# Magneto's set-ups that are not in the explorer's matrix, as test_wakeup.magneto gives them:
# (the gap in dots on frame 0, his events).
# psy: Psylocke called as he lands (the blade hits on frame 2, measured), then he walks back,
# out of reach of anything Ryu does on waking. The follow-up has to dash in.
SETUPS = {'psy': (150, [(-26, 2, 'seq', tw.press('A1')), (-24, 2, 'hold', 4), (40, 2, 'release')])}


def emit_from(start):
    """test_wakeup.emit with Magneto's own inputs from `start` on replaced by s.punish, sent so
    its first input lands on `start` (as the hand-written follow-up's does). Ryu's play on."""
    def emit(s, events, window=tw.WINDOW):
        evs = [e for e in events if not (e[1] == 2 and e[0] >= start)] + [(start, 2, 'choose')]
        cur = 0
        for f, port, op, *rest in sorted(evs, key=lambda e: e[0]):
            t = max(0, tw.CAL + f - 1 - tw.LAG)
            if t > cur:
                s.wait(t - cur)
                cur = t
            pad = s.p1 if port == 1 else s.p2
            if op == 'choose':
                s.p2.release()
                s.punish(s.p2, mag_candidates(), lag=tw.LAG, wait=False)
            elif op == 'seq':
                pad.seq(rest[0], wait=False)
            elif op == 'hold':
                pad.hold(rest[0])
            elif op == 'release':
                pad.release()
        end = tw.CAL + window
        if end > cur:
            s.wait(end - cur)
    return emit


def cell_test(d, a, start, move, approach, hit_on):
    @test('wakeup', f's.punish: {d} vs {a}: Magneto picks his {move}'
                    f'{" after a " + approach if approach else ""}, Ryu hit on {hit_on}',
          features=[], p1=tw.P1, p2=tw.P2, timeout=2400)
    def _(s):
        real = tw.emit
        tw.emit = emit_from(start)
        try:
            # Ryu's own events run to the window's end; Magneto's stop where the choice starts
            tw.setup(s, a, d, mag_ev=SETUPS[a][1] if a in SETUPS else None,
                     follow=[(start, 2, 'release')], cell_id=f'punish:{d}-vs-{a}')
        finally:
            tw.emit = real

        def verdict(r):
            o = tw.observe(r)
            if not o or o.get('f1') is None:
                return r.true(False, 'the cell', 'Ryu gets up and the log has frame 1', None)
            c = mag_candidates()
            i = r['choice.index']
            pick = c[i - 1] if i else None
            name = pick['name'] if pick else 'the fallback'
            ap = (pick.get('approach') or {}).get('kind') if pick else None
            hit = tw.hit_after(o, 'r_', start)
            r.say(f"guard {r['choice.guard']}, distance {r['choice.dist']}, active in {r['choice.frames']}; "
                  f"chose {name}{' after a ' + ap if ap else ''}; Ryu hit on {hit}")
            dmg = (o.get('damage') or {}).get('ryu')
            return all([r.eq(name, move, 'the move chosen'),
                        r.eq(ap or 'none', approach or 'none', 'its approach'),
                        r.eq(hit, hit_on, 'the frame Ryu is hit'),
                        r.ge(dmg, 1, 'the damage Ryu takes'),
                        r.true(not (o.get('mag_hit') and o['mag_hit'] >= start), 'Magneto', 'not hit back',
                               o.get('mag_hit'))])
        s.check(f'{move} hits on {hit_on}', verdict)


for _cell in CELLS:
    cell_test(*_cell)
