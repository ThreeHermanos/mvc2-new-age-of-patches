"""Variable Cross and Always Escape Win Poses in one build (tools/partner_play.py, the code they share).

P1 is Ryu, Ken (assist 1), Akuma (assist 2), so Ken is struct slot 2 and Akuma slot 4. After a win while
Variable Cross runs, Ryu is still the point and the partners stay, then START frees them all.

  python tools/autotest/run.py --file partner_play
"""
from dsl import test, nz, VS, slot_base

ON = ['quick_training', 'variable_cross', 'escape_win_poses']
P1, P2 = 'ryu+ken+akuma', 'cable+cyclops+guile'
KEN, AKUMA = 2, 4
N_WIN = 22                       # the action: a win pose
PHASE = f'u8(0x{VS:08X})'
MOVE = [(6, [], 20), (5, [], 4), (5, ['HP'], 3), (5, [], 30)]
KEN_POINT = 'PT(0)==0x%08X' % slot_base(KEN)


def begin(s, a, b):
    s.neutral()
    s.place(a, b)
    for off in (0xA6, 0xAE):                     # no health refill: a round that can end
        s.steps.append({'op': 'poke_gs', 'off': off, 'value': 0})
    s.meter(1, bars=0)
    s.wait(20)


def last_one(s):
    """Only P2's point is left, at 1 health."""
    for m in (1, 2):
        b = slot_base(m * 2 + 1)
        s.poke(b + 0x420, 16, 0)
        s.poke(b + 0x424, 16, 0)
    s.health(1, 1)


def clock_out(s):
    s.poke(VS + 0x41, 8, 2)                      # the last frames of the last second
    s.poke(VS + 0x40, 8, 0)
    s.steps.append({'op': 'poke_gs', 'off': 0x4D, 'value': 0})


def cross(s, *buttons):
    """Variable Cross, and the partners are down and standing."""
    s.meter(0, bars=5)
    s.p1.motion('214', *buttons)
    s.wait(130)
    s.snap('in', ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be))


def watch_team(s):
    s.watch('t', ryu=nz(s.c[0].be), ken=nz(s.c[KEN].be), akuma=nz(s.c[AKUMA].be), kx=s.c[KEN].x, kact=s.c[KEN].act,
            ax=s.c[AKUMA].x, ract=s.c[0].act, rx=s.c[0].x,
            aact=s.c[AKUMA].act,
            aas=f'u8(0x{slot_base(AKUMA) + 0x212:08X})', stop=f'u8(0x{VS + 6:08X})', tm=f's16(0x{VS + 0x12:08X})')


def rows(r, frm='go'):
    go = r.marks[frm][0]
    return [d for t, _, d in r.watches['t'] if t >= go]


def walked(xs):
    return max(xs) - min(xs)


def free(r, who):
    R = rows(r)
    act, x = who[0] + 'act', who[0] + 'x'
    out = any(d[act] != N_WIN for d in R)
    return r.true(out and walked([d[x] for d in R]) > 20, who, 'out of the pose and walking',
                  f'left the pose: {out}, moved {walked([d[x] for d in R]):.0f}')


def finish(s):
    watch_team(s)
    s.wait(2)
    s.mark('go')
    s.p1.press('START', frames=3)
    s.wait(4)
    s.p1.seq(MOVE)
    s.wait(60)
    s.unwatch('t')


def not_frozen(r):
    return r.eq(max(d['stop'] for d in rows(r)), 0, 'frames stopped')


for buttons, title in ((('A1',), 'one partner'), (('A1', 'A2'), 'both partners')):
    @test('partner_play', f'a win during Variable Cross with {title}: everyone stays and START frees them all',
          features=ON, p1=P1, p2=P2)
    def _(s, buttons=buttons):
        begin(s, -60.0, 60.0)
        cross(s, *buttons)
        last_one(s)
        s.p1.press('HP', frames=3)
        s.until(f'{PHASE}==6', 700, 'the win')
        s.wait(40)
        s.snap('won', point='PT(0)', ryu=s.c[0].act, ken=s.c[KEN].act, akuma=s.c[AKUMA].act)
        finish(s)
        both = len(buttons) - 1
        s.check('the partners were in', lambda r: r.eq((r['in.ken'], r['in.akuma']), (1, both), '(Ken, Akuma)'))
        s.check('Ryu is still the point', lambda r: r.eq(r['won.point'], slot_base(0), 'the point'))
        s.check('each does a win pose', lambda r: r.eq([r['won.' + c] for c in ('ryu', 'ken', 'akuma')[:2 + both]],
                                                       [N_WIN] * (2 + both), 'actions'))
        s.check('all stay on the screen', lambda r: r.eq({(d['ryu'], d['ken'], d['akuma']) for d in rows(r)},
                                                         {(1, 1, both)}, '(Ryu, Ken, Akuma) visible'))
        s.check('Ryu plays', lambda r: free(r, 'ryu'))
        s.check('Ken plays', lambda r: free(r, 'ken'))
        if both:
            s.check('Akuma plays', lambda r: free(r, 'akuma'))
        s.check('nothing is frozen', not_frozen)


@test('partner_play', 'an assist wins after Variable Cross has ended: START frees both', features=ON, p1=P1, p2=P2,
      timeout=1800)
def _(s):
    begin(s, -90.0, 60.0)
    cross(s, 'A1')
    s.until(KEN_POINT, 900, 'Ken becomes the point')
    s.wait(150)
    s.place(-60.0, 60.0)
    last_one(s)
    s.p1.press('A2', frames=3)                   # Akuma's assist lands the last hit
    s.until(f'{PHASE}==6', 700, 'the win')
    s.wait(30)
    s.snap('won', akuma=nz(s.c[AKUMA].be))
    finish(s)
    s.check('Akuma is still there', lambda r: r.eq(r['won.akuma'], 1, 'Akuma visible'))
    s.check('Ken plays', lambda r: free(r, 'ken'))
    s.check('Akuma plays', lambda r: free(r, 'akuma'))
    s.check('Akuma blocks and is hit as the point', lambda r: r.eq({d['aas'] for d in rows(r)[6:]}, {0}, 'its unk_212 values'))


@test('partner_play', 'time runs out during Variable Cross: START frees the winner and the partner', features=ON,
      p1=P1, p2=P2)
def _(s):
    begin(s, -60.0, 60.0)
    cross(s, 'A1')
    s.health(1, 90)
    clock_out(s)
    s.until(f'{PHASE}==6', 700, 'the win')
    s.wait(40)
    finish(s)
    s.check('Ryu plays', lambda r: free(r, 'ryu'))
    s.check('Ken plays', lambda r: free(r, 'ken'))
