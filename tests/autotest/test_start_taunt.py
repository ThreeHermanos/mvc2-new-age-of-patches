"""Start taunts, Start + LK pauses, and so does a pad button set to TAUNT (patches/start_taunt.patch).

The button is set the way a player does it, in the pause menu's BUTTON CONFIG. TAUNT is entry 11 of
the button functions (key_func_tbl, 0x8C144134): Start + LK on the original game, Start alone with
the patch. Each test first sets B to TAUNT, then tries the button, Start and Start + LK, and Dan's
rolling taunt (↓↘→ + Start) with the button.

  python tools/autotest/run.py --file start_taunt
"""
from dsl import test

B_SETTING = 'u16(0x8C212C22)'       # side 1's button config: what B does
PAUSE = 'u8(0x8C212C9C)'            # not 0 while the game is paused
TAUNT = 11                          # the button config's number for TAUNT
STAND_TAUNT, ROLL_TAUNT = 0x150E, 0x1511    # Dan's animations 21/14 and 21/17


def tap(s, d, *buttons):
    s.p1.seq([(d, list(buttons), 3), (5, [], 6)])


def set_b_to_taunt(s, pause):
    """Pause, BUTTON CONFIG, B's line, left past L.PUNCH to TAUNT, EXIT, CONTINUE."""
    s.p1.press(*pause, frames=3)
    s.wait(30)
    tap(s, 2), tap(s, 2), tap(s, 5, 'LK')
    s.wait(30)
    for d in (2, 2, 2, 4, 4, 4, 4):
        tap(s, d)
    s.shot('button_config')
    for _ in range(4):
        tap(s, 8)
    tap(s, 5, 'LK')
    s.wait(30)
    tap(s, 8), tap(s, 8), tap(s, 5, 'LK')
    s.wait(60)
    s.snap('set', b=B_SETTING, pause=PAUSE)


def play(s, name, *buttons, motion=None):
    s.neutral()
    s.wait(30)
    s.watch(name, anim=s.pt[0].field(0x158, 'u16'), pause=PAUSE)
    if motion:
        s.p1.motion(motion, *buttons)
    else:
        s.p1.press(*buttons, frames=3)
    s.wait(60)
    s.unwatch(name)


def anims(r, name):
    return set(r.values(name, 'anim'))


def paused(r, name):
    return any(r.values(name, 'pause'))


for feats, tag in ((['start_taunt'], ''), ([], 'original: ')):
    @test('start_taunt', tag + 'a button set to TAUNT, Start, and Start + LK',
          features=['quick_training'] + feats, p1='dan+ken+akuma', p2='cable+guile+ryu')
    def _(s, patched=bool(feats)):
        s.neutral()
        s.place(-250.0, 200.0)
        s.wait(20)
        pause, taunt = ('LK', 'START'), ('START',)
        if not patched:
            pause, taunt = taunt, pause
        set_b_to_taunt(s, pause)
        play(s, 'button', 'HK')
        play(s, 'roll', 'HK', motion='236')
        s.wait(90)
        play(s, 'taunt', *taunt)
        play(s, 'pause', *pause)            # last: it leaves the game paused
        s.check('B is set to TAUNT, and the game goes on',
                lambda r: r.eq(r['set.b'], TAUNT, 'B') and r.eq(r['set.pause'], 0, 'paused'))
        s.check('the TAUNT button taunts and does not pause',
                lambda r: r.eq(STAND_TAUNT in anims(r, 'button') and not paused(r, 'button'), True, 'taunts'))
        s.check("the TAUNT button does Dan's rolling taunt",
                lambda r: r.eq(ROLL_TAUNT in anims(r, 'roll') and not paused(r, 'roll'), True, 'rolls'))
        s.check(' + '.join(taunt) + ' taunts and does not pause',
                lambda r: r.eq(STAND_TAUNT in anims(r, 'taunt') and not paused(r, 'taunt'), True, 'taunts'))
        s.check(' + '.join(pause) + ' pauses and does not taunt',
                lambda r: r.eq(paused(r, 'pause') and STAND_TAUNT not in anims(r, 'pause'), True, 'pauses'))
