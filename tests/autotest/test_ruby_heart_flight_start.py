"""Ruby Heart's flights turned with Start held (patches/ruby_heart_flight_start.patch).

Schwarzaile (↓↘→ + P) and her hyper flight (↓↘→ + P+P) turn when a punch is held mid-flight, the
way the stick points. Each test flies forward, then turns up-forward by tapping LP with ↗ held, once
without Start and once with Start held (LK held too, so the Dreamcast's pause doesn't start).
A turn takes a new punch press, from the flight's timer (+0x1C) at 22 on. With the fix both
turns rise as fast and the turn's index (+0x23) is the stick's, 9.
Without it the held Start sends the turn past the end of its table.

  python tools/autotest/run.py --file ruby_heart_flight_start
"""
from dsl import test

FLY = 2                     # routine_2 of both flights while they fly
UP_FORWARD = 9              # the stick's index for ↗
TURN_AT = 22                # the flight's timer (+0x1C) from which a punch turns it


def fly_and_turn(s, name, start, hyper):
    s.neutral()
    s.place(150.0, 700.0)
    s.wait(10)
    if hyper:
        s.meter(0, bars=3)
        s.p1.motion('236', 'LP', 'HP')
    else:
        s.p1.motion('236', 'LP')
    s.until(f'{s.pt[0].r2}=={FLY}', 200, f'{name}: flying')
    s.until(f'{s.pt[0].field(0x1C, "s16")}<={TURN_AT}', 60, f'{name}: past the flight\'s first frames')
    held = ['LK', 'START'] if start else []
    s.p1.hold(5, *held)                     # Start pressed with LK held: no pause
    s.wait(2)
    s.snap(f'{name}0', y=s.pt[0].y)
    s.watch(name, y=s.pt[0].y, turn=s.pt[0].field(0x23))
    s.p1.seq([(UP_FORWARD, ['LP', *held], 2), (UP_FORWARD, held, 2)] * 3)   # LP tapped: a turn takes a new press
    s.wait(12)
    s.unwatch(name)
    s.p1.release()
    s.wait(120)


def climb(r, name):
    """The most the flight rises in one frame, after the turn."""
    ys = r.values(name, 'y')
    return max([b - a for a, b in zip(ys, ys[1:])] + [0])

for hyper, what in ((False, 'Schwarzaile'), (True, 'the hyper flight')):
    @test('ruby_heart_flight_start', f'{what}: a turn with Start held climbs like one without',
          features=['quick_training', 'ruby_heart_flight_start'],
          p1='ruby_heart+ken+akuma', p2='ryu+ken+akuma')
    def _(s, hyper=hyper):
        fly_and_turn(s, 'plain', False, hyper)
        fly_and_turn(s, 'start', True, hyper)
        s.check('the plain turn climbs', lambda r: r.ge(climb(r, 'plain'), 10, 'units a frame'))
        s.check('the turn with Start held climbs as fast',
                lambda r: r.between(climb(r, 'start'), climb(r, 'plain') - 1, climb(r, 'plain') + 1,
                                    'units a frame'))
        s.check('the turn with Start held reads the stick alone',
                lambda r: r.eq(r.values('start', 'turn')[-1], UP_FORWARD, 'turn index'))
