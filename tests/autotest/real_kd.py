"""An attacker's setup from the knockdown as a match gives it: nobody is placed and the lying time isn't held.
From his first free frame the attacker walks to the spacing he wants, or as far as he gets before the setup's own
inputs begin. test_wakeup_all.py's setup() is the same with both points placed and the defender kept down.

real_nat.json ("attacker|defender|sweep" or "...|slam", tests/autotest/real_nat.py) has where each knockdown leaves
them: free (his first free frame), dist (units between them then), walk and back (units a frame), cross (his sweep slid through, so he is on the
defender's other side: the knockdown then starts mirrored, and he ends on the right as always), lie (the frame the defender
starts to lie, if he does), rise (the get-up's frames), slam (the combo that ends in the slam on this defender).
"""
import json
from pathlib import Path

import test_wakeup_all as WA

HERE = Path(__file__).resolve().parent
_n = HERE / 'real_nat.json'
NAT = json.loads(_n.read_text(encoding='utf-8')) if _n.exists() else {}
DEF, ATT = WA.DEF, WA.ATT
MIRROR = {1: 3, 3: 1, 4: 6, 6: 4, 7: 9, 9: 7}
FALL = {'iron_man': -46}               # the frame the swept defender comes down on, for inputs before he lies (the same for all 56, measured)
KEEPS = ('tjx', 'dashpsy')            # setups that end behind him: a guard held one way is the option there


def ANCHOR_ORDER(n, kd):
    """what the get-up's start sets game_timer0 to: its parity is the side that moves first"""
    return WA.ANCHOR_TIMER + (n['rise'] - 29 if kd != 'slam' else 1)


class Skip(WA.Skip):
    pass


class Mirrored:
    """the test's own steps with left and right swapped in every place"""
    def __init__(self, s):
        self.__dict__['s'] = s

    def place(self, a, b, *k):
        return self.s.place(-a, -b, *k)

    def __getattr__(self, k):
        return getattr(self.s, k)

    def __setattr__(self, k, v):
        setattr(self.s, k, v)


def nat(att, d, kd):
    n = NAT.get(f'{att}|{d}|{kd}')
    if not n:
        raise Skip(f'no {kd} on {d}')
    return n


def slam(s, way, y):
    """Magneto's air combo into the slam, by defender (real_nat.json slam: [way, the height he starts at])"""
    act = s.c[ATT].act
    for x in range(0, WA.SLAM_X + 1, 50):
        s.place(x - 35, x + 35)
        s.wait(4)
    s.wait(10)
    s.until(f'u32({WA.GAME_TIMER:#x}) % 2 == 0', 5, 'the move order')
    if way == 'armour':                   # the first hit doesn't stagger him: a cr.LK, then the cr.HP
        s.p2.seq([(2, [], 2), (2, ['LK'], 3), (2, [], 5)] + [(2, ['HP'], 2), (2, [], 2)] * 4 + [(5, [], 1)])
        s.until(f'{s.c[DEF].y}>4', 80, 'cr.HP launches him')
    else:
        s.p2.seq([(2, [], 2), (2, ['HP'], 3), (5, [], 1)])
        s.until(f'{WA.pt(s, DEF, WA.R1)}=={WA.PL_DAMAGE}', 30, 'cr.HP launches him')
    s.p2.hold(9)
    s.until(f'{s.c[ATT].y}>{y}', 60, 'Magneto follows him up')
    s.p2.hold(2)
    mash = [(5, ['HP'], 1), (5, [], 1)] * 8
    if way == 'magic':                    # j.LP, j.LK, j.LK, j.HP with no dash
        s.p2.seq([(5, ['LP'], 2), (5, [], 4)] + [(5, ['LK'], 2), (5, [], 4)] * 2 + mash * 2)
    else:
        s.p2.seq([(2, ['LK'], 2), (2, [], 1)])
        s.until(f'{act}~={WA.ACT_NML}', 60, 'j.LK over')
        s.p2.seq([(6, ['LP', 'HP'], 2), (6, [], 1)])
        s.until(f'{act}=={WA.ACT_AIR_DASH}', 30, 'air dash')
        s.wait(1)
        s.p2.release()
        s.p2.seq([(5, ['LP'], 2), (5, [], 3)] + mash)
    s.checkpoint()


def watch(s):
    """test_wakeup_all.py's own watch: observe() reads it"""
    d, a, p, pt = s.c[DEF], s.c[ATT], s.c[WA.PSY], WA.pt
    s.watch('w', d_act=d.act, d_r1=pt(s, DEF, WA.R1), d_hp=d.health, d_gb=pt(s, DEF, WA.GUARD_BACK, 's8'), d_x=d.x, d_y=d.y, d_hs=pt(s, DEF, 0x1A0),
            a_act=a.act, a_r1=pt(s, ATT, WA.R1), a_hp=a.health, a_gb=pt(s, ATT, WA.GUARD_BACK, 's8'), a_x=a.x, a_y=a.y,
            p_be=p.be, p_act=p.act, p_r1=pt(s, WA.PSY, WA.R1), p_hp=p.health, p_x=p.x,
            d_dir=pt(s, DEF, 0x1D2), d_disp=pt(s, DEF, 0x130, 's16'), d_fb=pt(s, DEF, 0x1C0, 'u32'), a_dir=pt(s, ATT, 0x1D2), a_disp=pt(s, ATT, 0x130, 's16'),
            d_gt=d.guard_timer, a_gt=a.guard_timer)


def first_input(a_ev):
    return min((e[0] for e in a_ev if e[2] == 'seq'), default=None)


def then_guard(ev, stick, until=None):
    """once his last press has played out he guards, unless what he holds goes on"""
    seqs = [e for e in ev if e[2] == 'seq']
    if not seqs:
        return ev
    end = max(e[0] + sum(x[2] for x in e[3]) for e in seqs) + 1
    if until is not None and end >= until or any(e[0] >= end and e[2] in ('hold', 'release', 'guard') for e in ev):
        return ev
    return ev + [(end, ev[0][1], 'guard', stick)]


def setup(s, a, d, att, de, gap, a_ev, d_ev, follow=None, window=110, kd='sweep', walk=True, clock=None):
    """gap: the spacing he walks to, in dots, or None to stay. a_ev, d_ev: each side's inputs by the matrix's frames.
    clock(s, todo, act): plays the inputs itself, from the knockdown on (test_setup_clock.py: the game's turbo)."""
    n, slug = nat(att['slug'], de['slug'], kd), att['slug']
    up_mv = WA.up_row(de['slug'], d)
    if d == 'roll' and kd != 'slam':
        raise Skip('he rolls as he lands, before the attacker recovers')
    # (the get-up's data counts one frame more than its traces show between its first frame and frame 1)
    cal = de['getUp'] + n['rise'] - 29
    if follow:
        start = follow[1]
        a_ev, d_ev = [e for e in a_ev if e[0] < start], [e for e in d_ev if e[0] < start]
        if follow[2].get('probe'):
            if follow[0] == 'M':
                d_ev = d_ev + [(start, 1, 'guard', 1)]
            else:
                a_ev = a_ev + [(start, 2, 'guard', 1)]
        window = start
    over = a in ('ovh', 'ioh', 'ioh2', 'tjf', 'tjx', 'ji', 'jx', 'flyhi') and (first_input(a_ev) or -99) > (first_input(d_ev) or -99)
    d_ev = then_guard(d_ev, 4 if over else 1, follow and follow[1])
    # his free frame, and the walk to the spacing from there until the setup begins
    # (the shimmy has no press: he stands at his spacing until he walks back)
    free, go = n['free'] + 1, first_input(a_ev)
    if go is None and a == 'bait':
        go = a_ev[0][0]
    a_ev = [((max(e[0], free),) + tuple(e[1:])) if e[2] == 'hold' else e for e in a_ev]
    if go is not None and go < n['free'] - 4:
        raise Skip(f"his inputs start on {go}, and he is free on {n['free']} after this knockdown")
    s.pin(WA.SPEED_RATE, 8, 0)
    s.neutral()
    if up_mv:
        s.meter(0, 5)
        s.watch('up', gt=WA.read_expr(f'{WA.GAME_TIMER:#x}', 'u32'))
    watch(s)
    save = s.checkpoint if up_mv and up_mv.get('chargeBtn') and hasattr(s, 'checkpoint') else None
    if up_mv and up_mv.get('chargeBtn'):
        # a button's charge (Mega Man's buster: 88 frames of HP, s_pl1c.c com_buster) is longer than most knockdowns:
        # held from before it, his normal played out far from the attacker, and kept through it (without the
        # checkpoint as the sweep connects: the save lets go of the button and the count starts again)
        for x in range(50, 251, 50):
            s.place(-x, x)
            s.wait(4)
        s.p1.hold(up_mv['charge'], *up_mv['chargeBtn'], track=True)
        s.wait(100)
        for x in range(200, 49, -50):
            s.place(-x, x)
            s.wait(4)
        if save:
            s.checkpoint = lambda *_, **__: s
    # (a sweep that slides through him: started from the other side)
    k = Mirrored(s) if n.get('cross') else s
    if kd == 'slam':
        slam(k, *n['slam'])
        if d == 'roll':
            # ← ↙ ↓ + a button as he lands and lies (test_wakeup_all.py setup): after the slam no roll comes
            for _ in range(3):
                s.p1.seq([(4, [], 2), (1, [], 2), (2, ['LK'], 3), (5, [], 3)])
    else:
        WA.knockdown(k, att)
    if save:
        s.checkpoint = save
    ch = WA.charge_of(de['reversal']) if d == 'srk' else None
    if up_mv and up_mv.get('charge'):
        s.p1.hold(up_mv['charge'], *up_mv.get('chargeBtn', []), track=True)
    if ch:
        s.p1.hold(ch, track=True)
    # the walk: as many frames as the distance takes at his speed, and over two frames before the setup
    if walk and gap is not None and go is not None:
        far = n['dist'] - gap * WA.U
        # (where the attacker is free before the defender lies, as Cable is, he walks from then; one in FALL is timed sooner, from his first free frame)
        begin = free if n.get('lie') is None or slug in FALL else max(free, n['lie'] - 1 + n['rise'] - cal + 1 + WA.LAG + WA.ANCHOR_LATE)
        t = min(round(abs(far) / n['walk' if far > 0 else 'back']), go - 2 - begin)
        if t > 0:
            a_ev = [(begin, 2, 'walk', 6 if far > 0 else 4), (begin + t, 2, 'release')] + a_ev
    send = lambda f: cal + f - 1 - WA.LAG - WA.ANCHOR_LATE
    # what is sent, by its time from the get-up's start
    todo = sorted(((send(e[0]), i, e) for i, e in enumerate(a_ev + d_ev)), key=lambda q: q[:2])
    if clock:
        clock(s, todo, lambda e: act(s, e, n, a, d))
        s.unwatch('w')
        return
    # a stick the attacker holds from his first free frame, before the defender lies: held through his recovery, it counts then
    held = [q for q in todo if q[2][1] == 2 and q[2][2] == 'hold' and q[2][0] <= free and n.get('lie') is not None and q[0] < n['lie'] - 1 + n['rise']]
    for q in held:
        act(s, q[2], n, a, d)
    todo = [q for q in todo if q not in held]
    early = [q for q in todo if q[0] < 0]
    dist = f'math.abs({s.c[ATT].x} - {s.c[DEF].x})'
    if early:
        # before the get-up: counted from where he starts to lie, which the game brings on its own frame
        if n.get('lie') is None:
            raise Skip(f"inputs {-early[0][0]} frames before a get-up that no lying comes before")
        t0 = n['lie'] - 1 + n['rise']                    # (frames from the anchor to there: negative)
        # (sooner still, his sweep not over yet: counted from the frame the defender comes down)
        sooner = [q for q in early if q[0] < t0]
        if sooner:
            t1 = FALL.get(slug, 99) - 1 + n['rise']
            if kd != 'sweep' or sooner[0][0] < t1:
                raise Skip(f'an input {t0 - sooner[0][0]} frames before he lies')
            s.until(f'{s.c[DEF].y}>20', 100, 'the sweep lifts him')
            s.until(f'{s.c[DEF].y}<=0', 100, 'he comes down')
            s.mark('fell')
            for t, _, e in sooner:
                s.until(f'VBL() - MARKS.fell >= {t - t1}', 60, 'the frame')
                act(s, e, n, a, d)
        early = [q for q in early if q[0] >= t0]
        if early:
            s.until(f'{s.c[DEF].act}=={WA.ACT_DOWN} and {WA.pt(s, DEF, WA.R1)}==0', 400, 'lying')
            s.mark('lying')
        for t, _, e in early:
            s.until(f'VBL() - MARKS.lying >= {t - t0}', 60, 'the frame')
            act(s, e, n, a, d)
        todo = [q for q in todo if q[0] >= 0]
    s.until(f'{s.c[DEF].act}=={WA.ACT_GET_UP} and {WA.pt(s, DEF, WA.R1)}==0', 400, 'gets up')
    s.mark('anchor')
    # which side moves first swaps every frame: always the defender on frame 4, as test_wakeup_all.py has it
    s.poke(WA.GAME_TIMER, 32, ANCHOR_ORDER(n, kd))
    s.snap('set', gap=dist)
    at = lambda t: f'VBL() - MARKS.anchor >= {t}'
    for t, _, e in todo:
        s.until(at(t), 400, 'the frame')
        act(s, e, n, a, d)
    s.until(at(cal + window), 500, 'the end')
    if follow:
        WA.act_out(s, follow[2], cal)
    s.unwatch('w')
    s.unpin(WA.SPEED_RATE)


def act(s, e, n, a, d):
    """After a sweep that slid through him the attacker turns round as he recovers, and the defender on frame 1: until
    then the game reads his motions by the way he still faces, while a guard counts from where the attacker is. So a
    motion's directions before frame 1 are entered as he faces, and everything else as the attacker stands."""
    f, port, op, *rest = e
    pad, turned = s.p1 if port == 1 else s.p2, bool(n.get('cross')) and a not in KEEPS
    motion = port == 1 and f < 1 and (d == 'srk' or d.startswith('up_'))
    if op == 'seq':
        l = rest[0]
        if turned and port == 1 and 1 <= f <= 1 + WA.LAG and not motion and any(x[0] not in (2, 5, 8) for x in l):
            # (sent before he turns, read after)
            pad.pick('false', [], [(MIRROR.get(x[0], x[0]), *x[1:]) for x in l], 'he turns round', wait=False)
        else:
            pad.seq(l, wait=False)
    elif op == 'hold':
        pad.hold(rest[0], *rest[1:], track=turned and not motion)
    elif op in ('guard', 'walk'):
        pad.hold(rest[0], track=True)
    elif op == 'release':
        pad.release()
