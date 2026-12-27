"""Always Escape Win Poses (tools/escape_win_poses.py): START in the win poses the game keeps locked.

Each win is played twice, on the original game and with the feature: Ryu wins, presses START, walks
and punches. The original keeps Ryu in the pose, the feature gives him back. Marrow is the pose that
ignores START (her cracked screen), and the round's length is measured from the win to the fade.

  python tools/autotest/run.py --file escape_win_poses
"""
from dsl import test, VS, slot_base

N_WIN, N_DAMAGE = 22, 32         # the actions: a win or losing pose, a hit reaction
VS_WIN = 6
MORE = 450                       # tools/escape_win_poses.py
ON = ['quick_training', 'escape_win_poses']
OFF = ['quick_training']
P1, P2 = 'ryu+ken+akuma', 'cable+cyclops+guile'
PHASE = f'u8(0x{VS:08X})'
TIMER = f's16(0x{VS + 0x12:08X})'
MOVE = [(6, [], 20), (5, [], 4), (5, ['HP'], 3), (5, [], 30)]


def begin(s, a=-40.0, b=40.0):
    s.neutral()
    s.place(a, b)
    for off in (0xA6, 0xAE):                     # no health refill: a round that can end
        s.steps.append({'op': 'poke_gs', 'off': off, 'value': 0})
    s.meter(0, bars=0)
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


def won(s, wait=30):
    s.until(f'{PHASE}=={VS_WIN}', 700, 'the win')
    s.wait(wait)
    f = dict(vs=PHASE, tm=TIMER)
    for n, i in (('a', 0), ('b', 1), ('c', 2)):
        c = s.c[i]
        f.update({n: c.act, n + 'x': c.x, n + 'h': c.health})
    s.watch('w', **f)
    s.wait(2)


def start_and_move(s, player=None):
    p = player or s.p1
    s.mark('go')
    p.press('START', frames=3)
    s.wait(4)
    p.seq(MOVE)


def done(s):
    s.unwatch('w')


def after(r):
    go = r.marks['go'][0]
    return [d for t, _, d in r.watches['w'] if t >= go]


def acts(rows, who):
    """The actions `who` goes through, in order."""
    out = []
    for d in rows:
        if out[-1:] != [d[who]]:
            out.append(d[who])
    return out


def freed(who, name, yes=True):
    def fn(r):
        rows = after(r)
        out = any(d[who] != N_WIN for d in rows)
        xs = [d[who + 'x'] for d in rows]
        moved = max(xs) - min(xs)
        return r.true((out and moved > 20) if yes else (not out and moved < 20), name,
                      'out of the pose and walking' if yes else 'still in the pose',
                      f'left the pose: {out}, moved {moved:.0f}')
    return fn


def pair(title, p1=P1):
    """The same win with the feature and without it."""
    def deco(fn):
        for feats, on in ((ON, True), (OFF, False)):
            test('escapewin', f"{title}: {'START frees the winner' if on else 'the original stays locked'}",
                 features=feats, p1=p1, p2=P2)(lambda s, on=on: fn(s, on))
        return fn
    return deco


@pair('a win on time')
def _(s, on):
    begin(s)
    s.health(1, 90)
    clock_out(s)
    won(s)
    start_and_move(s)
    done(s)
    s.check('the winner', freed('a', 'the winner', on))


@pair('a partner on the screen')
def _(s, on):
    begin(s, -90.0, 60.0)
    last_one(s)
    s.p1.press('A1', frames=3)                   # Ken's assist lands the last hit
    won(s)
    start_and_move(s)
    done(s)
    s.check('the winner', freed('a', 'the winner', on))
    s.check('his partner', freed('c', 'the partner', on))


@pair("Marrow's cracked screen", p1='marrow+ken+akuma')
def _(s, on):
    begin(s)
    last_one(s)
    s.p1.press('LK', frames=3)
    s.until(f'{PHASE}==5', 200, 'the KO')
    s.poke(0x8C1F9D7C, 8, 1)                     # Krnd0, Krnd1: the pose is a random pick, this is the screen
    s.poke(0x8C1F9D7D, 8, 0xC3)
    won(s, 60)
    start_and_move(s)
    done(s)
    s.check('Marrow', freed('a', 'Marrow', on))


@test('escapewin', 'a win on time: the loser stays helpless and can be hit', features=ON, p1=P1, p2=P2)
def _(s):
    begin(s)
    s.health(1, 90)
    clock_out(s)
    won(s)
    s.p2.press('START', frames=3)                # the loser's own START does nothing
    s.wait(4)
    s.snap('loser', act=s.c[1].act)
    s.mark('go')
    s.p1.press('START', frames=3)
    s.wait(4)
    s.p2.seq([(4, [], 20), (5, ['HP'], 3), (5, [], 20)], wait=False)
    s.p1.seq([(6, [], 14), (5, [], 2), (5, ['HP'], 3), (5, [], 40)])
    done(s)
    s.check('the winner', freed('a', 'the winner'))
    s.check('the loser never acts and is hit',
            lambda r: r.eq(acts(after(r), 'b'), [N_WIN, N_DAMAGE, N_WIN], "the loser's actions"))
    s.check('the hit does no damage',
            lambda r: r.eq(len({d['bh'] for d in after(r)}), 1, "the loser's health values"))


@test('escapewin', 'a draw on time: each side has its own START', features=ON, p1=P1, p2=P2)
def _(s):
    begin(s, -60.0, 60.0)
    clock_out(s)
    won(s)
    s.mark('go')
    s.p1.press('START', frames=3)
    s.wait(4)
    s.p1.seq([(6, [], 12), (5, [], 10)])
    s.mark('p2')
    s.p2.press('START', frames=3)
    s.wait(4)
    s.p2.seq([(4, [], 12), (6, [], 24), (5, [], 10)])
    done(s)

    def fn(r):
        go, p2 = r.marks['go'][0], r.marks['p2'][0]
        rows = [(t, d) for t, _, d in r.watches['w']]
        alone = [d for t, d in rows if go + 4 <= t < p2]
        both = [d for t, d in rows if t >= p2 + 4]
        return r.eq((N_WIN in acts(alone, 'a'), acts(alone, 'b'), N_WIN in acts(both, 'b'), 1 in acts(both, 'b')),
                    (False, [N_WIN], False, True), 'P1 out alone, then P2 out and walking')
    s.check('each on their own', fn)


for press in (True, False):
    @test('escapewin', f"the time to the fade: {'6 seconds more with START' if press else 'the same without START'}",
          features=ON, p1=P1, p2=P2)
    def _(s, press=press):
        begin(s)
        last_one(s)
        s.p1.press('LP', frames=3)
        won(s)
        s.mark('go')
        if press:
            s.p1.press('START', frames=3)
        s.wait(6)
        done(s)

        def fn(r):
            t = [d['tm'] for _, _, d in r.watches['w']]
            jump = max(b - a for a, b in zip(t, t[1:]))
            return r.true(MORE - 3 <= jump <= MORE if press else jump <= 0, 'vs_timer',
                          f'+{MORE}' if press else 'only counts down', jump)
        s.check('the time left', fn)
