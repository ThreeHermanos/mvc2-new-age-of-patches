"""Variable Cross (tools/variable_cross.py): quarter circle back + an assist button.

Side 1: Ryu, Ken (assist 1), Akuma (assist 2), so Ken is struct slot 2 and
Akuma slot 4. COST_ONE = 2 bars, COST_BOTH = 4, 600 frames. A partner is in play
while its struct's +0 (be_flag) is 1: an assist call's goes back to 0 about 160
screen frames after the call, a Variable Cross partner's stays 1.
The game runs about 1.27 logic frames per screen frame (turbo), so its 600
frames are about 470 screen frames.
"""
from dsl import test, nz, VS, slot_base

TEAM = 'ryu+ken+akuma'
FEATS = ['variable_cross']
KEN, AKUMA = 2, 4


def call(s, bars, *buttons):
    s.meter(0, bars=bars)
    s.snap('before', bars=s.bars(0))
    s.watch('w', bars=s.bars(0), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be),
            ken_act=s.c[KEN].act)
    s.p1.motion('214', *buttons)
    s.wait(300)                              # an assist would be long gone by now
    s.snap('later', bars=s.bars(0), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be),
           ken_x=s.c[KEN].x, ryu_x=s.pt[0].x)
    s.unwatch('w')


@test('variable_cross', 'qcb+A1 costs 2 bars and Ken fights beside Ryu', features=FEATS, p1=TEAM, p2=TEAM, isolate=True,
      priority=True, original=True)
def _(s):
    call(s, 3, 'A1')
    if s.original:                           # the original game: an assist call, gone by now
        s.check('no bar spent', lambda r: r.eq(min(r.values('w', 'bars')), 3, 'lowest bars'))
        s.check('Ken came and went', lambda r: r.true(1 in r.values('w', 'ken') and r['later.ken'] == 0,
                                                      'Ken', 'in (an assist), then gone',
                                                      (r.values('w', 'ken'), r['later.ken'])))
        return
    s.check('2 bars spent', lambda r: r.eq(min(r.values('w', 'bars')), 1, 'lowest bars (from 3)'))
    s.check('Ken still in 300 frames later', lambda r: r.eq(r['later.ken'], 1, 'Ken visible'))
    s.check('Akuma stays out', lambda r: r.eq(r['later.akuma'], 0, 'Akuma visible'))


@test('variable_cross', 'both assist buttons cost 4 bars and bring both partners', features=FEATS,
      p1=TEAM, p2=TEAM, priority=True, isolate=True, original=True)
def _(s):
    call(s, 4, 'A1', 'A2')
    if s.original:
        # The original's both-assist command is its own Variable Combination (the team
        # hyper): 3 bars, lowest 1, and nobody stays afterwards.
        s.check('the team hyper\'s 3 bars', lambda r: r.eq(min(r.values('w', 'bars')), 1, 'lowest bars (from 4)'))
        s.check('nobody stays', lambda r: r.eq((r['later.ken'], r['later.akuma']), (0, 0),
                                               '(Ken, Akuma) visible 300 frames later'))
        return
    s.check('4 bars spent', lambda r: r.eq(min(r.values('w', 'bars')), 0, 'lowest bars (from 4)'))
    s.check('both partners in', lambda r: r.eq((r['later.ken'], r['later.akuma']), (1, 1),
                                               '(Ken, Akuma) visible'))


@test('variable_cross', 'both buttons with 3 bars bring one partner for 2', features=FEATS, p1=TEAM, p2=TEAM, isolate=True,
      priority=True)
def _(s):
    call(s, 3, 'A1', 'A2')
    s.check('2 bars spent', lambda r: r.eq(min(r.values('w', 'bars')), 1, 'lowest bars (from 3)'))
    s.check('only the first partner', lambda r: r.eq((r['later.ken'], r['later.akuma']), (1, 0),
                                                     '(Ken, Akuma) visible'))


@test('variable_cross', 'with 1 bar the command does nothing (the button calls an assist)', features=FEATS,
      p1=TEAM, p2=TEAM, priority=True, isolate=True)
def _(s):
    call(s, 1, 'A1')
    s.check('no bar spent', lambda r: r.eq(min(r.values('w', 'bars')), 1, 'lowest bars'))
    s.check('Ken gone after the assist', lambda r: r.eq(r['later.ken'], 0, 'Ken visible after 300 frames'))


@test('variable_cross', 'it ends after 600 frames with Ken on point', features=FEATS, p1=TEAM, p2=TEAM, isolate=True,
      timeout=1500)
def _(s):
    s.meter(0, bars=3)
    s.p1.motion('214', 'A1')
    s.wait(40)
    s.mark('in')
    s.until('PT(0)==0x%08X' % (0x8C268340 + KEN * 0x5A4), 900, 'Ken becomes the point')
    s.mark('point')
    s.wait(120)
    s.snap('end', ryu=nz(s.c[0].be), ken=nz(s.c[KEN].be), point='PT(0)')

    def length(r):
        a, b = r.marks.get('in'), r.marks.get('point')
        if not a or not b:
            return r.true(False, 'marks', 'both', (a, b))
        return r.between(b[1] - a[1], 430, 560,
                         'screen frames until Ken is point (600 logic frames at turbo, about 470)')
    s.check('about 600 frames', length)
    s.check('Ryu hopped out', lambda r: r.eq(r['end.ryu'], 0, 'Ryu visible'))


@test('variable_cross', 'a win during it: all three stay, do their win poses, and the round ends', features=['quick_training'] + FEATS,
      p1=TEAM, p2='cable+cyclops+guile', isolate=True, timeout=1500)
def _(s):
    s.neutral()
    s.place(-60.0, 60.0)
    for off in (0xA6, 0xAE):                     # no health refill: a round that can end
        s.steps.append({'op': 'poke_gs', 'off': off, 'value': 0})
    s.meter(0, bars=5)
    s.p1.motion('214', 'A1', 'A2')
    s.wait(130)
    for m in (1, 2):
        s.poke(slot_base(m * 2 + 1) + 0x420, 16, 0)
        s.poke(slot_base(m * 2 + 1) + 0x424, 16, 0)
    s.health(1, 1)
    s.p1.press('HP', frames=3)
    s.until(f'u8(0x{VS:08X})==6', 700, 'the win')
    s.wait(40)
    s.snap('won', acts=s.c[0].act, ken=s.c[KEN].act, akuma=s.c[AKUMA].act, point='PT(0)')
    s.until(f'u8(0x{VS:08X})!=6', 400, 'the round goes on to its end')
    s.check('Ryu is the point', lambda r: r.eq(r['won.point'], slot_base(0), 'the point'))
    s.check('all in a win pose', lambda r: r.eq((r['won.acts'], r['won.ken'], r['won.akuma']), (22, 22, 22),
                                                'actions of (Ryu, Ken, Akuma)'))
