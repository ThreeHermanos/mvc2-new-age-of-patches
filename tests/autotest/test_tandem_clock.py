"""Tandem Attack as timed (tools/tandem.py): a pause while the gauge fills, then the clock starts, so the wait before
the first press is played back too, from when the partner has landed."""
from dsl import test, nz, VS

TEAM = 'ryu+ken+akuma'
FEATS, TIMED = ['tandem'], ['tandem', 'tandem_timed']
KEN, AKUMA, NML = 2, 4, 20
PAUSE = 36                              # screen frames of the pause, 45 game frames at turbo


def go(s, moves, d=5, first=()):
    """The command with the stick at d, `first`, then the moves."""
    st = s.sym('tandem.state')
    s.neutral()
    s.place(-60.0, 60.0) if d == 5 else s.place(-200.0, 100.0)
    s.meter(0, bars=5)
    s.wait(5)
    s.watch('w', phase=f'u8(0x{st:08X})', ken=s.c[KEN].act, kenin=nz(s.c[KEN].be), aku=s.c[AKUMA].act, akuin=nz(s.c[AKUMA].be),
            combo=f'u8(0x{VS + 0x4E:08X})')
    s.p1.seq([(d, ['LP', 'LK', 'A1'], 3)] + list(first) + moves)
    s.until(f'u8(0x{st:08X})==2', 450, 'the freeze ends')
    s.wait(420)
    s.snap('end', phase=f'u8(0x{st:08X})', ken=nz(s.c[KEN].be), aku=nz(s.c[AKUMA].be))
    s.check('it ends', lambda r: r.eq((r['end.phase'], r['end.ken'], r['end.aku']), (0, 0, 0), '(phase, Ken, Akuma)'))


def wait(r):
    """Screen frames from the list's first to the first attack's."""
    on = next(t for t, _, d in r.watches['w'] if d['phase'] >= 3)
    return next(t for t, _, d in r.watches['w'] if t >= on and d['ken'] == NML and d['kenin']) - on


for _n in (20, 60, 100):
    @test('tandem_timed', f'as timed: {_n} screen frames into the recording is {_n} after the partner is there', features=TIMED, p1=TEAM, p2=TEAM)
    def _(s, n=_n):
        go(s, [(5, [], PAUSE + n - 3), (5, ['LP'], 3), (5, [], 5)])
        s.check('the wait', lambda r: r.true(abs(wait(r) - n) <= 4, 'screen frames', n, wait(r)))


@test('tandem_timed', 'as timed: forward still held from the command counts as let go', features=TIMED, p1=TEAM, p2=TEAM)
def _(s):
    go(s, [(6, [], PAUSE + 37), (5, ['LP'], 3), (5, [], 5)], d=6)
    s.check('the wait', lambda r: r.true(abs(wait(r) - 40) <= 4, 'screen frames', 40, wait(r)))


@test('tandem_timed', 'as timed: nothing pressed, the partner comes and goes at once', features=TIMED, p1=TEAM, p2=TEAM)
def _(s):
    go(s, [(5, [], 5)])
    def stays(r):
        ts = [t for t, _, d in r.watches['w'] if d['kenin']]
        off = next(t for t, _, d in r.watches['w'] if t > ts[0] and d['phase'] == 0)
        return off - ts[0]
    s.check('soon', lambda r: r.true(stays(r) <= 40, 'screen frames', 'about 20', stays(r)))


@test('tandem_timed', 'as timed: after a swap the second partner starts with its first press', features=TIMED, p1=TEAM, p2=TEAM)
def _(s):
    hits = lambda *bs: [e for b in bs for e in ((5, [b], 3), (5, [], 5))]
    go(s, [(5, [], PAUSE + 5)] + hits('LP', 'LK', 'HP') + [(5, ['A2'], 3), (5, [], 60)] + hits('LP', 'LK', 'HP'))

    def begins(r):
        """Screen frames from Akuma's part's first to his first attack's."""
        ds = [(t, d) for t, _, d in r.watches['w'] if d['akuin']]
        on = next(t for t, d in ds if d['phase'] >= 3)
        return next(t for t, d in ds if t >= on and d['aku'] == NML) - on
    s.check('Akuma attacks at once', lambda r: r.true(begins(r) <= 6, 'screen frames', 'a few', begins(r)))
    s.check('one combo', lambda r: r.ge(max(r.values('w', 'combo')), 5, 'combo hits'))


@test('tandem', 'in order: the wait before the first press is not played back', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    go(s, [(5, [], 80), (5, ['LP'], 3), (5, [], 5)])
    s.check('at once', lambda r: r.true(wait(r) <= 6, 'screen frames', 'a few', wait(r)))


def gaps(r):
    """Screen frames from the first hit to Ken's next move, and how many hits combo."""
    ds = [(t, d) for t, _, d in r.watches['w'] if d['kenin'] and d['phase'] >= 3]
    hit = next(t for t, d in ds if d['combo'] == 1)
    two = next((t for t, d in ds if d['combo'] == 2), None)
    return two and two - hit, max(d['combo'] for _, d in ds)


for _name, _d, _up in (('quick', 5, 5), ('slow', 5, 14), ('slower', 5, 25), ('forward held', 6, 14), ('back held', 4, 14)):
    @test('tandem', f'in order: the pace of the presses does not matter: {_name}', features=FEATS, p1=TEAM, p2=TEAM)
    def _(s, d=_d, up=_up, least=2 if _d == 4 else 3):      # his back and HP is out of reach there
        go(s, [(d, [], 8)] + [e for b in ('LP', 'LK', 'HP') for e in ((d, [b], 3), (d, [], up))] + [(5, [], 3)])
        s.check('a combo', lambda r: r.true(gaps(r)[1] >= least, '(LP to LK, hits)', f'{least} hits', gaps(r)))
        s.check('LK right after LP', lambda r: r.true((gaps(r)[0] or 99) <= 16, '(LP to LK, hits)', 'at most 16', gaps(r)))


@test('tandem', 'in order: a Hadouken let go for long, then LP: a jab, no second special', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    go(s, [(5, [], 5), (2, [], 2), (3, [], 2), (6, [], 2), (6, ['LP'], 3), (5, [], 30), (5, ['LP'], 3), (5, [], 5)])

    def acts(r):
        out = []
        for _, _, d in r.watches['w']:
            if d['kenin'] and d['phase'] >= 3 and d['ken'] in (20, 21) and (not out or out[-1] != d['ken']):
                out.append(d['ken'])
        return out
    s.check('special, normal', lambda r: r.eq(acts(r), [21, 20], 'acts'))


def frozen(r):
    """Screen frames of the pause and the recording."""
    on = next(t for t, _, d in r.watches['w'] if d['phase'] == 1)
    return next(t for t, _, d in r.watches['w'] if t > on and d['phase'] != 1) - on


@test('tandem_timed', 'as timed: the pause comes on top of the time to press moves', features=TIMED, p1=TEAM, p2=TEAM)
def _(s):
    go(s, [(5, [], 5)])
    s.check('180 game frames', lambda r: r.true(abs(frozen(r) - 144) <= 4, 'screen frames', 144, frozen(r)))


@test('tandem_timed', 'as timed: a press let go in the flash is not recorded', features=TIMED, p1=TEAM, p2=TEAM)
def _(s):
    go(s, [(5, [], 4), (5, ['LP'], 3), (5, [], 5)])
    s.check('no attack', lambda r: r.true(not any(d['ken'] == NML and d['kenin'] for _, _, d in r.watches['w']), 'Ken', 'no normal', 'one'))
    s.check('the whole pause', lambda r: r.true(abs(frozen(r) - 144) <= 4, 'screen frames', 144, frozen(r)))


@test('tandem_timed', 'as timed: a press in the flash, still held as it ends, starts the recording', features=TIMED, p1=TEAM, p2=TEAM)
def _(s):
    go(s, [(5, [], 5), (5, ['LP'], 12), (5, [], 5)])
    s.check('at once', lambda r: r.true(wait(r) <= 4, 'screen frames', 'a few', wait(r)))
    s.check('the pause is over', lambda r: r.true(frozen(r) <= 126, 'screen frames', 'about 120', frozen(r)))


for _at in (14, 22, 30):
    @test('tandem_timed', f'as timed: the first press starts the recording: {_at} screen frames after the command', features=TIMED, p1=TEAM, p2=TEAM)
    def _(s, at=_at):
        go(s, [(5, [], at), (5, ['LP'], 3), (5, [], 7), (5, ['LK'], 3), (5, [], 5)])
        s.check('it is the first command', lambda r: r.true(wait(r) <= 4, 'screen frames', 'a few', wait(r)))
        s.check('all the time from there', lambda r: r.true(abs(frozen(r) - at - 3 - 108) <= 4, 'screen frames', at + 111, frozen(r)))
        s.check('a combo', lambda r: r.ge(gaps(r)[1], 2, 'combo hits'))


def acts(r):
    """Ken's attacks and jumps, in turn."""
    out = []
    for _, _, d in r.watches['w']:
        if d['kenin'] and d['phase'] >= 3 and d['ken'] in (2, 3, 10, 20, 21) and (not out or out[-1] != d['ken']):
            out.append(int(d['ken']))
    return out


FIRSTS = {'Hadouken': ([(2, [], 3), (3, [], 3), (6, [], 3), (6, ['LP'], 3)], [21]),
          'Hadouken, the stick let go before the button': ([(2, [], 3), (3, [], 3), (6, [], 3), (5, [], 3), (5, ['LP'], 3)], [21]),
          'Shoryuken': ([(6, [], 3), (2, [], 3), (3, [], 3), (3, ['HP'], 3)], [21]),
          'a dash, then LP': ([(6, [], 3), (5, [], 3), (6, [], 3), (5, [], 4), (5, ['LP'], 3)], [10, 20])}
for _name, (_seq, _want) in FIRSTS.items():
    for _at in (8, 16):
        @test('tandem_timed', f'as timed: {_name} in the pause, {_at} screen frames in', features=TIMED, p1=TEAM, p2=TEAM)
        def _(s, seq=_seq, want=_want, at=_at):
            go(s, [(5, [], at)] + seq + [(5, [], 5)])
            s.check('it comes out', lambda r: r.eq(acts(r)[:len(want)], want, 'acts'))
            s.check('it started early', lambda r: r.true(frozen(r) <= 140, 'screen frames', 'under 144', frozen(r)))


for _gap in (3, 8):
    @test('tandem_timed', f'as timed: a dash in the pause starts it, and the LP after it keeps its time: {_gap} between the taps', features=TIMED, p1=TEAM, p2=TEAM)
    def _(s, gap=_gap):
        go(s, [(5, [], 14), (6, [], 3), (5, [], gap), (6, [], 3), (5, [], 27), (5, ['LP'], 3), (5, [], 5)])
        s.check('dash, LP', lambda r: r.eq(acts(r)[:2], [10, 20], 'acts'))
        s.check('it started early', lambda r: r.true(frozen(r) <= 14 + 6 + gap + 112, 'screen frames', f'about {14 + 6 + gap + 108}', frozen(r)))

        def later(r):
            ts = [(t, d['ken']) for t, _, d in r.watches['w'] if d['kenin'] and d['phase'] >= 3]
            return next(t for t, a in ts if a == NML) - next(t for t, a in ts if a == 10)
        s.check('its time', lambda r: r.true(abs(later(r) - 30) <= 4, 'screen frames from the dash', 30, later(r)))


@test('tandem_timed', 'as timed: a jump in the pause starts it, and the kick keeps its time', features=TIMED, p1=TEAM, p2=TEAM)
def _(s):
    go(s, [(5, [], 16), (8, [], 5), (5, [], 25), (5, ['HK'], 3), (5, [], 5)])
    s.check('jump, kick', lambda r: r.true(acts(r)[-1] == 20 and acts(r)[0] in (2, 3), 'acts', 'a jump, then a normal', acts(r)))

    def kick(r):
        ds = [(t, d) for t, _, d in r.watches['w'] if d['kenin'] and d['phase'] >= 3]
        return next(t for t, d in ds if d['ken'] == NML) - next(t for t, d in ds if d['ken'] in (2, 3))
    s.check('its time', lambda r: r.true(abs(kick(r) - 30) <= 5, 'screen frames from the jump', 30, kick(r)))


@test('tandem_timed', 'as timed: down held for long before LK does not delay it', features=TIMED, p1=TEAM, p2=TEAM)
def _(s):
    go(s, [(5, [], 6), (2, [], 20), (2, ['LK'], 3), (5, [], 5)])
    s.check('at once', lambda r: r.true(wait(r) <= 5, 'screen frames', 'a few', wait(r)))


@test('tandem_timed', 'as timed: the other assist in the pause, then a press: that partner alone', features=TIMED, p1=TEAM, p2=TEAM)
def _(s):
    go(s, [(5, [], 8), (5, ['A2'], 3), (5, [], 5), (5, ['LP'], 3), (5, [], 5)])
    s.check('only Akuma', lambda r: r.eq((max(r.values('w', 'kenin')), max(r.values('w', 'akuin'))), (0, 1), '(Ken, Akuma) in'))
    s.check('he hits', lambda r: r.ge(max(r.values('w', 'combo')), 1, 'combo hits'))


@test('tandem_timed', 'as timed: down held from the pause and LK at the start: his crouching LK', features=TIMED, p1=TEAM, p2=TEAM)
def _(s):
    s.watch('c', stance=s.c[KEN].field(0x1F9, 'u8'))
    go(s, [(5, [], 8), (2, [], PAUSE - 8), (2, ['LK'], 3), (2, [], 5), (5, [], 3)])
    s.check('at once', lambda r: r.true(wait(r) <= 6, 'screen frames', 'a few', wait(r)))
    s.check('it hits', lambda r: r.ge(max(r.values('w', 'combo')), 1, 'combo hits'))


for _name, _first in (('pressed again', [(5, [], 6), (5, ['A1'], 3), (5, [], 5)]), ('held', [(5, ['A1'], 30), (5, [], 5)])):
    @test('tandem_timed', f'as timed: the assist button {_name} in the pause makes it longer', features=TIMED, p1=TEAM, p2=TEAM)
    def _(s, first=_first):
        go(s, first)
        s.check('315 game frames', lambda r: r.true(abs(frozen(r) - 252) <= 4, 'screen frames', 252, frozen(r)))
