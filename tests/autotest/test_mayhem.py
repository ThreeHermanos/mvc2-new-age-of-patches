"""Marvelous Mayhem features (patches/features.txt [mayhem]), Ryu unless the test
says otherwise. Custom Combo and Variable Cross have files of their own.

Most tests run twice (original=True): on the feature's build, and without the
feature ("original: ..." when nothing else is left, "without <feature>: ..." when
the test needs another feature too, Flight for a Flight option, say). The checks
there show the inputs do something else without it, so a pass means the feature
did it.

Speeds: the game runs about 1.27 logic frames per screen frame (turbo), and the
watches sample once a screen frame, so speeds here are per screen frame.
"""
from dsl import test, manual, nz

_ctl = {}           # values measured without the feature, for the feature's checks


def acts_hex(r, key='act'):
    return [hex(a) for a in r.values('w', key)]


def jump_watch(s, **extra):
    s.watch('w', act=s.pt[0].act, x=s.pt[0].x, y=s.pt[0].y, **extra)


# --- air dashes (magic_rom, air_dash and its styles) ----------------------------
def air_dash(s, d=6, wait=10):
    jump_watch(s)
    s.p1.jump(8)
    s.wait(wait)
    s.p1.seq([(d, ['LP', 'HP'], 3), (5, [], 1)])
    s.wait(50)
    s.unwatch('w')


def dash_seen(s):
    def chk(r):
        seen = 0x1A in r.values('w', 'act')
        if s.original:
            return r.true(not seen, 'air dash action (0x1A)', 'never (no air dash)', acts_hex(r))
        return r.true(seen, 'air dash action (0x1A)', 'seen', acts_hex(r))
    return chk


def air_dx(r):
    """(average step toward side 2, average speed) per screen frame while in action 0x1A."""
    rows = [(v, d) for v, _, d in r.watches.get('w', []) if d['act'] == 0x1A]
    if len(rows) < 2 or rows[-1][0] == rows[0][0]:
        return 0.0, 0.0
    (v1, a), (v2, b) = rows[0], rows[-1]
    dx, dy = b['x'] - a['x'], b['y'] - a['y']
    return dx / (v2 - v1), (dx * dx + dy * dy) ** 0.5 / (v2 - v1)


@test('magic_rom', 'Ryu (Magic ROM): LP+HP in the air air-dashes', features=['magic_rom.ryu'],
      original=True)
def _(s):
    air_dash(s)
    s.check('air dash', dash_seen(s))


@test('air_dash', '8-way: up-forward + LP+HP air-dashes up and forward, fast', features=['air_dash.ryu'],
      original=True)
def _(s):
    air_dash(s, d=9)
    s.check('air dash', dash_seen(s))
    if not s.original:
        def fast(r):
            dx, sp = air_dx(r)
            _ctl['8way'] = sp
            return (r.ge(sp, 18, 'average speed in the dash (1250: 20.8 a frame)')
                    and r.ge(dx, 5, 'average step toward side 2 (up-forward)'))
        s.check('up and forward, fast', fast)


@test('air_dash_slow', 'Slow: the dash covers less ground per frame than 8-way',
      features=['air_dash_slow.ryu'])
def _(s):
    air_dash(s, d=6)
    s.check('air dash', dash_seen(s))
    s.check('slower than 8-way', lambda r: r.between(air_dx(r)[1], 13, (_ctl.get('8way') or 99) - 2,
                                                    "average speed (1000: 16.7 a frame; 8-way's - 2)"))


@test('air_dash_forward', 'Forward only: holding back + LP+HP still dashes forward',
      features=['air_dash_forward.ryu'], original=True)
def _(s):
    air_dash(s, d=4)
    s.check('air dash', dash_seen(s))
    if not s.original:
        s.check('forward', lambda r: r.ge(air_dx(r)[0], 15, 'average step toward side 2 (1250: 20.8)'))


@test('air_dash_back_cancel', 'Forward + back cancel: back ends the dash early',
      features=['air_dash_back_cancel.ryu'])
def _(s):
    def dash(tag, back):
        s.watch(tag, act=s.pt[0].act, x=s.pt[0].x)
        s.p1.jump(8)
        s.wait(10)
        s.p1.seq([(6, ['LP', 'HP'], 3), (5, [], 1)])
        s.until(f'{s.pt[0].act}==0x1A', 30, 'dashing')
        if back:
            s.wait(4)
            s.p1.seq([(4, [], 3), (5, [], 1)])
        s.until(f'{s.pt[0].y}<=0.01', 120, 'landed')
        s.unwatch(tag)
        s.neutral(120)
    dash('full', back=False)
    dash('cut', back=True)

    def shorter(r):
        n = {k: sum(1 for _, _, d in r.watches.get(k, []) if d['act'] == 0x1A) for k in ('full', 'cut')}
        return (r.ge(n['full'], 8, 'screen frames dashing, untouched')
                and r.le(n['cut'], n['full'] - 5, 'screen frames dashing with back pressed (full - 5)'))
    s.check('back ends it', shorter)


@test('air_dash_speed', 'Forward only at 1500 dashes faster than at 1250 (its default)',
      features=['air_dash_forward.ryu', 'air_dash_speed.ryu=1500'], original=True)
def _(s):
    air_dash(s, d=6)

    def speed(r):
        dx = air_dx(r)[0]
        if s.original:
            _ctl['fwd'] = dx
            return r.ge(dx, 15, 'average step toward side 2 at the default 1250')
        return r.ge(dx, 1.1 * (_ctl.get('fwd') or 99), 'average step toward side 2 (1.1 x the default)')
    s.check('speed', speed)


# --- infinite_air ---------------------------------------------------------------
def jab_count(r):
    acts = r.values('w', 'act')
    return sum(1 for a, b in zip([None] + acts, acts) if b == 0x14 and a != 0x14)


@test('infinite_air', 'any number of jumping LPs in one jump (one without it)',
      features=['infinite_air.ryu'], original=True)
def _(s):
    jump_watch(s)
    s.p1.jump(8)
    s.wait(6)
    for _ in range(3):
        s.p1.press('LP', frames=2)
        s.until(f'{s.pt[0].act}~=0x14', 40, 'the jab is over')
        s.wait(2)
    s.wait(60)
    s.unwatch('w')
    if s.original:
        s.check('one', lambda r: r.eq(jab_count(r), 1, 'jumping LPs in one jump'))
    else:
        s.check('three', lambda r: r.ge(jab_count(r), 3, 'jumping LPs in one jump'))


# --- blackheart_dash_cancel -----------------------------------------------------
@test('blackheart_dash_cancel', 'Blackheart can jab once he reappears from the dash',
      p1='blackheart+ken+akuma', original=True)
def _(s):
    s.watch('w', act=s.pt[0].act, x=s.pt[0].x)
    s.p1.dash()
    s.mark('dash')
    s.wait(20)                                  # he reappears after 16 frames
    s.p1.press('LP', frames=2)
    s.wait(60)
    s.unwatch('w')

    def jab(r):
        d = r.marks.get('dash')
        v = d and r.first('w', 'act', lambda a: a == 0x14, d[0])
        n = v - d[0] if v else None
        if s.original:
            _ctl['bh'] = n
            return r.true(n is None or n > 26, 'screen frames from the dash to the jab',
                          'late or lost (the dash runs out first)', n)
        return r.true(n is not None and n <= 26 and (_ctl.get('bh') is None or n < _ctl['bh'] - 5),
                      'screen frames from the dash to the jab', f'about 22 (original {_ctl.get("bh")})', n)
    s.check('jab', jab)


# --- stamina --------------------------------------------------------------------
@test('stamina', 'stamina.ryu=64 doubles the damage Ryu takes', features=['stamina.ryu=64'],
      original=True)
def _(s):
    s.close_in(80)
    s.watch('w', hp=s.pt[1].health)
    s.p1.press('HP', frames=2)
    s.wait(40)
    s.unwatch('w')
    lo, hi = (13, 13) if s.original else (25, 26)
    s.check('damage', lambda r: r.between((r.drops('w', 'hp') or [None])[0], lo, hi,
                                          "Ryu's HP on Ryu (13 at 100%)"))


# --- short_jump -----------------------------------------------------------------
@test('short_jump', 'a tapped up jumps lower than a held one', features=['short_jump.ryu'],
      original=True)
def _(s):
    s.watch('w', y=s.pt[0].y, act=s.pt[0].act)
    s.p1.seq([(8, [], 1), (5, [], 1)])         # tap
    s.until(f'{s.pt[0].y}>1', 30, 'airborne')
    s.until(f'{s.pt[0].y}<=0.01', 120, 'landed')
    s.wait(10)
    s.p1.seq([(8, [], 20), (5, [], 1)])        # hold
    s.wait(90)
    s.unwatch('w')

    def heights(r):
        p = r.peaks('w', 'y', 5)
        if len(p) < 2:
            return r.true(False, 'two jumps', 'two peaks', p)
        if s.original:
            return r.true(p[0] > 0.9 * p[1], 'tapped jump height', f'the same as held ({p[1]:.0f})',
                          f'{p[0]:.0f}')
        return r.true(p[0] < 0.7 * p[1], 'tapped jump height', f'< 70% of held ({p[1]:.0f})', f'{p[0]:.0f}')
    s.check('height', heights)


# --- extra_jump, extra_jump_count -----------------------------------------------
def jumps(s, n):
    s.watch('w', y=s.pt[0].y, act=s.pt[0].act)
    s.p1.jump(8)
    for _ in range(n - 1):
        s.wait(18)
        s.p1.jump(8)
    s.until(f'{s.pt[0].y}<=0.01', 200, 'landed')
    s.wait(5)
    s.unwatch('w')


@test('extra_jump', 'Ryu double jumps', features=['extra_jump.ryu'], original=True)
def _(s):
    jumps(s, 2)
    want = 1 if s.original else 2
    s.check('jumps', lambda r: r.eq(len(r.peaks('w', 'y', 5)), want, 'tops of jumps before landing'))


@test('extra_jump_count', 'with extra_jump_count.ryu=3 Ryu triple jumps',
      features=['extra_jump.ryu', 'extra_jump_count.ryu=3'], original=True)
def _(s):
    jumps(s, 3)
    want = 2 if s.original else 3
    s.check('jumps', lambda r: r.eq(len(r.peaks('w', 'y', 5)), want, 'tops of jumps before landing'))


# --- wall_jump ------------------------------------------------------------------
@test('wall_jump', 'Ryu kicks off the wall and rises again', features=['wall_jump.ryu'], timeout=900,
      original=True)
def _(s):
    s.p1.hold(4)
    s.wait(150)                                  # back into the corner
    s.p1.release()
    s.watch('w', y=s.pt[0].y, x=s.pt[0].x, act=s.pt[0].act, wall=s.pt[0].wall_flag)
    s.p1.jump(7)
    s.wait(10)
    s.p1.seq([(9, [], 4), (5, [], 1)])           # away from the wall
    s.until(f'{s.pt[0].y}<=0.01', 200, 'landed')
    s.unwatch('w')
    # The kick comes while he is still rising, so it shows as the wall jump's action
    # 0x19 (tools/wall_jump.py), not as a second top (one top, at y 466).
    seen = lambda r: 0x19 in r.values('w', 'act')
    if s.original:
        s.check('no wall jump', lambda r: r.true(not seen(r), 'action', 'never the wall jump (0x19)', acts_hex(r)))
    else:
        s.check('wall jump', lambda r: r.true(seen(r), 'action', 'the wall jump (0x19)', acts_hex(r)))


# --- flight and its options -----------------------------------------------------
def fly(s, frames=60, hold=6):
    s.watch('w', fly=s.pt[0].fly, act=s.pt[0].act, x=s.pt[0].x, y=s.pt[0].y)
    s.p1.motion('214', 'LK', 'HK')
    s.mark('cmd')
    s.until(f'{s.pt[0].act}==0x18', 90, 'flying')
    s.mark('flying')
    s.wait(20)
    s.p1.hold(hold)
    s.mark('hold')
    s.wait(frames)
    s.mark('stop')
    s.p1.release()


@test('flight', 'qcb+LK+HK starts flight; the command again ends it', features=['flight.ryu'],
      original=True)
def _(s):
    if s.original:
        s.watch('w', fly=s.pt[0].fly, act=s.pt[0].act)
        s.p1.motion('214', 'LK', 'HK')
        s.wait(60)
        s.unwatch('w')
        s.check('no flight', lambda r: r.true(0x18 not in r.values('w', 'act'), "Ryu's action",
                                              'never flight (0x18)', acts_hex(r)))
        return
    fly(s, 20, 5)
    s.p1.motion('214', 'LK', 'HK')
    s.wait(40)
    s.unwatch('w')
    s.check('flew', lambda r: r.true(any(r.values('w', 'fly')), '+0x201', 'set while flying',
                                     r.values('w', 'fly')))
    s.check('ended by the command', lambda r: r.eq(r.values('w', 'fly')[-1], 0, '+0x201 at the end'))


def fly_try(s, motion, tag):
    """One try at the flight command; the action and the flying flag 60 frames on."""
    s.neutral(60)
    s.watch(tag, fly=s.pt[0].fly, act=s.pt[0].act)
    s.p1.motion(motion, 'LK', 'HK')
    s.wait(60)
    s.unwatch(tag)


def flew(r, tag):
    return any(r.values(tag, 'fly')) and 0x18 in r.values(tag, 'act')


@test('flight_command', 'start command: Ryu on 3 (half circle back + LK+HK) starts and ends flight; '
      'quarter circle back + LK+HK no longer flies', features=['quick_training', 'flight.ryu',
                                                               'flight_command.ryu=3'], timeout=3000)
def _(s):
    fly_try(s, '214', 'old')
    s.until(f'{s.pt[0].y}<=0.01 and {s.pt[0].act}<=1', 300, 'back on the ground, standing')
    fly_try(s, '63214', 'new')
    s.watch('end', fly=s.pt[0].fly)
    s.p1.motion('63214', 'LK', 'HK')
    s.wait(40)
    s.unwatch('end')
    s.check('values', lambda r: r.say(
        f"quarter circle back + LK+HK: {'flew' if flew(r, 'old') else 'no flight'}; half circle back + LK+HK: "
        f"{'flew' if flew(r, 'new') else 'no flight'}, then again: +0x201 {r.values('end', 'fly')[-1]}") or True)
    s.check('the old command no longer flies', lambda r: r.true(not flew(r, 'old'), 'flight', 'none', flew(r, 'old')))
    s.check('the chosen command starts flight', lambda r: r.true(flew(r, 'new'), 'flight', 'on', flew(r, 'new')))
    s.check('the chosen command ends it', lambda r: r.eq(r.values('end', 'fly')[-1], 0, '+0x201 at the end'))


@test('flight_command', 'start command: Ryu on 0 keeps quarter circle back + LK+HK',
      features=['quick_training', 'flight.ryu', 'flight_command.ryu=0'], timeout=3000)
def _(s):
    fly_try(s, '214', 'old')
    s.check('quarter circle back + LK+HK flies', lambda r: r.true(flew(r, 'old'), 'flight', 'on', flew(r, 'old')))


@test('flight_command', "Speed-Up keeps quarter circle back + LK+HK when Flight is on another command (Cable on 8)",
      features=['quick_training', 'speed_up.cable', 'flight.cable', 'flight_command.cable=8'],
      p1='cable+ken+akuma', isolate=True, timeout=3000)
def _(s):
    try_speed(s, '214', ('LK', 'HK'), 'q')
    s.check('values', lambda r: r.say(f"quarter circle back + LK+HK: {'sped up' if sped(r, 'q') else 'not sped up'}, "
                                      f"bars {r['q0.bars']} -> {r['q1.bars']}") or True)
    s.check('Speed-Up starts', lambda r: r.true(sped(r, 'q'), 'Speed-Up', 'on', sped(r, 'q')))


@test('flight_command', "Speed-Up moves to back, down, down-back + LK+HK when Flight is on half circle back "
      "+ LK+HK, which holds its quarter circle back (Cable on 3)",
      features=['quick_training', 'speed_up.cable', 'flight.cable', 'flight_command.cable=3'],
      p1='cable+ken+akuma', isolate=True, timeout=3000)
def _(s):
    try_speed(s, '421', ('LK', 'HK'), 'r')
    s.check('values', lambda r: r.say(f"back, down, down-back + LK+HK: {'sped up' if sped(r, 'r') else 'not sped up'}, "
                                      f"bars {r['r0.bars']} -> {r['r1.bars']}") or True)
    s.check('Speed-Up starts', lambda r: r.true(sped(r, 'r'), 'Speed-Up', 'on', sped(r, 'r')))


@test('flight_time', 'flight_time.ryu=120 ends the flight after about 95 screen frames',
      features=['flight.ryu', 'flight_time.ryu=120'], original=True, timeout=2400)
def _(s):
    s.watch('w', fly=s.pt[0].fly, act=s.pt[0].act)
    s.p1.motion('214', 'LK', 'HK')
    s.wait(900)
    s.unwatch('w')

    def length(r):
        on = r.first('w', 'fly', lambda v: v != 0)
        off = on and r.first('w', 'fly', lambda v: v == 0, on)
        n = off - on if on and off else None
        if s.original:
            return r.true(n is None or n > 130, 'screen frames flying with the default time',
                          'well over 95', n)
        return r.between(n, 80, 110, 'screen frames flying (120 logic frames)')
    s.check('time', length)


@test('flight_speed', 'flight_speed.ryu=1000 flies faster than the default (600)',
      features=['flight.ryu', 'flight_speed.ryu=1000'], original=True)
def _(s):
    fly(s, frames=30)
    s.unwatch('w')

    def speed(r):
        a, b = r.marks.get('hold'), r.marks.get('stop')
        xs = [(v, d['x']) for v, _, d in r.watches.get('w', []) if a and b and a[0] + 5 <= v <= b[0]]
        sp = abs(xs[-1][1] - xs[0][1]) / (xs[-1][0] - xs[0][0]) if len(xs) > 1 else None
        if s.original:
            _ctl['fly'] = sp
            return r.ge(sp, 3, 'flying speed (per screen frame) at the default')
        return r.ge(sp, 1.4 * (_ctl.get('fly') or 99), 'flying speed, 1.4 x the default')
    s.check('speed', speed)


def rise_frames(r):
    """Screen frames the takeoff rises: from the first flight frame (0x18), while y
    still goes up. Ryu (flight.ryu): the default takeoff rises
    8 screen frames (y 36 -> 60); instant sits at y 34 from the first frame (0)."""
    ys = [d['y'] for _, _, d in r.watches.get('w', []) if d['act'] == 0x18]
    n = 0
    while n + 1 < len(ys) and ys[n + 1] > ys[n]:
        n += 1
    return n


@test('flight_takeoff', 'flight_takeoff.ryu=instant flies at once',
      features=['flight.ryu', 'flight_takeoff.ryu=instant'], original=True)
def _(s):
    # The command is marked after its inputs, when flight (0x18) has already begun on
    # both builds, so the takeoff shows as the rise, not as a delay before 0x18.
    fly(s, 10)
    s.unwatch('w')

    def quick(r):
        n = rise_frames(r)
        if s.original:
            return r.ge(n, 5, 'screen frames the default takeoff rises (8 measured)')
        return r.le(n, 1, 'screen frames the takeoff rises (instant: 0 measured)')
    s.check('takeoff', quick)


# --- universal_cancel -----------------------------------------------------------
def meter_total(s, side=0):
    return f'({s.bars(side)}*144+{s.fill(side)})'


def uc(s, buttons):
    s.meter(0, bars=2)
    s.watch('w', act=s.pt[0].act, m=meter_total(s))
    s.p1.press('HP', frames=2)                  # whiffed at the start distance
    s.mark('hp')
    s.wait(5)
    s.p1.press(*buttons, frames=2)
    s.wait(60)
    s.unwatch('w')

    def cancelled(r):
        h = r.marks.get('hp')
        free = r.first('w', 'act', lambda a: a <= 1, h and h[0] + 2)
        n = free - h[0] if free and h else None
        m = [x for x in r.values('w', 'm') if x is not None]
        # spent: the biggest fall (the whiffed HP itself builds meter: +8)
        spent = max((m[i] - min(m[i:]) for i in range(len(m))), default=None)
        if s.original:
            _ctl['hp'] = n
            return r.eq(spent, 0, 'meter spent (no cancel)') and r.ge(n, 15, 'heavy punch to free (whole)')
        return (r.between(spent, 60, 80, 'meter spent (half a bar = 72)')
                and r.le(n, (_ctl.get('hp') or 0) - 8, 'heavy punch to free, at least 8 sooner than whole'))
    s.check('cancel', cancelled)


@test('universal_cancel', 'LP+HK cancels a normal for half a bar', features=['universal_cancel.ryu'],
      original=True)
def _(s):
    uc(s, ['LP', 'HK'])


@test('universal_cancel_pp', 'LP+HP also cancels with the option',
      features=['universal_cancel.ryu', 'universal_cancel_pp'], original=True)
def _(s):
    uc(s, ['LP', 'HP'])


# --- speed_up and its options ---------------------------------------------------
def speed_up_cmd(s):
    s.p1.motion('421', 'LK', 'HK')               # Ryu's command: back, down, down-back + LK+HK


def walk_speed(s, tag):
    # Back at the start places first: the screen edge (x -356 with side 2 at 213)
    # stops a second walk back after about 30 units.
    s.place(-213.0, 213.0)
    s.wait(10)
    s.watch(tag, x=s.pt[0].x)
    s.p1.hold(4)                                 # back: away, so nothing is in the way
    s.wait(20)
    s.p1.release()
    s.unwatch(tag)


def speed_of(r, tag):
    xs = r.col(tag, 'x')
    return abs(xs[-1][1] - xs[0][1]) / max(1, xs[-1][0] - xs[0][0]) if len(xs) > 1 else None


def airtime(s, tag):
    """Screen frames airborne in one jump, from the start place."""
    s.place(-213.0, 213.0)
    s.wait(10)
    s.watch(tag, y=s.pt[0].y)
    s.p1.jump(8)
    s.until(f'{s.pt[0].y}>1', 30, 'up')
    s.until(f'{s.pt[0].y}<=0.01', 200, 'down')
    s.wait(3)
    s.unwatch(tag)


def air_frames(r, tag):
    rows = [v for v, _, d in r.watches.get(tag, []) if d['y'] > 0.01]
    return rows[-1] - rows[0] if rows else None


@test('speed_up', 'Ryu speeds up for a bar: his jump is quicker', features=['speed_up.ryu'], original=True)
def _(s):
    # Sped up, his walk is only 1.06 x faster (6.14 a screen frame against 5.81)
    # and his jump clearly quicker; Juggernaut's walk not at all
    # (test_mayhem_chars.py). So the jump shows it.
    s.meter(0, bars=3)
    airtime(s, 'before')
    speed_up_cmd(s)
    s.wait(80)
    s.snap('t', bars=s.bars(0), timer=s.pt[0].speed_up_timer)
    airtime(s, 'after')
    if s.original:
        s.check('nothing', lambda r: r.eq(r['t.bars'], 3, 'bars (no Speed-Up)'))
        return
    s.check('bar spent', lambda r: r.eq(r['t.bars'], 2, 'bars (from 3)'))
    s.check('timer', lambda r: r.ge(r['t.timer'], 1, 'speed-up timer'))
    s.check('quicker jump', lambda r: r.le(air_frames(r, 'after'), (air_frames(r, 'before') or 0) - 3,
                                           'screen frames airborne after, 3 fewer than before'))


@test('speed_up_pause', 'with the pause option Ryu stands still after the flash',
      features=['speed_up.ryu', 'speed_up_pause'], original=True)
def _(s):
    s.meter(0, bars=3)
    s.watch('w', stop=s.pt[0].hitstop, timer=s.pt[0].speed_up_timer)
    speed_up_cmd(s)
    s.wait(120)
    s.unwatch('w')
    s.check('sped up', lambda r: r.ge(max(r.values('w', 'timer') or [0]), 1, 'speed-up timer'))
    if s.original:
        s.check('no pause', lambda r: r.le(max(r.values('w', 'stop') or [0]), 2, "Ryu's hitstop"))
    else:
        s.check('pause', lambda r: r.ge(max(r.values('w', 'stop') or [0]), 15, "Ryu's hitstop (20)"))


@test('speed_up_ground_only', 'ground only: the command does nothing in the air',
      features=['speed_up.ryu', 'speed_up_ground_only'], original=True)
def _(s):
    s.meter(0, bars=3)
    s.p1.jump(8)
    s.wait(8)
    speed_up_cmd(s)
    s.wait(80)
    s.snap('t', bars=s.bars(0), timer=s.pt[0].speed_up_timer)
    if s.original:
        s.check('works in the air', lambda r: r.ge(r['t.timer'], 1, 'speed-up timer'))
    else:
        s.check('no speed-up', lambda r: r.eq(r['t.timer'], 0, 'speed-up timer'))
        s.check('no bar spent', lambda r: r.eq(r['t.bars'], 3, 'bars'))


@test('speed_up_ground_only', 'ground only: on the ground it still works',
      features=['speed_up.ryu', 'speed_up_ground_only'])
def _(s):
    s.meter(0, bars=3)
    speed_up_cmd(s)
    s.wait(80)
    s.snap('t', bars=s.bars(0), timer=s.pt[0].speed_up_timer)
    s.check('sped up', lambda r: r.ge(r['t.timer'], 1, 'speed-up timer'))


def try_speed(s, motion, buttons, tag):
    """One try at Speed-Up from 3 bars: the timer and the bars around it."""
    s.meter(0, bars=3)
    s.until(f'{s.pt[0].speed_up_timer}==0', 600, 'no speed-up running')
    s.neutral(300)
    s.snap(f'{tag}0', bars=s.bars(0))
    s.watch(tag, t=s.pt[0].speed_up_timer)
    s.p1.motion(motion, *buttons)
    s.wait(90)
    s.unwatch(tag)
    s.snap(f'{tag}1', bars=s.bars(0))


def sped(r, tag):
    """Started: the timer came on and a bar was spent."""
    on = max(((x['t'] or 0) for _, _, x in r.watches.get(tag, [])), default=0) > 0
    return on and r[tag + '1.bars'] < r[tag + '0.bars']


@test('speed_up_command', 'start command: Ryu on 3 (half circle back + LK+HK); his default no longer starts it',
      features=['quick_training', 'speed_up.ryu', 'speed_up_command.ryu=3'], isolate=True, timeout=3000)
def _(s):
    try_speed(s, '63214', ('LK', 'HK'), 'new')
    try_speed(s, '421', ('LK', 'HK'), 'old')
    s.check('values', lambda r: r.say(
        f"half circle back + LK+HK: {'sped up' if sped(r, 'new') else 'not sped up'}, "
        f"bars {r['new0.bars']} -> {r['new1.bars']}; back, down, down-back + LK+HK: "
        f"{'sped up' if sped(r, 'old') else 'not sped up'}, bars {r['old0.bars']} -> {r['old1.bars']}") or True)
    s.check('the chosen command starts it', lambda r: r.true(sped(r, 'new'), 'Speed-Up', 'on', sped(r, 'new')))
    s.check('the default no longer does', lambda r: r.true(not sped(r, 'old'), 'Speed-Up', 'off', sped(r, 'old')))


@test('speed_up_command', 'start command: Ryu on 0 keeps his default (back, down, down-back + LK+HK)',
      features=['quick_training', 'speed_up.ryu', 'speed_up_command.ryu=0'], isolate=True, timeout=3000)
def _(s):
    try_speed(s, '421', ('LK', 'HK'), 'old')
    s.check('his default starts it', lambda r: r.true(sped(r, 'old'), 'Speed-Up', 'on', sped(r, 'old')))


# --- custom_combo_shadows -------------------------------------------------------
@test('custom_combo_shadows', 'three shadows: one heavy punch hits four times',
      features=['custom_combo', 'custom_combo_shadows.ryu=3'], original=True)
def _(s):
    slot = (0x8C268340 >> 10) & 7
    cc = f'u16(0x{s.sym("custom_combo.state") + slot * 8:08X})'
    s.meter(0, bars=3)
    s.p1.motion('63214', 'LP', 'HP')
    s.until(f'{cc}>0', 120, 'Custom Combo on')
    s.neutral(240)
    s.close_in(80)
    s.watch('w', hp=s.pt[1].health)
    s.p1.press('HP', frames=3)
    s.wait(90)
    s.unwatch('w')
    def hits(r):
        n = len(r.drops('w', 'hp'))
        if s.original:
            _ctl['cc_hits'] = n
            return r.le(n, 3, 'hits without the shadow setting')
        return r.true(n == 4 and n > (_ctl.get('cc_hits') or 0), 'hits (Ryu + 3 shadows)',
                      f'4 (without the setting: {_ctl.get("cc_hits")})', n)
    s.check('hits', hits)


# --- ground_combos --------------------------------------------------------------
@test('ground_combos', "Ryu's standing LP weighs 1 (+0-2) toward the dizzy",
      features=['ground_combos.ryu'], original=True)
def _(s):
    s.close_in(80)
    s.watch('w', stun=s.pt[1].stun, hp=s.pt[1].health)
    s.p1.press('LP', frames=2)
    s.wait(40)
    s.unwatch('w')
    lo, hi = (4, 6) if s.original else (1, 3)
    s.check('hit', lambda r: r.true(bool(r.drops('w', 'hp')), 'damage', 'the jab hits', None))
    s.check('weight', lambda r: r.between((r.drops('w', 'stun') or [None])[0], lo, hi,
                                          'dizzy taken by one standing LP'))


# --- armor ----------------------------------------------------------------------
# Super Armor: on the ground a hit doesn't stagger (until the hits add up); none in
# the air. Hyper Armor: no hit staggers, anywhere, and blocking still works. Heavy
# Armor: Hyper Armor, but no block. Side 2 (Ryu) has it.
HYPER, HEAVY = ['armor.ryu', 'armor_type.ryu=hyper'], ['armor.ryu', 'armor_type.ryu=heavy']


def ground_jab(s):
    s.close_in(80)
    s.watch('w', act=s.pt[1].act, hp=s.pt[1].health)
    s.p1.press('LP', frames=2)
    s.wait(30)
    s.unwatch('w')


def staggered(r):
    return any(a > 1 for a in r.values('w', 'act'))


def ground_check(s):
    s.check('hit', lambda r: r.true(bool(r.drops('w', 'hp')), 'damage to side 2', 'the jab hits', None))
    if s.original:
        s.check('staggers', lambda r: r.true(staggered(r), "side 2's action", 'a hit reaction',
                                             acts_hex(r)))
    else:
        s.check('no stagger', lambda r: r.true(not staggered(r), "side 2's action", 'stays standing (0/1)',
                                               acts_hex(r)))


def air_hit(s):
    s.close_in(80)
    s.watch('w', act=s.pt[1].act, hp=s.pt[1].health, y=s.pt[1].y)
    s.p1.jump(8)
    s.p2.jump(8)
    s.wait(12)
    s.p1.press('HK', frames=2)                   # both rising: side 1's jumping HK
    s.wait(60)
    s.unwatch('w')


def air_reaction(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    hit = next((i for i in range(1, len(rows)) if rows[i]['hp'] < rows[i - 1]['hp']), None)
    if hit is None:
        return None
    return [hex(d['act']) for d in rows[hit:hit + 6]]


def air_check(s):
    if s.original:
        s.check('staggers', lambda r: r.true(
            air_reaction(r) is not None and any(a not in ('0x3', '0x4') for a in air_reaction(r)),
            "side 2's action after the air hit", 'a hit reaction', air_reaction(r)))
    else:
        s.check('no stagger', lambda r: r.true(
            air_reaction(r) is not None and all(a in ('0x3', '0x4') for a in air_reaction(r)),
            "side 2's action after the air hit", 'still jumping (0x3/0x4)', air_reaction(r)))


def guard_jab(s):
    """Side 2 holds down-back from the start (down-back: with no guard he crouches rather
    than walk away); side 1 jabs. guard_cnt (+0x211) counts blocks."""
    s.close_in(80)
    s.p2.guard('crouch')
    s.wait(10)
    s.watch('w', act=s.pt[1].act, hp=s.pt[1].health, g=s.pt[1].field(0x211))
    s.p1.press('LP', frames=2)
    s.wait(30)
    s.unwatch('w')
    s.p2.release()


def blocks(s):
    s.check('blocked', lambda r: r.true(any(g > 0 for g in r.values('w', 'g')) and not r.drops('w', 'hp'),
                                        "side 2's guard count (+0x211) and health", 'a block, no damage',
                                        (max(r.values('w', 'g') or [0]), acts_hex(r))))


@test('armor', "Super Armor: a jab doesn't stagger Ryu on the ground", features=['armor.ryu'],
      original=True)
def _(s):
    ground_jab(s)
    ground_check(s)


@test('armor', 'Super Armor does nothing in the air', features=['armor.ryu'])
def _(s):
    air_hit(s)
    s.check('staggers in the air', lambda r: r.true(
        air_reaction(r) is not None and any(a not in ('0x3', '0x4') for a in air_reaction(r)),
        "side 2's action after the air hit", 'a hit reaction', air_reaction(r)))


@test('armor', "Hyper Armor: a jab doesn't stagger Ryu on the ground", features=HYPER, original=True)
def _(s):
    ground_jab(s)
    ground_check(s)


@test('armor', 'Hyper Armor holds in the air too', features=HYPER, original=True)
def _(s):
    air_hit(s)
    air_check(s)


@test('armor', 'Hyper Armor: Ryu still blocks', features=HYPER, original=True)
def _(s):
    guard_jab(s)
    blocks(s)


@test('armor', 'Heavy Armor holds in the air too', features=HEAVY, original=True)
def _(s):
    air_hit(s)
    air_check(s)


@test('armor', "Heavy Armor: Ryu can't block, the jab is taken with no stagger", features=HEAVY, original=True)
def _(s):
    guard_jab(s)
    if s.original:
        blocks(s)
    else:
        s.check('no block', lambda r: r.true(not any(g > 0 for g in r.values('w', 'g')),
                                             "side 2's guard count (+0x211)", '0: no block', max(r.values('w', 'g') or [0])))
        s.check('hit', lambda r: r.true(bool(r.drops('w', 'hp')), 'damage to side 2', 'the jab hits', acts_hex(r)))
        s.check('no stagger', lambda r: r.true(set(r.values('w', 'act')) <= {5, 6}, "side 2's action",
                                               'crouching down or crouching (0x5/0x6): no guard (0x12), no hit reaction',
                                               acts_hex(r)))


# --- parry ----------------------------------------------------------------------
@test('parry', 'tapping forward as a jab comes parries it (no damage)', features=['parry.ryu'],
      original=True)
def _(s):
    s.close_in(80)
    s.watch('w', hp=s.pt[1].health, act=s.pt[1].act)
    s.p1.seq([(5, ['LP'], 2)], wait=False)
    s.p2.seq([(6, [], 2), (5, [], 1)])
    s.wait(40)
    s.unwatch('w')
    if s.original:
        s.check('the jab hits', lambda r: r.true(bool(r.drops('w', 'hp')), 'damage to side 2', 'some',
                                                 None))
    else:
        s.check('parried', lambda r: r.eq(r.drops('w', 'hp'), [], 'damage to side 2'))


# --- true_reversal --------------------------------------------------------------
GETUP = 23          # screen frames in action 17 (get-up) after Ryu's sweep, measured


@test('true_reversal', 'a Shoryuken input in the get-up comes out on the first free frame',
      original=True)
def _(s):
    s.close_in(80)
    s.p2.seq([(2, ['HK'], 3), (5, [], 1)])      # side 2 sweeps side 1
    s.until(f'{s.pt[0].health}<144', 40, 'the sweep hits')
    s.watch('w', act=s.pt[0].act, y=s.pt[0].y)
    s.until(f'{s.pt[0].act}==17', 120, 'side 1 getting up')
    s.wait(GETUP - 8)
    s.p1.motion('623', 'LP', step=1, hold=2)     # LP 3-4 frames before the get-up ends
    s.p1.release()
    s.wait(60)
    s.unwatch('w')

    def first_free(r):
        acts = r.values('w', 'act')
        if 17 not in acts:
            return None
        rest = acts[len(acts) - acts[::-1].index(17):]
        return rest[0] if rest else None

    if s.original:
        s.check('lost', lambda r: r.true(first_free(r) is not None and first_free(r) != 0x15,
                                         'first action after the get-up', 'not the Shoryuken (lost)',
                                         first_free(r)))
    else:
        s.check('reversal', lambda r: r.eq(first_free(r), 0x15, 'first action after the get-up'))


# --- samurai_teleport -----------------------------------------------------------
@test('samurai_teleport', 'with lightning on, forward, down, down-forward + LK teleports',
      p1='silver_samurai+ken+akuma', timeout=1200, original=True)
def _(s):
    s.p1.motion('214', 'LP')                      # Toki-Rai: lightning element
    s.wait(120)
    s.neutral(300)
    s.snap('before', x=s.pt[0].x, opp=s.pt[1].x)
    s.watch('w', act=s.pt[0].act, x=s.pt[0].x)
    s.p1.motion('623', 'LK')
    s.wait(80)
    s.unwatch('w')
    s.snap('after', x=s.pt[0].x, opp=s.pt[1].x)

    def moved(r):
        if r['after.x'] is None or r['before.x'] is None:
            return r.true(False, 'positions', 'measured', None)
        gap = abs(r['after.x'] - r['after.opp'])
        if s.original:
            return r.true(gap > 250, 'distance to side 2 after', 'still far (no teleport)', f'{gap:.0f}')
        return r.true(gap < 150, 'distance to side 2 after', '< 150 (he formed again over them)',
                      f'{gap:.0f}')
    s.check('teleport', moved)


# --- tac ------------------------------------------------------------------------
@test('tac', 'LP+LK while an air attack has side 2 in hitstun tags Ken in, in the air',
      isolate=True, original=True)
def _(s):
    s.close_in(80)
    s.watch('w', ract=s.c[0].act, ry=s.c[0].y, kact=s.c[2].act, ken=s.c[2].be, ostop=s.pt[1].hitstop)
    s.p1.jump(8)                                   # straight up: a forward jump crosses over
    s.wait(16)                                     # past the top of the jump
    s.until(f'{s.c[0].y}<200', 40, 'Ryu coming down')
    s.p1.press('HK', frames=2)                     # jump-in kick
    s.until(f'{s.pt[1].hitstop}>0', 30, 'the kick hits')
    for _ in range(8):                             # tag while side 2 is in hitstun
        s.p1.press('LP', 'LK', frames=1)
        s.wait(1)
    s.wait(90)
    s.unwatch('w')

    def tag_height(r):
        rows = [(d['ract'], d['ry']) for _, _, d in r.watches.get('w', [])]
        return next((y for a, y in rows if a == 0x1C), None)
    if s.original:
        s.check('no air tag', lambda r: r.true(tag_height(r) is None or tag_height(r) <= 1,
                                               "Ryu's height when a tag starts", 'none in the air',
                                               tag_height(r)))
    else:
        s.check('Ken came in', lambda r: r.true(28 in r.values('w', 'kact'), "Ken's action", 'tag in (28)',
                                                r.values('w', 'kact')))
        s.check('from the air', lambda r: r.true(tag_height(r) is not None and tag_height(r) > 10,
                                                 "Ryu's height when the tag starts (0x1C)", '> 10',
                                                 tag_height(r)))


manual('magic_rom', 'air down+LK is a dive kick; jumping MP and MK stun 20 frames',
       'Needs a jumping opponent hit in the air to measure the air hitstun and the dive kick\'s '
       'downward knock; the air dash part is automated.')
