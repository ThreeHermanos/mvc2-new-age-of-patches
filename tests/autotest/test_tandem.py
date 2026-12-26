"""Tandem Attack (tools/tandem.py): LP + LK + assist 1, or HP + HK + assist 2.

Side 1: Ryu, Ken (assist 1, struct slot 2), Akuma (assist 2, slot 4). COST = 2 bars. The
freeze takes WINDOW = 200 game frames (about 157 screen frames at turbo) of input, then
the partner jumps in and plays the list. ST is the side's state (CONSTS in tools/tandem.py):
phase 1 the freeze, 2 coming in, 3 the list, 4 a hyper combo, 5 the last move, 0 none.
"""
import itertools

from dsl import test, nz, VS, slot_base

TEAM = 'ryu+ken+akuma'
FEATS = ['tandem']
TIMED = ['tandem', 'tandem_timed']      # the playback "as timed"
KEN, AKUMA = 2, 4
NML, SPECIAL, SUPER, CHANGE = 20, 21, 29, 28
TRIO = {'A1': ('LP', 'LK', 'A1'), 'A2': ('HP', 'HK', 'A2')}


def st(s, off, size=8):
    return f'u{size}(0x{s.sym("tandem.state") + off:08X})'


def watch(s, slot=KEN):
    s.watch('w', phase=st(s, 0), pos=st(s, 16, 16), count=st(s, 18, 16), left=st(s, 14, 16), sub=st(s, 2),
            bars=s.bars(0), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be), act=s.c[slot].act, x=s.c[slot].x, vx=s.c[slot].vx, y=s.c[slot].y,
            char=s.c[slot].field(0x158, 'u16'), ryu_act=s.c[0].act, ryu_x=s.c[0].x, foe_x=s.pt[1].x,
            stop=f'u8(0x{VS + 6:08X})', combo=f'u8(0x{VS + 0x4E:08X})')


def start(s, bars=5, button='A1', gap=120.0):
    s.neutral()
    s.place(-gap / 2, gap / 2)
    s.meter(0, bars=bars)
    s.wait(5)
    watch(s, AKUMA if button == 'A2' else KEN)
    s.p1.press(*TRIO[button])
    s.p1.seq([(5, [], 8)])


def runs(s):
    """Side 1's list, for a snap: entry -> stick and buttons << 16 | pressed << 8 | frames."""
    b = s.sym('tandem.runs')
    return {f'e{i}': f'u16(0x{b + i * 4:08X})*65536+u8(0x{b + i * 4 + 3:08X})*256+u8(0x{b + i * 4 + 2:08X})' for i in range(12)}


def ran(r, a, b):
    """The values `a` in order, each before the next, are among `b`."""
    it = iter(b)
    return all(x in it for x in a)


for _timed in (False, True):
    @test('tandem_timed' if _timed else 'tandem', 'LP+LK+A1: 2 bars, a freeze, Ken does LP LK HP and hops out', features=TIMED if _timed else FEATS, p1=TEAM, p2=TEAM,
          isolate=True, priority=True)
    def _(s):
        start(s)
        s.shot('freeze')
        s.p1.seq([(5, ['LP'], 3), (5, [], 5), (5, ['LK'], 3), (5, [], 5), (5, ['HP'], 3), (5, [], 5)])
        s.wait(90)
        s.shot('freeze_late')
        s.until(f'{st(s, 0)}==3', 320, 'the list begins')
        s.shot('playing')
        s.wait(15)
        s.shot('playing2')
        s.wait(265)
        s.snap('end', bars=s.bars(0), ken=nz(s.c[KEN].be), phase=st(s, 0), ryu=s.c[0].act)
        s.check('2 bars spent', lambda r: r.eq(min(r.values('w', 'bars')), 3, 'lowest bars (from 5)'))
        s.check('3 presses kept', lambda r: r.ge(max(r.values('w', 'count')), 3, 'entries on the list'))
        s.check('the phases in order', lambda r: r.eq(r.values('w', 'phase'), [0, 1, 2, 3, 5, 0], 'phase'))
        s.check('Ken attacks', lambda r: r.true(NML in r.values('w', 'act'), 'Ken', 'a normal', r.values('w', 'act')))
        s.check('three normals hit', lambda r: r.ge(max(r.values('w', 'combo')), 3, 'combo hits'))
        s.check('Akuma stays out', lambda r: r.eq(r.values('w', 'akuma'), [0], 'Akuma in'))
        s.check('Ken gone', lambda r: r.eq((r['end.ken'], r['end.phase']), (0, 0), '(Ken in, phase) at the end'))


@test('tandem', 'A2 brings Akuma', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s, button='A2')
    s.p1.seq([(5, ['HP'], 3), (5, [], 5)])
    s.wait(300)
    s.snap('end', akuma=nz(s.c[AKUMA].be), phase=st(s, 0))
    s.check('Akuma came', lambda r: r.eq((max(r.values('w', 'akuma')), max(r.values('w', 'ken'))), (1, 0), '(Akuma, Ken) in'))
    s.check('Akuma attacks', lambda r: r.true(NML in r.values('w', 'act'), 'Akuma', 'a normal', r.values('w', 'act')))
    s.check('and leaves', lambda r: r.eq((r['end.akuma'], r['end.phase']), (0, 0), '(in, phase)'))


@test('tandem', 'a string into a special: c.LK c.HP tatsu', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(2, ['LK'], 3), (2, [], 4), (2, ['HP'], 3), (2, [], 3), (1, [], 2), (4, [], 2), (4, ['HK'], 3), (5, [], 4)])
    s.snap('list', **runs(s))
    s.check('the list', lambda r: r.true(True, 'list', '-', [hex(r[f'list.e{i}']) for i in range(12)]))
    s.wait(340)
    s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0))
    s.check('normals, then a special', lambda r: r.true(ran(r, [NML, SPECIAL], r.values('w', 'act')), 'Ken',
                                                        'normal then special', r.values('w', 'act')))
    s.check('combo', lambda r: r.ge(max(r.values('w', 'combo')), 3, 'combo hits'))
    s.check('leaves', lambda r: r.eq((r['end.ken'], r['end.phase']), (0, 0), '(in, phase)'))


@test('tandem', 'a hyper combo ends the list; the rest is dropped', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(5, ['LP'], 3), (5, [], 3), (2, [], 2), (3, [], 2), (6, [], 2), (6, ['LP', 'HP'], 3), (5, [], 4),
              (5, ['HK'], 3), (5, [], 4), (5, ['HK'], 3), (5, [], 4)])
    s.wait(500)
    s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0), bars=s.bars(0), stop=f'u8(0x{VS + 6:08X})')
    s.check('hyper combo phase', lambda r: r.true(4 in r.values('w', 'phase'), 'phase', '4', r.values('w', 'phase')))
    s.check('time left goes at once', lambda r: r.eq(
        [d['left'] for _, _, d in r.watches['w'] if d['phase'] == 4][:1], [0], 'left at the hyper combo'))
    s.check('no move after it', lambda r: r.true(
        NML not in [d['act'] for _, _, d in r.watches['w'] if d['phase'] in (4, 5)], 'Ken', 'no normal', 'acts'))
    s.check('it costs a bar more', lambda r: r.eq(min(r.values('w', 'bars')), 2, 'lowest bars (from 5)'))
    s.check('leaves, no stop left', lambda r: r.eq((r['end.ken'], r['end.phase'], r['end.stop']), (0, 0, 0), '(in, phase, stop)'))


def refused(s, why):
    s.wait(150)
    s.check(why, lambda r: r.eq(max(r.values('w', 'phase')), 0, 'phase'))


for _timed in (False, True):
    @test('tandem_timed' if _timed else 'tandem', 'refused with 1 bar', features=TIMED if _timed else FEATS, p1=TEAM, p2=TEAM, isolate=True)
    def _(s):
        start(s, bars=1)
        refused(s, 'no tandem')
        s.check('no bar spent', lambda r: r.eq(r.values('w', 'bars'), [1], 'bars'))


@test('tandem', 'refused with that partner knocked out, and alone', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    s.neutral()
    s.poke(slot_base(KEN) + 0x420, 16, 0)
    s.poke(slot_base(KEN) + 0x424, 16, 0)
    start(s)
    refused(s, 'Ken knocked out: no tandem')
    s.poke(slot_base(AKUMA) + 0x420, 16, 0)
    s.poke(slot_base(AKUMA) + 0x424, 16, 0)
    s.wait(120)
    s.meter(0, bars=5)
    s.p1.press(*TRIO['A2'])
    s.wait(150)
    s.check('alone: no tandem', lambda r: r.eq(max(r.values('w', 'phase')), 0, 'phase'))
    s.check('no bar spent', lambda r: r.ge(min(r.values('w', 'bars')), 5, 'bars'))


@test('tandem', 'the assist buttons are not played back', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    # an assist, a snapback, both assists (a team hyper combo), then LP
    s.p1.seq([(5, ['A2'], 3), (5, [], 4), (2, [], 2), (3, [], 2), (6, [], 2), (6, ['A1'], 3), (5, [], 4),
              (5, ['A1', 'A2'], 3), (5, [], 20), (5, ['LP'], 3), (5, [], 4)])
    s.wait(340)
    s.check('Akuma never comes', lambda r: r.eq(max(r.values('w', 'akuma')), 0, 'Akuma in'))
    s.check('only the 2 bars', lambda r: r.eq(min(r.values('w', 'bars')), 3, 'lowest bars'))
    s.check('LP is done', lambda r: r.true(NML in r.values('w', 'act'), 'Ken', 'a normal', r.values('w', 'act')))


@test('tandem', 'the point is free: it jumps and attacks meanwhile', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(5, ['LP'], 3), (5, [], 5)] * 5)
    s.until(f'{st(s, 0)}>=2', 200, 'the freeze ends')
    s.p1.seq([(5, [], 4), (8, [], 3), (5, [], 10), (5, ['HK'], 3)])
    s.wait(280)
    s.check('Ryu jumps and attacks', lambda r: r.true(ran(r, [2, 3, NML], r.values('w', 'ryu_act')), 'Ryu',
                                                      'jump, then a normal', r.values('w', 'ryu_act')))
    s.check('Ken keeps to the list', lambda r: r.true(2 not in r.values('w', 'act'), 'Ken', 'no jump', r.values('w', 'act')))


@test('tandem', 'a launcher and an air combo', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(2, ['HP'], 3), (5, [], 3), (8, [], 5), (5, [], 9),
              (5, ['LP'], 3), (5, [], 4), (5, ['LK'], 3), (5, [], 4), (5, ['HP'], 3), (5, [], 4)])
    s.snap('list', **runs(s))
    s.check('the list', lambda r: r.true(True, 'list', '-', [hex(r[f'list.e{i}']) for i in range(12)]))
    s.wait(380)
    s.check('combo', lambda r: r.ge(max(r.values('w', 'combo')), 4, 'combo hits'))
    s.check('acts', lambda r: r.true(14 in r.values('w', 'act'), 'Ken', 'a super jump', r.values('w', 'act')))
    s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0))
    s.check('leaves', lambda r: r.eq((r['end.ken'], r['end.phase']), (0, 0), '(in, phase)'))


@test('tandem', 'the partner is hit: the rest is dropped', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s, gap=200.0)
    s.p1.seq([(5, ['HK'], 3), (5, [], 5)] * 5)
    s.until(f'{st(s, 0)}>=2', 200, 'the freeze ends')
    s.p2.seq([(5, [], 10), (6, [], 2), (2, [], 2), (3, [], 2), (3, ['HP'], 3), (5, [], 2)])      # a dragon punch
    s.wait(330)
    s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0))
    s.check('ends', lambda r: r.eq((r['end.ken'], r['end.phase']), (0, 0), '(in, phase)'))
    s.check('acts', lambda r: r.say(str(r.values('w', 'act'))) or r.true(True, 'acts', '-', '-'))


@test('tandem', 'charge moves need no charge: Guile\'s boom, then his flash kick', features=FEATS, p1='ryu+guile+akuma',
      p2=TEAM, isolate=True)
def _(s):
    start(s, gap=300.0)
    s.p1.seq([(5, [], 6), (4, [], 4), (6, [], 2), (6, ['HP'], 3), (5, [], 8), (2, [], 5), (8, [], 1), (8, ['HK'], 3), (5, [], 4)])
    s.snap('list', **runs(s))
    s.wait(380)
    s.check('the list', lambda r: r.true(True, 'list', '-', [hex(r[f'list.e{i}']) for i in range(12)]))
    s.check('two specials', lambda r: r.ge(len({int(d['char']) for _, _, d in r.watches['w'] if d['act'] == SPECIAL}), 2,
                                           'specials (by animation)'))
    s.check('acts', lambda r: r.true(NML not in r.values('w', 'act'), 'Guile', 'no normal', r.values('w', 'act')))


for _timed in (False, True):
    @test('tandem_timed' if _timed else 'tandem', 'nothing pressed: the partner comes and goes', features=TIMED if _timed else FEATS, p1=TEAM, p2=TEAM, isolate=True)
    def _(s):
        start(s)
        s.wait(340)
        s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0))
        s.check('came and went', lambda r: r.eq((max(r.values('w', 'ken')), r['end.ken'], r['end.phase']), (1, 0, 0), '(came, in, phase)'))
        s.check('no attack', lambda r: r.true(NML not in r.values('w', 'act'), 'Ken', 'no normal', r.values('w', 'act')))


for _timed in (False, True):
    @test('tandem_timed' if _timed else 'tandem', 'side 2 does it, facing left', features=TIMED if _timed else FEATS, p1=TEAM, p2=TEAM, isolate=True)
    def _(s):
        s.neutral()
        s.place(-60.0, 60.0)
        s.meter(1, bars=5)
        s.wait(5)
        s.watch('w', phase=st(s, 32), act=s.c[KEN + 1].act, x=s.c[KEN + 1].x, combo=f'u8(0x{VS + 0x4F:08X})', bars=s.bars(1),
                left=st(s, 46, 16), count=st(s, 50, 16))
        s.p2.press(*TRIO['A1'])
        s.p2.seq([(5, [], 8), (2, ['LK'], 3), (2, [], 4), (2, ['HP'], 3), (2, [], 3), (3, [], 2), (6, [], 2), (6, ['HP'], 3), (5, [], 4)])
        s.wait(380)
        s.snap('end', ken=nz(s.c[KEN + 1].be), phase=st(s, 32))
        s.check('normals, then a special', lambda r: r.true(ran(r, [NML, SPECIAL], r.values('w', 'act')), 'Ken', 'normal then special',
                                                            r.values('w', 'act')))
        s.check('from the right edge', lambda r: r.ge(max(r.values('w', 'x')), 250, 'x'))
        s.check('leaves', lambda r: r.eq((r['end.ken'], r['end.phase'], min(r.values('w', 'bars'))), (0, 0, 3), '(in, phase, bars)'))


@test('tandem', 'while it lasts: no assist, no tag, no second tandem, no delayed hyper combo', features=FEATS, p1=TEAM, p2=TEAM,
      isolate=True)
def _(s):
    start(s, gap=200.0)
    s.p1.seq([(5, ['HK'], 3), (5, [], 4)] * 8)
    s.until(f'{st(s, 0)}==3', 320, 'the list begins')
    s.p1.press('A2')
    s.wait(12)
    s.p1.press('LP', 'LK')
    s.wait(12)
    s.p1.press(*TRIO['A2'])
    s.wait(10)
    s.snap('during', phase=st(s, 0), bars=s.bars(0))
    s.p1.motion('236', 'LP', 'HP')          # the point's own hyper combo is allowed
    s.wait(25)
    s.p1.motion('236', 'LP', 'HP')          # no delayed hyper combo calls a partner
    s.wait(480)
    s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0), stop=f'u8(0x{VS + 6:08X})', point='PT(0)')
    s.check('it was still on', lambda r: r.eq(r['during.phase'], 3, 'phase'))
    s.check('Akuma never comes', lambda r: r.eq(max(r.values('w', 'akuma')), 0, 'Akuma in'))
    s.check('Ryu does his hyper combo', lambda r: r.true(SUPER in [d['ryu_act'] for _, _, d in r.watches['w'] if d['phase'] != 1], 'Ryu',
                                                         'a hyper combo', r.values('w', 'ryu_act')))
    s.check('all over', lambda r: r.eq((r['end.ken'], r['end.phase'], r['end.stop'], r['end.point']), (0, 0, 0, slot_base(0)),
                                       '(Ken in, phase, stop, point)'))


@test('tandem', 'the point is knocked out during it: it ends and the fight goes on', features=['quick_training'] + FEATS, p1=TEAM,
      p2=TEAM, isolate=True)
def _(s):
    s.neutral()
    for off in (0xA6, 0xAE):
        s.steps.append({'op': 'poke_gs', 'off': off, 'value': 0})
    start(s, gap=120.0)
    s.p1.seq([(2, ['HK'], 3), (5, [], 4)] * 8)
    s.until(f'{st(s, 0)}==3', 320, 'the list begins')
    s.health(0, 1)
    s.poke_f(s.pt_addr(1, 0x34), 20.0)
    for _ in range(6):
        s.p2.press('LP')
        s.wait(8)
    s.wait(480)
    s.snap('end', phase=st(s, 0), point='PT(0)', be=nz(s.pt[0].be), stop=f'u8(0x{VS + 6:08X})', vs=f'u8(0x{VS:08X})',
           hp=s.c[0].health, ryu=nz(s.c[0].be))
    s.check('Ryu is out', lambda r: r.eq((r['end.hp'], r['end.ryu']), (0, 0), '(health, in)'))
    s.check('a partner is the point', lambda r: r.true(r['end.point'] != slot_base(0) and r['end.be'] == 1, 'the point',
                                                       'a partner, in', (hex(r['end.point']), r['end.be'])))
    s.check('the fight goes on', lambda r: r.eq((r['end.phase'], r['end.stop'], r['end.vs']), (0, 0, 4), '(phase, stop, vs_st)'))


BOTH = ['tandem', 'variable_cross']


@test('tandem', 'with Variable Cross built: each has its command, neither starts in the other', features=BOTH, p1=TEAM, p2=TEAM,
      isolate=True)
def _(s):
    start(s)                                 # LP+LK+A1: the tandem, not Variable Cross
    s.p1.seq([(5, ['HK'], 3), (5, [], 4)] * 4)
    s.until(f'{st(s, 0)}==3', 320, 'the list begins')
    s.p1.motion('214', 'A1')                 # refused: a partner is in
    s.wait(380)
    vc = f'u16(0x{s.sym("variable_cross.state"):08X})'
    s.snap('one', bars=s.bars(0), vc=vc, phase=st(s, 0))
    s.check('the tandem alone', lambda r: r.eq((r['one.bars'], r['one.vc'], max(r.values('w', 'phase')) > 0), (3, 0, True),
                                               '(bars, Variable Cross time, tandem)'))
    s.meter(0, bars=5)
    s.wait(60)
    s.p1.motion('214', 'A1')
    s.wait(120)
    s.snap('two', vc=vc, bars=s.bars(0))
    s.p1.press(*TRIO['A2'])
    s.wait(60)
    s.snap('three', phase=st(s, 0), vc=vc, bars=s.bars(0))
    s.check('Variable Cross runs', lambda r: r.true(r['two.vc'] > 0, 'its time', '> 0', r['two.vc']))
    s.check('no tandem in it', lambda r: r.eq((r['three.phase'], r['three.bars']), (0, 3), '(phase, bars)'))


@test('tandem', 'with Custom Combo built: refused during it', features=['tandem', 'custom_combo'], p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    s.neutral()
    s.place(-150.0, 150.0)
    s.meter(0, bars=5)
    s.wait(5)
    watch(s)
    cc = f'u16(0x{s.sym("custom_combo.state"):08X})'
    s.p1.motion('63214', 'LP', 'HP')
    s.wait(70)
    s.snap('cc', time=cc, bars=s.bars(0))
    s.p1.press(*TRIO['A1'])
    s.wait(30)
    s.snap('in', time=cc, phase=st(s, 0))
    s.check('Custom Combo is on', lambda r: r.true(r['cc.time'] > 0, 'its time', '> 0', (r['cc.time'], r['cc.bars'])))
    s.check('no tandem', lambda r: r.eq((r['in.phase'], r['in.time'] > 0), (0, True), '(phase, Custom Combo on)'))
    s.until(f'{cc}==0', 900, 'Custom Combo ends')
    s.meter(0, bars=5)
    s.neutral()
    s.wait(120)
    s.p1.press(*TRIO['A1'])
    s.wait(20)
    s.snap('after', phase=st(s, 0))
    s.check('and done after it', lambda r: r.eq(r['after.phase'], 1, 'phase'))


@test('tandem', 'beside the other Mayhem systems', p1=TEAM, p2=TEAM, isolate=True,
      features=['tandem', 'variable_cross', 'custom_combo', 'universal_cancel', 'parry', 'speed_up', 'flight', 'air_dash',
                'escape_win_poses', 'true_reversal', 'quick_rise'])
def _(s):
    start(s)
    s.p1.seq([(2, ['HP'], 3), (5, [], 3), (8, [], 5), (5, [], 9),
              (5, ['LP'], 3), (5, [], 4), (5, ['LK'], 3), (5, [], 4), (5, ['HP'], 3), (5, [], 4)])
    s.wait(380)
    s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0), bars=s.bars(0))
    s.check('combo', lambda r: r.ge(max(r.values('w', 'combo')), 4, 'combo hits'))
    s.check('leaves', lambda r: r.eq((r['end.ken'], r['end.phase'], min(r.values('w', 'bars'))), (0, 0, 3), '(in, phase, lowest bars)'))


@test('tandem', 'the list goes on when it is blocked', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(5, ['LP'], 3), (5, [], 5), (5, ['LK'], 3), (5, [], 5), (5, ['HP'], 3), (5, [], 5)])
    s.p2.guard('stand')
    s.wait(340)
    s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0), hp=s.pt[1].health)
    s.watch('g', guard=s.pt[1].act)
    s.check('all of it done', lambda r: r.eq((max(r.values('w', 'pos')) >= 5, r['end.ken'], r['end.phase']), (True, 0, 0),
                                             '(end of the list, in, phase)'))
    s.check('no combo', lambda r: r.eq(max(r.values('w', 'combo')), 0, 'combo hits'))
    s.check('Ken attacks three times', lambda r: r.ge(len({int(d['char']) for _, _, d in r.watches['w'] if d['act'] == NML}), 3,
                                                      'normals (by animation)'))


@test('tandem', 'it cancels a normal attack', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    s.neutral()
    s.place(-30.0, 30.0)
    s.meter(0, bars=5)
    s.wait(5)
    watch(s)
    s.p1.seq([(5, ['HP'], 3)])
    s.wait(8)
    s.p1.press(*TRIO['A1'])
    s.p1.seq([(5, [], 8), (5, ['HP'], 3), (5, [], 5)])
    s.wait(310)
    s.check('started in the normal', lambda r: r.true(any(d['phase'] == 1 and d['combo'] >= 1 for _, _, d in r.watches['w']),
                                                      'the freeze', 'with the hit still counted',
                                                      [(d['phase'], d['ryu_act'], d['combo']) for _, _, d in r.watches['w']][:12]))
    s.check('combo', lambda r: r.ge(max(r.values('w', 'combo')), 2, 'combo hits'))


# --- no throws for the partner -------------------------------------------------------------------
CAUGHT = 2
TURN = [(6, [], 2), (3, [], 2), (2, [], 2), (1, [], 2), (4, [], 2), (7, [], 2), (8, [], 2)]
BACK_HALF = [(6, [], 2), (3, [], 2), (2, [], 2), (1, [], 2)]


def foe(s):
    s.watch('t', foe=s.pt[1].field(5, 'u8'), hp=s.pt[1].health)


def no_throw(s):
    s.check('no grab', lambda r: r.true(CAUGHT not in r.values('t', 'foe'), 'the opponent', 'never caught', r.values('t', 'foe')))


def to_point(s, slot=KEN):
    """The partner tagged in, close to the opponent."""
    s.until(f'{st(s, 0)}==0', 600, 'the tandem is over')
    s.wait(60)
    s.p1.press('LP', 'LK')
    s.wait(150)
    s.snap('tagged', point='PT(0)')
    s.check('tagged in', lambda r: r.eq(r['tagged.point'], slot_base(slot), 'the point'))
    s.place(-20.0, 20.0)
    s.wait(3)


for _timed in (False, True):
    @test('tandem_timed' if _timed else 'tandem', 'a throw press up close is the normal attack, and the list goes on', features=TIMED if _timed else FEATS, p1=TEAM, p2=TEAM, isolate=True)
    def _(s):
        start(s)
        foe(s)
        s.p1.seq([(6, [], 12), (6, ['HP'], 3), (5, [], 8), (4, ['HK'], 3), (5, [], 5)])
        s.wait(340)
        s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0))
        no_throw(s)
        s.check('normals', lambda r: r.ge(len({int(d['char']) for _, _, d in r.watches['w'] if d['act'] == NML}), 2, 'normals (by animation)'))
        s.check('they hit', lambda r: r.true(min(r.values('t', 'hp')) < 144, 'health', 'less', min(r.values('t', 'hp'))))
        s.check('leaves', lambda r: r.eq((r['end.ken'], r['end.phase']), (0, 0), '(in, phase)'))


@test('tandem', 'the same press throws again once he is the point', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(5, ['LP'], 3), (5, [], 5)])
    to_point(s)
    foe(s)
    s.p1.seq([(6, [], 3), (6, ['HP'], 3), (5, [], 5)])
    s.wait(60)
    s.check('thrown', lambda r: r.true(CAUGHT in r.values('t', 'foe'), 'the opponent', 'caught', r.values('t', 'foe')))


for _timed in (False, True):
    @test('tandem_timed' if _timed else 'tandem', 'an air throw press side by side is the air attack', features=TIMED if _timed else FEATS, p1=TEAM, p2=TEAM, isolate=True)
    def _(s):
        start(s)
        s.p1.seq([(5, [], 10), (8, [], 14), (6, ['HP'], 3), (5, [], 5)])
        s.until(f'{st(s, 0)}==3', 320, 'the list begins')
        foe(s)
        s.until(f'{s.c[KEN].act}==2', 100, 'Ken jumps')
        s.p2.seq([(8, [], 5)], wait=False)
        s.until(f'{s.c[KEN].field(0x1F9, "u8")}==2', 100, 'Ken in the air')
        for base, x in ((slot_base(1), 20.0), (slot_base(KEN), -20.0)):
            s.poke_f(base + 0x34, x)
        s.wait(200)
        no_throw(s)
        s.check('an attack in the air', lambda r: r.true(any(d['act'] == NML and d['y'] > 20 for _, _, d in r.watches['w']), 'Ken', 'an air normal',
                                                         r.values('w', 'act')))
        s.check('it hits', lambda r: r.true(min(r.values('t', 'hp')) < 144, 'health', 'less', min(r.values('t', 'hp'))))


@test('tandem', 'the same air press throws again once he is the point', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(5, ['LP'], 3), (5, [], 5)])
    to_point(s)
    foe(s)
    s.p2.seq([(8, [], 5)], wait=False)
    s.p1.seq([(8, [], 5)])
    s.until(f'{s.c[KEN].field(0x1F9, "u8")}==2 and {s.pt[1].field(0x1F9, "u8")}==2', 60, 'both in the air')
    s.wait(5)
    s.p1.seq([(6, [], 1), (6, ['HP'], 3), (5, [], 5)])
    s.wait(60)
    s.check('thrown', lambda r: r.true(CAUGHT in r.values('t', 'foe'), 'the opponent', 'caught', r.values('t', 'foe')))


ZANGIEF = 'ryu+zangief+akuma'
SKIPS = {'Zangief\'s Spinning Pile Driver': (ZANGIEF, TURN + [(8, ['HP'], 3)]),
         'Zangief\'s Final Atomic Buster': (ZANGIEF, TURN + [(8, ['LP', 'HP'], 3)]),
         'Zangief\'s Ultra Final Atomic Buster': (ZANGIEF, TURN + [(8, ['LK', 'HK'], 3)]),
         'Morrigan\'s Vector Drain': ('ryu+morrigan+akuma', BACK_HALF + [(4, ['HP'], 3)]),
         'Cyclops\'s half circle back + punch': ('ryu+cyclops+akuma', BACK_HALF + [(4, ['HP'], 3)]),
         'Cammy\'s Hooligan Combination': ('ryu+cammy+akuma', [(2, [], 2), (1, [], 2), (4, ['HK'], 3)]),
         'Spiral\'s Metamorphose': ('ryu+spiral+akuma', [(2, [], 2), (1, [], 2), (4, ['LP', 'HP'], 3)])}
for (_name, (_team, _seq)), _timed in itertools.product(SKIPS.items(), (False, True)):
    @test('tandem_timed' if _timed else 'tandem', f'passed over: {_name}', features=TIMED if _timed else FEATS, p1=_team, p2=TEAM, isolate=True)
    def _(s, seq=_seq, timed=_timed):
        if timed and seq[:7] == TURN:       # as quick as it has to be for a player to do it on the ground
            seq = TURN[:5] + [(7, [], 1)] + seq[7:]
        start(s)
        foe(s)
        s.p1.seq([(5, ['LP'], 3), (5, [], 8)] + seq + [(5, [], 20), (5, ['LK'], 3), (5, [], 5)])
        s.snap('list', **runs(s))
        s.wait(380)
        s.snap('end', partner=nz(s.c[KEN].be), phase=st(s, 0))
        no_throw(s)
        s.check('no special, no hyper', lambda r: r.true(not {SPECIAL, SUPER, 23, 30} & set(r.values('w', 'act')), 'its acts', 'none', r.values('w', 'act')))
        s.check('no bar spent', lambda r: r.eq(min(r.values('w', 'bars')), 3, 'bars'))
        s.check('the two normals', lambda r: r.eq(len({int(d['char']) for _, _, d in r.watches['w'] if d['act'] == NML}), 2, 'normals (by animation)'))
        s.check('no jump', lambda r: r.true(max(d['y'] for _, _, d in r.watches['w'] if d['phase'] == 3) < 10, 'y', 'on the ground',
                                            max(d['y'] for _, _, d in r.watches['w'] if d['phase'] == 3)))
        s.check('leaves', lambda r: r.eq((r['end.partner'], r['end.phase']), (0, 0), '(in, phase)'))


for _name, _press, _bars in (('Spinning Pile Driver', ['HP'], 3), ('Final Atomic Buster', ['LP', 'HP'], 2)):
    @test('tandem', f'after it Zangief\'s {_name} works again', features=FEATS, p1=ZANGIEF, p2=TEAM, isolate=True)
    def _(s, press=_press, bars=_bars):
        start(s)
        s.p1.seq([(5, ['LP'], 3), (5, [], 5)])
        to_point(s)
        foe(s)
        s.p1.seq(TURN + [(8, press, 3), (5, [], 5)])
        s.wait(150)
        s.snap('end', bars=s.bars(0))
        s.check('caught', lambda r: r.true(CAUGHT in r.values('t', 'foe'), 'the opponent', 'caught', r.values('t', 'foe')))
        s.check('its cost', lambda r: r.true(bars <= r['end.bars'] <= bars + 1, 'bars', bars, r['end.bars']))


# --- nor for the point; the opponent throws as ever ---------------------------------------------
def point_during(s, gap=40.0):
    """The point and the opponent close together while the partner's list, only jumps, goes on."""
    start(s)
    s.p1.seq([(8, [], 8), (5, [], 8)] * 7 + [(5, ['LP'], 3), (5, [], 5)])
    s.until(f'{st(s, 0)}==3', 320, 'the list begins')
    foe(s)
    s.place(-gap / 2, gap / 2)
    s.watch('p', phase=st(s, 0), act=s.pt[0].act, me=s.pt[0].field(5, 'u8'), bars=s.bars(0), y=s.pt[0].y)


def live(r):
    return [d for _, _, d in r.watches['p'] if d['phase'] > 0]


for _timed in (False, True):
    @test('tandem_timed' if _timed else 'tandem', 'the point\'s throw press up close is the normal attack', features=TIMED if _timed else FEATS, p1=TEAM, p2=TEAM, isolate=True)
    def _(s):
        point_during(s)
        s.p1.seq([(6, [], 2), (6, ['HP'], 3), (5, [], 5)])
        s.snap('mid', phase=st(s, 0))
        s.wait(60)
        s.check('during it', lambda r: r.true(r['mid.phase'] > 0, 'phase', 'on', r['mid.phase']))
        no_throw(s)
        s.check('a normal', lambda r: r.true(NML in [d['act'] for d in live(r)], 'Ryu', 'a normal', sorted({d['act'] for d in live(r)})))


@test('tandem', 'the point\'s air throw press is the air attack', features=FEATS, p1='ken+ryu+akuma', p2=TEAM, isolate=True)
def _(s):
    point_during(s)
    s.p2.seq([(8, [], 5)], wait=False)
    s.p1.seq([(8, [], 5)])
    s.until(f'{s.pt[0].field(0x1F9, "u8")}==2 and {s.pt[1].field(0x1F9, "u8")}==2', 60, 'both in the air')
    s.wait(5)
    s.p1.seq([(6, [], 1), (6, ['HP'], 3), (5, [], 5)])
    s.snap('mid', phase=st(s, 0))
    s.wait(60)
    s.check('during it', lambda r: r.true(r['mid.phase'] > 0, 'phase', 'on', r['mid.phase']))
    no_throw(s)
    s.check('an air normal', lambda r: r.true(any(d['act'] == NML and d['y'] > 20 for d in live(r)), 'Ryu', 'an air normal', sorted({d['act'] for d in live(r)})))


Z_POINT = 'zangief+ken+akuma'
for _name, _press, _cost in (('Spinning Pile Driver', ['HP'], 0), ('Final Atomic Buster', ['LP', 'HP'], 1)):
    @test('tandem', f'Zangief on point: no {_name} during it, and it is back after', features=FEATS, p1=Z_POINT, p2=TEAM, isolate=True)
    def _(s, press=_press, cost=_cost):
        point_during(s)
        s.p1.seq(TURN + [(8, press, 3), (5, [], 5)])
        s.snap('mid', phase=st(s, 0), bars=s.bars(0), caught=s.pt[1].field(5, 'u8'))
        s.until(f'{st(s, 0)}==0', 600, 'the tandem is over')
        s.wait(60)
        s.snap('over', bars=s.bars(0))
        s.meter(0, bars=5)
        s.place(-20.0, 20.0)
        s.wait(3)
        s.watch('u', foe=s.pt[1].field(5, 'u8'))
        s.p1.seq(TURN + [(8, press, 3), (5, [], 5)])
        s.wait(150)
        s.snap('end', bars=s.bars(0))
        s.check('refused', lambda r: r.eq((r['mid.phase'] > 0, r['mid.bars'], r['over.bars']), (True, 3, 3), '(during it, bars, bars after it)'))
        s.check('no special, no hyper, no grab', lambda r: r.true(not {SPECIAL, SUPER, 23, 30} & {d['act'] for d in live(r)}, 'Zangief', 'none',
                                                                  sorted({d['act'] for d in live(r)})))
        s.check('back after it', lambda r: r.true(CAUGHT in r.values('u', 'foe'), 'the opponent', 'caught', r.values('u', 'foe')))
        s.check('its cost', lambda r: r.true(5 - cost <= r['end.bars'] + (1 if cost else 0) and r['end.bars'] <= 5 - cost + (1 if cost else 0), 'bars', 5 - cost, r['end.bars']))


for _timed in (False, True):
    @test('tandem_timed' if _timed else 'tandem', 'the opponent throws the point during it', features=TIMED if _timed else FEATS, p1=TEAM, p2=TEAM, isolate=True)
    def _(s):
        point_during(s)
        s.p2.seq([(6, [], 2), (6, ['HP'], 3), (5, [], 5)])
        s.snap('mid', phase=st(s, 0))
        s.wait(60)
        s.check('Ryu is thrown', lambda r: r.true(any(d['me'] == CAUGHT for d in live(r)), 'Ryu', 'caught during it', sorted({d['me'] for d in live(r)})))


@test('tandem', 'the ban ends when the partner is hit out of it', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(5, ['LP'], 3), (5, [], 5)] * 9)
    s.until(f'{st(s, 0)}==3', 320, 'the list begins')
    s.poke(slot_base(KEN) + 5, 8, 3)              # PL_DAMAGE
    s.until(f'{st(s, 0)}==0', 60, 'it is over')
    s.wait(90)
    foe(s)
    s.place(-20.0, 20.0)
    s.wait(3)
    s.p1.seq([(6, [], 2), (6, ['HP'], 3), (5, [], 5)])
    s.wait(60)
    s.check('Ryu throws', lambda r: r.true(CAUGHT in r.values('t', 'foe'), 'the opponent', 'caught', r.values('t', 'foe')))


@test('tandem', 'half circle back + HK is Akuma\'s Tatsumaki, as out of a throw\'s reach', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s, button='A2')
    foe(s)
    s.p1.seq(BACK_HALF + [(4, ['HK'], 3), (5, [], 5)])
    s.wait(340)
    no_throw(s)
    s.check('a special', lambda r: r.true(SPECIAL in r.values('w', 'act'), 'Akuma', 'a special', r.values('w', 'act')))


@test('tandem', 'while it lasts: the point\'s own snapback and guard; no variable counter', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s, gap=70.0)
    s.p1.seq([(5, ['LP'], 3), (5, [], 4)] * 8)
    s.until(f'{st(s, 0)}==3', 320, 'the list begins')
    s.p1.motion('236', 'A2')
    s.wait(20)
    s.snap('snap', phase=st(s, 0), bars=s.bars(0), foe='PT(1)')
    s.p1.guard('stand')
    s.p2.press('LP')
    s.wait(8)
    s.p1.motion('412', 'A2')
    s.wait(30)
    s.snap('counter', phase=st(s, 0), bars=s.bars(0), point='PT(0)')
    s.wait(380)
    s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0), point='PT(0)')
    s.check('on for both', lambda r: r.true(r['snap.phase'] in (2, 3) and r['counter.phase'] in (2, 3), 'phases', '2 or 3',
                                            (r['snap.phase'], r['counter.phase'])))
    s.check('the counter spends nothing, Ryu stays', lambda r: r.eq((r['counter.bars'], r['counter.point']), (r['snap.bars'], slot_base(0)),
                                                                    '(bars, point)'))
    s.check('Akuma never comes', lambda r: r.eq(max(r.values('w', 'akuma')), 0, 'Akuma in'))
    s.check('all over', lambda r: r.eq((r['end.ken'], r['end.phase'], r['end.point']), (0, 0, slot_base(0)), '(in, phase, point)'))


@test('tandem', 'the point snaps the opponent back during it: the partner fights the new one', features=FEATS, p1=TEAM, p2=TEAM,
      isolate=True)
def _(s):
    start(s, gap=50.0)
    s.p1.seq([(5, ['LP'], 3), (5, [], 4)] * 8)
    s.p1.motion('236', 'A1')
    s.until(f'{st(s, 0)}==3', 320, 'the list begins')
    s.poke_f(s.pt_addr(0, 0x34), 0.0)
    s.poke_f(s.pt_addr(1, 0x34), 40.0)
    s.p1.motion('236', 'A1')
    s.wait(480)
    s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0), foe='PT(1)', bars=s.bars(0), stop=f'u8(0x{VS + 6:08X})', vs=f'u8(0x{VS:08X})')
    s.check('snapped', lambda r: r.true(r['end.foe'] != slot_base(1), 'their point', 'a new one', hex(r['end.foe'])))
    s.check('all over, the fight goes on', lambda r: r.eq((r['end.ken'], r['end.phase'], r['end.stop'], r['end.vs']), (0, 0, 0, 4),
                                                          '(Ken in, phase, stop, vs_st)'))


for _n in range(2, 8):
    @test('tandem', f'a motion after a held down, whatever its timing: down for {_n} more', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
    def _(s, n=_n):
        start(s)
        s.p1.seq([(2, ['LK'], 3), (2, [], 4), (2, ['HP'], 3), (2, [], n), (1, [], 2), (4, [], 2), (4, ['HK'], 3), (5, [], 4)])
        s.wait(340)
        s.check('normals, then a special', lambda r: r.true(ran(r, [NML, SPECIAL], r.values('w', 'act')), 'Ken',
                                                            'normal then special', r.values('w', 'act')))
        s.check('combo', lambda r: r.ge(max(r.values('w', 'combo')), 3, 'combo hits'))


ORDERS = {'LP, LK, A1 a frame apart': [(5, ['LP'], 1), (5, ['LP', 'LK'], 1), (5, ['LP', 'LK', 'A1'], 3)],
          'the tag buttons first': [(5, ['LP', 'LK'], 2), (5, ['LP', 'LK', 'A1'], 3)],
          'the assist button first': [(5, ['A1'], 2), (5, ['LP', 'LK', 'A1'], 3)],
          'held down, crouching': [(2, [], 10), (2, ['LK'], 1), (2, ['LP', 'LK', 'A1'], 3)]}
for _name, _seq in ORDERS.items():
    @test('tandem', f'not quite together: {_name}', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
    def _(s, seq=_seq):
        s.neutral()
        s.place(-60.0, 60.0)
        s.meter(0, bars=5)
        s.wait(5)
        watch(s)
        s.p1.seq(seq + [(5, [], 8), (5, ['LP'], 3), (5, [], 5), (5, ['HP'], 3), (5, [], 5)])
        s.snap('list', **runs(s))
        s.wait(320)
        s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0), point='PT(0)', ryu=s.c[0].act)
        s.check('it starts', lambda r: r.eq((max(r.values('w', 'phase')) > 0, min(r.values('w', 'bars'))), (True, 3), '(tandem, bars)'))
        s.check('Ken: LP, HP and no more', lambda r: r.true(len({int(d['char']) for _, _, d in r.watches['w'] if d['act'] == NML}) == 2,
                'Ken', 'two normals', ([hex(int(c)) for c in r.values('w', 'char')], [hex(r[f'list.e{i}']) for i in range(6)])))
        s.check('no tag, Ryu stands', lambda r: r.eq((r['end.point'], r['end.ken'], r['end.phase'], r['end.ryu']), (slot_base(0), 0, 0, 0),
                                                     '(point, Ken in, phase, Ryu act)'))


@test('tandem', 'refused with 1 bar: no tag, no assist, no attack', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    s.neutral()
    s.meter(0, bars=1)
    s.wait(5)
    watch(s)
    s.p1.seq([(5, ['LP', 'LK', 'A1'], 12), (5, [], 40), (5, ['LP', 'LK'], 2), (5, ['LP', 'LK', 'A1'], 12), (5, [], 60)])
    s.snap('end', point='PT(0)', bars=s.bars(0), ryu=s.c[0].act)
    s.check('nothing came of it', lambda r: r.eq((max(r.values('w', 'phase')), max(r.values('w', 'ken')), r['end.point'], r['end.bars'], r['end.ryu']),
                                                 (0, 0, slot_base(0), 1, 0), '(phase, Ken in, point, bars, Ryu act)'))
    s.check('no normal', lambda r: r.true(NML not in r.values('w', 'ryu_act'), 'Ryu', 'no normal', r.values('w', 'ryu_act')))


@test('tandem', 'the game\'s own buttons still work: a tag, an assist, jabs', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    s.neutral()
    s.meter(0, bars=5)
    s.wait(5)
    watch(s)
    s.p1.press('LP')
    s.wait(40)
    s.p1.press('A2')
    s.wait(200)
    s.p1.press('LP', 'LK')
    s.wait(120)
    s.snap('end', point='PT(0)', bars=s.bars(0))
    s.check('all of them', lambda r: r.eq((max(r.values('w', 'phase')), NML in r.values('w', 'ryu_act'), max(r.values('w', 'akuma')), r['end.point']),
                                          (0, True, 1, slot_base(KEN)), '(tandem, jab, Akuma came, point is Ken)'))


# --- after a jumping attack ------------------------------------------------------------------------
def jump_in(s, seq, partner='ken', pause=3, button='HK', wait=230):
    """An up jump, `button` after `pause` screen frames, then `seq`; the partner's moves with its height."""
    start(s, button='A1' if partner == 'ken' else 'A2')
    c = s.c[KEN if partner == 'ken' else AKUMA]
    s.watch('j', phase=st(s, 0), act=c.act, char=c.field(0x158, 'u16'), y=c.y, combo=f'u8(0x{VS + 0x4E:08X})')
    s.p1.seq([(8, [], 5), (5, [], pause), (5, [button], 3)] + seq + [(5, [], 5)])
    s.wait(wait)


def moves(r, kinds=(NML, SPECIAL)):
    """The partner's attacks: (act, on the ground as it began), in order."""
    out, last = [], None
    for _, _, d in r.watches['j']:
        now = (int(d['act']), int(d['char'])) if d['phase'] >= 3 and d['act'] in kinds else None
        if now and now != last:
            out.append((now[0], d['y'] < 5))
        last = now
    return out


FOLLOW = {'s.LP': [(5, ['LP'], 3)], 'c.LK': [(2, [], 5), (2, ['LK'], 3)]}
for _gap in (3, 15, 30):
    for _follow, _keys_ in FOLLOW.items():
        @test('tandem', f'j.HK, {_gap} screen frames, {_follow}: it waits for the ground', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
        def _(s, gap=_gap, keys=_keys_):
            jump_in(s, [(5, [], gap)] + keys)
            s.check('in the air, then on the ground', lambda r: r.eq(moves(r), [(NML, False), (NML, True)], '(act, on the ground)'))

for _gap in (3, 15, 30):
    @test('tandem', f'a jump-in j.HK, {_gap} screen frames, s.LP: a combo', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
    def _(s, gap=_gap):
        jump_in(s, [(5, [], gap), (5, ['LP'], 3)], partner='akuma', pause=26)
        s.check('both', lambda r: r.eq(moves(r), [(NML, False), (NML, True)], '(act, on the ground)'))
        s.check('a combo', lambda r: r.ge(max(r.values('j', 'combo')), 2, 'combo hits'))


@test('tandem', 'a jump-in, then Shoryuken: its motion is kept for the ground', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    jump_in(s, [(5, [], 6), (6, [], 2), (2, [], 2), (3, [], 2), (3, ['LP'], 3)], partner='akuma', pause=26, button='LK')
    s.check('both', lambda r: r.true([m[0] for m in moves(r)][:2] == [NML, SPECIAL] and moves(r)[1][1], 'Akuma', 'a normal in the air, a special on the ground', moves(r)))
    s.check('a combo', lambda r: r.ge(max(r.values('j', 'combo')), 2, 'combo hits'))


@test('tandem', 'a jump over with an attack, then a Hadouken: from the ground, turned round', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.watch('j', phase=st(s, 0), act=s.c[KEN].act, char=s.c[KEN].field(0x158, 'u16'), y=s.c[KEN].y, combo=f'u8(0x{VS + 0x4E:08X})')
    s.p1.seq([(9, [], 8), (5, ['HK'], 3), (5, [], 10), (2, [], 2), (3, [], 2), (6, [], 2), (6, ['HP'], 3), (5, [], 5)])
    s.wait(260)
    s.check('a normal in the air, a special on the ground', lambda r: r.eq(moves(r), [(NML, False), (SPECIAL, True)], '(act, on the ground)'))
    s.check('it hits', lambda r: r.ge(max(r.values('j', 'combo')), 1, 'hits'))


@test('tandem', 'a rising j.LK on a tall opponent, LP: still an air chain', features=FEATS, p1=TEAM, p2='sentinel+guile+captain_commando', isolate=True)
def _(s):
    jump_in(s, [(5, [], 4), (5, ['LP'], 3)], partner='akuma', button='LK')
    s.check('both in the air', lambda r: r.eq(moves(r)[:2], [(NML, False), (NML, False)], '(act, on the ground)'))


@test('tandem', 'a jump-in, two normals and a special', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    jump_in(s, [(5, [], 12), (2, [], 3), (2, ['LK'], 3), (2, [], 4), (2, ['HP'], 3), (2, [], 2), (1, [], 2), (4, [], 2), (4, ['HK'], 3)],
            partner='akuma', pause=26, button='LK', wait=300)
    s.check('all four', lambda r: r.eq([m[0] for m in moves(r)][:4], [NML, NML, NML, SPECIAL], 'acts'))
    s.check('a combo', lambda r: r.ge(max(r.values('j', 'combo')), 4, 'combo hits'))


# --- the option: played back as it was pressed ----------------------------------------------------
def starts(r, kinds=(NML,)):
    """The screen frames the partner's moves began on, and what they were."""
    out, last = [], None
    for _, g, d in r.watches['w']:
        now = (d['act'], d['char']) if d['act'] in kinds else None
        if now and now != last:
            out.append((g, int(d['act']), int(d['char'])))
        last = now
    return out


for _gap in (25, 40, 60):
    @test('tandem_timed', f'the gap between two presses is kept: {_gap} screen frames', features=TIMED, p1=TEAM, p2=TEAM, isolate=True)
    def _(s, gap=_gap):
        start(s)
        s.p1.seq([(4, [], 30), (5, ['LP'], 3), (5, [], gap - 3), (5, ['LK'], 3), (5, [], 5)])
        s.wait(320)
        s.check('the two', lambda r: r.eq(len(starts(r)), 2, 'normals'))
        s.check('as far apart', lambda r: r.true(abs(starts(r)[1][0] - starts(r)[0][0] - gap) <= 2, 'screen frames between them', gap,
                                                 [x[0] - starts(r)[0][0] for x in starts(r)]))


@test('tandem_timed', 'time before the first press is not played back', features=TIMED, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(5, [], 70), (5, ['LP'], 3), (5, [], 5)])
    s.snap('list', count=st(s, 18, 16))
    s.wait(260)
    s.check('the list is the press', lambda r: r.true(r['list.count'] <= 6, 'frames', 'a few', r['list.count']))
    s.check('a jab', lambda r: r.eq(len(starts(r)), 1, 'normals'))


GAPS = {'s.LP to s.HP': (lambda g: [(5, ['LP'], 2), (5, [], g), (5, ['HP'], 3)], {2: True, 6: True, 10: True, 14: False, 20: False}),
        'c.HP to Tatsumaki': (lambda g: [(2, ['HP'], 2), (2, [], g - 6), (1, [], 2), (4, [], 2), (4, ['HK'], 3)], {8: True, 14: True, 20: False})}
for _name, (_make, _want) in GAPS.items():
    for _g, _hits in _want.items():
        @test('tandem_timed', f'{_name}, {_g} screen frames apart: ' + ('combos' if _hits else 'does not'), features=TIMED, p1=TEAM, p2=TEAM, isolate=True)
        def _(s, make=_make, g=_g, hits=_hits):
            start(s)
            s.p1.seq(make(g) + [(5, [], 5)])
            s.wait(260)
            s.check('as in live play', lambda r: r.eq(max(r.values('w', 'combo')) > 1, hits, 'a combo'))


@test('tandem_timed', 'a launcher, a super jump and an air combo', features=TIMED, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(2, ['HP'], 2), (5, [], 11), (9, [], 5), (5, [], 10), (5, ['LP'], 3), (5, [], 10), (5, ['LK'], 3), (5, [], 5)])
    s.wait(340)
    s.check('a super jump', lambda r: r.true(14 in r.values('w', 'act'), 'Ken', 'a super jump (14)', r.values('w', 'act')))
    s.check('combo', lambda r: r.ge(max(r.values('w', 'combo')), 3, 'combo hits'))


@test('tandem_timed', 'a dash, by two taps and by both punches', features=TIMED, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(4, [], 3), (5, [], 3), (4, [], 3), (5, [], 40), (6, ['LP', 'HP'], 3), (5, [], 5)])
    s.wait(320)
    s.check('back, then forward', lambda r: r.true(ran(r, [11, 10], r.values('w', 'act')), 'Ken', 'a back dash (11), a dash (10)', r.values('w', 'act')))


for _hold in (20, 60):
    @test('tandem_timed', f'a held direction is held as long: back for {_hold} screen frames', features=TIMED, p1=TEAM, p2=TEAM, isolate=True)
    def _(s, hold=_hold):
        start(s)
        s.p1.seq([(4, [], hold), (5, [], 5)])
        s.wait(300)
        def walked(r):
            g = [f for _, f, d in r.watches['w'] if d['act'] == 1 and d['phase'] in (3, 5)]
            return g[-1] - g[0] if g else 0
        s.check('walks', lambda r: r.true(abs(walked(r) - hold) <= 2, 'screen frames', hold, walked(r)))


@test('tandem_timed', 'charge moves need no charge: Guile\'s boom, a pause, his flash kick', features=TIMED, p1='ryu+guile+akuma', p2=TEAM, isolate=True)
def _(s):
    start(s, gap=300.0)
    s.p1.seq([(4, [], 4), (6, [], 2), (6, ['HP'], 3), (5, [], 50), (2, [], 5), (8, [], 1), (8, ['HK'], 3), (5, [], 4)])
    s.wait(330)
    s.check('two specials', lambda r: r.ge(len({int(d['char']) for _, _, d in r.watches['w'] if d['act'] == SPECIAL}), 2, 'specials (by animation)'))


@test('tandem_timed', 'a hyper combo ends it: its own bar, and nothing after it', features=TIMED, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    start(s)
    s.p1.seq([(2, [], 2), (3, [], 2), (6, [], 2), (6, ['LP', 'HP'], 3), (5, [], 40), (5, ['LK'], 3), (5, [], 5)])
    s.wait(420)
    s.snap('end', ken=nz(s.c[KEN].be), phase=st(s, 0))
    s.check('the hyper combo', lambda r: r.true(SUPER in r.values('w', 'act') and 4 in r.values('w', 'phase'), 'Ken', 'a hyper combo', (r.values('w', 'act'), r.values('w', 'phase'))))
    s.check('3 bars in all', lambda r: r.true(min(r.values('w', 'bars')) == 2, 'bars', 2, min(r.values('w', 'bars'))))
    s.check('no kick after it', lambda r: r.true(NML not in r.values('w', 'act'), 'Ken', 'no normal', r.values('w', 'act')))
    s.check('over', lambda r: r.eq((r['end.ken'], r['end.phase']), (0, 0), '(in, phase)'))
