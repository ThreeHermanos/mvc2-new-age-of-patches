"""Parity video v5 clips: unfly_refill, the same sequence from the two kinds of jump, each
on both builds (the sequence and the spacing from the user's own takes,
build/autotest/rec_sentinel/take1.csv and take2.csv):

  Before each clip, off camera: Ryu's cr.LP, cr.HP next to Sentinel launches him and he
  air-recovers. On the original only an air recovery fills the air set (+0x1D6 0xFF), and
  a super jump keeps it, so the original's unfly gives an attack too. Ryu's hit is the
  round's first attack, so its FIRST ATTACK banner is gone before the clip.
  super jump: Sentinel 120 from Ryu, super jump straight up, fly, down to Ryu's head
    height, j.LK, j.HK into Ryu (2 hits), unfly, j.LK at once: it comes out and hits on
    both builds (3 hits), the original's result kept.
  normal jump: the same inputs from a normal jump. A normal jump resets the air set
    (0x11) and the flight doesn't refill it: no j.LK after the unfly on either build.
"""
import sys
from pathlib import Path

from dsl import test

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_base import acts_hex  # noqa: E402

GAP = 120.0                    # Sentinel to Ryu: the flight j.HK and, past its push-back, the j.LK after the unfly reach him
HK_Y = 100.0                   # the height the flight comes down to before the j.HK: the fall after the unfly
                               # outlasts the j.LK presses, so none is held over into a standing LK on landing


def air_recovery(s):
    """Off camera: Ryu's cr.LP, cr.HP next to Sentinel launches him and he air-recovers
    (automatic). On the original only an air recovery fills the air set (+0x1D6 0xFF),
    and nothing takes it away before the next normal jump, so the original's unfly gives
    an attack after it. Ryu's hit is also the round's first attack: its FIRST ATTACK
    banner is gone before the clip, so it doesn't cover the combo counter."""
    s.place(-10, 10)               # touching: the push boxes part them to the closest they go
    s.neutral()
    s.wait(10)
    s.watch('pre', act=s.pt[0].act, allot=s.pt[0].jump_atk_cnt, y=s.pt[0].y, ryu=s.pt[1].act,
            stop=s.pt[0].hitstop)
    s.p2.seq([(2, [], 2), (2, ['LP'], 2), (2, [], 1)])     # Ryu's cr.LP
    s.until(f'{s.pt[0].hitstop}>0', 40, "Ryu's cr.LP hits")
    s.p2.seq([(2, ['HP'], 2), (2, [], 2), (2, ['HP'], 2), (2, [], 2), (2, ['HP'], 2), (5, [], 1)])  # cr.HP, chained
    s.until(f'{s.pt[0].act}==0xf', 150, "Sentinel's air recovery")
    s.until(f'{s.pt[0].y}<=0.01', 200, 'Sentinel lands')
    s.neutral()
    s.wait(240)                    # the banner gone
    s.unwatch('pre')
    s.health(0)
    s.health(1)


def sequence(s, super_jump, chain):
    """chain: the flight's attack is j.LK, j.HK (a 2-hit combo), else the j.HK alone"""
    air_recovery(s)
    s.place(-GAP / 2, GAP / 2)
    s.wait(40)                     # the camera settles on the two points
    s.clip_start()
    s.watch('w', vbl='VBL()', act=s.pt[0].act, y=s.pt[0].y, allot=s.pt[0].jump_atk_cnt,
            hp=s.pt[1].health, stop=s.pt[1].hitstop)
    if super_jump:
        s.p1.super_jump(8)
        s.until(f'{s.pt[0].y}>150', 60, 'up in the super jump')
    else:
        s.p1.jump(8)
        s.until(f'{s.pt[0].y}>20', 30, 'up in the jump')
    s.p1.motion('214', 'LK', 'HK')            # fly
    s.until(f'{s.pt[0].act}==0x18', 60, 'flying')
    s.mark('fly')
    s.p1.hold(2)                               # down to Ryu's head height
    s.until(f'{s.pt[0].y}<={HK_Y}', 240, 'down to the attack height')
    s.p1.release()
    s.mark('hk')
    if chain:
        s.p1.press('LK', frames=2)
        s.until(f'{s.pt[0].act}==0x14', 20, 'the j.LK')
        s.until(f'{s.pt[1].hitstop}>0', 30, 'the j.LK hits')
        s.p1.press('HK', frames=2)             # chained on contact
        s.until(f'{s.pt[1].hitstop}==0', 30, 'the j.LK hitstop over')
    else:
        s.p1.press('HK', frames=2)
        s.until(f'{s.pt[0].act}==0x14', 20, 'the j.HK')
    s.until(f'{s.pt[1].hitstop}>0', 30, 'the j.HK hits')
    s.p1.motion('214', 'LK', 'HK')            # unfly, cancelled from the j.HK as it hits (as in the user's take):
                                               # waiting it out, Ryu recovers and blocks the j.LK
    s.until(f'{s.pt[0].act}==0x3', 60, 'the unfly')
    s.mark('unfly')
    for _ in range(2):                         # j.LK at once (pressed twice, 6 frames)
        s.p1.press('LK', frames=2)
        s.wait(1)
    s.shot('after_unfly')
    s.until(f'{s.pt[0].y}<=0.01', 200, 'landed')
    s.wait(40)
    s.unwatch('w')


def rows(r):
    return [d for _, _, d in r.watches.get('w', [])]


def between(r, a, b):
    """watch rows from mark a up to mark b (or the end)"""
    ta = r.marks.get(a, (None,))[0]
    tb = r.marks.get(b, (None,))[0] if b else None
    return [d for d in rows(r) if ta is not None and d['vbl'] >= ta and (tb is None or d['vbl'] < tb)]


def hits(rs):
    return sum(1 for p, q in zip(rs, rs[1:]) if q['stop'] > 0 and p['stop'] == 0)


def after_unfly(r):
    """(actions from the unfly to landing, +0x1D6 at the unfly, hits on Ryu in that time)"""
    air = []
    for d in between(r, 'unfly', None):
        if d['y'] <= 0.01:
            break
        air.append(d)
    return [d['act'] for d in air], (air[0]['allot'] if air else None), hits(air)


def flight_origin(r):
    """(the action Sentinel left the ground with before the flight; whether he landed first)"""
    origin, landed, up = None, False, False
    for d in rows(r):
        if d['act'] == 0x18:
            return origin, landed
        if d['act'] in (0x2, 0xd, 0xe) and not up:
            origin = d['act']
        if d['y'] > 0.01:
            up = True
        elif up:
            landed = True
    return origin, landed


def recovered(r):
    pre = [d for _, _, d in r.watches.get('pre', [])]
    return any(d['act'] == 0xf for d in pre), (pre[-1]['allot'] if pre else None)


def setup_check(s, want, n_hits=1):
    names = {0x2: 'a normal jump', 0xd: 'a super jump', 0xe: 'a super jump'}
    s.check('air recovery first', lambda r: r.true(
        recovered(r) == (True, 0xFF), "before the clip, after Ryu's cr.LP, cr.HP",
        'an air recovery (0xF), +0x1D6 0xFF after it',
        {'air recovery': recovered(r)[0], '+0x1D6': recovered(r)[1]}))
    s.check('set-up', lambda r: r.true(
        flight_origin(r)[0] in want and not flight_origin(r)[1] and hits(between(r, 'hk', 'unfly')) == n_hits,
        'the flight', f'begun in {names[want[0]]}, no landing before it, {n_hits} hit(s) on Ryu in it',
        {'from': names.get(flight_origin(r)[0], flight_origin(r)[0]), 'landed first': flight_origin(r)[1],
         'hits in the flight': hits(between(r, 'hk', 'unfly')), 'actions': acts_hex(r)}))


def no_attack(s):
    s.check('no j.LK after the unfly', lambda r: r.true(
        0x14 not in after_unfly(r)[0], 'after the unfly, until landing', 'no air normal',
        {'actions': sorted(set(after_unfly(r)[0])), '+0x1D6': after_unfly(r)[1]}))


@test('unfly_refill', 'Sentinel after an air recovery: super jump, fly, j.LK, j.HK, unfly, j.LK hits on both builds',
      p1='sentinel+ken+akuma', original=True, timeout=2400)
def _(s):
    sequence(s, True, chain=True)
    setup_check(s, (0xd, 0xe), n_hits=2)
    s.check('the j.LK after the unfly hits', lambda r: r.true(
        0x14 in after_unfly(r)[0] and after_unfly(r)[2] > 0, 'after the unfly, until landing',
        'an air normal (0x14) that hits Ryu',
        {'actions': sorted(set(after_unfly(r)[0])), '+0x1D6': after_unfly(r)[1], 'hits': after_unfly(r)[2]}))


@test('unfly_refill', 'Sentinel after an air recovery: normal jump, fly, j.LK, j.HK, unfly, j.LK: no j.LK on either build',
      p1='sentinel+ken+akuma', original=True, timeout=2400)
def _(s):
    sequence(s, False, chain=True)
    setup_check(s, (0x2,), n_hits=2)
    no_attack(s)
