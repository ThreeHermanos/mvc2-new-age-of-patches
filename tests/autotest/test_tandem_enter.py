"""Tandem Attack's way in (tools/tandem.py): the partner lands FRONT dots in front of the point, or GAP from
the opponent if that is nearer. A dash is one of the presses. In order the press after it waits until just before
the two touch; as timed it comes when it was pressed."""
from dsl import test, nz, VS

TEAM = 'ryu+ken+akuma'
FEATS, TIMED = ['tandem'], ['tandem', 'tandem_timed']
KEN, AKUMA, DASH, NML = 2, 4, 10, 20
TRIO = {'A1': ('LP', 'LK', 'A1'), 'A2': ('HP', 'HK', 'A2')}
FRONT, GAP = 40 * 5 / 3, 45 * 5 / 3     # units
MODES = [('tandem', FEATS, 'in order'), ('tandem_timed', TIMED, 'as timed')]


def hits(*buttons):
    return [e for b in buttons for e in ((5, [b], 3), (5, [], 5))]


def taps(gap=3):
    """Forward, forward."""
    return [(6, [], 3), (5, [], gap), (6, [], 3), (5, [], 5)]


def pause(s):
    """As timed: screen frames from the command until the recording starts (45 game frames at turbo)."""
    return 36 if 'tandem_timed.pause' in s.syms else 0


def go(s, d=5, button='A1', side=0, x=(-200.0, 100.0), moves=None, slots=None):
    """The command with the stick at d, then the moves."""
    who = s.c[(slots or {'A1': KEN, 'A2': AKUMA})[button] + side]
    s.neutral()
    s.place(*x)
    s.meter(side, bars=5)
    s.wait(5)
    st = s.sym('tandem.state') + side * 32
    s.watch('e', phase=f'u8(0x{st:08X})', act=who.act, on=nz(who.be), x=who.field(0x34, 'f32'), y=who.field(0x38, 'f32'),
            px=s.pt[side].field(0x34, 'f32'), fx=s.pt[1 - side].field(0x34, 'f32'), combo=f'u8(0x{VS + 0x4E + 2 * side:08X})')
    me = (s.p1, s.p2)[side]
    me.seq([(d, TRIO[button], 3), (5, [], pause(s) + 8)] + (hits('LP', 'LK', 'HP') if moves is None else moves))
    s.until(f'u8(0x{st:08X})==2', 450, 'the freeze ends')
    s.until(f'u8(0x{st:08X})>=3', 200, 'its list begins')
    s.wait(200)
    s.snap('end', phase=f'u8(0x{st:08X})', be=nz(who.be), stop=f'u8(0x{VS + 6:08X})')
    s.check('it ends', lambda r: r.eq((r['end.phase'], r['end.be'], r['end.stop']), (0, 0, 0), '(phase, partner, stop)'))


def rows(r):
    return [d for _, _, d in r.watches['e']]


def lands(r):
    """How far from the point and from the opponent it is as its list begins."""
    d = next(d for d in rows(r) if d['phase'] >= 3)
    return round(abs(d['x'] - d['px'])), round(abs(d['x'] - d['fx']))


def starts(r):
    """How far from the opponent it is as its first attack begins."""
    d = next(d for d in rows(r) if d['phase'] >= 3 and d['act'] == NML)
    return round(abs(d['x'] - d['fx']))


def dashed(r):
    return any(d['on'] and d['act'] == DASH for d in rows(r))


def length(r):
    """Screen frames from the list's first to the first attack's."""
    ts = [(t, d) for t, _, d in r.watches['e'] if d['phase'] >= 3]
    return next(t for t, d in ts if d['act'] in (NML, 21)) - ts[0][0]


for feat, feats, how in MODES:
    @test(feat, f'{how}: it lands in front of the point, far from the opponent, and does not dash', features=feats, p1=TEAM, p2=TEAM)
    def _(s):
        go(s)
        s.check('by the point', lambda r: r.true(abs(lands(r)[0] - FRONT) <= 6, '(from the point, from the opponent)', round(FRONT), lands(r)))
        s.check('no dash', lambda r: r.eq(dashed(r), False, 'dashed'))
        s.check('out of reach', lambda r: r.eq(max(d['combo'] for d in rows(r)), 0, 'combo hits'))

    @test(feat, f'{how}: forward held with the command is no dash', features=feats, p1=TEAM, p2=TEAM, priority=True)
    def _(s):
        go(s, d=6)
        s.check('by the point', lambda r: r.true(abs(lands(r)[0] - FRONT) <= 6, '(from the point, from the opponent)', round(FRONT), lands(r)))
        s.check('no dash', lambda r: r.eq(dashed(r), False, 'dashed'))

    @test(feat, f'{how}: a dash, then moves', features=feats, p1=TEAM, p2=TEAM, priority=True)
    def _(s, timed=feat == 'tandem_timed'):
        go(s, moves=taps() + ([(5, [], 3)] if timed else []) + hits('LP', 'LK', 'HP'))
        s.check('a dash', lambda r: r.eq(dashed(r), True, 'dashed'))
        s.check('LP LK HP', lambda r: r.ge(max(d['combo'] for d in rows(r)), 3, 'combo hits'))


for _name, _gap, _then in (('quick', 2, []), ('slow', 7, []), ('a pause after it', 3, [(5, [], 25)]), ('forward held on', 3, [(6, [], 10)])):
    @test('tandem', f'in order: a dash, then LP: {_name}', features=FEATS, p1=TEAM, p2=TEAM)
    def _(s, gap=_gap, then=_then):
        go(s, moves=taps(gap)[:3] + (then or [(5, [], 5)]) + hits('LP', 'LK', 'HP'))
        s.check('just before the two touch', lambda r: r.true(80 <= starts(r) <= 125, 'units away', '80 to 125', starts(r)))
        s.check('its time', lambda r: r.true(length(r) <= 20, 'screen frames from the landing', 'at most 20', length(r)))
        s.check('LP LK HP', lambda r: r.ge(max(d['combo'] for d in rows(r)), 3, 'combo hits'))


for _name, _seq, _want in (('Hadouken', [(2, [], 3), (3, [], 3), (6, [], 3), (6, ['LP'], 3)], 21), ('a low kick', [(2, [], 3), (2, ['LK'], 3)], NML)):
    @test('tandem', f'in order: a dash, then {_name}', features=FEATS, p1=TEAM, p2=TEAM)
    def _(s, seq=_seq, want=_want):
        go(s, moves=taps() + seq + [(5, [], 5)])
        s.check('a dash', lambda r: r.eq(dashed(r), True, 'dashed'))
        s.check('it comes out', lambda r: r.eq(next(d['act'] for d in rows(r) if d['phase'] >= 3 and d['act'] in (NML, 21)), want, 'act'))
        s.check('hits', lambda r: r.ge(max(d['combo'] for d in rows(r)), 1, 'combo hits'))


@test('tandem', 'in order: a dash by both punches, then LP', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    go(s, moves=[(6, ['LP', 'HP'], 3), (5, [], 5)] + hits('LP', 'LK', 'HP'))
    s.check('a dash', lambda r: r.eq(dashed(r), True, 'dashed'))
    s.check('LP LK HP', lambda r: r.ge(max(d['combo'] for d in rows(r)), 3, 'combo hits'))


@test('tandem', 'in order: a dash up close, then LP', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    go(s, x=(-40.0, 40.0), moves=taps() + hits('LP', 'LK', 'HP'))
    s.check('its place', lambda r: r.true(abs(lands(r)[1] - GAP) <= 12, '(from the point, from the opponent)', round(GAP), lands(r)))
    s.check('LP LK HP', lambda r: r.ge(max(d['combo'] for d in rows(r)), 3, 'combo hits'))


@test('tandem', 'side 2, facing left, Akuma dashes in', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    go(s, button='A2', side=1, x=(-100.0, 200.0), moves=taps() + hits('LP', 'LK', 'HP'))
    s.check('a dash', lambda r: r.eq(dashed(r), True, 'dashed'))
    s.check('LP LK HP', lambda r: r.ge(max(d['combo'] for d in rows(r)), 3, 'combo hits'))


@test('tandem', 'Ken dashes in, then a swap: Akuma goes on', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    aku = s.c[AKUMA]
    s.watch('k', act=aku.act, on=nz(aku.be))
    go(s, moves=taps() + hits('LP', 'LK', 'HP') + [(5, ['A2'], 3), (5, [], 5)] + hits('LP', 'LK'))
    s.wait(150)
    s.check('Ken dashes', lambda r: r.eq(dashed(r), True, 'dashed'))
    s.check('one combo', lambda r: r.ge(max(d['combo'] for d in rows(r)), 4, 'combo hits'))


for _who, _foe, _least, _long in (('zangief', 'ryu', 2, 20), ('blackheart', 'ryu', 1, 60), ('sentinel', 'juggernaut', 1, 20), ('juggernaut', 'juggernaut', 1, 20),
                                  ('sentinel', 'sentinel', 1, 20), ('servbot', 'roll', 1, 24), ('morrigan', 'ryu', 2, 20), ('sonson', 'ryu', 2, 20)):
    @test('tandem', f'{_who} dashes in at {_foe} and hits', features=FEATS, p1=f'ryu+{_who}+akuma', p2=f'{_foe}+guile+ken')
    def _(s, least=_least, long=_long):
        go(s, moves=taps() + hits('LP', 'LK'))
        s.check('a dash', lambda r: r.eq(dashed(r), True, 'dashed'))
        s.check('its time', lambda r: r.true(length(r) <= long, 'screen frames', long, length(r)))
        s.check('hits', lambda r: r.ge(max(d['combo'] for d in rows(r)), least, 'combo hits'))
