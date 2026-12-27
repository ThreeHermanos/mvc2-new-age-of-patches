"""Demo clips of Silver Samurai's teleport (samurai_teleport), for the Reclaimed Assets highlight.

    python tools/autotest/run.py --file demo_teleport --video        the pictures
    python tools/autotest/record_sound.py --file demo_teleport      then the game's sound

Each test is one clip, filmed from its first step: Touki: Ikazuchi turning his lightning element
on, then the teleports. That step is marked for record_sound.py (each test runs from its own
start, no shared checkpoint, so both runs play the same). The checks only record what happened (the teleports seen), so a
clip that shows the wrong thing is caught before it goes in the video.

Inputs (tools/samurai_teleport.py): forward, down, down-forward + a kick. Where he comes
back is picked by the button held as he forms again: none over the opponent's head, LP
above to the left, HP above to the right, LK on the ground to the left, HK to the right.
"""
import re

from dsl import test
from record_sound import dsl_mark

P1 = 'silver_samurai+ken+akuma'
OURS = 0x20          # pl_sp_type of the teleport
TELE = '623'


def lightning(s, title):
    """The clip's start (marked for the sound), then Touki: Ikazuchi (down, down-back, back + LP,
    1 bar): his element is lightning."""
    s.clip_start()
    mark = dsl_mark(re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-'))
    if mark:
        s.touch(mark)
    s.meter(0, bars=5, infinite=True)
    s.p1.motion('214', 'LP')
    s.wait(150)
    s.neutral(300)
    s.watch('w', act=s.pt[0].act, sp=s.pt[0].field(0x1E9), x=s.pt[0].x, y=s.pt[0].y,
            ox=s.pt[1].x, shown=s.pt[0].field(0x12C))


def tele(s, place=None, d=None, after=60):
    """One teleport: the motion + LK, then `place` held while he is gone (and the stick
    held `d`, for the drift as he starts to fall), then `after` frames to watch."""
    s.p1.motion(TELE, 'LK')
    if place:
        s.p1.hold(d or 5, place)
        s.wait(22)
        s.p1.release()
    elif d:
        s.p1.hold(d)
        s.wait(22)
        s.p1.release()
    s.wait(after)


def count(r):
    """teleports: each time he is shown again in ours (pl_sp_type stays set between them, so a
    new one is told by his forming again). Read row by row: r.values() drops repeats, each key's
    own, so its lists don't line up."""
    n, prev = 0, None
    for _, _, d in r.watches.get('w', []):
        if prev is not None and d['shown'] and not prev and d['act'] == 0x15 and d['sp'] == OURS:
            n += 1
        prev = d['shown']
    return n


def seen(n):
    return lambda r: r.ge(count(r), n, 'teleports')


@test('samurai_teleport', 'demo: the five places', p1=P1, timeout=1800)
def _(s):
    lightning(s, 'demo: the five places')
    s.wait(30)
    tele(s, None, after=70)          # over the opponent's head
    tele(s, 'LP', after=70)          # above, to the left
    tele(s, 'HP', after=70)          # above, to the right
    tele(s, 'LK', after=50)          # on the ground, to the left
    tele(s, 'HK', after=60)          # on the ground, to the right
    s.check('five teleports', seen(5))


@test('samurai_teleport', 'demo: out of an attack', p1=P1, timeout=1800)
def _(s):
    lightning(s, 'demo: out of an attack')
    s.close_in(70)
    s.wait(10)
    # a standing HP, cancelled into the teleport behind him
    s.p1.press('HP', frames=3)
    s.wait(9)
    tele(s, 'HK', after=40)
    # again from a crouching LK, back over to the left
    s.p1.press('LK', frames=3, d=2)
    s.wait(6)
    tele(s, 'LK', after=40)
    # and in the air: a jumping HP, then the teleport over the head
    s.p1.jump(8)
    s.wait(14)
    s.p1.press('HP', frames=3)
    s.wait(6)
    tele(s, None, after=70)
    s.check('three teleports out of attacks', seen(3))


@test('samurai_teleport', 'demo: one teleport after another', p1=P1, timeout=1800)
def _(s):
    lightning(s, 'demo: one teleport after another')
    s.wait(20)
    # from the ground over the head: he is in the air with a fresh jump, so again, and again
    # (the next press 37 frames after the last teleport started: earlier, while he forms
    # again, it is refused; later, he has landed)
    tele(s, None, after=28)
    tele(s, 'HP', after=6)
    tele(s, 'LP', after=50)
    # in a super jump, any number: three, drifting as he falls
    s.p1.super_jump(8)
    s.wait(16)
    tele(s, 'HP', after=6)
    tele(s, 'LP', after=6)
    tele(s, None, d=6, after=70)
    s.check('six teleports in a row', seen(6))
