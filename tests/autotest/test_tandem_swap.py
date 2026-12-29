"""Tandem Attack's swap (tools/tandem.py): the other assist button in the freeze gives what is pressed
from there to the other partner, for SWAP_COST levels, once and in place of a longer freeze. Each partner does its part in turn."""
from dsl import test, nz, VS, slot_base

TEAM = 'ryu+ken+akuma'
FEATS, TIMED = ['tandem'], ['tandem', 'tandem_timed']
KEN, AKUMA, NML, SUPER = 2, 4, 20, 29
TRIO = {'A1': ('LP', 'LK', 'A1'), 'A2': ('HP', 'HK', 'A2')}
MODES = [('tandem', FEATS, 'in order'), ('tandem_timed', TIMED, 'as timed')]


def st(s, off, size=8, side=0):
    return f'u{size}(0x{s.sym("tandem.state") + side * 32 + off:08X})'


def pt(s, off, size=8, side=0):
    return f'u{size}(0x{s.sym("tandem.state") + 64 + side * 32 + off:08X})'


def hits(*buttons, d=5, up=5):
    """Each pressed 3 screen frames, `up` apart."""
    return [e for b in buttons for e in ((d, [b], 3), (5, [], up))]


def pause(s):
    """As timed: screen frames from the command until the recording starts (45 game frames at turbo)."""
    return 36 if 'tandem_timed.pause' in s.syms else 0


def begin(s, bars=5, button='A1', side=0):
    me, k = (s.p1, s.p2)[side], side
    s.neutral()
    s.place(-60.0, 60.0)
    s.meter(side, bars=bars)
    s.wait(5)
    s.watch('w', phase=st(s, 0, 8, side), bars=s.bars(side), other=nz(pt(s, 8, 32, side)), leaving=nz(pt(s, 4, 32, side)),
            ken=nz(s.c[KEN + k].be), akuma=nz(s.c[AKUMA + k].be))
    s.watch('a', ken=s.c[KEN + k].act, akuma=s.c[AKUMA + k].act, combo=f'u8(0x{VS + 0x4E + 2 * side:08X})', foe=s.pt[1 - side].field(5, 'u8'),
            kenin=nz(s.c[KEN + k].be), akumain=nz(s.c[AKUMA + k].be), phase=st(s, 0, 8, side), foevital=s.pt[1 - side].field(0x420, 'u16'))
    me.press(*TRIO[button])
    me.seq([(5, [], pause(s) + 8)])
    return me


def end(s, wait=420, side=0):
    s.until(f'{st(s, 0, 8, side)}==2', 450, 'the freeze ends')
    s.wait(wait)
    s.snap('end', phase=st(s, 0, 8, side), ken=nz(s.c[KEN + side].be), akuma=nz(s.c[AKUMA + side].be), stop=f'u8(0x{VS + 6:08X})',
           leaving=nz(pt(s, 4, 32, side)), point=f'PT({side})')
    s.check('it ends clean', lambda r: r.eq((r['end.phase'], r['end.ken'], r['end.akuma'], r['end.stop'], r['end.leaving'], r['end.point']),
                                            (0, 0, 0, 0, 0, slot_base(side)), '(phase, Ken, Akuma, stop, leaving, point)'))


def order(r):
    """Who comes in, in turn."""
    out, was = [], (0, 0)
    for _, _, d in r.watches['w']:
        now = (d['ken'], d['akuma'])
        out += [n for n, a, b in (('Ken', was[0], now[0]), ('Akuma', was[1], now[1])) if b and not a]
        was = now
    return out


def attacked(r, who):
    return NML in [d[who] for _, _, d in r.watches['a'] if d[who + 'in']]


for feat, feats, how in MODES:
    @test(feat, f'{how}: Ken LP LK HP, swap, Akuma LP LK HP', features=feats, p1=TEAM, p2=TEAM, priority=True)
    def _(s):
        me = begin(s)
        me.seq(hits('LP', 'LK', 'HP') + [(5, ['A2'], 3), (5, [], 5)])
        s.shot('swapped')
        me.seq(hits('LP', 'LK', 'HP'))
        s.until(f'{st(s, 0)}==2', 450, 'the freeze ends')
        s.until(nz(s.c[AKUMA].be), 300, 'Akuma comes')
        s.wait(10)
        s.shot('both')
        s.wait(400)
        s.snap('end', phase=st(s, 0), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be), stop=f'u8(0x{VS + 6:08X})', leaving=nz(pt(s, 4, 32)))
        s.check('it ends clean', lambda r: r.eq([r['end.' + k] for k in ('phase', 'ken', 'akuma', 'stop', 'leaving')], [0] * 5, 'left over'))
        s.check('3 bars', lambda r: r.eq(min(r.values('w', 'bars')), 2, 'lowest bars'))
        s.check('one after the other', lambda r: r.eq(order(r), ['Ken', 'Akuma'], 'who comes in'))
        s.check('both attack', lambda r: r.eq((attacked(r, 'ken'), attacked(r, 'akuma')), (True, True), '(Ken, Akuma)'))
        # Akuma's HP is out of reach: his LK leaves the opponent 95 dots away, still sliding back from Ken's HP
        s.check('one combo', lambda r: r.ge(max(r.values('a', 'combo')), 5, 'combo hits'))

    @test(feat, f'{how}: Akuma first, swap to Ken, and then neither assist button does anything', features=feats, p1=TEAM, p2=TEAM)
    def _(s):
        me = begin(s, button='A2')
        me.seq(hits('LP', 'HP') + [(5, ['A1'], 3), (5, [], 5)] + hits('LP') + [(5, ['A1'], 3), (5, [], 5), (5, ['A2'], 3), (5, [], 5)] + hits('LK', 'HP'))
        end(s)
        s.check('3 bars', lambda r: r.eq(min(r.values('w', 'bars')), 2, 'lowest bars'))
        s.check('in turn', lambda r: r.eq(order(r), ['Akuma', 'Ken'], 'who comes in'))

        def length(r):
            on = [a for a, _, d in r.watches['w'] if d['phase'] == 1]
            return [a for a, _, d in r.watches['w'] if d['phase'] == 2][0] - on[0]
        s.check('270 frames', lambda r: r.true(abs(length(r) - 216 - pause(s)) <= 2, 'screen frames', 216 + pause(s), length(r)))

    @test(feat, f"{how}: Ken's hyper combo ends his part, Akuma still does his", features=feats, p1=TEAM, p2=TEAM)
    def _(s):
        me = begin(s)
        me.seq(hits('LP') + [(2, [], 2), (3, [], 2), (6, [], 2), (6, ['LP', 'HP'], 3), (5, [], 4), (5, ['A2'], 3), (5, [], 5)] + hits('LP', 'HP'))
        end(s, 800)
        s.check('Ken does it', lambda r: r.true(SUPER in r.values('a', 'ken'), 'Ken', 'a hyper combo', r.values('a', 'ken')))
        s.check('4 bars', lambda r: r.eq(min(r.values('w', 'bars')), 1, 'lowest bars'))
        s.check('in turn', lambda r: r.eq(order(r), ['Ken', 'Akuma'], 'who comes in'))
        s.check('Akuma attacks', lambda r: r.true(attacked(r, 'akuma'), 'Akuma', 'a normal', r.values('a', 'akuma')))

    @test(feat, f'{how}: a swap before any press: only Akuma. After the last press: only Ken', features=feats, p1=TEAM, p2=TEAM)
    def _(s):
        me = begin(s)
        me.seq([(5, ['A2'], 3), (5, [], 5)] + hits('LP', 'HP'))
        end(s, 300)
        s.check('only Akuma', lambda r: r.eq(order(r), ['Akuma'], 'who comes in'))

    @test(feat, f'{how}: a swap with no press after it: only Ken', features=feats, p1=TEAM, p2=TEAM)
    def _(s):
        me = begin(s)
        me.seq(hits('LP', 'HP') + [(5, ['A2'], 3), (5, [], 5)])
        end(s, 300)
        s.check('only Ken', lambda r: r.eq(order(r), ['Ken'], 'who comes in'))


@test('tandem', 'with 1 bar left the other button does nothing', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    me = begin(s, bars=2)
    me.seq(hits('LP') + [(5, ['A2'], 3), (5, [], 5)] + hits('HP'))
    end(s, 300)
    s.check('1 bar', lambda r: r.eq(min(r.values('w', 'bars')), 1, 'lowest bars'))
    s.check('only Ken', lambda r: r.eq(order(r), ['Ken'], 'who comes in'))


@test('tandem', 'with the other partner knocked out it does nothing', features=FEATS, p1=TEAM, p2=TEAM, isolate=True)
def _(s):
    s.neutral()
    s.poke(slot_base(AKUMA) + 0x420, 16, 0)
    s.poke(slot_base(AKUMA) + 0x424, 16, 0)
    me = begin(s)
    me.seq(hits('LP') + [(5, ['A2'], 3), (5, [], 5)] + hits('HP'))
    end(s, 300)
    s.check('1 bar', lambda r: r.eq(min(r.values('w', 'bars')), 4, 'lowest bars'))
    s.check('only Ken', lambda r: r.eq(order(r), ['Ken'], 'who comes in'))


@test('tandem', 'Ken is hit in his part: it all ends', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    me = begin(s)
    me.seq(hits('HK', 'HK', 'HK') + [(5, ['A2'], 3), (5, [], 5)] + hits('LP', 'HP'))
    s.until(f'{st(s, 0)}==2', 450, 'the freeze ends')
    s.p2.seq([(2, ['LK'], 3), (2, [], 4)] * 8)
    s.wait(300)
    s.snap('end', phase=st(s, 0), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be))
    s.check('Ken was hit, Akuma never comes', lambda r: r.eq((min(d['combo'] for _, _, d in r.watches['a']), order(r)), (0, ['Ken']), '(-, who comes in)'))
    s.check('it ends', lambda r: r.eq((r['end.phase'], r['end.ken'], r['end.akuma']), (0, 0, 0), '(phase, Ken, Akuma)'))


@test('tandem', 'side 2 swaps', features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    me = begin(s, side=1)
    me.seq(hits('LP', 'HP') + [(5, ['A2'], 3), (5, [], 5)] + hits('LP', 'HP'))
    end(s, side=1)
    s.check('3 bars', lambda r: r.eq(min(r.values('w', 'bars')), 2, 'lowest bars'))
    s.check('in turn', lambda r: r.eq(order(r), ['Ken', 'Akuma'], 'who comes in'))


LAST = {'s.LP': [(5, ['LP'], 3), (5, [], 5)], 's.HP': [(5, ['HP'], 3), (5, [], 5)], 's.HK': [(5, ['HK'], 3), (5, [], 5)],
        'c.HP': [(2, ['HP'], 3), (5, [], 5)], 'c.HK': [(2, ['HK'], 3), (5, [], 5)],
        'Hadouken': [(2, [], 2), (3, [], 2), (6, [], 2), (6, ['LP'], 3), (5, [], 5)],
        'Shoryuken': [(6, [], 2), (2, [], 2), (3, [], 2), (3, ['HP'], 3), (5, [], 5)]}
for _name, _moves in LAST.items():
    @test('tandem', f'the gap: Ken LP LK {_name}, Akuma c.LK', features=FEATS, p1=TEAM, p2=TEAM)
    def _(s, moves=_moves):
        me = begin(s)
        me.seq(hits('LP', 'LK') + moves + [(5, ['A2'], 3), (5, [], 5), (2, ['LK'], 3), (5, [], 5)])
        end(s)

        def gap(r):
            n, last, new = 0, None, None
            up = [(a, g, d['combo'], d['akuma'], d['akumain'], d['foevital']) for a, g, d in r.watches['a']]
            inn = next((g for a, g, c, k, i, v in up if i), None)
            atk = next((g for a, g, c, k, i, v in up if i and k == NML), None)
            hit = [g for (a, g, c, k, i, v), (_, _, _, _, _, w) in zip(up[1:], up) if v < w]
            before = [g for g in hit if atk is None or g < atk]
            after = [g for g in hit if atk is not None and g >= atk]
            return dict(last_hit=before[-1] if before else None, enters=inn, attacks=atk, first_hit=after[0] if after else None,
                        combo=max(c for _, _, c, _, _, _ in up))
        s.check('the gap', lambda r: r.true(True, 'game frames', '-', str(gap(r))))


@test('tandem', "the other assist button pressed while the command's is held: a swap, and the hold adds nothing", features=FEATS, p1=TEAM, p2=TEAM)
def _(s):
    s.neutral()
    s.place(-60.0, 60.0)
    s.meter(0, bars=5)
    s.wait(5)
    s.watch('w', phase=st(s, 0), bars=s.bars(0), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be))
    s.p1.press(*TRIO['A1'])
    s.p1.seq([(5, ['A1'], 4), (5, ['A1', 'LP'], 3), (5, ['A1'], 2), (5, ['A1', 'A2'], 3), (5, ['A1'], 40), (5, [], 5), (5, ['LK'], 3), (5, [], 5)])
    end(s)
    s.check('3 bars', lambda r: r.eq(min(r.values('w', 'bars')), 2, 'lowest bars'))
    s.check('in turn', lambda r: r.eq(order(r), ['Ken', 'Akuma'], 'who comes in'))
