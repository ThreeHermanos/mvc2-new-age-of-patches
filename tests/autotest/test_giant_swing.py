"""Colossus's full Giant Swing (colossus_giant_swing, tools/colossus_giant_swing.py): against
Iceman, Spiral and Silver Samurai the swing shows his whole turn (sprites 432 to 439 on the
ground, 440 to 446 in the air) and the opponent's, side for side; against anyone else the game's
own. The full turn is held for 120 frames, the game's own for 60. The damage is the game's own
either way."""
from dsl import test

FEATURE = 'colossus_giant_swing'
OPPONENTS = {'iceman': range(871, 879), 'spiral': range(688, 696), 'silver_samurai': range(597, 605)}
N_CATCH = 1
HOLD, OWN_HOLD = 120, 60
SPR, GRIP, TIMER0 = 0x144, 0x150, 0x1C


def swing(s, mash=False, air=False, side=1, corner=False, who=0):
    """Colossus on the left (side 1) or right, the swing from close by; the frames watched."""
    s.health(1 - who)
    s.place(-45 * side, 45 * side)
    s.wait(40)
    if corner:
        for k in range(1, 13):                       # the camera follows them to the right corner
            s.place(500 * k / 12 - 45, 500 * k / 12 + 45)
            s.wait(8)
        s.wait(20)
    pad, a, b = (s.p1, s.p2)[who], s.pt[who], s.pt[1 - who]
    if air:                                          # both jump, he grabs on the way up
        s.p2.seq([(8, [], 6), (5, [], 4)], wait=False)
        s.p1.seq([(8, [], 6), (5, [], 4)])
    s.watch('w', act=a.act, r1=a.r1, r2=a.r2, spr=a.field(SPR, 'u16'), grip=a.field(GRIP), t0=a.field(TIMER0, 's16'),
            x=a.x, y=a.y, dir=a.dir, r1b=b.r1, ct=b.field(0x1F6), sprb=b.field(SPR, 'u16'), xb=b.x, yb=b.y, hp=b.health)
    pad.motion('236', 'LP', step=2)
    pad.seq([(4, [], 2), (6, [], 2)] * 70 if mash else [(5, [], 280)])
    s.wait(60)
    s.unwatch('w')


def rows(r):
    return [d for _, _, d in r.watches.get('w', [])]


def seq(L):
    return [x for i, x in enumerate(L) if not i or L[i - 1] != x]


def report(r):
    held = [d for d in rows(r) if d['r1'] == N_CATCH and d['r1b'] == 2]
    r.say(f"{len(held)} frames holding, damage {r.drops('w', 'hp')}")
    r.say('steps ' + ' '.join(f"{a}/{b}" for a, b in seq([(d['spr'], d['sprb']) for d in held])))
    r.say(f"rise {max((d['y'] for d in rows(r)), default=0) - rows(r)[0]['y']:.0f}")
    return held


def held_for(r, frames):
    top = max(d['t0'] for d in rows(r) if d['r1'] == N_CATCH and d['r1b'] == 2)
    return r.true(frames - 3 <= top <= frames, "the hold's length", frames, top)


def full(r, foe, air=False, laps=False):
    """Each drawing of his turn with the opponent's right side, up to the throw."""
    turn = [(a, b) for a, b in seq([(d['spr'], d['sprb']) for d in report(r)]) if 432 <= a <= 448]
    first = OPPONENTS[foe][0]
    way = -1 if foe == 'silver_samurai' else 1           # his eight are drawn the other way round
    side = {432: 4, 433: 5, 434: 6, 435: 7, 436: 0, 437: 1, 438: 2, 439: 3,
            440: 1, 441: 2, 442: 3, 443: 4, 444: 6, 445: 0, 446: 1, 447: 2, 448: 3}
    wrong = [(a, b) for a, b in turn if b != first + way * side[a] % 8]
    want = set() if air else set(range(432, 440))
    want |= set(range(441, 447)) if laps else {447, 448}
    ok = r.true(want <= {a for a, _ in turn}, 'every drawing of his turn', sorted(want), sorted({a for a, _ in turn}))
    ok &= held_for(r, HOLD)
    if not air:
        seen = {(b - first) * way % 8 for a, b in turn if a < 440}
        ok &= r.eq(sorted(seen), list(range(8)), "the opponent's eight sides on the ground")
    return ok & r.true(not wrong, "the opponent's side at each", 'right', wrong or 'right')


def make(foe):
    team = foe + '+ken+akuma'

    @test(FEATURE, f'giant swing on {foe}', features=['quick_training', FEATURE], p1='colossus+ken+akuma', p2=team)
    def _(s):
        swing(s)
        s.check('the full turn', lambda r: full(r, foe))

    @test(FEATURE, f'giant swing on {foe}, mashed, from the right', features=['quick_training', FEATURE],
          p1='colossus+ken+akuma', p2=team)
    def _(s):
        swing(s, mash=True, side=-1)
        s.check('the full turn, then in the air', lambda r: full(r, foe, laps=True))


@test(FEATURE, 'giant swing on iceman in the corner', features=['quick_training', FEATURE],
      p1='colossus+ken+akuma', p2='iceman+ken+akuma')
def corner(s):
    swing(s, mash=True, corner=True)
    s.check('the full turn', lambda r: full(r, 'iceman', laps=True))


@test(FEATURE, 'giant swing on spiral, grabbed in the air', features=['quick_training', FEATURE],
      p1='colossus+ken+akuma', p2='spiral+ken+akuma')
def in_air(s):
    swing(s, air=True)
    s.check('the air turn', lambda r: full(r, 'spiral', air=True))


@test(FEATURE, 'giant swing on spiral, with the overhead lift in the build', features=['quick_training', FEATURE, 'colossus_lift'],
      p1='colossus+ken+akuma', p2='spiral+ken+akuma')
def with_lift(s):
    swing(s, mash=True)
    s.check('the full turn', lambda r: full(r, 'spiral', laps=True))


@test(FEATURE, 'giant swing by player 2 on ryu: the game\'s own', features=['quick_training', FEATURE],
      p1='ryu+ken+akuma', p2='colossus+ken+akuma')
def player_2(s):
    swing(s, mash=True, side=-1, who=1)
    s.check('one drawing of his turn', lambda r: r.ge(len(held := report(r)), 40, 'frames holding') and held_for(r, OWN_HOLD) and r.true(
        not {d['spr'] for d in held} & {432, 433, 434, 435, 437, 438, 439}, 'the full turn', 'not shown', 'shown'))


for _foe in OPPONENTS:
    make(_foe)


@test(FEATURE, 'giant swing on ryu: the game\'s own', features=['quick_training', FEATURE],
      p1='colossus+ken+akuma', p2='ryu+ken+akuma')
def ryu(s):
    swing(s, mash=True)
    s.check('one drawing of his turn', lambda r: held_for(r, OWN_HOLD) and r.true(
        not {d['spr'] for d in report(r)} & {432, 433, 434, 435, 437, 438, 439}, 'the full turn', 'not shown', 'shown'))


@test(FEATURE, 'the original swing on iceman, for its length', features=['quick_training'],
      p1='colossus+ken+akuma', p2='iceman+ken+akuma')
def original(s):
    swing(s)
    s.check('held', lambda r: r.ge(len(report(r)), 40, 'frames holding'))


@test(FEATURE, 'the original swing on iceman, mashed', features=['quick_training'],
      p1='colossus+ken+akuma', p2='iceman+ken+akuma')
def original_mashed(s):
    swing(s, mash=True, side=-1)
    s.check('held', lambda r: r.ge(len(report(r)), 40, 'frames holding'))
