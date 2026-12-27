"""Parry (tools/parry.py): a tap is live as long on the ground as in the air, nothing hits a character
through the freeze of a parry, whichever pose it holds, one parry's freeze, pose, shake and way out, and
the short window of a parry in blockstun."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools' / 'autotest'))
from dsl import test  # noqa: E402
from parry_scenes import LIVE, SCENES, parries, seq, taps  # noqa: E402

LIVE_FRAMES, RUN_FRAMES = 8, 26      # 10 and 33 game frames, as screen frames at turbo


@test('parry', 'a tap is live for 10 game frames standing, crouching and in the air',
      features=['quick_training', 'parry'], p1='ryu+ken+akuma', p2='iron_man+ken+akuma')
def _(s):
    p = s.pt[0]
    t = s.sym('parry.table')
    ways = {'standing': [(6, 1)], 'crouching': [(2, 1)], 'air': [(8, 4), (5, 8), (6, 1)]}
    for name, moves in ways.items():
        s.neutral()
        s.place(-250, 250)
        s.wait(30)
        s.sync_speed()
        s.watch(name, fwd=f'u8({t})', down=f'u8({t}+1)')
        s.p1.seq([(d, [], n) for d, n in moves] + [(5, [], 1)], wait=False)
        s.wait(80)
        s.unwatch(name)
    for name in ways:
        s.check(f'{name}: live, then locked out', lambda r, n=name: r.eq(
            [sum(max(d['fwd'], d['down']) > low for _, _, d in r.watches[n]) for low in (LIVE, 0)],
            [LIVE_FRAMES, RUN_FRAMES], 'screen frames (live, running)'))


# Ways to forward and down, and the screen frames each one's tap is live (forward, down). 3rd Strike's rule: from
# neutral, that direction alone, let go in time, nothing pressed after it. At turbo a hold limit of 7 game
# frames is 5 or 6 screen frames.
WAYS = {
    'forward, let go': ([(6, 2)], (8,), (0,)),
    'down, let go': ([(2, 2)], (0,), (8,)),
    'back, neutral, forward': ([(4, 6), (5, 1), (6, 2)], (8,), (0,)),
    'back to forward': ([(4, 6), (6, 2)], (0,), (0,)),
    'down to forward': ([(2, 2), (6, 2)], (0,), None),
    'a fireball motion': ([(2, 3), (3, 3), (6, 2)], (0,), None),
    'a half circle': ([(4, 3), (1, 3), (2, 3), (3, 3), (6, 2)], (0,), (0,)),
    'down-forward': ([(3, 2)], (0,), (0,)),
    'up-forward': ([(9, 2)], (0,), (0,)),
    'a dragon punch motion': ([(6, 2), (2, 2), (3, 2)], (2, 3), (0,)),
    'forward held': ([(6, 14)], (5, 6), (0,)),
    'forward twice': ([(6, 2), (5, 2), (6, 2)], (4, 5), (0,)),
    'forward, neutral, down': ([(6, 2), (5, 2), (2, 2)], (4, 5), (8,)),
}


@test('parry', 'only a tap from neutral, let go, is live: no part of a motion',
      features=['quick_training', 'parry'], p1='ryu+ken+akuma', p2='iron_man+ken+akuma')
def _(s):
    t = s.sym('parry.table')
    for i, (moves, _, _) in enumerate(WAYS.values()):
        s.neutral()
        s.place(-250, 250)
        s.wait(45)
        s.sync_speed()
        s.watch(f'w{i}', fwd=f'u8({t})', down=f'u8({t}+1)')
        s.p1.seq([(5, [], 2)] + [(d, [], n) for d, n in moves] + [(5, [], 1)], wait=False)
        s.wait(60)
        s.unwatch(f'w{i}')

    def live(r, i):
        return [sum(d[k] > LIVE for _, _, d in r.watches[f'w{i}']) for k in ('fwd', 'down')]
    for i, (name, (_, fwd, down)) in enumerate(WAYS.items()):
        s.check(name, lambda r, n=i, f=fwd, w=down: r.true(
            live(r, n)[0] in f and (w is None or live(r, n)[1] in w),
            'screen frames live (forward, down)', (f, w or 'any'), live(r, n)))


@test('parry', "Magneto parries Iron Man's Proton Cannon with Ryu's taps, and is hit once he stops",
      features=['quick_training', 'parry'], p1='magneto+ken+akuma', p2='iron_man+ken+akuma', timeout=3000)
def _(s):
    sc, p, q = SCENES['iron_man'], s.pt[0], s.pt[1]
    for name, n in (('all', len(sc['hits'])), ('one', 1)):
        s.neutral()
        s.place(-sc['gap'] / 2, sc['gap'] / 2)
        s.wait(50)
        s.sync_speed()
        s.watch(name, hp=p.health, act=p.act, stop=p.hitstop, guard=p.guard_timer, foe_stop=q.hitstop,
                tap=f"u8({s.sym('parry.table')})")
        s.mark(name)
        s.p2.seq(sc['foe'] + [(5, [], 1)], wait=False)
        s.p1.seq(seq(taps(sc)[:n]), wait=False)
        s.wait(260)
        s.unwatch(name)
    # the beam meets him a frame sooner after a freeze than it does Ryu, so the frames aren't the scene's
    s.check('parry after parry', lambda r: r.ge(len(parries(r.watches['all'], r.marks['all'][0])),
                                                len(sc['hits']) - 1, 'parries'))
    s.check('no damage or chip', lambda r: r.eq(r.drops('all', 'hp'), [], 'damage to Magneto'))
    s.check('hittable after the freeze', lambda r: r.true(
        len(parries(r.watches['one'], r.marks['one'][0])) == 1 and bool(r.drops('one', 'hp')),
        'damage to Magneto after his one parry', 'some', r.drops('one', 'hp')))


FREEZE, STALL, MOVED = 15, 8, (5, 2)       # game frames; the guard going down
CALL = (24, 1), (24, 1)                    # the pose of a variable counter call, held
# Marrow has no such pose. Gambit's has frames of no length, Doom's asks for a voice, Sentinel's is one picture.
WHO = {'ryu': CALL, 'magneto': CALL, 'gambit': CALL, 'doom': CALL, 'sentinel': CALL, 'marrow': ((5, 0), MOVED)}


DOWN = (5, 4), MOVED                    # a down tap: the crouching guard, whoever it is and with the stick let go


def one_parry(who, tap=6):
    held, after = WHO[who] if tap == 6 else DOWN

    @test('parry', f'{who} parries one punch{"" if tap == 6 else " with down"}: the freeze, the pose, the shake and the way out',
          features=['quick_training', 'parry'], p1=f'{who}+ken+akuma', p2='ken+iron_man+akuma')
    def _(s):
        p, q = s.pt[0], s.pt[1]
        for name, press in (('neutral', []), ('jab', [(10, 5, ['LP'], 3)])):
            s.neutral()
            s.place(-60, 60)
            s.wait(40)
            s.sync_speed()
            s.watch(name, act=p.act, stop=p.hitstop, foe_stop=q.hitstop, foe_x=q.x, foe_hp=q.health, hp=p.health,
                    grp=p.field(0x159), idx=p.field(0x158), pic=p.field(0x144, 'u16'))
            s.p2.seq([(5, ['HP'], 3), (5, [], 1)], wait=False)
            s.p1.seq(seq([(4, tap, [], 2)] + press), wait=False)
            s.wait(80)
            s.unwatch(name)

        def rows(r, name='neutral'):
            return [d for _, _, d in r.watches[name]]

        def poses(r, pred):
            out = []
            for d in rows(r):
                if pred(d) and (d['grp'], d['idx']) not in out:
                    out.append((d['grp'], d['idx']))
            return out
        s.check('the freeze', lambda r: r.eq([max(r.values('neutral', k)) for k in ('stop', 'foe_stop')],
                                             [FREEZE, FREEZE + STALL], 'game frames (own, attacker)'))
        s.check('the pose in the freeze', lambda r: r.eq(poses(r, lambda d: d['stop']), [held], 'animations'))
        if who != 'sentinel' and tap == 6:           # the others here are one held picture
            s.check('it plays on', lambda r: r.true(
                len({d['pic'] for d in rows(r) if d['stop']}) > 1, 'pictures in the freeze', 'more than one', '...'))
        s.check('then the way out, until the attacker moves', lambda r: r.eq(
            [poses(r, lambda d: d['foe_stop'] and not d['stop'])[0],
             {d['act'] for d in rows(r) if d['foe_stop'] and not d['stop']}], [after, {0}], '(animation, actions)'))
        s.check('back in the stance', lambda r: r.eq(rows(r)[-1]['grp'], 0, 'animation group'))
        s.check('the attacker shakes and ends where it was', lambda r: r.true(
            max(r.values('neutral', 'foe_x')) - min(r.values('neutral', 'foe_x')) > 3
            and abs(rows(r)[-1]['foe_x'] - rows(r)[0]['foe_x']) < 0.1,
            'the attacker\'s x', 'moves, then back', sorted({round(d['foe_x'], 1) for d in rows(r)})))
        s.check('a jab pressed in the freeze comes out as it ends', lambda r: r.true(
            [d['act'] for a, d in zip(rows(r, 'jab'), rows(r, 'jab')[1:]) if a['stop'] and not d['stop']][:1] == [0x14],
            'action on the first free frame', '0x14', [d['act'] for d in rows(r, 'jab')]))


for _who in WHO:
    one_parry(_who)
for _who in ('ryu', 'magneto', 'sentinel'):
    one_parry(_who, 2)


# A tap on each frame before a hit, by what the hit meets: (gap, the attack, back held for, the hit's frame,
# the first tap tried, the screen frames that parry, how long until both are free). The game frames are 10,
# 4 and 3: at turbo a screen frame holds one or two.
LP_HP = [(5, ['LP'], 3), (5, [], 5), (5, ['HP'], 3)]
LP_HK = [(5, ['LP'], 3), (5, [], 5), (5, ['HK'], 3)]
WINDOWS = {
    'out of blockstun': (60, [(5, [], 12), (5, ['HP'], 3)], 0, 20, 8, (7, 8), 30),
    'with down, let go before it': (60, [(5, [], 12), (5, ['HP'], 3)], 0, 20, 8, (7, 8), 30),
    'after the blockstun of a jab has run out': (60, LP_HK, 8, 24, 11, (7, 8), 30),
    'in blockstun, against a normal': (60, LP_HP, 8, 20, 8, (3, 4), 30),
    'in blockstun, against a hyper': (200, SCENES['ken']['foe'], 68, 83, 73, (2, 3), 170),
}


def window(what):
    gap, foe, hold, hit, first, want, rest = WINDOWS[what]
    way = 2 if 'down' in what else 6

    @test('parry', f'the taps that parry a hit {what}', features=['quick_training', 'parry'],
          p1='ryu+ken+akuma', p2='ken+iron_man+akuma', timeout=3000)
    def _(s):
        p, q = s.pt[0], s.pt[1]
        tries = list(range(first, hit))
        for i, t in enumerate([first, *tries]):       # the first round is a warm-up: its hyper meets him later
            n = f't{t}' if i else 'warm-up'
            s.neutral()
            s.place(-gap / 2, gap / 2)
            s.wait(50)
            s.sync_speed()
            s.watch(n, hp=p.health, act=p.act, guard=p.guard_timer, stop=p.hitstop, foe_stop=q.hitstop, hurt=p.r1,
                    tap=f"u8({s.sym('parry.table')}+{int(way == 2)})")
            s.mark(n)
            s.p2.seq(foe + [(5, [], 1)], wait=False)
            s.p1.seq(([(4, [], hold)] if hold else []) + [(5, [], t - hold), (way, [], 2), (5, [], 1)][t == hold:],
                     wait=False)
            s.wait(hit + 8)
            s.unwatch(n)
            s.wait(rest)

        def parried(r):
            return [t for t in tries if any(v == hit for v, _, _ in parries(r.watches[f't{t}'], r.marks[f't{t}'][0]))]
        s.check('the hit comes on its frame, in or out of blockstun', lambda r: r.eq(
            {next((bool(d['guard']) for v, _, d in reversed(r.watches[f't{t}']) if v - r.marks[f't{t}'][0] < hit), None)
             for t in tries}, {'in blockstun' in what}, 'blockstun just before'))
        # a press reaches the game 2 frames later, and the frame after that is the first it can parry on
        s.check('the last taps before it, and no others', lambda r: r.true(
            len(parried(r)) in want and hit - parried(r)[-1] in (2, 3)
            and parried(r) == list(range(parried(r)[0], parried(r)[-1] + 1)),
            'taps that parry (frames before the hit)', f'{" or ".join(map(str, want))} in a row, the last 2 or 3 before',
            [hit - t for t in parried(r)]))
        if hold and 'in blockstun' in what:
            s.check('any other tap is blocked', lambda r: r.eq(
                {d['hurt'] for t in tries for _, _, d in r.watches[f't{t}']}, {0}, 'hitstun state (+0x05)'))


for _what in WINDOWS:
    window(_what)


# Ryu's jump, the gap and when Ken's Shoryuken starts: he meets it on the way down or up. (Up after a
# quick down is a super jump.)
HOP = 0.3
FLIGHTS = {
    'falling forward': ([(9, 4)], 330, 20), 'falling straight down': ([(8, 4)], 90, 22),
    'rising': ([(8, 4)], 90, 2), 'rising forward': ([(9, 4)], 150, 2),
    'falling out of a super jump': ([(2, 2), (8, 4)], 90, 54),
}


@test('parry', 'an air parry: a fall turns into a hop, and the flight goes on with no push',
      features=['quick_training', 'parry'], p1='ryu+ken+akuma', p2='ken+iron_man+akuma', timeout=3000)
def _(s):
    p, t = s.pt[0], s.sym('parry.table')
    for i, (jump, gap, at) in enumerate(FLIGHTS.values()):
        s.neutral()
        s.place(-gap / 2, gap / 2)
        s.wait(45)
        s.sync_speed()
        s.watch(f'w{i}', stop=p.hitstop, guard=p.guard_timer, act=p.act, hp=p.health, y=p.field(0x38, 'f32'),
                vx=p.field(0x5C, 'f32'), vy=p.field(0x60, 'f32'), fall=p.field(0x6C, 'f32'))
        s.p1.seq([(d, [], n) for d, n in jump] + [(5, [], 1)], wait=False)
        s.p2.seq([(5, [], at), (6, [], 2), (2, [], 2), (3, ['HP'], 3), (5, [], 1)], wait=False)
        s.wait(8)
        s.pin(t, 8, 33)
        s.wait(at + 45)
        s.unpin(t)
        s.wait(40)
        s.unwatch(f'w{i}')

    def meets(r, i):
        """The frame before the first parry, and its first frame."""
        rows = [d for _, _, d in r.watches[f'w{i}']]
        return next(((a, b) for a, b in zip(rows, rows[1:]) if b['stop'] and not a['stop'] and not b['guard']), (None, None))

    def goes_on(r, i):
        a, b = meets(r, i)
        if not a:
            return False
        speeds = [a['vy'] + k * a['fall'] for k in (0, 1, 2)]         # one or two game frames later
        return abs(a['vx'] - b['vx']) < 0.1 and any(abs(b['vy'] - (v if v >= 0 else -HOP * v)) < 0.05 for v in speeds)
    for i, name in enumerate(FLIGHTS):
        s.check(name, lambda r, i=i: r.true(goes_on(r, i), 'speeds (x, y) before and after', 'x kept, y kept or -30%',
                                            [d and (round(d['vx'], 2), round(d['vy'], 2)) for d in meets(r, i)]))
        s.check(f'{name}: unhurt', lambda r, i=i: r.eq(r.drops(f'w{i}', 'hp'), [], 'damage'))


@test('parry', 'in the air: forward parries and down does not, in a jump and in a super jump',
      features=['quick_training', 'parry'], p1='ryu+ken+akuma', p2='ken+iron_man+akuma', timeout=3000)
def _(s):
    p, t = s.pt[0], s.sym('parry.table')
    cases = [(name, way, k) for name in ('falling straight down', 'falling out of a super jump')
             for k, way in enumerate(('forward', 'down'))]
    for i, (name, way, k) in enumerate(cases):
        jump, gap, at = FLIGHTS[name]
        s.neutral()
        s.place(-gap / 2, gap / 2)
        s.wait(45)
        s.sync_speed()
        s.watch(f'w{i}', stop=p.hitstop, guard=p.guard_timer, act=p.act, hp=p.health)
        s.p1.seq([(d, [], n) for d, n in jump] + [(5, [], 1)], wait=False)
        s.p2.seq([(5, [], at), (6, [], 2), (2, [], 2), (3, ['HP'], 3), (5, [], 1)], wait=False)
        s.wait(12)
        s.pin(t + k, 8, 33)
        s.wait(at + 41)
        s.unpin(t + k)
        s.wait(40)
        s.unwatch(f'w{i}')
    for i, (name, way, k) in enumerate(cases):
        s.check(f'{name}: {way}', lambda r, i=i, k=k: r.eq(bool(r.drops(f'w{i}', 'hp')), bool(k), 'damage'))


@test('parry', 'blocking in the air: a tap older than 3 frames blocks a hyper, a fresh one parries it',
      features=['quick_training', 'parry'], p1='ryu+ken+akuma', p2='iron_man+ken+akuma', timeout=3000)
def _(s):
    p, t = s.pt[0], s.sym('parry.table')
    for name, timer in (('old', 30), ('fresh', 33)):        # both live out of blockstun
        s.neutral()
        s.place(-200, 200)
        s.wait(50)
        s.sync_speed()
        s.watch(name, hp=p.health, act=p.act, guard=p.guard_timer, stop=p.hitstop, foe_stop=p.hitstop, hurt=p.r1,
                tap=f'u8({t})')
        s.mark(name)
        s.p2.seq(SCENES['iron_man']['foe'] + [(5, [], 1)], wait=False)
        s.p1.seq([(5, [], 4), (7, [], 3), (4, [], 72), (5, [], 1)], wait=False)      # the beam meets him at 77
        s.wait(82)
        s.pin(t, 8, timer)
        s.wait(14)
        s.unpin(t)
        s.unwatch(name)
        s.wait(150)

    def seen(r, name):
        """(blocked hits, parries) in the air while the timer is pinned"""
        rows = [(v - r.marks[name][0], d) for v, _, d in r.watches[name]]
        met = [b for (_, a), (v, b) in zip(rows, rows[1:]) if v > 83 and b['stop'] > a['stop'] and b['act'] == 0x13]
        return sum(b['guard'] > 0 for b in met), sum(b['guard'] == 0 for b in met)
    s.check('an old tap: every hit blocked', lambda r: r.true(
        seen(r, 'old')[0] >= 2 and seen(r, 'old')[1] == 0, '(blocked, parried)', 'some, 0', seen(r, 'old')))
    s.check('a fresh tap: parried', lambda r: r.ge(seen(r, 'fresh')[1], 1, 'parries'))
    s.check('never hit', lambda r: r.eq({d['hurt'] for n in ('old', 'fresh') for _, _, d in r.watches[n]}, {0},
                                        'hitstun state (+0x05)'))
