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


# --- the start command (tools/start_commands.py) -----------------------------------
# M. Bison's hyper Psycho Explosion is half circle back + LP+HP, so his default start
# is back, down, down-back + LP+HP; custom_combo_shadows.<character>_command picks a
# command from the shared list instead.
BISON = 'm_bison+ken+akuma'


def cc_off(s):
    s.poke(s.sym('custom_combo.state') + ((slot_base(0) >> 10) & 7) * 8, 16, 0)
    s.wait(10)


def try_start(s, motion, buttons, tag):
    s.meter(0, bars=3)
    s.neutral(300)
    s.snap(f'{tag}0', bars=s.bars(0))
    s.watch(tag, act=s.pt[0].act, cc=cc_time(s))
    s.p1.motion(motion, *buttons)
    s.wait(90)
    s.unwatch(tag)
    s.snap(f'{tag}1', bars=s.bars(0), cc=cc_time(s))
    s.wait(240)


def started(r, tag):
    return max(((x['cc'] or 0) for _, _, x in r.watches.get(tag, [])), default=0) > 0


def hyper(r, tag):
    return any(x['act'] == 0x1D for _, _, x in r.watches.get(tag, []))


def say_start(r, tag, what):
    r.say(f"{what}: Custom Combo {'started' if started(r, tag) else 'not started'}; "
          f"{'a hyper combo' if hyper(r, tag) else 'no hyper combo'}; "
          f"bars {r[tag + '0.bars']} -> {r[tag + '1.bars']}")


def check_start(s, tag, what, on):
    s.check(what, lambda r: r.true(started(r, tag) == on, 'Custom Combo', 'on' if on else 'off',
                                   started(r, tag)))


def check_hyper(s, tag, what):
    s.check(what, lambda r: r.true(hyper(r, tag) and not started(r, tag), what, 'his hyper',
                                   (hyper(r, tag), started(r, tag))))


@test('custom_combo', 'M. Bison starts it with back, down, down-back + LP+HP; his hyper keeps the half circle',
      features=['quick_training'] + FEATS, p1=BISON, p2=TEAM, isolate=True, timeout=2400)
def _(s):
    try_start(s, '421', ('LP', 'HP'), 'alt')
    cc_off(s)
    try_start(s, '63214', ('LP', 'HP'), 'hcb')
    s.check('values', lambda r: [say_start(r, 'alt', 'back, down, down-back + LP+HP'),
                                 say_start(r, 'hcb', 'half circle back + LP+HP')] and True)
    check_start(s, 'alt', 'back, down, down-back + LP+HP starts it', True)
    check_hyper(s, 'hcb', 'half circle back + LP+HP is Psycho Explosion')


@test('custom_combo_shadows', 'start command per character: M. Bison on 3 (half circle back + LK+HK)',
      features=['quick_training'] + FEATS + ['custom_combo_shadows.m_bison_command=3',
                                             'custom_combo_shadows.ryu_command=2'],
      p1=BISON, p2=TEAM, isolate=True, timeout=3000)
def _(s):
    try_start(s, '63214', ('LK', 'HK'), 'kk')
    cc_off(s)
    try_start(s, '421', ('LP', 'HP'), 'old')
    cc_off(s)
    try_start(s, '63214', ('LP', 'HP'), 'hcb')
    s.check('values', lambda r: [say_start(r, 'kk', 'command 3, half circle back + LK+HK'),
                                 say_start(r, 'old', 'his default, back, down, down-back + LP+HP'),
                                 say_start(r, 'hcb', 'half circle back + LP+HP')] and True)
    check_start(s, 'kk', 'half circle back + LK+HK starts it', True)
    check_start(s, 'old', 'his default no longer does', False)
    check_hyper(s, 'hcb', 'half circle back + LP+HP is still Psycho Explosion')


@test('custom_combo_shadows', 'start command per character: Ryu on 6 (quarter circle back + LP+HP)',
      features=['quick_training'] + FEATS + ['custom_combo_shadows.ryu_command=6'],
      p1=TEAM, p2=TEAM, isolate=True, timeout=3000)
def _(s):
    try_start(s, '214', ('LP', 'HP'), 'q')
    s.check('values', lambda r: say_start(r, 'q', 'quarter circle back + LP+HP') or True)
    check_start(s, 'q', 'quarter circle back + LP+HP starts it', True)


@test('custom_combo_shadows', 'start command per character: Ryu on 7 (half circle forward + LP+HP)',
      features=['quick_training'] + FEATS + ['custom_combo_shadows.ryu_command=7'],
      p1=TEAM, p2=TEAM, isolate=True, timeout=3000)
def _(s):
    # His Shinku Hadoken (quarter circle forward + LP+HP) is inside the half circle.
    try_start(s, '41236', ('LP', 'HP'), 'f')
    s.check('values', lambda r: say_start(r, 'f', 'half circle forward + LP+HP') or True)
    check_start(s, 'f', 'half circle forward + LP+HP starts it', True)


# Off point (issue 22). Ryu (side 1, slot 0) starts Custom Combo, then stops being the
# point: a tag, a snapback, a variable counter, a knock-out, the end of Variable Cross.
# His time left once off point. Ken is slot 2.
def cc_slot(s, slot):
    return f'u16(0x{s.sym("custom_combo.state") + ((slot_base(slot) >> 10) & 7) * 8:08X})'


FROZEN = 'u8(u32(0x8C2896B0)+6)'               # the game stopped for a flash


def cc_on(s):
    s.meter(0, bars=5, infinite=True)
    s.meter(1, bars=5, infinite=True)
    s.p1.motion('63214', 'LP', 'HP')
    s.until(f'{cc_slot(s, 0)}>0', 120, 'Custom Combo on')
    s.neutral(240)


def off_point(s, timeout):
    ryu = s.c[0]
    cc = cc_slot(s, 0)
    s.until(f'{ryu.team_no}~=0', timeout, 'Ryu off point')
    s.snap('left', cc=cc, tn=ryu.team_no)
    s.wait(60)
    s.snap('later', cc=cc, tn=ryu.team_no, be=ryu.be, hp=ryu.health)


def off_checks(s):
    s.check('values', lambda r: r.say(f"off point: time left {r['left.cc']} as he left (team_no "
                                      f"{r['left.tn']}), {r['later.cc']} 60 frames on (health "
                                      f"{r['later.hp']}, on screen {r['later.be']})") or True)
    s.check('off once off point', lambda r: r.eq(r['later.cc'], 0, 'time left 60 frames after'))


@test('custom_combo', 'off point: a tag ends it; as an assist and back on point he has none',
      features=FEATS, p1=TEAM, p2=TEAM, isolate=True, timeout=3000)
def _(s):
    ryu = s.c[0]
    cc = cc_slot(s, 0)
    cc_on(s)
    s.snap('on', cc=cc)
    s.p1.press('LP', 'LK', frames=3)                 # tag: Ken comes in
    s.until(f'{ryu.team_no}~=0', 120, 'Ryu tagged out')
    s.until(f'{s.c[2].act}<=1 and {s.c[2].team_no}==0', 300, 'Ken in and standing')
    s.wait(30)
    s.snap('out', cc=cc, tn=ryu.team_no)
    s.p1.pick(f'{ryu.team_no}==1', [(5, ['A1'], 3)], [(5, ['A2'], 3)], label='assist button')
    s.until(f'{ryu.be}==1', 60, 'Ryu called as an assist')
    s.wait(40)
    s.snap('assist', cc=cc, be=ryu.be)
    s.until(f'{ryu.be}==0', 400, 'the assist has left')
    s.wait(200)                                      # the tag's cool-down
    s.until(f'{s.c[2].act}<=1', 300, 'Ken standing')
    s.p1.pick(f'{ryu.team_no}==1', [(5, ['LP', 'LK'], 3)], [(5, ['HP', 'HK'], 3)], label='tag button')
    s.until(f'{ryu.team_no}==0', 200, 'Ryu tagged back in')
    s.wait(120)
    s.snap('back', cc=cc, tn=ryu.team_no)
    s.check('values', lambda r: r.say(f"on {r['on.cc']}; tagged out {r['out.cc']}; as an assist "
                                      f"{r['assist.cc']}; back on point {r['back.cc']}") or True)
    s.check('on before the tag', lambda r: r.ge(r['on.cc'], 1, 'time left on point'))
    s.check('off once Ken is in', lambda r: r.eq(r['out.cc'], 0, 'time left with Ken in'))
    s.check('the assist has none', lambda r: r.eq(r['assist.cc'], 0, 'time left as an assist'))
    s.check('none back on point', lambda r: r.eq(r['back.cc'], 0, 'time left back on point'))


@test('custom_combo', 'off point: a snapback ends it', features=FEATS, p1=TEAM, p2=TEAM, isolate=True,
      timeout=3000)
def _(s):
    cc_on(s)
    s.close_in(80)
    s.p2.motion('236', 'A1')                         # side 2's snapback on Ryu
    off_point(s, 300)
    off_checks(s)


@test('custom_combo', 'off point: a variable counter ends it', features=FEATS, p1=TEAM, p2=TEAM,
      isolate=True, timeout=3000)
def _(s):
    cc_on(s)
    s.close_in(80)
    s.p1.hold(4)                                     # Ryu guards
    s.p2.press('HP')
    s.wait(4)
    s.p1.motion('412', 'A1')                         # variable counter (back, down-back, down + A1)
    s.p1.release()
    off_point(s, 300)
    off_checks(s)


@test('custom_combo', 'off point: a TAC (air tag) ends it', features=FEATS + ['tac'], p1=TEAM, p2=TEAM,
      isolate=True, timeout=3000)
def _(s):
    cc_on(s)
    s.close_in(80)
    s.p1.jump(8)                                     # straight up: a forward jump crosses over
    s.wait(16)
    s.until(f'{s.c[0].y}<200', 40, 'Ryu coming down')
    s.p1.press('HK', frames=2)                       # jump-in kick
    s.until(f'{s.pt[1].hitstop}>0', 30, 'the kick hits')
    for _ in range(8):                               # tag while side 2 is in hitstun
        s.p1.press('LP', 'LK', frames=1)
        s.wait(1)
    off_point(s, 300)
    off_checks(s)


@test('custom_combo', 'off point: a knock-out ends it', features=FEATS, p1=TEAM, p2=TEAM, isolate=True,
      timeout=3000)
def _(s):
    cc_on(s)
    s.steps.append({'op': 'poke_gs', 'off': 0xA6, 'value': 0})   # Sys->no_ko_flag: Training can knock out
    s.close_in(80)
    s.health(0, 1)
    s.watch('ko', hp=s.c[0].health, tn=s.c[0].team_no, cc=cc_slot(s, 0), nko=f'u8(u32(0x8C26823C)+0xA6)')
    for _ in range(4):
        s.p2.press('HP')
        s.wait(20)
    s.wait(400)
    s.snap('later', cc=cc_slot(s, 0), tn=s.c[0].team_no, hp=s.c[0].health, ktn=s.c[2].team_no)
    s.unwatch('ko')
    s.neutral(300)
    s.p1.motion('63214', 'LP', 'HP')                 # the new point starts its own
    s.wait(90)
    s.snap('ken', cc=cc_slot(s, 2))

    def report(r):
        hps = sorted({x['hp'] for _, _, x in r.watches.get('ko', []) if x['hp'] is not None})
        r.say(f"Ryu health values {hps}; no_ko_flag seen {sorted(set(r.values('ko', 'nko')))}; at the end: "
              f"time left {r['later.cc']}, team_no {r['later.tn']} (Ken's {r['later.ktn']}); Ken's own after his start {r['ken.cc']}")
        return True
    s.check('values', report)
    s.check('knocked out: off point', lambda r: r.ne(r['later.tn'], 0, 'Ryu team_no at the end'))
    s.check('off at the end', lambda r: r.eq(r['later.cc'], 0, 'Ryu time left'))
    s.check('the next point can start it', lambda r: r.ge(r['ken.cc'], 1, 'Ken time left'))


@test('custom_combo', 'Variable Cross: starting it ends Custom Combo; Ryu hops out with none',
      features=FEATS + ['variable_cross'], p1=TEAM, p2=TEAM, isolate=True, timeout=4000)
def _(s):
    ryu, ken = s.c[0], s.c[2]
    cc, cck = cc_slot(s, 0), cc_slot(s, 2)
    cc_on(s)
    s.snap('on', cc=cc)
    s.watch('w', cc=cc, ken=cck, bg=ryu.field(0x327), frozen=FROZEN)
    s.p1.motion('214', 'A1')                         # Variable Cross: Ken beside Ryu
    s.until(f'{ken.be}==1', 120, 'Ken in')
    s.wait(60)
    s.unwatch('w')
    s.snap('during', cc=cc, ken=cck, tn=ryu.team_no, bg=ryu.field(0x327))
    off_point(s, 900)
    s.check('values', lambda r: r.say(f"on {r['on.cc']}; in Variable Cross: Ryu {r['during.cc']} "
                                      f"(team_no {r['during.tn']}, hyper_bg {r['during.bg']}), Ken "
                                      f"{r['during.ken']}; Ryu's time left seen {sorted(set(r.values('w', 'cc')))[:6]}; "
                                      f"after it Ryu {r['left.cc']} as he hopped out, {r['later.cc']} 60 frames on") or True)
    s.check('on before', lambda r: r.ge(r['on.cc'], 1, 'time left before Variable Cross'))
    s.check('Variable Cross ended it', lambda r: r.eq(r['during.cc'], 0, 'Ryu time left beside Ken'))
    s.check('Ken has none', lambda r: r.eq(r['during.ken'], 0, 'Ken time left'))
    s.check('none once he hops out', lambda r: r.eq(r['later.cc'], 0, 'time left 60 frames after'))


@test('custom_combo', "Variable Cross: Custom Combo can't be started in it (no bar, no flash)",
      features=FEATS + ['variable_cross'], p1=TEAM, p2=TEAM, isolate=True, timeout=3000)
def _(s):
    ryu, ken = s.c[0], s.c[2]
    s.meter(0, bars=5)
    s.p1.motion('214', 'A1')                         # Variable Cross: 2 bars
    s.until(f'{ken.be}==1', 120, 'Ken in')
    s.wait(90)
    s.snap('before', bars=s.bars(0))
    s.watch('w', ryu=cc_slot(s, 0), ken=cc_slot(s, 2), frozen=FROZEN, bars=s.bars(0), act=ryu.act)
    s.p1.motion('63214', 'LP', 'HP')                 # both read it (Ken plays the point's inputs)
    s.wait(90)
    s.unwatch('w')
    s.snap('after', bars=s.bars(0), ryu=cc_slot(s, 0), ken=cc_slot(s, 2))
    s.check('values', lambda r: r.say(f"bars {r['before.bars']} -> {r['after.bars']}; time left seen: Ryu "
                                      f"{sorted(set(r.values('w', 'ryu')))}, Ken {sorted(set(r.values('w', 'ken')))}; "
                                      f"frozen seen {sorted(set(r.values('w', 'frozen')))}") or True)
    s.check('Ryu never has it', lambda r: r.eq(max(r.values('w', 'ryu')), 0, 'Ryu highest time left'))
    s.check('Ken never has it', lambda r: r.eq(max(r.values('w', 'ken')), 0, 'Ken highest time left'))
    s.check('no flash', lambda r: r.eq(max(r.values('w', 'frozen')), 0, 'game stopped for a flash'))
    s.check('no bar spent', lambda r: r.eq(r['after.bars'], r['before.bars'], 'bars after'))


@test('custom_combo', 'Variable Cross over: Custom Combo starts again on the new point',
      features=FEATS + ['variable_cross'], p1=TEAM, p2=TEAM, isolate=True, timeout=3000)
def _(s):
    ryu, ken = s.c[0], s.c[2]
    s.meter(0, bars=5, infinite=True)
    s.p1.motion('214', 'A1')
    s.until(f'{ken.be}==1', 120, 'Ken in')
    s.until(f'{ken.team_no}==0 and {ryu.team_no}~=0', 900, 'Ken on point')
    s.neutral(300)
    s.wait(30)
    s.p1.motion('63214', 'LP', 'HP')
    s.wait(90)
    s.snap('after', ken=cc_slot(s, 2))
    s.check('Ken starts it', lambda r: r.ge(r['after.ken'], 1, 'Ken time left'))
