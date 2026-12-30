"""Rogue's borrowed moves (rogue_steal_moves, tools/rogue_steal_moves.py): Rogue on point
steals from the opponent's point with Power Drain (down, down-back, back + HK), then does
the move she takes. She loses it when the power runs out, when she tags out and when she
steals from somebody else. On the original game the drain gives the power alone.
"""
from dsl import test

ROGUE = 0x0A
POWER_TYPE = 0x2A8        # u32: the id of the character she drained (her own id with none)
DEF_POW = 0x206          # u8: 32, 16 with the Defence power
POWER = 0xCC              # u32: the power power_set gave (1 Attack, 2 Defence, 3 Speed, 4 Super Armour)
ATCK_POW = 0x205          # u8: 32, 40 with the Attack power
SP_TYPE = 0x1E9           # pl_sp_type
TEAM = 'rogue+ryu+ken'

LEAP, SCREW, SPIKE, BARRAGE, SHUNGOKU = 8, 12, 17, 18, 23   # pl0a_sp_*


def qcf_k(s):
    """From a crouch: walking in leaves forward in the buffer, and forward, down, down-forward
    + kick is her own Dive, which her checks try first."""
    s.p1.seq([(2, [], 12)])
    s.p1.motion('236', 'HK')


def spd(s):
    """360 + punch. com_rot_ck counts the stick only on the four straight ways, each a new
    press (so not straight out of a walk forward): the punch goes with straight up (up-back
    alone starts her jump, but straight up on the next frame still makes it)."""
    s.p1.seq([(5, [], 8), (6, [], 2), (3, [], 2), (2, [], 2), (1, [], 2), (4, [], 2), (7, [], 1), (8, ['HP'], 2),
              (5, [], 1)])


def shungoku(s):
    s.p1.seq([(5, ['LP'], 2), (5, [], 3), (5, ['LP'], 2), (5, [], 3), (6, [], 3),
              (5, ['LK'], 2), (5, [], 3), (5, ['HP'], 2), (5, [], 1)])


def charge(s):
    """A step back first: forward + HP within reach is her throw."""
    s.p1.seq([(4, [], 14), (5, [], 10), (6, ['HP'], 3), (5, [], 1)])


# slug, id, power, the move's name, its input, its pl_sp_type (None: a normal attack)
MOVES = (('ken', 0x27, 1, 'Shoryuken', qcf_k, LEAP),
         ('cammy', 0x24, 3, 'Cannon Drill', qcf_k, SPIKE),
         ('wolverine', 0x07, 3, 'Berserker Barrage', qcf_k, BARRAGE),
         ('bone_wolverine', 0x39, 3, 'Berserker Barrage', qcf_k, BARRAGE),
         ('zangief', 0x01, 2, 'Spinning Pile Driver', spd, SCREW),
         ('akuma', 0x1E, 1, 'Shun Goku Satsu', shungoku, SHUNGOKU),
         ('juggernaut', 0x29, 4, 'Earthquake Punch', charge, None))


GAP = {'zangief': 105, 'juggernaut': 115}      # as close as the push boxes allow


def drain(s, slug):
    """Walk in and Power Drain the opponent's point, then wait until both can act."""
    s.health(1)
    s.close_in(GAP.get(slug, 50))
    s.neutral()
    s.p1.motion('214', 'HK')
    s.wait(30)
    s.neutral()
    s.snap('drained', pt=s.pt[0].field(POWER_TYPE, 'u32'), power=s.pt[0].field(POWER, 'u32'),
           atk=s.pt[0].field(ATCK_POW))


def rows(r, w='m'):
    return [d for _, _, d in r.watches.get(w, [])]


def attack_frames(r, w='m'):
    """The longest run of watch rows with Rogue in an attack (act > 1), in frames."""
    w = r.watches.get(w, [])
    best, start = 0, None
    for v, _, d in w:
        if d['act'] > 1 and start is None:
            start = v
        elif d['act'] <= 1 and start is not None:
            best, start = max(best, v - start), None
    return best


def drained_ok(r, cid, power, original):
    if original:
        return (r.eq(r['drained.power'], power, 'power') and
                r.eq(r['drained.pt'], ROGUE, 'power_type (her own id)'))
    return r.eq(r['drained.power'], power, 'power') and r.eq(r['drained.pt'], cid, 'power_type')


def make(slug, cid, power, name, move, sp):
    @test('rogue_steal_moves', f'drain {slug}, then the {name}', p1=TEAM, p2=f'{slug}+ryu+ken',
          timeout=900, original=True)
    def _(s):
        s.meter(0, bars=3)
        drain(s, slug)
        s.close_in(GAP.get(slug, 50))
        s.neutral()
        s.watch('m', act=s.pt[0].act, sp=s.pt[0].field(SP_TYPE), hp=s.pt[1].health)
        s.snap('before', hp=s.pt[1].health)
        move(s)
        s.wait(30)
        s.shot('move')
        s.wait(150)
        s.unwatch('m')
        s.snap('after', hp=s.pt[1].health)

        s.check('the drain gives the power' + ('' if s.original else ' and keeps whom she drained'),
                lambda r: drained_ok(r, cid, power, s.original))
        sps = lambda r: sorted({(d['act'], d['sp']) for d in rows(r)})
        if sp is not None:
            seen = lambda r: any(d['sp'] == sp and d['act'] > 1 for d in rows(r))
            if s.original:
                s.check(f'no {name}', lambda r: r.true(not seen(r), f'pl_sp_type {sp}', 'never', sps(r)))
                return
            s.check(f'the {name} comes out', lambda r: r.true(seen(r), f'pl_sp_type {sp}', 'seen', sps(r)))
        else:
            if s.original:
                s.check('a plain standing HP', lambda r: (r.say(f'attack {attack_frames(r)} frames'),
                                                          r.le(attack_frames(r), 50, 'attack frames'))[1])
                return
            s.check(f'the {name}: an attack of more than 60 frames',
                    lambda r: r.ge(attack_frames(r), 61, 'attack frames'))
        s.check('it hits', lambda r: r.true(any(r.drops('m', 'hp')), 'opponent health',
                                            'drops', r.drops('m', 'hp')))


for m in MOVES:
    make(*m)


@test('rogue_steal_moves', 'drain Ryu: the Attack power as before, no move', p1=TEAM, p2='ryu+ken+akuma',
      timeout=600, original=True)
def _(s):
    drain(s, 'ryu')
    s.check('Attack: 1.25x damage', lambda r: r.eq(r['drained.power'], 1, 'power') and
            r.eq(r['drained.atk'], 40, 'atck_pow'))
    s.check('power_type', lambda r: r.eq(r['drained.pt'], ROGUE if s.original else 0x00, 'power_type'))


def does(s, slug, name, move, sp, w):
    """Her move once more, watched as w."""
    s.health(1)
    s.close_in(GAP.get(slug, 50))
    s.neutral()
    s.watch(w, act=s.pt[0].act, sp=s.pt[0].field(SP_TYPE))
    move(s)
    s.wait(150)
    s.unwatch(w)
    s.neutral()


def did(r, sp, w):
    if sp is not None:
        return any(d['sp'] == sp and d['act'] > 1 for d in rows(r, w))
    return attack_frames(r, w) > 60


TIMERS = tuple(0x2D0 + 4 * i for i in range(8))      # u32: the powers' own timers


def state(s, name):
    a = s.pt[0]
    s.snap(name, id=a.field(1), pt=a.field(POWER_TYPE, 'u32'), power=a.field(POWER, 'u32'), atk=a.field(ATCK_POW), dfn=a.field(DEF_POW),
           flag=a.field(0x202), timers='+'.join(a.field(t, 'u32') for t in TIMERS), speed=a.speed_up_timer, armor=a.field(0x3E4, 's16'))


def over(r, name, marker=0):
    """No part of a power is left."""
    got = [r[f'{name}.{k}'] for k in ('power', 'atk', 'dfn', 'flag', 'timers', 'speed', 'armor')]
    return r.eq(got, [marker, 0, 0, 0, 0, 0, 0], 'power, atck_pow, def_pow, armor_flag, timers, speed_up_timer, armor_timer')


def expiry(slug, cid, frames, name, move, sp, marker=0):
    """marker: what a Speed or Super Armor power leaves in +0xCC in the original game."""
    @test('rogue_steal_moves', f'steal from {slug} and wait out the power: it ends' + (f', and the {name} with it' if move else ''),
          p1=TEAM, p2=f'{slug}+ryu+ken', timeout=frames + 900, original=True)
    def _(s):
        drain(s, slug)
        s.wait(frames)
        s.neutral()
        state(s, 'expired')
        s.check('the power is over', lambda r: over(r, 'expired', marker if s.original else 0))
        s.check('her own id', lambda r: r.eq(r['expired.pt'], ROGUE, 'power_type'))
        if s.original:
            return
        s.check('during the power: whom she stole from', lambda r: r.eq(r['drained.pt'], cid, 'power_type'))
        if move:
            does(s, slug, name, move, sp, 'm')
            s.check(f'no {name}', lambda r: r.true(not did(r, sp, 'm'), 'the move', 'never', rows(r)[-1:]))


def during(slug, frames, timer, name, move, sp):
    @test('rogue_steal_moves', f'steal from {slug}: the {name} still comes out late in the power', p1=TEAM, p2=f'{slug}+ryu+ken',
          timeout=frames + 900)
    def _(s):
        left = s.pt[0].field(timer, 'u32')
        s.watch('t', left=left, pt=s.pt[0].field(POWER_TYPE, 'u32'))
        drain(s, slug)
        s.wait(frames)
        s.snap('late', left=left)
        does(s, slug, name, move, sp, 'm')
        s.wait(200)
        s.unwatch('t')
        s.check('the power is still on', lambda r: r.true(0 < r['late.left'] < 300, 'its timer', '1 to 299', r['late.left']))
        s.check(f'the {name}', lambda r: r.true(did(r, sp, 'm'), 'the move', 'seen', rows(r)[-1:]))
        s.check('the move goes when the timer is at 0', lambda r: r.eq(
            {d['left'] for d in rows(r, 't') if d['pt'] == ROGUE}, {0}, 'the timer with her own id back'))


expiry('ken', 0x27, 940, 'Shoryuken', qcf_k, LEAP)                          # Attack: 900 frames
expiry('zangief', 0x01, 940, 'Spinning Pile Driver', spd, SCREW)            # Defense, the same
expiry('akuma', 0x1E, 940, 'Shun Goku Satsu', shungoku, SHUNGOKU)           # Attack
expiry('cammy', 0x24, 640, 'Cannon Drill', qcf_k, SPIKE, 3)                 # Speed: 600 frames
expiry('wolverine', 0x07, 640, 'Berserker Barrage', qcf_k, BARRAGE, 3)
expiry('bone_wolverine', 0x39, 640, 'Berserker Barrage', qcf_k, BARRAGE, 3)
expiry('juggernaut', 0x29, 940, 'Earthquake Punch', charge, None, 4)        # Super Armor: 900 frames
expiry('captain_america', 0x0B, 940, None, None, None)                      # a special case in power_set
during('cammy', 250, 0x2D8, 'Cannon Drill', qcf_k, SPIKE)
during('juggernaut', 480, 0x2E0, 'Earthquake Punch', charge, None)


def tag(s):
    """Ryu in for Rogue, then Rogue for Ryu."""
    s.close_in(300)
    for c in (2, 0):
        s.neutral()
        s.wait(60)
        s.p1.press('LP', 'LK', frames=3)
        s.until(f'{s.c[c].act}==0x1C', 60, 'the partner tags in')
        s.wait(200)


@test('rogue_steal_moves', 'steal from Ken, tag out and in: the power and the Shoryuken are gone', p1=TEAM, p2='ken+guile+morrigan',
      timeout=2400, original=True)
def _(s):
    drain(s, 'ken')
    tag(s)
    state(s, 'in')
    s.check('Rogue is back', lambda r: r.eq(r['in.id'], ROGUE, 'character'))
    s.check('no power', lambda r: r.eq([r[f'in.{k}'] for k in ('atk', 'dfn', 'flag', 'timers')], [0, 0, 0, 0], 'atck_pow, def_pow, armor_flag, timers'))
    does(s, 'ken', 'Shoryuken', qcf_k, LEAP, 'm')
    s.check('no Shoryuken', lambda r: r.true(not did(r, LEAP, 'm'), 'the move', 'never', None))
    s.check('nobody', lambda r: r.eq(r['in.pt'], 0, 'power_type'))


def replaced(slug, cid, power):
    @test('rogue_steal_moves', f'steal from Ken, then from {slug}: the Shoryuken is gone', p1=TEAM, p2=f'ken+{slug}+morrigan', timeout=2400)
    def _(s):
        drain(s, 'ken')
        s.wait(100)
        s.close_in(300)
        s.neutral()
        s.p2.press('LP', 'LK', frames=3)
        s.until(f'{s.c[3].act}==0x1C', 60, 'his partner tags in')
        s.wait(200)
        s.snap('first', pt=s.pt[0].field(POWER_TYPE, 'u32'))
        drain(s, slug)
        does(s, slug, 'Shoryuken', qcf_k, LEAP, 'm')
        s.check('Ken first', lambda r: r.eq(r['first.pt'], 0x27, 'power_type'))
        s.check('then the other', lambda r: r.eq((r['drained.pt'], r['drained.power']), (cid, power), 'power_type, power'))
        s.check('no Shoryuken', lambda r: r.true(not did(r, LEAP, 'm'), 'the move', 'never', None))


replaced('guile', 0x02, 2)
replaced('rogue', ROGUE, 0)
