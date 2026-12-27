"""Dan's crouching taunt (dan_crouching_taunt): the taunt with down held plays 21/15, which the
game has but never picks, and leaves him crouching. Without the patch the same buttons play the
standing one (21/14). His standing and air taunts, and other characters', stay as they were.
"""
from dsl import test

STAND, CROUCH, AIR = 2114, 2115, 2116       # group * 100 + entry
PATCHED = ['quick_training', 'start_taunt', 'dan_crouching_taunt']


def play(s, down, air=False):
    p = s.pt[0]
    s.neutral()
    s.place(-150.0, 100.0)
    s.wait(10)
    s.meter(0, bars=0)
    s.watch('w', grp=p.field(0x159), no=p.field(0x158), st=p.stance, act=p.act, y=p.y, bars=s.bars(0))
    if air:
        s.p1.hold(8)
        s.wait(8)
        s.p1.release()
        s.p1.press('START', frames=3)
    else:
        if down:
            s.p1.hold(2)
            s.wait(20)
            s.p1.hold(2, 'START')
            s.wait(3)
            s.p1.hold(2)
        else:
            s.p1.press('START', frames=3)
    s.wait(110)
    s.unwatch('w')
    s.p1.release()


def rows(r):
    return [d for _, _, d in r.watches['w']]


def played(r, group=21):
    return sorted({d['grp'] * 100 + d['no'] for d in rows(r) if d['grp'] == group})


def taunt(title, who, features, want, down=False, air=False, group=21, low=None):
    @test('dan_crouching_taunt', title, features=features, p1=f'{who}+ken+akuma', p2='cable+cyclops+ryu')
    def _(s):
        play(s, down, air)
        s.check('it plays its animation', lambda r: r.eq(played(r, group), [want], 'group * 100 + entry'))
        if low is not None:
            s.check('his stance during it', lambda r: r.eq(
                sorted({d['st'] for d in rows(r) if d['grp'] == group}), [low], '0 standing, 1 crouching'))
        if low:
            s.check('it leaves him crouching with down held', lambda r: r.eq(rows(r)[-1]['st'], 1, 'stance'))


taunt('down and the taunt: crouching', 'dan', PATCHED, CROUCH, down=True, low=1)
taunt('the taunt alone: standing', 'dan', PATCHED, STAND, low=0)
taunt('in the air on the way up: air', 'dan', PATCHED, AIR, air=True)
taunt('without the patch, down and the taunt: standing', 'dan', PATCHED[:2], STAND, down=True, low=0)
taunt("Sakura's stays standing with down held", 'sakura', PATCHED, 2000, down=True, group=20, low=0)
