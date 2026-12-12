"""Custom Combo (tools/custom_combo.py, custom_combo_hits.py, shadow_projectiles.py).

Ryu vs Ryu. Side 2 is a person who presses nothing, so it never blocks.
Custom Combo's state is the build's piece custom_combo.state: 8 bytes a slot,
slot = (character struct address >> 10) & 7, +0 time left (u16, 0 = off).

Tests with original=True also run on the original game (no Custom Combo, so no
state to read): there the same inputs must not give the extra hits, bar or cancel.
"""
from dsl import test, slot_base

TEAM = 'ryu+ken+akuma'
FEATS = ['custom_combo']


def cc_time(s, side=0):
    slot = (slot_base(side) >> 10) & 7      # the point's struct (slot 0 / 1 at the start)
    return f'u16(0x{s.sym("custom_combo.state") + slot * 8:08X})'


def start_cc(s, bars=3, infinite=True):
    s.meter(0, bars=bars, infinite=infinite)
    s.p1.motion('63214', 'LP', 'HP')         # half circle back + LP+HP
    s.until(f'{cc_time(s)}>0', 120, 'Custom Combo on')
    s.neutral(240)                             # the flash's freeze is over


def hits(r, watch='w', key='hp'):
    return r.drops(watch, key)


@test('custom_combo', 'starting it costs one bar and turns it on', features=FEATS, p1=TEAM, p2=TEAM,
      priority=True, original=True)
def _(s):
    s.meter(0, bars=3)
    if s.original:
        s.p1.motion('63214', 'LP', 'HP')
        s.wait(90)
        s.snap('after', bars=s.bars(0))
        s.check('no bar spent', lambda r: r.eq(r['after.bars'], 3, 'bars after (from 3)'))
        return
    s.snap('before', bars=s.bars(0), cc=cc_time(s))
    s.p1.motion('63214', 'LP', 'HP')
    s.wait(90)
    s.snap('after', bars=s.bars(0), cc=cc_time(s), act=s.pt[0].act)
    s.check('off before', lambda r: r.eq(r['before.cc'], 0, 'time left before'))
    s.check('one bar spent', lambda r: r.eq(r['after.bars'], 2, 'bars after (from 3)'))
    s.check('on after', lambda r: r.between(r['after.cc'], 1, 600, 'time left after'))


@test('custom_combo', 'shadow hits do half, then a quarter, of the character\'s damage',
      features=FEATS, p1=TEAM, p2=TEAM, priority=True, original=True)
def _(s):
    if not s.original:
        start_cc(s)
    s.close_in(70)
    s.health(1, 144)
    s.watch('w', hp=s.pt[1].health, combo=s.pt[1].combo_cnt)
    s.p1.press('HP', frames=3)               # standing heavy punch: big enough to halve twice
    s.wait(90)
    s.unwatch('w')
    if s.original:
        s.check('one hit', lambda r: r.eq(len(hits(r)), 1, 'hits from one heavy punch'))
        return

    def scaled(r):
        d = hits(r)
        r.say(f'damage per hit {d}')
        if len(d) < 3:
            return r.true(False, 'hits', 'the character + 2 shadows = 3', len(d))
        c, s1, s2 = d[0], d[1], d[2]
        ok1 = r.between(s1, 1, max(1, c // 2), 'shadow 1 (half of the character\'s, at least 1)')
        ok2 = r.between(s2, 1, max(1, c // 4), 'shadow 2 (a quarter, at least 1)')
        return ok1 and ok2
    s.check('3 hits, scaled', scaled)


@test('custom_combo', 'each shadow throws its own fireball, at the shadow\'s damage',
      features=FEATS, p1=TEAM, p2=TEAM, priority=True, original=True)
def _(s):
    if not s.original:
        start_cc(s)
    s.health(1, 144)
    s.snap('gap', d=s.dist())
    s.watch('w', hp=s.pt[1].health)
    s.p1.motion('236', 'LP')                  # Hadouken
    s.wait(150)
    s.unwatch('w')
    if s.original:
        s.check('one fireball', lambda r: r.eq(len(hits(r)), 1, 'fireball hits'))
        return

    def three(r):
        d = hits(r)
        r.say(f'damage per hit {d}; distance {r["gap.d"]}')
        if len(d) < 3:
            return r.true(False, 'fireball hits', '3 (Ryu + 2 shadows)', len(d))
        c, s1, s2 = d[0], d[1], d[2]
        return (r.between(s1, 1, max(1, c // 2), 'shadow 1 fireball')
                and r.between(s2, 1, max(1, c // 4), 'shadow 2 fireball'))
    s.check('3 fireballs hit, scaled', three)


def strings(s, second):
    """jab, medium punch, cancel, then `second` (two presses of one button)."""
    start_cc(s)
    s.close_in(55)
    s.health(1, 144)
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, dz=s.pt[1].dizzy, act=s.pt[0].act)
    s.p1.press('LP', frames=2)
    s.wait(7)
    s.p1.press('LP', frames=2)               # chains to the medium punch
    s.wait(10)
    s.p1.press(second, frames=2)              # cancels the medium (it can't chain into it)
    s.wait(7)
    s.p1.press(second, frames=2)
    s.wait(120)
    s.unwatch('w')


def dizzy_events(r):
    """(stun drops on a hit frame, stun drops with no damage that frame)"""
    rows = r.watches.get('w', [])
    hit, extra = [], []
    for (_, _, a), (_, _, b) in zip(rows, rows[1:]):
        if a['stun'] is None or b['stun'] is None or b['stun'] >= a['stun']:
            continue
        (hit if (b['hp'] or 0) < (a['hp'] or 0) else extra).append(a['stun'] - b['stun'])
    return hit, extra


_loss = {}


@test('custom_combo', 'a repeated string costs dizzy (LP MP, cancel, LP MP)', features=FEATS,
      p1=TEAM, p2=TEAM, priority=True)
def _(s):
    strings(s, 'LP')

    def penalty(r):
        hit, extra = dizzy_events(r)
        vals = r.values('w', 'stun')
        _loss['same'] = (vals[0] - min(v for v in vals if v is not None)) if vals else None
        r.say(f'stun meter {vals}; per hit {hit}; with no hit {extra}')
        return r.true(len(extra) >= 1 and sum(extra) > 0, 'an extra dizzy loss when the repeat ends',
                      'one drop with no hit', extra)
    s.check('extra dizzy loss at the repeat', penalty)
    s.check('never dizzies by itself', lambda r: r.ge(
        min([v for v in r.values('w', 'stun') if v is not None] or [None]), 1, 'lowest stun meter'))


@test('custom_combo', 'varied strings cost nothing extra (LP MP, cancel, LK MK)', features=FEATS,
      p1=TEAM, p2=TEAM, priority=True)
def _(s):
    strings(s, 'LK')

    def none(r):
        hit, extra = dizzy_events(r)
        vals = r.values('w', 'stun')
        _loss['varied'] = (vals[0] - min(v for v in vals if v is not None)) if vals else None
        r.say(f'stun meter {vals}; per hit {hit}; with no hit {extra}')
        return r.true(not extra, 'no dizzy loss without a hit', 'none', extra)
    s.check('no extra loss', none)


@test('custom_combo', 'a hyper in Custom Combo is free and ends it', features=FEATS, p1=TEAM, p2=TEAM,
      priority=True)
def _(s):
    start_cc(s, bars=3, infinite=False)
    s.snap('on', bars=s.bars(0), cc=cc_time(s))
    s.watch('w', bars=s.bars(0), act=s.pt[0].act, cc=cc_time(s))
    s.p1.motion('236', 'LP', 'HP')            # Shinku Hadouken
    s.wait(150)
    s.unwatch('w')
    s.snap('after', bars=s.bars(0), cc=cc_time(s))
    s.check('Custom Combo cost one bar', lambda r: r.eq(r['on.bars'], 2, 'bars once on (from 3)'))
    s.check('the hyper came out', lambda r: r.true(0x1D in r.values('w', 'act'), 'action 0x1D (hyper)',
                                                   'seen', [hex(a) for a in r.values('w', 'act') if a]))
    s.check('the hyper cost nothing', lambda r: r.eq(r['after.bars'], r['on.bars'], 'bars after the hyper'))
    s.check('the hyper ended Custom Combo', lambda r: r.eq(r['after.cc'], 0, 'time left after'))


@test('custom_combo', 'no bar, no Custom Combo', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    s.meter(0, bars=0)
    s.p1.motion('63214', 'LP', 'HP')
    s.wait(60)
    s.snap('after', bars=s.bars(0), cc=cc_time(s))
    s.check('stays off', lambda r: r.eq(r['after.cc'], 0, 'time left'))


_delay = {}


def hp_then_lp(s, on):
    """Standing HP; the moment it connects, LP. Records when the jab starts."""
    if on:
        start_cc(s)
    s.close_in(80)
    s.watch('w', act=s.pt[0].act, nml=s.pt[0].field(0x1E8), hp=s.pt[1].health,
            stop=s.pt[0].hitstop)
    s.p1.press('HP', frames=2)
    s.until(f'{s.pt[0].hitstop}>0', 60, 'HP connects')
    s.mark('hit')
    s.p1.press('LP', frames=2)
    s.wait(60)
    s.unwatch('w')


def jab_delay(r):
    """Screen frames from HP connecting to the jab (nml_no 0) starting."""
    hit = r.marks.get('hit')
    if not hit:
        return None
    for v, _, d in r.watches.get('w', []):
        if v >= hit[0] and d['act'] == 0x14 and d['nml'] == 0:
            return v - hit[0]
    return None


@test('custom_combo', 'control: without Custom Combo a jab pressed in HP\'s hitstop is lost',
      features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    hp_then_lp(s, on=False)
    s.check('no jab', lambda r: r.true(jab_delay(r) is None, 'a jab within 60 frames', 'none',
                                       jab_delay(r)))


@test('custom_combo', 'a heavy punch that hits cancels into a jab', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    hp_then_lp(s, on=True)
    s.check('the jab comes out as the hitstop ends', lambda r: r.between(
        jab_delay(r), 1, 15, 'frames from the hit to the jab'))
