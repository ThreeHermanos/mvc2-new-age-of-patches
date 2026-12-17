"""The wake-up explorer's later decision steps, played in the game: Magneto vs Ryu.

A cell continues while its end state isn't neutral (tests/autotest/wakeup_neutral.py: someone free
first, close enough to touch the other before he is free). Its next step starts from that end
state: each side chooses again from his own free frame, from a few options picked for it. At most
three decision layers in all.

  BASES (the end states a step starts from), each played from the path that reaches it:
    main cells with no second step yet   ->  a second step (layer 2)
    second-step cells of test_wakeup2.py ->  a shared third step (layer 3): many second-step cells
                                             end the same way (who is ahead, by how much, how far
                                             apart); each shared state is measured once, from the
                                             path named here, and linked from the others
  The options, by who is ahead (LEAD_R: Ryu; LEAD_M: Magneto), are timed from each side's free
  frame; an attack that must walk into reach walks with → held and starts as soon as it reaches
  (the runner's pick reads the distance on the frame), once.

  python tools/autotest/run.py --file wakeup3 -k "wakeup3:"      every step
tests/autotest/wakeup3_results.py collects the RESULT lines into web/src/design/wakeup3.json.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dsl  # noqa: E402
from dsl import test  # noqa: E402

_n = len(dsl.REGISTRY)
import test_wakeup2 as T2  # noqa: E402
del dsl.REGISTRY[_n:]
W = T2.W
from wakeup_neutral import classify, MOVES, HURT, U  # noqa: E402

RYU, MAG = W.RYU, W.MAG
T2.WINDOW = 230                       # the judged window: room for a third step
WINDOW = T2.WINDOW

# --- the bases ------------------------------------------------------------------------------
# id: layer, the path, each side's free frame and the distance on it (game units), all as
# measured in the runs the path comes from (wake_root end1/end2 reports)
#   main path: ('main', attack, defence, True Reversals, call)
#   second-step path: ('two', test_wakeup2 state, Magneto's choice, Ryu's)
BASES = {
    # layer 2: main cells that end open
    'crhp_blk': dict(layer=2, path=('main', 'crhp', 'cg', False, False), rf=30, mf=44, gap=232,
                     title='cr.HP blocked: Ryu 14 ahead'),
    'dpsy_blk': dict(layer=2, path=('main', 'dashpsy', 'xg', False, False), rf=32, mf=15, gap=270, land=37,
                     title='Dash + Psy-Blade blocked: Magneto 17 ahead, landing from his jump over Ryu'),
    'srk_whiff': dict(layer=2, path=('main', 'dashpsy', 'srk', True, False), rf=56, mf=15, gap=258,
                      title='Shoryuken whiffed (Magneto jumped over): Magneto 41 ahead'),
    'slp_whiff': dict(layer=2, path=('main', 'slp', 'cg', False, False), rf=3, mf=13, gap=104,
                      title='s.LP whiffed over the crouch: Ryu free while Magneto recovers'),
    'tech_thr4': dict(layer=2, path=('main', 'thr4', 'tech', False, False), rf=36, mf=28, gap=137,
                      title='Throw broken: Magneto 8 ahead as Ryu lands'),
    'cor_close': dict(layer=2, path=('main', 'bait', 'xg', False, True), rf=38, mf=68, gap=90,
                      title='Magneto held by the Corridor, close: Ryu 30 ahead'),
    'cor_mid': dict(layer=2, path=('main', 'dashpsy', 'xg', False, True), rf=38, mf=68, gap=243,
                    title='Magneto held by the Corridor, far: Ryu 30 ahead'),
    # layer 3: shared end states of second-step cells
    'r_close': dict(layer=3, path=('two', 'meaty_blk', 'crhk', 'cg'), rf=46, mf=71, gap=105,
                    title='Ryu 20–29 ahead, close: Magneto recovering from a blocked heavy'),
    'r_mid': dict(layer=3, path=('two', 'tjx_blk', 'crhp', 'cg'), rf=52, mf=67, gap=217,
                  title='Ryu 7–15 ahead, at mid range'),
    'm_close': dict(layer=3, path=('two', 'tjf_blk', 'shimmy', 'cg'), rf=22, mf=12, gap=90,
                    title='Magneto up to 15 ahead, close (measured: 10 ahead)'),
    'm_pb': dict(layer=3, path=('two', 'tjx_blk', 'crhp', 'pb'), rf=40, mf=16, gap=92,
                 title='Magneto 16 or more ahead, close (measured after Ryu\'s push block: 24 ahead)'),
    'm_pbfar': dict(layer=3, path=('two', 'slp_blk', 'throw', 'pb'), rf=40, mf=21, gap=339,
                    title='Magneto ahead, far (measured after Ryu\'s push block: 19 ahead)'),
    'r_far': dict(layer=3, path=('two', 'meaty_blk+call', 'shimmy', 'sg'), rf=38, mf=67, gap=244,
                  title='Magneto held by the Corridor, far: Ryu 29 ahead'),
}

# the contacts before the new step, as the source run had them (the base check)
EXPECT = {'crhp_blk': [(1, 'ryu_block')], 'dpsy_blk': [(2, 'ryu_block'), (9, 'ryu_block')], 'srk_whiff': [], 'slp_whiff': [], 'tech_thr4': [(4, 'ryu_thrown'), (27, 'tech')], 'cor_close': [(23, 'corridor'), (37, 'mag_block')], 'cor_mid': [(2, 'ryu_block'), (9, 'ryu_block'), (23, 'corridor'), (37, 'mag_block')], 'r_close': [(1, 'ryu_block'), (18, 'ryu_block')], 'r_mid': [(1, 'ryu_block'), (24, 'ryu_block')], 'm_close': [(1, 'ryu_block')], 'm_pb': [(1, 'ryu_block')], 'm_pbfar': [(1, 'ryu_block')], 'r_far': [(1, 'ryu_block'), (23, 'corridor'), (37, 'mag_block')]}
CONTACT = ('ryu_block', 'mag_block', 'ryu_thrown', 'mag_thrown', 'tech', 'corridor', 'ryu_dmg', 'mag_dmg')

# the options, by who leads
RYU_LEADS = ('crhp_blk', 'slp_whiff', 'cor_close', 'cor_mid', 'r_close', 'r_mid', 'r_far')
LEAD_R = {
    'ryu': {'jab': 'cr.LP, LP again: chains to cr.MP (walks in)', 'crlk': 'cr.LK, LK again: chains to cr.MK, a low (walks in)',
            'srk': 'Shoryuken (walks in if needed)', 'throw': 'walk-in throw', 'wait': 'crouch guard'},
    'mag': {'cg': 'crouch guard', 'sg': 'stand guard', 'mash': 'cr.LK as soon as free',
            'jump': 'jump back (↖)'},
}
LEAD_M = {
    'mag': {'crlk': 'cr.LK, LK again: chains to cr.MK, a low (walks in)', 'slp': 's.LP, LP again: chains to s.MP (walks in)', 'throw': 'walk-in throw',
            'tj': 'tri-jump ↓+LK dive, an overhead; LK again', 'shp': 's.HP, long reach (walks in)'},
    'ryu': {'cg': 'crouch guard', 'sg': 'stand guard', 'srk': 'Shoryuken as soon as free',
            'mash': 'mash cr.LP', 'ub': 'jump back (↖)'},
}


def options(b):
    """(Magneto's, Ryu's) option ids for base b"""
    if b == 'slp_whiff':
        return ['cg', 'sg'], list(LEAD_R['ryu'])
    if b == 'srk_whiff':
        # Ryu is in his Shoryuken: no choice; Magneto punishes as he lands
        return list(WHIFF), ['cg']
    if b in RYU_LEADS:
        return list(LEAD_R['mag']), list(LEAD_R['ryu'])
    far = BASES[b]['gap'] > 200
    ms = [m for m in LEAD_M['mag'] if far or m != 'shp']
    if 'land' in BASES[b]:
        # in the air: the tri-jump's air dash and j.LK from where he is, the rest once he lands
        ms = [m if m != 'tj' else 'adash' for m in ms]
    return ms, list(LEAD_M['ryu'])


# after the whiffed Shoryuken (Ryu lands on 39 and recovers until 56; Magneto lands from his
# jump on 36): Magneto's punishes, from his landing
WHIFF = {'shp': 's.HP from where he lands (it reaches)', 'launch': 'dash in, cr.HP launcher',
         'crlk': 'dash in, cr.LK, LK again', 'throw': 'dash in, throw'}
NAMES = {'mag': {**LEAD_R['mag'], **LEAD_M['mag'], 'adash': 'from the air: LP+HP ↘, his j.HP (too low for an air dash)'}, 'ryu': {**LEAD_R['ryu'], **LEAD_M['ryu']}, 'whiff': WHIFF}

# --- the inputs -------------------------------------------------------------------------------
PORT = {'ryu': 1, 'mag': 2}
THROW_REACH = 100                     # units: both throw from here (the push boxes keep them about 90 apart)


def tap(d, *b, n=1):
    return [(d, list(b), n), (5, [], 1)]


def ram(s, who):
    c = s.c[RYU if who == 'ryu' else MAG]
    return c, W.pt(s, RYU if who == 'ryu' else MAG, W.R1)


def free_cond(s, who):
    """free to start a move on this frame"""
    c, r1 = ram(s, who)
    acts = ' or '.join(f'{c.act}=={a}' for a in W.FREE_ACTS)
    return f'{r1}==0 and ({acts} or ({c.act}=={W.ACT_GUARD} and {c.guard_timer}==0))'


def near_cond(s, d):
    return f'math.abs({s.c[RYU].x}-{s.c[MAG].x})<={d:.0f}'


def once(flag, cond):
    """a condition that holds once: the first frame it is true (a Lua global per test and event)"""
    return f'(not {flag}) and ({cond}) and (function() {flag} = true; return true end)()'


def tries(s, who, flag, cond):
    """a condition that holds on the first frame cond does, and again 8 frames on (3 tries at
    most) until the move has started: a press on the frame a guard ends starts nothing"""
    c, r1 = ram(s, who)
    free = ' or '.join(f'{c.act}=={x}' for x in W.FREE_ACTS + (W.ACT_GUARD,))
    return (f'(function() if {flag}d then return false end '
            f'if {flag}n and not ({free}) then {flag}d = true return false end '
            f'if ({cond}) and (not {flag}t or VBL() - {flag}t >= 8) and ({flag}n or 0) < 3 then '
            f'{flag}n = ({flag}n or 0) + 1 {flag}t = VBL() return true end return false end)()')


def reach(who, move):
    other = 'magneto' if who == 'ryu' else 'ryu'
    r = next(x[2] for x in MOVES['ryu' if who == 'ryu' else 'magneto'] if x[0] == move)
    return (r + HURT[other] - 4) * U          # a few dots inside the edge


def attack(s, who, f, seq, d, flag, walk=True, span=70, dash=False, target=False):
    """walk in (→ tracked) from frame f and play seq once, on the first frame he is free and
    within d units (d None: as soon as he is free). dash: a forward dash (→→) on f first.
    The press is repeated (a press on the frame a guard ends starts nothing); a light is pressed
    again every 3 frames, chaining into its medium on contact"""
    p = PORT[who]
    # Ryu's attacks are all ground moves: once he is on the ground (after the broken throw he is
    # free in the air first, and a press there is a jumping normal)
    cond = free_cond(s, who) + (f' and {near_cond(s, d)}' if d else '') + (f' and {s.c[RYU].y}<=0' if who == 'ryu' else '')
    if target:
        # a throw: only once the other can be thrown (on the ground, out of hit and guard stun)
        other = 'mag' if who == 'ryu' else 'ryu'
        cond += f" and {free_cond(s, other)} and {s.c[MAG if other == 'mag' else RYU].y}<=0"
    ev = [(f, p, 'thold', 6 if walk and d else (2 if seq[0][0] in (1, 2, 3) else 5))]
    if dash:
        ev.append((f, p, 'seq', [(6, [], 1), (5, [], 1), (6, [], 2)]))
    last = [e for e in seq if e[1]][-1]
    if len(seq) == 2 and last[1] in (['LP'], ['LK']):
        # a light: pressed again every 3 frames, the magic series (MvC2 has no medium button: the
        # light again in a chain is the medium, on contact)
        seq = [(last[0], list(last[1]), 1), (last[0], [], 2)] * 5
    else:
        # its last button pressed again 2 frames on (a press on the frame a guard ends starts nothing)
        seq = seq[:-1] + [(seq[-1][0], [], 1), (last[0], list(last[1]), 1)]
    seq = seq + [(1, [], 90)]          # then crouch guard (no more walking in)
    reset = f'(function() {flag}n = nil; {flag}t = nil; {flag}d = nil; return false end)() or '
    t0 = f + (4 if dash else 0)
    ev += [(t, p, 'rawpick', (reset if t == t0 else '') + tries(s, who, flag, cond), seq) for t in range(t0, t0 + span)]
    return ev + [(t0 + span, p, 'thold', 1)]


SRK = [(6, [], 2), (2, [], 2), (3, ['LP'], 1), (3, [], 1), (3, ['LP'], 1), (5, [], 1)]
# walking in first: → held for the walk is too old to start the motion (the LP comes out as a
# cr.LP), and a neutral frame of the seq lets the held → through, which makes ↓↘→ + LP a
# Hadouken (measured): ↓ for a frame first, then the motion, with no neutral frame in it
SRK_WALK = [(2, [], 1), (6, [], 2), (2, [], 2), (3, ['LP'], 1), (3, [], 1), (3, ['LP'], 1), (3, [], 1)]
SJ_TJ = [(2, [], 2), (8, [], 3), (5, [], 5), (3, ['LP', 'HP'], 2), (5, [], 3), (5, ['LK'], 2), (5, [], 1), (5, ['LK'], 2), (5, [], 1)]
SHOCK = [(2, [], 2), (3, [], 2), (6, ['LP', 'HP'], 2), (5, [], 1)]


def ryu3(s, opt, f, flag, leads=True, free=None):
    """Ryu's option from frame f (the step's start: still in stun when he is behind); free: his
    own free frame, which mashing and attacks wait for"""
    free = f if free is None else free
    if opt in ('wait', 'cg'):
        return [(f, 1, 'thold', 1)]
    if opt == 'sg':
        return [(f, 1, 'thold', 4)]
    if opt == 'ub':
        # one jump back, then guarding (← held: air guard, and on landing a stand guard)
        return [(f, 1, 'thold', 7), (f + 4, 1, 'thold', 4)]
    if opt == 'mash':
        # ↓ and LP every other frame for 30 frames from his own first free frame on the ground
        # (the stun can run past the step's, and a press in the air is a j.LP), then ↙
        c, r1 = ram(s, 'ryu')
        on = f'{free_cond(s, "ryu")} and {c.y}<=0'
        lua = (f'(function() if not {flag}0 and ({on}) then {flag}0 = VBL() end '
               f'return {flag}0 ~= nil and VBL() - {flag}0 < 30 and (VBL() - {flag}0) % 2 == 0 end)()')
        stop = f'({flag}0 ~= nil and VBL() - {flag}0 == 30)'
        reset = f'(function() {flag}0 = nil; return false end)() or '
        return ([(f, 1, 'thold', 2)] + [(t, 1, 'rawpick', (reset if t == f else '') + lua, tap(2, 'LP')) for t in range(f, f + 110)]
                + [(t, 1, 'rawpick', stop, [(1, [], 120)]) for t in range(f, f + 110)])
    span = free - f + 70
    if opt == 'jab':
        return attack(s, 'ryu', f, tap(2, 'LP'), reach('ryu', 'cr.LP'), flag, span=span)
    if opt == 'crlk':
        return attack(s, 'ryu', f, tap(2, 'LK'), reach('ryu', 'cr.LK'), flag, span=span)
    if opt == 'srk':
        # LEAD_M: as soon as free (a reversal); LEAD_R: walks into reach first
        return attack(s, 'ryu', f, SRK_WALK if leads else SRK, reach('ryu', 'SRK') if leads else None, flag, walk=leads, span=span)
    if opt == 'throw':
        return attack(s, 'ryu', f, [(6, ['HP'], 2), (5, [], 1)], THROW_REACH, flag, target=True, span=span)
    raise KeyError(opt)


LANDED = 37               # after the whiffed Shoryuken: Magneto's first frame on the ground (measured)


AIR = ('adash',)          # Magneto's options played from the air


def mag3(s, opt, f, flag, landing=False, free=None):
    free = f if free is None else free
    span = free - f + 70
    if opt == 'cg':
        return [(f, 2, 'thold', 1)]
    if opt == 'sg':
        return [(f, 2, 'thold', 4)]
    if opt == 'jump':
        return [(f, 2, 'thold', 7), (f + 4, 2, 'thold', 4)]
    if opt == 'mash':
        return [(f, 2, 'thold', 2)] + [(t, 2, 'seq', tap(2, 'LK')) for t in range(f, free + 30, 2)] + [(free + 30, 2, 'thold', 1)]
    if opt == 'shock':
        return attack(s, 'mag', f, SHOCK, None, flag, walk=False, span=span)
    if landing:
        # the whiffed Shoryuken: from his own landing (36), Ryu landing on 39 and recovering to 56
        if opt == 'shp':
            return attack(s, 'mag', LANDED, tap(5, 'HP'), reach('mag', 's.HP'), flag, walk=False)
        seq = {'launch': tap(2, 'HP'), 'crlk': tap(2, 'LK'), 'throw': [(6, ['HP'], 2), (5, [], 1)]}[opt]
        d = {'launch': reach('mag', 'cr.HP'), 'crlk': reach('mag', 'cr.LK'), 'throw': THROW_REACH}[opt]
        return attack(s, 'mag', LANDED, seq, d, flag, dash=True, target=opt == 'throw')
    if opt == 'crlk':
        return attack(s, 'mag', f, tap(2, 'LK'), reach('mag', 'cr.LK'), flag, span=span)
    if opt == 'slp':
        return attack(s, 'mag', f, tap(5, 'LP'), reach('mag', 's.LP'), flag, span=span)
    if opt == 'shp':
        return attack(s, 'mag', f, tap(5, 'HP'), reach('mag', 's.HP'), flag, span=span)
    if opt == 'throw':
        return attack(s, 'mag', f, [(6, ['HP'], 2), (5, [], 1)], THROW_REACH, flag, target=True, span=span)
    if opt == 'tj':
        return attack(s, 'mag', f, SJ_TJ, None, flag, walk=False, span=span)
    if opt == 'adash':
        # already in the air: the air dash ↘ (LP+HP) and j.LK, j.LK
        return [(f, 2, 'seq', SJ_TJ[3:]), (f + 30, 2, 'thold', 1)]
    raise KeyError(opt)


# --- playing a path -----------------------------------------------------------------------------
def emit(s, events, window, cp_at=None, after_cp=None):
    """test_wakeup2.emit with raw-condition picks ('rawpick'); cp_at and after_cp as there (the
    decision checkpoint)"""
    cur, srk0, em0, mash0 = 0, True, True, True
    cp_t = None if cp_at is None else max(0, W.CAL + cp_at - 1 - W.LAG)
    for f, port, op, *rest in sorted(events, key=lambda e: e[0]):
        t = max(0, W.CAL + f - 1 - W.LAG)
        if cp_t is not None and t >= cp_t:
            if cp_t > cur:
                s.wait(cp_t - cur)
            s.checkpoint('decision', keep=True, settle=T2.DECISION_SETTLE)
            cur, cp_t = cp_t + T2.DECISION_SETTLE, None
            if after_cp:
                after_cp(s)
        if t > cur:
            s.wait(t - cur)
            cur = t
        pad = s.p1 if port == 1 else s.p2
        if op == 'srk':
            # an earlier step's buffered Shoryuken (test_wakeup2.srk_when)
            pad.pick(T2.srk_cond(s, rest[0], srk0 or rest[1:2] == [True]), T2.SRK_MOTION, [], label='srk', wait=False)
            srk0 = False
        elif op == 'em':
            pad.pick(T2.em_cond(s, em0), T2.EM_MOTION, [], label='em', wait=False)
            em0 = False
        elif op == 'mash':
            # an earlier step's mash (test_wakeup2.mash_cond)
            pad.pick(T2.mash_cond(s, mash0, rest[1:2] == ['hit']), T2.tap(5, rest[0]), [], label='mash', wait=False)
            mash0 = False
        elif op == 'seq':
            pad.seq(rest[0], wait=False)
        elif op == 'hold':
            pad.hold(rest[0])
        elif op == 'thold':
            pad.hold(rest[0], track=True)
        elif op == 'release':
            pad.release()
        elif op == 'rawpick':
            pad.pick(rest[0], rest[1], [], label='opt', wait=False)
        elif op == 'pick':
            act = s.c[RYU].act
            cond = {'RYU_RECOVERS': f'({act}=={W.ACT_NML} or {act}=={W.ACT_SPECIAL}) and {W.pt(s, RYU, W.R1)}==0 '
                                    f'and {W.pt(s, RYU, T2.CG_ATCK)}<128'}[rest[0]]
            pad.pick(cond, rest[1], rest[2] or [(5, [], 1)], label='shimmy', wait=False)
    end = W.CAL + window
    if end > cur:
        s.wait(end - cur)


def st_of(b):
    """the test_wakeup2 state a base's first step is played from (registered for main paths)"""
    p = BASES[b]['path']
    if p[0] == 'two':
        return p[1]
    _, a, d, tr, call = p
    st = f'L2:{b}' + ('+call' if call else '')
    T2.STATES[st] = (a, d, 1, BASES[b]['rf'], BASES[b]['mf'], False)
    return st


def path_events(b):
    """(Magneto's, Ryu's) inputs of the base's earlier layers, cut where each side's new choice starts"""
    B, p = BASES[b], BASES[b]['path']
    if p[0] == 'main':
        _, a, d, tr, call = p
        if call:
            # as in test_wakeup's call cells: Magneto guards once his setup is done
            return [(max(20, max(e[0] for e in W.magneto(a)[1]) + 2), 2, 'hold', 1)], []
        return [], []
    _, st, m2, r2 = p
    s0 = min(B['rf'], B['mf'])
    me = [e for e in T2.mag2(m2, st) if e[0] < s0]
    re = [e for e in T2.ryu2(r2, st, vs=m2) if e[0] < s0]
    return me, re


def play3(s, b, m, r, slug):
    B = BASES[b]
    st = st_of(b)
    me, re = path_events(b)
    flag = 'F' + ''.join(ch for ch in slug if ch.isalnum())[:40]
    # both choose from the step's start: the side behind holds his guard (or a jump) through
    # the stun, as a player does, and his attacks wait until he is free. Magneto still in the
    # air from his jump: his ground options start as he lands
    s0 = min(B['rf'], B['mf'])
    mf = B['mf'] if m in AIR else B.get('land', B['mf'])
    me += mag3(s, m, s0 if m in AIR or 'land' not in B else mf, flag + 'm', landing=b == 'srk_whiff', free=mf)
    re += ryu3(s, r, s0, flag + 'r', leads=b in RYU_LEADS, free=B['rf'])
    T2.emit, saved = emit, T2.emit
    # the watch also logs what the explorer draws: each side's animation (group +0x159, entry
    # +0x158) and Magneto's facing (+0x1D2; Ryu's is r_dir)
    watch = s.watch

    def more(name, **kw):
        if name == 'w':
            kw.update(r_g=W.pt(s, RYU, 0x159), r_i=W.pt(s, RYU, 0x158), m_g=W.pt(s, MAG, 0x159), m_i=W.pt(s, MAG, 0x158),
                      m_dir=W.pt(s, MAG, 0x1D2))
        return watch(name, **kw)
    s.watch = more
    try:
        T2.play(s, st, me, re, slug, after_cp=T2.meter if m == 'shock' else None)
    finally:
        T2.emit = saved
        s.watch = watch


# --- the scene ---------------------------------------------------------------------------------
def track(fa, a, b):
    """each side's frames a..b as the explorer draws them: segments [at, n, group, entry, x0, x1,
    y0, y1, arc, face, tint] (dots, x as the game has it, y up; a new segment where the animation,
    facing or state changes; arc: the height over the straight line at the middle, for jumps), and
    spans [a, b, kind] of guarding (gu), attacking (ac) and in the air (ai)"""
    out = {}
    for who, pre in (('ryu', 'r_'), ('mag', 'm_')):
        fr = [(f, fa[f]) for f in range(a, b + 1) if f in fa]
        if not fr:
            continue

        def key(row):
            tint = 'hit' if row[pre + 'r1'] == T2.PL_DAMAGE else 'guard' if row[pre + 'act'] == W.ACT_GUARD else None
            face = 1 if row[pre + 'dir'] == 1 else -1
            return row.get(pre + 'g'), row.get(pre + 'i'), face, tint
        runs = []
        for f, row in fr:
            k, x, y = key(row), row[pre + 'x'] / U, max(0.0, row[pre + 'y']) / U
            if runs and runs[-1][1] == k:
                runs[-1][2].append((f, x, y))
            else:
                runs.append([f, k, [(f, x, y)]])
        segs = []
        for j, (f0, k, pts) in enumerate(runs):
            end = runs[j + 1][0] if j + 1 < len(runs) else pts[-1][0] + 1
            (_, x0, y0), (_, x1, y1) = pts[0], pts[-1]
            mid = pts[len(pts) // 2]
            t = (mid[0] - f0) / max(1, pts[-1][0] - f0)
            arc = (mid[2] - (y0 + (y1 - y0) * t)) / (4 * t * (1 - t)) if 0 < t < 1 else 0
            segs.append([f0, end - f0, k[0], k[1], round(x0, 1), round(x1, 1), round(y0, 1), round(y1, 1),
                         round(arc, 1) if abs(arc) > 2 else 0, k[2], k[3]])
        spans = []
        for f, row in fr:
            act = row[pre + 'act']
            kind = 'gu' if act == W.ACT_GUARD else 'ac' if act in (W.ACT_NML, W.ACT_SPECIAL) else 'ai' if row[pre + 'y'] > 1 else None
            if spans and spans[-1][2] == kind and spans[-1][1] == f:
                spans[-1][1] = f + 1
            elif kind:
                spans.append([f, f + 1, kind])
        out[who] = {'segs': segs, 'spans': spans}
    return out


# --- judging ---------------------------------------------------------------------------------
DECIDE = ('ryu_dmg', 'ryu_thrown', 'mag_dmg', 'mag_thrown', 'tech')


def judge3(b, m, r):
    B = BASES[b]
    st = st_of(b)
    s0 = min(B['rf'], B['mf'])

    def chk(rr):
        x, err = T2.read(rr, st)
        if x is None:
            return rr.true(False, 'the log', 'frame 1', err)
        log, f1 = W.observe(rr)['log'], x['f1']
        ev = x['events']
        rfree, mfree = T2.free_frames(log, 'r_', f1), T2.free_frames(log, 'm_', f1)
        # the base happened as measured: nothing decided before the new step, each side free
        # within 2 frames of the base's frame
        # the earlier steps replayed as measured: the same contacts before the new step, each
        # within a frame (the free frames are not compared: what the new step does moves them)
        got = [(e[0], e[1]) for e in ev if e[0] < s0 and e[1] in CONTACT]
        want = EXPECT[b]
        good = len(got) == len(want) and all(g[1] == w[1] and abs(g[0] - w[0]) <= 1 for g, w in zip(got, want))
        why = None if good else f'the earlier steps: contacts {got}, as measured {want}'
        later = [e for e in ev if e[0] >= s0]
        dec = next((e for e in later if e[1] in DECIDE), None)
        res = {'blocks': [e[0] for e in later if e[1] == 'ryu_block'], 'mag_blocks': [e[0] for e in later if e[1] == 'mag_block']}
        if dec is None:
            res['k'] = 'blocked' if res['blocks'] else ('mblocked' if res['mag_blocks'] else 'none')
            res['side'] = 'N'
        else:
            k = {'ryu_dmg': 'hitR', 'ryu_thrown': 'thrR', 'mag_dmg': 'hitM', 'mag_thrown': 'thrM', 'tech': 'tech'}[dec[1]]
            if k in ('thrR', 'thrM'):
                tech = next((e for e in later if e[1] == 'tech' and dec[0] < e[0] <= dec[0] + 30), None)
                hurt = any(e[1] in ('ryu_dmg', 'mag_dmg') and dec[0] < e[0] <= (tech or dec)[0] for e in later)
                if tech and not hurt:
                    k = 'tech'
            res['k'], res['at'] = k, dec[0]
            res['side'] = {'hitR': 'M', 'thrR': 'M', 'hitM': 'R', 'thrM': 'R', 'tech': 'N'}[k]
        res['dmg'] = {'ryu': sum(e[2] for e in later if e[1] == 'ryu_dmg'), 'magneto': sum(e[2] for e in later if e[1] == 'mag_dmg')}
        # who is free first: after the decision, or after the new step's last block or move
        s1 = max(B['rf'], B.get('land', B['mf']))      # both have started their new choice
        after = res.get('at', max(res['blocks'] + res['mag_blocks'] + [s1] +
                                  [e[0] for e in later if e[1] in ('ryu_atk', 'mag_atk')]))
        nf_r = next((f for f in rfree if f > after), None)
        nf_m = next((f for f in mfree if f > after), None)
        res['free'] = {'ryu': nf_r, 'magneto': nf_m}
        res['adv'] = None if nf_r is None or nf_m is None else nf_r - nf_m
        fa = T2.frames(log, f1)
        pos = lambda f: None if f is None or f not in fa else {'rx': fa[f]['r_x'], 'ry': fa[f]['r_y'], 'mx': fa[f]['m_x'], 'my': fa[f]['m_y'],
                                                             'gap': round(abs(fa[f]['m_x'] - fa[f]['r_x']), 1)}
        res['at_ryu'], res['at_mag'] = pos(nf_r), pos(nf_m)
        res['end'] = classify(res['k'], res['free'], res['at_ryu'], res['at_mag'])
        res['track'] = track(fa, s0, min(WINDOW, max([after, nf_r or 0, nf_m or 0]) + 20))
        res['atk'] = {'ryu': next((e[0] for e in later if e[1] == 'ryu_atk'), None), 'magneto': next((e[0] for e in later if e[1] == 'mag_atk'), None)}
        for e in ev:
            rr.say(f'  {e[0]}: {e[1]} {e[2]} {e[3]}')
        rr.say('RESULT ' + json.dumps({'pair': 'magneto_ryu', 'base': b, 'layer': B['layer'], 'm': m, 'r': r, 'pass': good, 'why': why,
                                       'events': ev, 'damage': x.get('damage'), 'gap0': x.get('gap0'), 'res': res}))
        return rr.true(good, 'the earlier steps (else the result does not count)', 'as measured', why or 'as measured')

    return chk


for b in BASES:
    ms, rs = options(b)
    tr = BASES[b]['path'][0] == 'main' and BASES[b]['path'][3]
    call = (BASES[b]['path'][0] == 'main' and BASES[b]['path'][4]) or (BASES[b]['path'][0] == 'two' and T2.CALLED(BASES[b]['path'][1]))
    for m in ms:
        for r in rs:
            title = f'wakeup3: {b} {m} vs {r}'

            def body(s, b=b, m=m, r=r, title=title):
                play3(s, b, m, r, W.slug(title))
                s.check('the step, measured', judge3(b, m, r))

            test('wakeup3', title, features=['true_reversal'] if tr else [], p1=W.P1_ASSIST if call else W.P1, p2=W.P2,
                 timeout=2400)(body)
