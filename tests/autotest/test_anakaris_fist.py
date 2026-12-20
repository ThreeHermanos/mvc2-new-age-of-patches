"""Anakaris's fist (anakaris_fist, tools/anakaris_fist.py): Anakaris on point against Ryu, with
3 bars. Pharaoh Magic (HK, LP, ↓, LK, HP) makes its last shot as a coffin that drops on Ryu
(shl04_00 type 2, ef_no 0x400). With Start held as it is made (LK held too, so the Dreamcast's
pause doesn't start) the big fist 22/23 drops instead of the coffin 22/14, and it hits Ryu.
"""
from dsl import test

TEAMS = dict(p1='anakaris+ryu+ken', p2='ryu+ken+akuma')
COFFIN, FIST = 14, 23           # group 22


def coffin_lua(s):
    """The group * 100 + entry of the animation of Anakaris's live type 2 coffin work (0: none)."""
    return ('(function() local me = PT(0) & 0x1FFFFFFF local n = 0 for i = 0, 255 do '
            'local o = 0x8C26AA54 + i * 0x1D0 '
            'if (u32(o + 24) & 0x1FFFFFFF) == me and u32(o + 16) ~= 0 and u16(o + 0x26) == 0x400 '
            'and u8(o + 0x20) == 2 and u8(o + 4) < 3 then n = u8(o + 0x159) * 100 + u8(o + 0x158) end '
            'end return n end)()')


def magic(s, start):
    s.neutral()
    s.place(-150.0, 0.0)
    s.wait(10)
    s.meter(0, bars=3)
    s.snap('before', health=s.pt[1].health)
    s.p1.seq([(5, ['HK'], 3), (5, [], 2), (5, ['LP'], 3), (5, [], 2), (2, [], 3), (5, [], 2),
              (5, ['LK'], 3), (5, [], 2), (5, ['HP'], 3), (5, [], 2)])
    if start:
        s.p1.hold(5, 'LK', 'START')         # Start with LK held: no pause
    s.watch('shot', anim=coffin_lua(s), health=s.pt[1].health)
    s.wait(600)
    s.unwatch('shot')
    s.p1.release()


def anims(r):
    """Its group 22 animations (the work goes on to 27/4 and 27/5 after either)."""
    return {a for a in r.values('shot', 'anim') if a // 100 == 22}


for start, what, want in ((False, 'without Start: the coffin', COFFIN), (True, 'with Start held: the fist', FIST)):
    @test('anakaris_fist', f'Pharaoh Magic {what}',
          features=['quick_training', 'anakaris_fist'], **TEAMS)
    def _(s, start=start, want=want):
        magic(s, start)
        s.check('the last shot plays its animation',
                lambda r: r.eq(sorted(anims(r)), [2200 + want], 'group * 100 + entry'))
        s.check('it hits Ryu', lambda r: r.true(min(r.values('shot', 'health')) < r['before.health'], 'health',
                                                f"below {r['before.health']}", min(r.values('shot', 'health'))))
