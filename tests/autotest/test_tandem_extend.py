"""Tandem Attack's freeze (tools/tandem.py): WINDOW game frames for COST level, and the partner's own
assist button pressed in it adds MORE for MORE_COST, once. So does the command's
press of it held for HOLD game frames (20 screen frames)."""
from dsl import test, nz, VS

TEAM = 'ryu+ken+akuma'
FEATS, TIMED = ['tandem'], ['tandem', 'tandem_timed']
KEN, AKUMA, NML = 2, 4, 20
TRIO = {'A1': ('LP', 'LK', 'A1'), 'A2': ('HP', 'HK', 'A2')}
TURBO = 1.25                    # game frames a screen frame: one more every fourth (speed_rate 4)


def st(s, off, size=8):
    return f'u{size}(0x{s.sym("tandem.state") + off:08X})'


def pause(s):
    """As timed: screen frames from the command until the recording starts (45 game frames at turbo)."""
    return 36 if 'tandem_timed.pause' in s.syms else 0


def begin(s, bars=5, hold=0, button='A1'):
    s.neutral()
    s.place(-60.0, 60.0)
    s.meter(0, bars=bars)
    s.wait(5)
    s.watch('w', phase=st(s, 0), count=st(s, 18, 16), bars=s.bars(0), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be),
            act=s.c[KEN if button == 'A1' else AKUMA].act, combo=f'u8(0x{VS + 0x4E:08X})')
    s.watch('f', phase=st(s, 0), stop=f'u8(0x{VS + 6:08X})', point='PT(0)')
    s.p1.press(*TRIO[button])
    if hold:
        s.p1.seq([(5, [button], hold)])
    s.p1.seq([(5, [], pause(s) + 8)])


def freeze(r):
    """Screen frames the freeze lasted."""
    on = [a for a, _, d in r.watches['w'] if d['phase'] == 1]
    off = [a for a, _, d in r.watches['w'] if d['phase'] == 2]
    return off[0] - on[0]


def lasts(s, frames, bars, button='A1'):
    frames += 45 if pause(s) else 0
    s.check('its length', lambda r: r.true(abs(freeze(r) - frames / TURBO) <= 2, 'screen frames', round(frames / TURBO), freeze(r)))
    s.check('its cost', lambda r: r.eq(min(r.values('w', 'bars')), bars, 'lowest bars'))
    s.check('Ryu stays, the other stays out', lambda r: r.eq((len(r.values('f', 'point')), max(r.values('w', 'akuma' if button == 'A1' else 'ken'))),
                                                             (1, 0), '(points, other in)'))
    s.check('it ends, no stop left', lambda r: r.eq((r['end.phase'], r['end.ken'], r['end.akuma'], r['end.stop']), (0, 0, 0, 0), '(phase, Ken, Akuma, stop)'))


def end(s, wait=330):
    s.until(f'{st(s, 0)}==2', 450, 'the freeze ends')
    s.wait(wait)
    s.snap('end', phase=st(s, 0), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be), stop=f'u8(0x{VS + 6:08X})')


for _timed in (False, True):
    feat, feats, how = ('tandem_timed', TIMED, 'as timed') if _timed else ('tandem', FEATS, 'in order')

    @test(feat, f'{how}: the short freeze, 1 bar', features=feats, p1=TEAM, p2=TEAM)
    def _(s):
        begin(s)
        s.p1.seq([(5, ['LP'], 3), (5, [], 5), (5, ['LK'], 3), (5, [], 5), (5, ['HP'], 3), (5, [], 5)])
        end(s)
        lasts(s, 135, 4)
        s.check('three hits', lambda r: r.ge(max(r.values('w', 'combo')), 3, 'combo hits'))

    @test(feat, f'{how}: assist 1 again: 1 bar more, the moves before it are kept', features=feats, p1=TEAM, p2=TEAM)
    def _(s):
        begin(s)
        s.p1.seq([(5, ['LP'], 3), (5, [], 5), (5, ['LK'], 3), (5, [], 20), (5, ['A1'], 3), (5, [], 63), (5, ['HP'], 3), (5, [], 5)])
        s.snap('late', phase=st(s, 0))
        end(s, 420)
        lasts(s, 270, 3)
        s.check('HP was still in the freeze', lambda r: r.eq(r['late.phase'], 1, 'phase'))
        s.check('LP LK hit', lambda r: r.ge(max(r.values('w', 'combo')), 2, 'combo hits'))


@test('tandem', 'only once: neither assist button does anything after it', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    begin(s)
    s.p1.seq([(5, ['LP'], 3), (5, [], 5)] + [(5, ['A1'], 3), (5, [], 5), (5, ['A2'], 3), (5, [], 5)] * 3)
    end(s)
    lasts(s, 270, 3)


@test('tandem', 'the other one refused for its meter does not use it up', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    begin(s, bars=2)
    s.p1.seq([(5, ['LP'], 3), (5, [], 5), (5, ['A2'], 3), (5, [], 5), (5, ['A1'], 3), (5, [], 5)])
    end(s)
    lasts(s, 270, 0)


@test('tandem', 'Akuma: assist 2 makes his longer', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    begin(s, button='A2')
    s.p1.seq([(5, ['LP'], 3), (5, [], 5), (5, ['A2'], 3), (5, [], 5)])
    end(s)
    lasts(s, 270, 3, 'A2')


for _button in TRIO:
    @test('tandem', f"{_button}: the command's assist button held on: longer, once", features=FEATS, p1=TEAM, p2=TEAM)
    def _(s, button=_button):
        begin(s, hold=270, button=button)
        s.wait(300)
        s.snap('end', phase=st(s, 0), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be), stop=f'u8(0x{VS + 6:08X})')
        lasts(s, 270, 3, button)


for _timed in (False, True):
    @test('tandem_timed' if _timed else 'tandem', f"{'as timed' if _timed else 'in order'}: moves pressed while the assist button is held are kept",
          features=TIMED if _timed else FEATS, p1=TEAM, p2=TEAM)
    def _(s):
        s.neutral()
        s.place(-60.0, 60.0)
        s.meter(0, bars=5)
        s.wait(5)
        s.watch('w', phase=st(s, 0), bars=s.bars(0), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be), combo=f'u8(0x{VS + 0x4E:08X})')
        s.watch('f', point='PT(0)')
        s.p1.press(*TRIO['A1'])
        s.p1.seq([(5, ['A1'], pause(s) + 8), (5, ['A1', 'LP'], 3), (5, ['A1'], 5), (5, ['A1', 'LK'], 3), (5, ['A1'], 3), (5, [], 5), (5, ['HP'], 3), (5, [], 5)])
        end(s)
        lasts(s, 270, 3)
        s.check('three hits', lambda r: r.ge(max(r.values('w', 'combo')), 3, 'combo hits'))


@test('tandem', 'let go a little before HOLD: nothing is added', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    begin(s, hold=11)
    end(s)
    lasts(s, 135, 4)


@test('tandem', 'held with 1 bar: nothing is added', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    begin(s, bars=1, hold=60)
    end(s)
    lasts(s, 135, 0)


@test('tandem', 'held for more time, then neither assist button does anything', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    begin(s, hold=30)
    s.p1.seq([(5, ['A2'], 3), (5, [], 5), (5, ['A1'], 3), (5, [], 5), (5, ['LP'], 3), (5, [], 5)])
    end(s)
    lasts(s, 270, 3)


@test('tandem', 'let go and pressed again, then held past the end: longer once, and no assist or tag comes', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    begin(s, hold=10)
    s.p1.seq([(5, ['LP'], 3), (5, [], 5), (5, ['A1'], 260), (5, [], 5)])
    s.wait(330)
    s.snap('end', phase=st(s, 0), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be), stop=f'u8(0x{VS + 6:08X})')
    lasts(s, 270, 3)


@test('tandem', 'with 1 bar it starts, and the assist button does nothing', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    begin(s, bars=1)
    s.p1.seq([(5, ['LP'], 3), (5, [], 5), (5, ['A1'], 3), (5, [], 5)])
    end(s)
    lasts(s, 135, 0)
    s.check('LP is done', lambda r: r.true(NML in r.values('w', 'act'), 'Ken', 'a normal', r.values('w', 'act')))


@test('tandem', 'with no bar it is refused', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    begin(s, bars=0)
    s.wait(100)
    s.check('no tandem', lambda r: r.eq(max(r.values('w', 'phase')), 0, 'phase'))


@test('tandem', 'side 2 makes its freeze longer', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    s.neutral()
    s.place(-60.0, 60.0)
    s.meter(1, bars=5)
    s.wait(5)
    s.watch('w', phase=st(s, 32), bars=s.bars(1))
    s.p2.press(*TRIO['A1'])
    s.p2.seq([(5, [], 8), (5, ['LP'], 3), (5, [], 10), (5, ['A1'], 3), (5, [], 5)])
    s.wait(420)
    s.check('longer', lambda r: r.true(abs(freeze(r) - 270 / TURBO) <= 2, 'screen frames', 216, freeze(r)))
    s.check('2 bars', lambda r: r.eq(min(r.values('w', 'bars')), 3, 'lowest bars'))
