"""Moves the game holds and never starts, turned on: Silver Samurai's Bushin
(samurai_bushin) and Guile's sliding Sonic Hurricane (guile_sonic_slide), and the finished
version of each (samurai_bushin_shadows, guile_sonic_slide_finish). All are hyper motions
(down, down-back, back) with both buttons, on the ground.

pl_sp_type is +0x1E9 (4 = Bushin, 4 = the Sonic Hurricane), routine_3 +7, act 29 = N_SUPER.
"""
from dsl import test

SHOTS = 's16(0x8C287ACE)'                      # works in the shots' list
SAMURAI, GUILE, FOE = 'silver_samurai+ken+akuma', 'guile+ken+akuma', 'ryu+ken+akuma'


def play(s, buttons, bars=3, gap=150.0, cmd='214'):
    a, b = s.pt[0], s.pt[1]
    s.meter(0, bars=bars)
    s.close_in(gap)
    s.neutral()
    s.p1.seq([(5, [], 20)])
    s.snap('before', bars=s.bars(0), hp=b.health)
    s.watch('w', sp=a.field(0x1E9), act=a.act, r3=a.field(7), grp=a.field(0x159), no=a.field(0x158), hp=b.health)
    s.p1.motion(cmd, *buttons)


def end(s, frames):
    s.wait(frames)
    s.unwatch('w')
    s.snap('after', bars=s.bars(0), hp=s.pt[1].health)


def did(r, sp):
    return any(d['sp'] == sp and d['act'] == 29 for _, _, d in r.watches.get('w', []))


@test('samurai_bushin', 'down, down-back, back + LK+HK: Bushin, no meter', features=['samurai_bushin'],
      p1=SAMURAI, p2=FOE, original=True)
def _(s):
    play(s, ['LK', 'HK'])
    s.wait(25)
    s.shot('early')
    s.wait(40)
    s.shot('images')
    end(s, 200)

    def chk(r):
        anims = sorted({(d['grp'], d['no']) for _, _, d in r.watches['w'] if d['sp'] == 4 and d['act'] == 29})
        r.say(f'animations {anims}; bars {r["before.bars"]} -> {r["after.bars"]}; damage {r["before.hp"] - r["after.hp"]}')
        if s.original:
            return r.true(not did(r, 4), 'Bushin', 'never started', anims)
        return r.true((21, 15) in anims, 'animation', '21/15', anims) and r.eq(r['after.bars'], r['before.bars'], 'bars')
    s.check('Bushin plays', chk)


@test('samurai_bushin', 'one kick is still his element change', features=['samurai_bushin'], p1=SAMURAI, p2=FOE)
def _(s):
    play(s, ['LK'])
    end(s, 120)
    s.check('not Bushin, 1 bar spent', lambda r: r.true(not did(r, 4), 'Bushin', 'never started', sorted(set(r.values('w', 'sp'))))
            and r.eq(r['after.bars'], r['before.bars'] - 1, 'bars'))


@test('guile_sonic_slide', 'down, down-back, back + LP+HP: the sliding boom, 1 bar', features=['guile_sonic_slide'],
      p1=GUILE, p2=FOE, original=True)
def _(s):
    play(s, ['LP', 'HP'], gap=220.0)
    for k in range(6):
        s.wait(22)
        s.shot(f'slide_{k}')
    end(s, 120)

    def chk(r):
        hp = r.values('w', 'hp')
        drops = [a - b for a, b in zip(hp, hp[1:]) if a > b]
        r.say(f'hits {len(drops)} {drops}; bars {r["before.bars"]} -> {r["after.bars"]}; r3 {sorted(set(r.values("w", "r3")))}')
        if s.original:
            return r.true(not did(r, 4), 'the hyper', 'never started', drops)
        return (r.true(did(r, 4), 'Sonic Hurricane', 'started', None) and r.eq(r['after.bars'], r['before.bars'] - 1, 'bars')
                and r.ge(len(drops), 3, 'hits'))
    s.check('it slides and hits', chk)


@test('guile_sonic_slide', 'his own Sonic Hurricane is unchanged', features=['guile_sonic_slide'], p1=GUILE, p2=FOE)
def _(s):
    play(s, ['LP', 'HP'], cmd='236')
    s.wait(80)
    s.shot('own')
    end(s, 160)
    s.check('Sonic Hurricane, routine_3 0', lambda r: r.true(did(r, 4), 'Sonic Hurricane', 'started', None)
            and r.true(all(d['r3'] == 0 for _, _, d in r.watches['w'] if d['sp'] == 4 and d['act'] == 29), 'routine_3', '0', None))


@test('guile_sonic_slide_finish', 'the last hit knocks the opponent away', features=['guile_sonic_slide_finish'],
      p1=GUILE, p2=FOE)
def _(s):
    b = s.pt[1]
    s.watch('y', y=b.y, r1=b.field(5), dm=b.field(0x1D0))
    play(s, ['LP', 'HP'], gap=220.0)
    for k in range(9):
        s.wait(18)
        s.shot(f'finish_{k}')
    end(s, 100)
    s.unwatch('y')

    def chk(r):
        hp = r.values('w', 'hp')
        drops = [a - b for a, b in zip(hp, hp[1:]) if a > b]
        ys = r.values('y', 'y')
        r.say(f'hits {len(drops)} {drops}; highest the opponent went {max(ys) - ys[0]:.0f}')
        return (r.eq(r['after.bars'], r['before.bars'] - 1, 'bars') and r.ge(len(drops), 7, 'hits')
                and r.true(drops[-1] == max(drops), 'the last hit', 'the biggest', drops)
                and r.ge(max(ys) - ys[0], 20, 'knocked up'))
    s.check('it ends in a knockdown', chk)


def shadows(s, gap=120.0):
    play(s, ['LK', 'HK'], gap=gap)


@test('samurai_bushin_shadows', 'five shadows form, follow him and strike, for 1 bar',
      features=['samurai_bushin_shadows'], p1=SAMURAI, p2=FOE)
def _(s):
    shadows(s, gap=260.0)
    s.wait(50)
    s.shot('formed')
    s.wait(40)
    s.shot('closing')
    s.p1.seq([(6, [], 40), (5, [], 1)])
    s.shot('walking')
    s.wait(10)
    s.close_in(110.0)
    s.wait(45)
    s.p1.seq([(2, ['HP'], 4), (5, [], 1)])
    for k in range(6):
        s.wait(7)
        s.shot(f'strike_{k}')
    end(s, 60)

    def chk(r):
        hp = r.values('w', 'hp')
        drops = [a - b for a, b in zip(hp, hp[1:]) if a > b]
        r.say(f'hits {len(drops)} {drops}; bars {r["before.bars"]} -> {r["after.bars"]}')
        return r.ge(len(drops), 4, 'hits from one attack')
    s.check('one attack, his hit and the shadows\'', chk)


@test('samurai_bushin_shadows', 'no bar: no Bushin', features=['samurai_bushin_shadows'], p1=SAMURAI, p2=FOE)
def _(s):
    play(s, ['LK', 'HK'], bars=0)
    end(s, 90)
    s.check('never started', lambda r: r.true(not did(r, 4), 'Bushin', 'never started', None))


def images(r):
    """Screen frames from the first shadow to the last one's end (the game runs more of
    its own at turbo), and the most there were."""
    n = r.watches['n']                    # (step, game frame, values), one a change
    out = [f for _, f, d in n if d['n'] >= 1]
    gone = [f for _, f, d in n if d['n'] == 0 and out and f > out[0]]
    return (gone[-1] if gone else n[-1][1]) - out[0], max(d['n'] for _, _, d in n)


def begin(s, gap=120.0):
    s.watch('n', n=SHOTS)
    play(s, ['LK', 'HK'], gap=gap)


def finish(s, frames):
    s.wait(frames)
    s.unwatch('n')
    s.unwatch('w')
    s.snap('after', hp=s.pt[1].health, left=SHOTS)


@test('samurai_bushin_shadows', 'left alone they last 8 seconds', features=['samurai_bushin_shadows'],
      p1=SAMURAI, p2=FOE)
def _(s):
    begin(s)
    finish(s, 700)

    def chk(r):
        t, most = images(r)
        r.say(f'out for {t} frames')
        return r.eq(most, 5, 'shadows') and r.between(t, 440, 600, 'frames') and r.eq(r['after.left'], 0, 'left')
    s.check('480 frames and the stance', chk)


@test('samurai_bushin_shadows', 'hits use them up', features=['samurai_bushin_shadows'], p1=SAMURAI, p2=FOE)
def _(s):
    begin(s)
    s.wait(75)
    for _ in range(4):
        s.place(-50.0, 50.0)
        s.p1.seq([(2, ['HP'], 4), (5, [], 70)])
    finish(s, 10)

    def chk(r):
        hp = r.values('w', 'hp')
        drops = [a - b for a, b in zip(hp, hp[1:]) if a > b]
        t, _ = images(r)
        r.say(f'hits {len(drops)} {drops}; out for {t} frames')
        return r.le(t, 440, 'frames') and r.eq(r['after.left'], 0, 'left')
    s.check('heavy attacks, 16 hits', chk)


@test('samurai_bushin_shadows', 'hit out of the stance, he keeps those that formed', features=['samurai_bushin_shadows'],
      p1=SAMURAI, p2=FOE)
def _(s):
    s.watch('n', n=SHOTS)
    play(s, ['LK', 'HK'], gap=70.0)
    s.wait(14)
    s.p2.seq([(2, ['HK'], 4), (5, [], 1)])
    s.wait(40)
    s.shot('hit_out')
    s.wait(50)
    s.shot('up_again')
    finish(s, 60)
    s.check('shadows out', lambda r: r.ge(r['after.left'], 1, 'shadows after the hit'))


@test('samurai_bushin_shadows', 'they leave when he tags out', features=['samurai_bushin_shadows'], p1=SAMURAI, p2=FOE)
def _(s):
    begin(s, gap=220.0)
    s.wait(90)
    s.p1.seq([(5, ['LP', 'LK'], 5), (5, [], 1)])
    s.wait(30)
    s.shot('tagging')
    finish(s, 100)
    s.check('gone', lambda r: r.eq(r['after.left'], 0, 'shadows left'))


@test('samurai_bushin_shadows', 'on the other side, in the air, blocked', features=['samurai_bushin_shadows'],
      p1=FOE, p2=SAMURAI)
def _(s):
    a = s.pt[0]
    s.meter(1, bars=3)
    s.close_in(150.0)
    s.watch('n', n=SHOTS)
    s.watch('w', hp=a.health)
    s.p2.motion('214', 'LK', 'HK')
    s.wait(75)
    s.shot('formed_left')
    s.p2.seq([(7, [], 4), (5, [], 14), (5, ['HP'], 4), (5, [], 1)])
    for k in range(4):
        s.wait(9)
        s.shot(f'air_{k}')
    s.wait(60)
    s.p1.guard('stand')
    s.p2.seq([(5, ['HP'], 4), (5, [], 50)])
    s.shot('blocked')
    finish(s, 10)

    def chk(r):
        hp = r.values('w', 'hp')
        r.say(f'drops {[x - y for x, y in zip(hp, hp[1:]) if x > y]}')
        return r.eq(max(r.values('n', 'n')), 5, 'shadows')
    s.check('five shadows', chk)
