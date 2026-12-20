"""Tea Bag Balance (tools/teabag.py): crouching over a knocked-down opponent.

Ryu sweeps Ryu and, as soon as he is free, crouches twice while the other is down. Each crouch gives the
side on the floor 9 of a bar's 144, and half a second after the last one the tea-bagging
side's VERY GOOD shows (teabag.state +22, the word the tea bag started). A crouch with the
opponent standing gives nothing.

  python tools/autotest/run.py --file teabag
"""
from dsl import test

GAUGE = 9                        # tools/teabag.py
STANCE_DOWN, N_GET_UP = 3, 17


def down(s):
    return f'({s.pt[1].stance}=={STANCE_DOWN} or ({s.pt[1].r1}==0 and {s.pt[1].act}=={N_GET_UP}))'


def bag(s, n):
    """n crouches from standing: down for 5 frames, then up for 5."""
    for _ in range(n):
        s.p1.press(frames=5, d=2)
        s.p1.press(frames=5, d=5)


@test('teabag', 'two tea bags on a knocked-down opponent: meter, then VERY GOOD',
      features=['quick_training', 'teabag'], p1='ryu+ken+akuma', p2='ryu+ken+akuma')
def _(s):
    s.neutral()
    s.place(200.0, 290.0)
    s.wait(10)
    s.p1.press('HK', frames=3, d=2)            # the sweep
    s.until(f'{s.pt[1].stance}=={STANCE_DOWN}', 120, 'swept')
    s.meter(1, bars=0, fill=0)
    s.until(f'{s.pt[0].act}<=1', 60, 'the sweeper free')
    s.snap('before', fill=s.fill(1), down=down(s), dist=s.dist())
    word = s.sym('teabag.state') + 22
    s.watch('w', word=f'u8(0x{word:08X})')
    bag(s, 2)
    s.snap('after', fill=s.fill(1))
    s.wait(60)
    s.unwatch('w')
    s.check('the opponent was down and in reach when the tea bags began',
            lambda r: r.true(bool(r['before.down']) and r['before.dist'] < 144, 'opponent',
                             'down or getting up, under 144 away', (r['before.down'], r['before.dist'])))
    s.check(f'each tea bag gives the side on the floor {GAUGE}',
            lambda r: r.eq(r['after.fill'] - r['before.fill'], 2 * GAUGE, 'meter gained'))
    s.check('VERY GOOD shows after the last tea bag',
            lambda r: r.true(1 in r.values('w', 'word'), 'the tea bag\'s word', 'shown', 'never'))


@test('teabag', 'a crouch next to a standing opponent gives nothing',
      features=['quick_training', 'teabag'], p1='ryu+ken+akuma', p2='ryu+ken+akuma')
def _(s):
    s.neutral()
    s.place(200.0, 280.0)
    s.wait(10)
    s.meter(1, bars=0, fill=0)
    s.snap('before', fill=s.fill(1))
    bag(s, 2)
    s.wait(60)
    s.snap('after', fill=s.fill(1))
    s.check('no meter', lambda r: r.eq(r['after.fill'], r['before.fill'], 'meter'))
