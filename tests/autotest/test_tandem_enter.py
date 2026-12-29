"""Tandem Attack's way in (tools/tandem.py): the partner lands FRONT dots in front of the point, or GAP from
the opponent if that is nearer. With forward held as the command is done it dashes at the opponent
first, and its first move begins just before the two touch."""
from dsl import test, nz, VS

TEAM = 'ryu+ken+akuma'
FEATS, TIMED = ['tandem'], ['tandem', 'tandem_timed']
KEN, AKUMA, DASH, NML = 2, 4, 10, 20
TRIO = {'A1': ('LP', 'LK', 'A1'), 'A2': ('HP', 'HK', 'A2')}
FRONT, GAP = 40 * 5 / 3, 45 * 5 / 3     # units
MODES = [('tandem', FEATS, 'in order'), ('tandem_timed', TIMED, 'as timed')]


def hits(*buttons):
    return [e for b in buttons for e in ((5, [b], 3), (5, [], 5))]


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
    """How far from the point and from the opponent it is as its way in is over: on its first dash frame or the list's first."""
    ds = rows(r)
    d = next(d for i, d in enumerate(ds) if d['phase'] >= 3 or d['phase'] == 2 and d['act'] == DASH)
    return round(abs(d['x'] - d['px'])), round(abs(d['x'] - d['fx']))


def starts(r):
    """How far from the opponent it is as the list begins."""
    d = next(d for d in rows(r) if d['phase'] >= 3)
    return round(abs(d['x'] - d['fx']))


def dashed(r):
    return any(d['phase'] == 2 and d['act'] == DASH for d in rows(r))


def length(r):
    """Screen frames from the dash's first to the list's."""
    ts = [(t, d) for t, _, d in r.watches['e']]
    return next(t for t, d in ts if d['phase'] >= 3) - next(t for t, d in ts if d['phase'] == 2 and d['act'] == DASH)


def stands(r):
    """The most screen frames in a row it stays in one place from the landing to its list's first."""
    most = run = 0
    last = None
    for t, _, d in r.watches['e']:
        if d['on'] and d['phase'] == 2 and d['act'] in (0, 4, DASH):
            run = t - since if last is not None and abs(d['x'] - last) < 1 else 0
            since = t if run == 0 else since
            most, last = max(most, run), d['x']
    return most


for feat, feats, how in MODES:
    @test(feat, f'{how}: it lands in front of the point, far from the opponent, and does not dash', features=feats, p1=TEAM, p2=TEAM)
    def _(s):
        go(s)
        s.check('by the point', lambda r: r.true(abs(lands(r)[0] - FRONT) <= 6, '(from the point, from the opponent)', round(FRONT), lands(r)))
        s.check('no dash', lambda r: r.eq(dashed(r), False, 'dashed'))
        s.check('out of reach', lambda r: r.eq(max(d['combo'] for d in rows(r)), 0, 'combo hits'))

    @test(feat, f'{how}: with forward held it dashes in, and the moves hit', features=feats, p1=TEAM, p2=TEAM, priority=True)
    def _(s):
        go(s, d=6)
        s.check('by the point', lambda r: r.true(abs(lands(r)[0] - FRONT) <= 25, '(from the point, from the opponent)', round(FRONT), lands(r)))
        s.check('a dash', lambda r: r.eq(dashed(r), True, 'dashed'))
        s.check('to the opponent', lambda r: r.true(80 <= starts(r) <= 125, 'units away', 'just before the two touch (80)', starts(r)))
        s.check('no stop on the way', lambda r: r.true(stands(r) <= 1, 'screen frames in one place', 'at most 1', stands(r)))
        s.check('no longer than it takes', lambda r: r.true(length(r) <= 12, 'screen frames', 'about 8', length(r)))
        s.check('LP LK HP', lambda r: r.ge(max(d['combo'] for d in rows(r)), 3, 'combo hits'))


@test('tandem', 'back held: no dash', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    go(s, d=4)
    s.check('no dash', lambda r: r.eq(dashed(r), False, 'dashed'))


@test('tandem', 'up close: in front of the opponent, and forward adds no dash', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    go(s, d=6, x=(-40.0, 40.0))
    s.check('no dash', lambda r: r.eq(dashed(r), False, 'dashed'))
    s.check('its place', lambda r: r.true(abs(lands(r)[1] - GAP) <= 12, '(from the point, from the opponent)', round(GAP), lands(r)))
    s.check('LP LK HP', lambda r: r.ge(max(d['combo'] for d in rows(r)), 3, 'combo hits'))


@test('tandem', 'side 2, facing left, Akuma dashes in', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    go(s, d=6, button='A2', side=1, x=(-100.0, 200.0))
    s.check('a dash', lambda r: r.eq(dashed(r), True, 'dashed'))
    s.check('LP LK HP', lambda r: r.ge(max(d['combo'] for d in rows(r)), 3, 'combo hits'))


@test('tandem', 'forward held, then a swap: Ken dashes in, Akuma lands by the opponent and does not', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    aku = s.c[AKUMA]
    s.watch('k', act=aku.act, on=nz(aku.be), y=aku.field(0x38, 'f32'), x=aku.field(0x34, 'f32'), fx=s.pt[1].field(0x34, 'f32'))
    go(s, d=6, moves=hits('LP', 'LK', 'HP') + [(5, ['A2'], 3), (5, [], 5)] + hits('LP', 'LK'))
    s.wait(150)
    s.check('Ken dashes', lambda r: r.eq(dashed(r), True, 'dashed'))
    s.check('Akuma attacks, no dash', lambda r: r.true({DASH, NML} & {d['act'] for _, _, d in r.watches['k'] if d['on']} == {NML}, 'acts', 'a normal, no dash',
                                                       sorted({d['act'] for _, _, d in r.watches['k'] if d['on']})))
    s.check('one combo', lambda r: r.ge(max(d['combo'] for d in rows(r)), 4, 'combo hits'))


for _who, _foe, _least, _long in (('zangief', 'ryu', 2, 12), ('blackheart', 'ryu', 1, 50), ('sentinel', 'juggernaut', 1, 12), ('juggernaut', 'juggernaut', 1, 12),
                                  ('sentinel', 'sentinel', 1, 12), ('servbot', 'roll', 1, 14), ('morrigan', 'ryu', 2, 12), ('sonson', 'ryu', 2, 12)):
    @test('tandem', f'{_who} dashes in at {_foe} and hits', features=FEATS, p1=f'ryu+{_who}+akuma', p2=f'{_foe}+guile+ken')
    def _(s, least=_least, long=_long):
        go(s, d=6, moves=hits('LP', 'LK'))
        s.check('a dash', lambda r: r.eq(dashed(r), True, 'dashed'))
        s.check('its time', lambda r: r.true(length(r) <= long, 'screen frames', long, length(r)))
        s.check('hits', lambda r: r.ge(max(d['combo'] for d in rows(r)), least, 'combo hits'))
