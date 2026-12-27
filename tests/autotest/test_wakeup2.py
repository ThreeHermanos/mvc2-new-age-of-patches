"""The wake-up explorer's second step, played in the game: Magneto vs Ryu.

The first step is one of test_wakeup.py's cells where Ryu blocks Magneto's light attack: the
meaty cr.LK, the s.LP and both tri-jumps (STATES). A light that hits decides its cell (the chain
that follows combos), so only a blocked light has a second step. Right after the block both
sides make a second choice:

  - Magneto (MAG2): a medium or heavy follow-up at each height (low cr.MK and cr.HK, mid s.MK
    and s.HK, high s.HP and the cr.HP launcher), a tick throw, a shimmy, or another tri-jump.
    After a ground light the attacks are chained into it (Magneto's chain table, s_pl2c.c
    nml_tbl: a light chains into the medium of the button pressed again or into a heavy, on
    hit or block; a medium or heavy chains into nothing). After a tri-jump he lands first and
    starts them fresh: a medium comes only from a chain, so the medium options are a light
    and its chain.
  - Ryu (RYU2): crouch guard, stand guard, jump back, mash cr.LP, throw (←+HP mashed while
    guarding), Shoryuken as soon as he is free (specials are refused while the guard stun
    lasts: pl_com.c sp_ok_ck), push block (LP+HP mashed in guard).

Every pair is played from test_wakeup.py's knockdown, and the log says what happened: a
combo (Ryu hit again before he was free), a hit, a throw, Ryu's hit or throw on Magneto, a
tech, or only blocks; then who is free first. tests/autotest/wakeup2_results.py collects the
RESULT lines into web/src/design/wakeup2.json, which the explorer opens over its matrix.

  python tools/autotest/run.py --file wakeup2 -k "wakeup2:"         the sub-matrix
  python tools/autotest/run.py --file wakeup2 -k "wakeup2 probe"    the timing probes
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dsl  # noqa: E402
from dsl import test  # noqa: E402

# test_wakeup.py's knockdown, setups and log reading; importing it would register its cells a
# second time, so whatever it adds to the registry is taken back out
_n = len(dsl.REGISTRY)
import test_wakeup as W  # noqa: E402
del dsl.REGISTRY[_n:]

RYU, MAG, PSY = W.RYU, W.MAG, W.PSY
PL_DAMAGE, PL_CAUGHT = W.PL_DAMAGE, W.PL_CAUGHT
ATCK_NO, NML_NO, CG_ATCK = 0x1A1, 0x1E8, 0x14A
WINDOW = 110                          # frames after frame 1 that are judged

# --- the first step ---------------------------------------------------------------------
# id: (attack, Ryu's first-step defence, contact frame, Ryu free, Magneto free, on hit: False
# for every state, the light is blocked). The frames are the first exchange's alone, measured
# (wakeup_results/magneto_ryu.json, free_first): the first frame each can start a move with no
# follow-up.
STATES = {
    'meaty_blk': ('meaty', 'cg', 1, 23, 24, False),
    'slp_blk': ('slp', 'sg', 1, 23, 21, False),
    'tjf_blk': ('tjf', 'sg', 1, 23, 12, False),
    'tjx_blk': ('tjx', 'xg', 1, 26, 16, False),
}
# The same blocks with Ryu's assist call (the explorer's call switch): Ryu also presses A1 in the
# get-up (test_wakeup.CALL), so Captain Commando jumps in on frame 1, lands on 23 and starts the
# Corridor, active on 37. State '<id>+call'
STATES.update({st + '+call': v for st, v in list(STATES.items())})
CALLED = lambda st: st.endswith('+call')
CUT = set()             # block states whose first step ends at the contact (test_wakeup_cancel.py)
CAP = W.CAP
GROUND = ('meaty', 'slp')

# --- the jump-outs: Ryu jumps out of the meaty cr.LK (the low passes under the jump's box from
# frame 1, test_wakeup.py's nj and fj cells), so nothing touches and both choose again while he is
# in the air: Magneto, free from the cr.LK on 14, against Ryu's descent and landing. Same tuple:
# contact 1 is the low passing under, Ryu free is his landing (measured by the probes, LAND)
LAND = {'meaty_nj': 47, 'meaty_fj': 47}
JUMPS = {
    'meaty_nj': ('meaty', 'nj', 1, LAND['meaty_nj'], 14, False),
    'meaty_fj': ('meaty', 'fj', 1, LAND['meaty_fj'], 14, False),
}
STATES.update(JUMPS)
JUMPED = lambda st: st in JUMPS

# --- Magneto's second choice --------------------------------------------------------------
MAG2 = {
    'crmk': ('cr.MK, chained', 'low', 'medium'),
    'crhk': ('cr.HK', 'low', 'heavy'),
    'crhp': ('cr.HP launcher', 'high', 'heavy'),
    'throw': ('tick throw', 'throw', ''),
    'shimmy': ('shimmy', 'shimmy', ''),
    'tj': ('tri-jump again', 'overhead', ''),
}
# Magneto's answers to the call (only in the '+call' states): see mag2(). Timed by the kill
# probes (test_wakeup_assist.py KILL): Captain Commando lands on 23 and his Corridor is active
# on 37; an assist can't guard
MAG2_CALL = {
    'capmk': ('cr.MK on Captain, chained', 'assist', 'medium'),
    'caphp': ('cr.HP on Captain', 'assist', 'heavy'),
    # (the Magnetic Shockwave, 'shock', is left out of the explorer for now: mag2() still plays it)
    'snap': ('snapback (A1)', 'snapback', 'hyper'),
}
# MvC2 has no medium button: a medium is the light pressed again in a chain. After a ground light
# the medium is chained to it; after a tri-jump he starts with the light (mag2), and with no light
# left to chain to as Captain lands (after the s.LP or a tri-jump), so does the cr.MK at Captain
TJ_NAMES = {'crmk': 'cr.LK → cr.MK → assist (A1)', 'capmk': 'cr.LK → cr.MK on Captain'}


def mag_name(st, m):
    """Magneto's option m as state st plays it"""
    a = STATES[st][0]
    if (a in ('tjf', 'tjx') and m in TJ_NAMES) or (a == 'slp' and m == 'capmk'):
        return TJ_NAMES[m]
    return {**MAG2, **MAG2_CALL, **JMAG2}[m][0]


# Magneto's second choice against the jump: an anti-air as Ryu comes down, a low or a throw on his
# landing, or a standing guard (a jump-in attack is an overhead)
JMAG2 = {
    'guard': ('stand guard', 'guard', ''),
    'aashp': ('s.HP anti-air', 'anti-air', 'heavy'),
    'aacrhp': ('cr.HP anti-air', 'anti-air', 'heavy'),
    'landlk': ('cr.LK on the landing', 'low', 'light'),
    'landthr': ('throw on the landing', 'throw', ''),
}
# calibrated by the jump probes: frames counted from Ryu's landing (LAND)
# (the probes: the s.HP hits Ryu coming down from -20 to -12 after ↑ and from -12 on after ↗, and
# is guarded on the ground from -8 after ↑; the cr.HP never reaches the ↑ jump, and reaches the ↗
# one from -12; Ryu's j.HK, against a guarding Magneto, is blocked pressed on 24 or 30 after ↑ and
# reaches nothing after ↗, which carries him over Magneto)
AA_SHP = {'meaty_nj': -12, 'meaty_fj': -12}      # s.HP pressed this many frames from the landing
AA_CRHP = {'meaty_nj': -12, 'meaty_fj': -12}     # cr.HP the same
LAND_WALK = {'meaty_nj': -12, 'meaty_fj': -6}     # the walk in to throw range starts
THR_AT = {'meaty_nj': 4, 'meaty_fj': 4}           # →+HP this many frames after the landing (on 1 nothing is thrown)
# the landing Shoryuken's LP, frames after the landing: a motion entered in the air is gone on landing
# (LP on the landing frame to 3 after it gives a normal, measured), so the whole motion is on the
# ground, from the landing frame, and LP comes 4 frames after it
SRK_LP = 4
# the chicken guard lands later after guarding something in the air (the guard stun runs on): its
# Shoryuken starts from the landing the runs measured against that option of Magneto's
CHICKEN_LAND = {('meaty_nj', 'aashp'): 69, ('meaty_fj', 'aashp'): 69, ('meaty_fj', 'aacrhp'): 75}
JHK_AT = {'meaty_nj': 30, 'meaty_fj': 30}          # Ryu's j.HK, pressed on this frame
CAP_HIT_AT = 24          # Magneto's normal, pressed as Captain lands: it hits him on 33
CAP_LK_AT = 31           # a cr.LK (active 2 frames on, for 4) pressed here: active on 33
SHOCK_AT = 15            # the Shockwave's motion: buttons on 19, the only frames that hit Captain cleanly


def meter(s):
    """Magneto's bars for the hyper and the snapback answers"""
    s.meter(1, bars=3)


# (stick, button) of each attack
ATK = {'crmk': (2, 'LK'), 'crhk': (2, 'HK'), 'crhp': (2, 'HP')}

# calibrated by the probes (CAL2): frames counted from Magneto's free frame
# →+HP: after a ground light, frames after Magneto's free frame (he walks in from it);
# after a tri-jump, frames after Ryu's free frame (Magneto walks in as he lands)
THROW_AT = {'meaty': 10, 'slp': 10, 'tjf': 7, 'tjx': 7}
TJ_START = {'meaty': 0, 'slp': 0, 'tjf': 3, 'tjx': 12}      # the super jump, after his free frame (tjf: after the blocked ↓+LK an earlier ↓ ↑ is a plain jump, measured)
TJ_DIR = {'meaty': 3, 'slp': 3, 'tjf': 3, 'tjx': 2}         # the air dash's direction (from on top of Ryu: down)
SHIMMY_PAST = 0          # he walks back until this many frames after Ryu is free, then guards
SHIMMY_SEE = 60          # and holds the crouching guard this many frames: the step's window
TJ_DASH, TJ_KICK = 10, 15                                   # air dash, then j.LK
# after a tri-jump: his first attack presses, from his first frame on the ground. After the
# front one he is free in the air on 12 and lands on 14 (measured: a press on 12 is an air
# normal, a heavy pressed on 14 is out on 14); after the cross-up he is free on the ground (16)
TJ_GROUND = {'tjf': 14, 'tjx': 16}
# after a tri-jump, the cr.LK → cr.MK ends with the assist call (A1, Psylocke), the BnB: A1 pressed
# every other frame from this frame for 12 frames, the cr.MK's cancel window on hit or block (it
# starts on 26 after the front tri-jump, 31 after the cross-up; an assist call is allowed in a
# normal's cancel window, measured)
CRMK_A1 = {'tjf': 28, 'tjx': 33}


def tap(d, *b, n=1):
    return [(d, list(b), n), (5, [], 1)]


def jmag2(opt, st, k=None):
    """Magneto's inputs against the jump-out (frames as the explorer counts them): from his
    free frame after the cr.LK; k moves the option's timing (the probes)."""
    a, _, c, rf, mf, _hit = STATES[st]
    ev = []
    if opt == 'guard':
        ev += [(mf, 2, 'thold', 4)]
    elif opt in ('aashp', 'aacrhp'):
        # pressed twice, 2 frames apart (a single press can be lost): the heavy starts on the first
        f0 = rf + ((AA_SHP if opt == 'aashp' else AA_CRHP)[st] if k is None else k)
        d = 5 if opt == 'aashp' else 2
        ev += [(mf, 2, 'thold', 4)] + [(f, 2, 'seq', tap(d, 'HP')) for f in (f0, f0 + 2)]
    elif opt == 'landlk':
        # the cr.LK active on the landing frame (pressed 2 before: startup 2)
        f0 = rf - 3 + (0 if k is None else k)
        ev += [(mf, 2, 'thold', 4), (f0, 2, 'seq', [(2, [], 2), (2, ['LK'], 2), (5, [], 1)])]
    elif opt == 'landthr':
        # walk in toward the landing, then →+HP (k: frames after the landing, the probes)
        t = rf + (THR_AT[st] if k is None else k)
        ev += [(mf, 2, 'thold', 4), (rf + LAND_WALK[st], 2, 'thold', 6)]
        ev += [(t, 2, 'seq', [(6, ['HP'], 2), (5, [], 1)]), (t + 2, 2, 'thold', 4)]
    else:
        raise KeyError(opt)
    return ev + [(rf + 40, 2, 'thold', 4)]


def mag2(opt, st, k=None):
    """Magneto's inputs for his second choice (frames as the explorer counts them)."""
    if JUMPED(st):
        return jmag2(opt, st, k)
    a, _, c, rf, mf, _hit = STATES[st]
    ev = []
    if opt in ATK:
        d, b = ATK[opt]
        start = c + 1 if k is None else k
        if a in GROUND:
            # pressed again and again from the frame after contact: the chain comes out on the
            # first press the game takes (presses during the hitstop count, pl_stop_now)
            ev += [(f, 2, 'seq', tap(d, b)) for f in range(start, start + 12, 2)]
        else:
            # from his first frame on the ground (after the front tri-jump he is free in the air
            # first, and a press there is an air normal)
            start = f0 = TJ_GROUND[a] if k is None else k
            if opt == 'crmk':
                # the medium is a chain: the cr.LK first, then LK again, ↓ held all through (the
                # chain can come out frames after its press, and it takes the stick then)
                ev += [(f0, 2, 'hold', 2)]
                ev += [(f, 2, 'seq', [(2, ['LK'], 1), (2, [], 1)]) for f in [f0] + list(range(f0 + 3, f0 + 19, 2))]
                if k is None and a in CRMK_A1:
                    ev += [(f, 2, 'seq', [(2, ['A1'], 1), (2, [], 1)]) for f in range(CRMK_A1[a], CRMK_A1[a] + 12, 2)]
            else:
                # pressed on his free frame and twice more: a single press on the first free
                # frame after landing can be lost (measured), and a heavy chains into nothing,
                # so the later presses start nothing once it is out
                ev += [(f, 2, 'seq', tap(d, b)) for f in (f0, f0 + 2, f0 + 4)]
        end = start + 40
    elif opt == 'capmk' and a != 'meaty':
        # no light left to chain from (Magneto is free before Captain lands): a cr.LK active as
        # Captain can first be hit (33; one on 23 whiffs, measured, and a whiff chains nothing),
        # then LK again, ↓ held all through: the cr.MK chained to it
        f0 = CAP_LK_AT if k is None else k
        ev += [(f0 - 1, 2, 'hold', 2)]
        ev += [(f, 2, 'seq', [(2, ['LK'], 2), (2, [], 1)]) for f in [f0 - 1, f0 + 1] + list(range(f0 + 4, f0 + 20, 2))]
        end = f0 + 40
    elif opt in ('capmk', 'caphp'):
        # a press as Captain lands, chained into the light where Magneto is still in it (the
        # meaty cr.LK: LK again is the cr.MK), and once more
        d, b = {'capmk': (2, 'LK'), 'caphp': (2, 'HP')}[opt]
        f0 = max(mf, CAP_HIT_AT) if k is None else k
        ev += [(f, 2, 'seq', [(d, [], 1), (d, [b], 2), (d, [], 1)]) for f in (f0 - 1, f0 + 1)]
        end = f0 + 40
    elif opt == 'shock':
        # ↓↘→ + LP+HP: cancels the light, flashes on 36; four waves hit Captain, Ryu blocks the rest
        # (after the cross-up, from his landing: in the air he still faces the old way)
        f0 = (max(SHOCK_AT, mf) if a == 'tjx' else SHOCK_AT) if k is None else k
        ev += [(f0, 2, 'seq', [(2, [], 2), (3, [], 2), (6, ['LP', 'HP'], 2), (5, [], 1)])]
        end = WINDOW
    elif opt == 'snap':
        # ↓↘→ + A1, cancelling the light (a tri-jump: as he lands): it hits only a standing Ryu
        f0 = (c if a in GROUND else mf) if k is None else k
        ev += [(f0, 2, 'seq', [(2, [], 2), (3, [], 2), (6, ['A1'], 2), (5, [], 1)])]
        end = WINDOW
    elif opt == 'throw':
        t = (mf if a in GROUND else rf) + (THROW_AT[a] if k is None else k)
        ev += [(mf, 2, 'thold', 6)]
        ev += [(t, 2, 'seq', [(6, ['HP'], 2), (5, [], 1)]), (t + 2, 2, 'release')]
        end = t + 30
    elif opt == 'shimmy':
        # walks back (← held) while Ryu can't act yet, then holds ↙ from the frame Ryu is free: a
        # crouching guard at that range, which guards his lows too. A shimmy never attacks: what
        # Magneto does about Ryu's answer (a punish of a whiffed attack) is the next decision
        stop = max(mf, rf + (SHIMMY_PAST if k is None else k))
        ev += ([(mf, 2, 'hold', 4)] if stop > mf else []) + [(stop, 2, 'thold', 1)]
        end = stop + SHIMMY_SEE
    elif opt == 'tj':
        j0 = mf + TJ_START[a]
        dash = TJ_DASH
        dd = TJ_DIR[a] if k is None else k
        sj = [(2, [], 2), (8, [], 3), (5, [], 1)]
        ev += [(j0, 2, 'seq', sj), (j0 + dash, 2, 'seq', [(dd, ['LP', 'HP'], 2), (5, [], 1)]),
               (j0 + dash + 5, 2, 'seq', tap(5, 'LK', n=2))]
        end = j0 + dash + 40
    else:
        raise KeyError(opt)
    # then he guards, crouching (Ryu's answers are lows and mids; a jump-in turns it), so
    # a later hit on him is Ryu's punish, not a press left over
    ev += [(end, 2, 'thold', 1)]
    return ev


# --- Ryu's second choice ----------------------------------------------------------------
RYU2 = {
    'cg': 'crouch guard (↙)',
    'sg': 'stand guard (←)',
    'ub': 'jump back (↖)',
    'mash': 'mash cr.LP',
    'thr': 'throw (←+HP mashed)',
    'pb': 'push block (LP+HP)',
    'fb': 'standing heavy fireball (↓↘→+HP)',
}


# Ryu's in the jump-out: a jump-in j.HK, the chicken guard (← in the air, then a Shoryuken on
# landing), the Shoryuken on landing without the guard, landing in a crouch guard, or the bad
# choice: no guard at all, nothing held from the air to the landing
JRYU2 = {
    'jhk': 'j.HK on the way down',
    'chicken': 'air guard (any back), Shoryuken on landing',
    'landsrk': 'Shoryuken on landing',
    'landcg': 'land, crouch guard',
    'jnone': 'no block, nothing held (bad)',
}


def srk_on_landing(rf, crossed, k=None):
    """The Shoryuken's motion in the air, LP SRK_LP frames after the landing and 2 later. A seq's
    directions are fixed by the facing as it starts, and in the air Ryu still faces the old way:
    after a jump over Magneto the motion toward him is 4 2 1. (LP on the landing frame itself
    comes out as a normal, measured: the probes time it.)"""
    f, b, df = (4, 2, 1) if crossed and (SRK_LP if k is None else k) < 4 else (6, 2, 3)
    t = rf + (SRK_LP if k is None else k)
    return [(t - 4, 1, 'seq', [(f, [], 2), (b, [], 2), (df, ['LP'], 1), (df, [], 1), (df, ['LP'], 1), (5, [], 1)])]


# Ryu's Shoryuken as a player buffers it: the motion over the last 4 frames of his guard stun (or
# from his first free frame, on the ground), facing Magneto, LP on his free frame and 2 later; tried again 8 frames
# on, 3 tries at most, until it is out. Fired by the game's state, not on fixed frames: a motion
# repeated blind while the stun lasts reads as ↓↘→ + LP, a Hadouken (measured)
SRK_MOTION = [(6, [], 2), (2, [], 2), (3, ['LP'], 1), (3, [], 1), (3, ['LP'], 1), (5, [], 1)]
# the heavy Hadoken: ↓ ↘ → with HP on its 5th frame and 2 later
FB_MOTION = [(2, [], 2), (3, [], 2), (6, ['HP'], 1), (6, [], 1), (6, ['HP'], 1), (5, [], 1)]
# the fireball's window: its motion may start from this many frames before Ryu's free frame to
# this many after, once (the first frame he is ready and facing Magneto). A fireball any later is
# a later decision, not this one
FB_WINDOW = (-6, 8)


EM_MOTION = [(4, [], 1), (1, [], 1), (2, [], 1), (3, [], 1), (6, ['LP'], 2), (5, [], 1)]


def em_cond(s, reset):
    """Magneto's EM Disruptor motion, once: buffered over his guard stun's last 4 frames (or from
    his first free frame), facing Ryu: the game turns him toward Ryu once he is free, so a
    motion begun facing the other way would turn under him and read backwards. A guard with its
    timer at 0 is the proximity guard (an attack near, none blocked): a motion there is lost
    (measured: after the push-blocked front tri-jump, the Corridor passes him by)"""
    c, flag = s.c[MAG], 'Gem'
    free = ' or '.join(f'{c.act}=={a}' for a in W.FREE_ACTS)
    ready = f'{W.pt(s, MAG, W.R1)}==0 and (({c.act}=={W.ACT_GUARD} and 0<{c.guard_timer} and {c.guard_timer}<=4) or {free}) and (({W.pt(s, MAG, 0x1D2)}==1) == ({s.c[RYU].x} > {c.x}))'
    return ((f'(function() {flag}d = nil; return false end)() or ' if reset else '') +
            f'(function() if {flag}d then return false end if {ready} then {flag}d = true return true end return false end)()')


MASH_AFTER = 40


def mash_cond(s, reset, hit=False):
    """Ryu's mash: a press while he is in guard stun (with hit, in hit stun too) and for
    MASH_AFTER frames after it last ends (checked every other frame)"""
    c, flag = s.c[RYU], 'Gmash'
    stun = f'{c.act}=={W.ACT_GUARD}' + (f' or {W.pt(s, RYU, W.R1)}>=2' if hit else '')
    return ((f'(function() {flag} = nil; return false end)() or ' if reset else '') +
            f'(function() if {stun} or not {flag} then {flag} = VBL() end '
            f'return VBL() - {flag} < {MASH_AFTER} end)()')


def srk_when(f0, n=60, ground=False):
    """the buffered Shoryuken, checked every frame from f0 for n frames (ground: on landing)"""
    return [(t, 1, 'srk', ground) for t in range(f0, f0 + n)]


def srk_cond(s, ground, reset, flag='Gsrk', tries=3):
    """the Lua condition of srk_when's frames (and the fireball's: its own flag, one try)"""
    c, r1 = s.c[RYU], W.pt(s, RYU, W.R1)
    free = ' or '.join(f'{c.act}=={a}' for a in W.FREE_ACTS)
    # and facing Magneto: the motion is read by his facing, which turns to a cross-up only once he
    # is free (a motion begun before the turn reads the other way: no Shoryuken, measured)
    facing = f'(({W.pt(s, RYU, 0x1D2)}==1) == ({s.c[MAG].x} > {c.x}))'
    ready = f'{r1}==0 and (({c.act}=={W.ACT_GUARD} and {c.guard_timer}<=4) or {free}) and {facing}' + (f' and {c.y}<=0' if ground else '')
    return ((f'(function() {flag}n = nil; {flag}t = nil; {flag}d = nil; return false end)() or ' if reset else '') +
            f'(function() if {flag}d then return false end '
            f'if {flag}n and not ({free} or {c.act}=={W.ACT_GUARD}) then {flag}d = true return false end '
            f'if ({ready}) and (not {flag}t or VBL() - {flag}t >= 8) and ({flag}n or 0) < {tries} then '
            f'{flag}n = ({flag}n or 0) + 1 {flag}t = VBL() return true end return false end)()')


def srk_after_landing(rf):
    """The Shoryuken's motion from the landing frame, on the ground (Ryu facing Magneto), LP on
    its 5th frame and 2 later: the chicken guard holds ← until he is down"""
    return [(rf, 1, 'seq', [(6, [], 2), (2, [], 2), (3, ['LP'], 1), (3, [], 1), (3, ['LP'], 1), (5, [], 1)])]


def jryu2(resp, st, k=None, vs=None):
    """Ryu's inputs in the jump-out: the first step's ↑ or ↗ is let go on frame 5, as he
    leaves the ground. vs: Magneto's choice, for the chicken guard's landing (CHICKEN_LAND)."""
    a, d, c, rf, mf, _hit = STATES[st]
    crossed = d == 'fj'
    if resp == 'jhk':
        f0 = JHK_AT[st] if k is None else k
        return [(5, 1, 'hold', 5), (f0, 1, 'seq', tap(5, 'HK', n=2)), (rf, 1, 'thold', 1)]
    if resp == 'chicken':
        # ← in the air, then the Shoryuken from the landing, once his air guard's stun allows
        land = CHICKEN_LAND.get((st, vs), rf)
        return [(5, 1, 'thold', 4)] + srk_when(rf - 4, land - rf + 40, ground=True) + [(land + 24, 1, 'thold', 1)]
    if resp == 'landsrk':
        if k is not None:
            return [(5, 1, 'hold', 5)] + srk_on_landing(rf, crossed, k) + [(rf + 24, 1, 'thold', 1)]
        return [(5, 1, 'hold', 5)] + srk_when(rf - 4, 44, ground=True) + [(rf + 40, 1, 'thold', 1)]
    if resp == 'landcg':
        return [(5, 1, 'hold', 5), (rf - 1, 1, 'thold', 1)]
    if resp == 'jnone':
        return [(5, 1, 'hold', 5)]
    raise KeyError(resp)


def ryus(st):
    """Ryu's second choices in a state"""
    return list(JRYU2) if JUMPED(st) else list(RYU2)


def ryu2(resp, st, k=None, vs=None):
    """Ryu's inputs for his second choice, from the frame after the first contact. Holds are
    tracked: ← is away from Magneto wherever he is (after the cross-up, too)."""
    if JUMPED(st):
        return jryu2(resp, st, k, vs)
    a, _, c, rf, mf, _hit = STATES[st]
    r0 = c + 1
    if resp in ('cg', 'sg', 'ub'):
        return [(r0, 1, 'thold', {'cg': 1, 'sg': 4, 'ub': 7}[resp])]
    if resp == 'mash':
        # LP every other frame until 40 frames after his last guard stun (a second attack he
        # blocks stuns him again: the mash goes on through it)
        return [(r0, 1, 'thold', 2)] + [(f, 1, 'mash', 'LP') for f in range(r0, WINDOW, 2)]
    if resp == 'thr':
        return [(r0, 1, 'thold', 4)] + [(f, 1, 'mash', 'HP') for f in range(rf - 2, WINDOW, 2)]
    if resp == 'pb':
        return [(r0, 1, 'thold', 1)] + [(f, 1, 'seq', tap(5, 'LP', 'HP')) for f in range(r0, r0 + 24, 2)]
    if resp == 'fb':
        # crouch guard, then the fireball's motion once, from the first frame of FB_WINDOW around
        # his free frame that he is ready and facing Magneto
        return [(r0, 1, 'thold', 1)] + [(t, 1, 'fb') for t in range(max(r0, rf + FB_WINDOW[0]), rf + FB_WINDOW[1])]
    raise KeyError(resp)


# --- the script ---------------------------------------------------------------------------
def emit(s, events, window, cp_at=None, after_cp=None):
    """test_wakeup.emit with tracked holds ('thold'). cp_at: the decision checkpoint's frame
    (decision_cp), then after_cp(s)."""
    cur, srk0, em0, mash0, fb0 = 0, True, True, True, True
    cp_t = None if cp_at is None else max(0, W.CAL + cp_at - 1 - W.LAG)
    for f, port, op, *rest in sorted(events, key=lambda e: e[0]):
        t = max(0, W.CAL + f - 1 - W.LAG)
        if cp_t is not None and t >= cp_t:
            if cp_t > cur:
                s.wait(cp_t - cur)
            s.checkpoint('decision', keep=True, settle=DECISION_SETTLE)
            cur, cp_t = cp_t + DECISION_SETTLE, None
            if after_cp:
                after_cp(s)
        if t > cur:
            s.wait(t - cur)
            cur = t
        pad = s.p1 if port == 1 else s.p2
        if op == 'srk':
            # a True after the ground flag starts a fresh count of tries there
            pad.pick(srk_cond(s, rest[0], srk0 or rest[1:2] == [True]), SRK_MOTION, [], label='srk', wait=False)
            srk0 = False
        elif op == 'fb':
            pad.pick(srk_cond(s, False, fb0, flag='Gfb', tries=1), FB_MOTION, [], label='fb', wait=False)
            fb0 = False
        elif op == 'em':
            pad.pick(em_cond(s, em0), EM_MOTION, [], label='em', wait=False)
            em0 = False
        elif op == 'mash':
            pad.pick(mash_cond(s, mash0, rest[1:2] == ['hit']), tap(5, rest[0]), [], label='mash', wait=False)
            mash0 = False
        elif op == 'seq':
            pad.seq(rest[0], wait=False)
        elif op == 'hold':
            pad.hold(rest[0])
        elif op == 'thold':
            pad.hold(rest[0], track=True)
        elif op == 'release':
            pad.release()
        elif op == 'pick':
            # Ryu's attack recovering: a normal or special with its attack frames over
            # (cg_atck_flag's CG_ATCK_ON, 0x80, marks start-up to the last frame that can hit)
            act = s.c[RYU].act
            cond = {'RYU_RECOVERS': f'({act}=={W.ACT_NML} or {act}=={W.ACT_SPECIAL}) and {W.pt(s, RYU, W.R1)}==0 '
                                    f'and {W.pt(s, RYU, CG_ATCK)}<128'}[rest[0]]
            pad.pick(cond, rest[1], rest[2] or [(5, [], 1)], label='shimmy', wait=False)
    end = W.CAL + window
    if end > cur:
        s.wait(end - cur)


# The decision checkpoint (off with AUTOTEST_DECISION_CP=0): every second step of a state plays the same
# knockdown and first step, so the first test of the state saves the game a few frames before
# the second choices start (s.checkpoint keep, settle) and the others load it there. Their logs
# still run from the start (the saving test's rows). Only where both sides' first-step inputs
# are all in before it; a filmed run (--video) plays every test whole.
DECISION_SETTLE = 4


def _ends(e):
    """the frame after an input event's sequence has played (a pick's longer branch)"""
    f, _, op, *rest = e
    n = lambda seq: sum(x[2] for x in seq)
    return f + {'seq': lambda: n(rest[0]), 'srk': lambda: n(SRK_MOTION), 'fb': lambda: n(FB_MOTION), 'em': lambda: n(EM_MOTION),
                'mash': lambda: n(tap(5, rest[0])),
                'pick': lambda: max(n(rest[1]), n(rest[2] or [(5, [], 1)]))}.get(op, lambda: 0)()


def decision_at(shared, second):
    """the decision checkpoint's frame, or None: the latest frame P with every input before it
    a first-step one, played out (no sequence still playing), and none from P for
    DECISION_SETTLE frames. The first-step inputs after it are the same for every second step
    of a state, so they all share it."""
    if os.environ.get('AUTOTEST_DECISION_CP') == '0' or os.environ.get('AUTOTEST_VIDEO') == '1' \
            or os.environ.get('WAKEUP_NOCP') == '1' or not second:
        return None
    starts = [e[0] for e in shared + second]
    for at in range(min(e[0] for e in second) - DECISION_SETTLE, min(starts) - DECISION_SETTLE - 1, -1):
        if any(at <= f < at + DECISION_SETTLE for f in starts):
            continue
        if all(_ends(e) + 1 <= at for e in shared if e[0] < at) and not _moving(shared, at):
            return at
    return None


def _moving(events, at):
    """Magneto's port holds a direction that walks or jumps him (4, 6, 7, 8, 9) at frame at. A
    checkpoint there comes back with him a walk frame further on (measured: psy_cr, Magneto
    walking back, 4.2 units nearer than the same test without it), so none is put there. Ryu's
    holds then are guards in his knockdown or hit stun, which a checkpoint keeps (meaty_lo+call:
    the same traces either way)."""
    last = {}
    for e in sorted(events, key=lambda e: e[0]):
        if e[0] >= at:
            break
        if e[2] in ('hold', 'thold', 'release'):
            last[e[1]] = e[3] if e[2] != 'release' else 5
    return last.get(2) in (4, 6, 7, 8, 9)


def play(s, st, mag_ev, ryu_ev, cell_id, after_cp=None, window=WINDOW):
    """test_wakeup.setup's knockdown, then the first step and both second choices, played to
    frame `window`."""
    a, d, *_ = STATES[st]
    _, first = W.magneto(a)
    if a == 'tjf' and d in W.TJF_CROUCH:
        # as test_wakeup.setup times it: a frame earlier against a crouch
        first = [(e[0] - 1,) + tuple(e[1:]) for e in first]
    # Ryu's first-step hold, cut where his second choice starts
    r1 = [e for e in W.ryu(d) if e[2] != 'release'] + (W.CALL if CALLED(st) else [])
    if STATES[st][5] or st in CUT:
        # after a hit (test_wakeup_hit.py), or a block the second step cancels (CUT,
        # test_wakeup_cancel.py), the first step ends at the contact: both sides' first inputs
        # after it (a mash, a walk back, a release) would run into the follow-up
        c = STATES[st][2]
        first, r1 = [e for e in first if e[0] <= c], [e for e in r1 if e[0] <= c]
    cp_at = decision_at(first + r1, mag_ev + ryu_ev) if hasattr(s, 'checkpoint') else None
    s.pin(W.SPEED_RATE, 8, 0)
    s.neutral()
    pt = W.pt
    s.watch('w', r_act=s.c[RYU].act, r_r1=pt(s, RYU, W.R1), r_hp=s.c[RYU].health,
            r_gb=pt(s, RYU, W.GUARD_BACK, 's8'), r_x=s.c[RYU].x, r_y=s.c[RYU].y,
            m_act=s.c[MAG].act, m_r1=pt(s, MAG, W.R1), m_hp=s.c[MAG].health, m_gb=pt(s, MAG, W.GUARD_BACK, 's8'),
            m_x=s.c[MAG].x, m_y=s.c[MAG].y,
            p_be=s.c[PSY].be, p_act=s.c[PSY].act, p_r1=pt(s, PSY, W.R1), p_hp=s.c[PSY].health, p_x=s.c[PSY].x,
            r_dir=pt(s, RYU, 0x1D2), r_nml=pt(s, RYU, NML_NO), r_atk=pt(s, RYU, ATCK_NO),
            m_nml=pt(s, MAG, NML_NO), m_atk=pt(s, MAG, ATCK_NO),
            r_gt=s.c[RYU].guard_timer, m_gt=s.c[MAG].guard_timer,
            # a hyper combo's or snapback's stop (vs_sys_work.game_stop, a bit for each side whose
            # flash holds the fight) and the hyper combo's background (hyper_bg_req)
            stop=dsl.read_expr('0x8C2895F6', 'u8'), bg=dsl.read_expr('0x8C289666', 'u8'),
            **({'c_be': s.c[CAP].be, 'c_act': s.c[CAP].act, 'c_r1': pt(s, CAP, W.R1), 'c_hp': s.c[CAP].health,
                'c_x': s.c[CAP].x} if CALLED(st) else {}))
    m_act = s.c[MAG].act
    s.until(f'u32({W.GAME_TIMER:#x}) % 2 == {W.PARITY}', 5, 'the move order')
    s.close_in(70, port=1)
    s.p2.seq([(2, [], 2), (2, ['HP'], 3), (5, [], 1)])
    s.until(f'{pt(s, RYU, W.R1)}=={PL_DAMAGE}', 30, 'cr.HP launches Ryu')
    s.p2.hold(9)
    s.until(f'{s.c[MAG].y}>{W.COMBO_Y}', 60, 'Magneto follows him up')
    s.p2.hold(2)
    s.p2.seq([(2, ['LK'], 2), (2, [], 1)])
    s.until(f'{m_act}~={W.ACT_NML}', 60, 'j.LK over')
    s.p2.seq([(6, ['LP', 'HP'], 2), (6, [], 1)])
    s.until(f'{m_act}=={W.ACT_AIR_DASH}', 30, 'air dash')
    s.wait(W.COMBO_DASH)
    s.p2.release()
    s.p2.seq([(5, ['LP'], 2), (5, [], 3)] + [(5, ['HP'], 1), (5, [], 1)] * 8)
    if hasattr(s, 'clip_start'):
        s.clip_start()
    if cp_at is None and hasattr(s, 'checkpoint') and os.environ.get('WAKEUP_NOCP') != '1':
        s.checkpoint()
    if cp_at is None:
        s.mark('cell:' + cell_id)
    if after_cp:
        after_cp(s)
    s.until(f'{s.c[RYU].y}<=0', 90, 'the slam lands')
    s.mark('anchor')
    emit(s, first + r1 + mag_ev + ryu_ev, window, cp_at=cp_at,
         after_cp=lambda s: s.mark('cell:' + cell_id))
    s.p1.release()
    s.p2.release()
    s.unwatch('w')
    s.unpin(W.SPEED_RATE)


# --- reading the log ------------------------------------------------------------------------
def frames(log, f1, upto=WINDOW):
    """{explorer frame: the watched values on it} to frame upto: the log holds changes only"""
    out, cur, k = {}, None, 0
    rows = list(log)
    for f in range(-40, upto + 1):
        v = f1 + f - 1
        while k < len(rows) and rows[k][0] <= v:
            cur = rows[k][1]
            k += 1
        if cur is not None:
            out[f] = cur
    return out


def is_free(row, pre):
    """able to start a move on this frame (test_wakeup.free_after: guarding with the guard
    timer at 0 counts from the next frame; here from the frame itself, a frame early, as
    both sides are read the same way)"""
    if row[pre + 'r1'] != 0:
        return False
    return row[pre + 'act'] in W.FREE_ACTS or (row[pre + 'act'] == W.ACT_GUARD and row[pre + 'gt'] == 0)


def free_frames(log, pre, f1):
    """Explorer frames on which `pre` ('r_' or 'm_') is free, each one"""
    return [f for f, row in frames(log, f1).items() if is_free(row, pre)]


def read(r, st):
    """-> the step's events and outcome, or (None, why)."""
    o = W.observe(r)
    if not o or o.get('f1') is None:
        return None, 'no frame 1'
    log, f1 = o['log'], o['f1']
    fr = o['fr']
    a, d, c, rf, mf, on_hit = STATES[st]
    ev = []
    prev = None
    for v, row in log:
        f = fr(v)
        if f < -3 or f > WINDOW:
            prev = row
            continue
        p = prev or row
        if row['r_hp'] < p['r_hp']:
            ev.append((f, 'ryu_dmg', p['r_hp'] - row['r_hp'], row['m_atk']))
        if row['m_hp'] < p['m_hp']:
            ev.append((f, 'mag_dmg', p['m_hp'] - row['m_hp'], row['r_atk']))
        # a block: the guard timer set (again), on a blocked hit (guard_back is set to 20 too,
        # but stays there through a blockstring)
        if row['r_gt'] > p['r_gt'] or (row['r_gb'] == 20 and p['r_gb'] != 20):
            ev.append((f, 'ryu_block', 0, row['m_atk']))
        if row['m_gt'] > p['m_gt'] or (row['m_gb'] == 20 and p['m_gb'] != 20):
            ev.append((f, 'mag_block', 0, row['r_atk']))
        # damage taken while still guarding an earlier hit (the guard timer is not set again
        # when the new guard stun is shorter than what is left): chip, not a hit
        elif row['m_hp'] < p['m_hp'] and row['m_act'] == W.ACT_GUARD and row['m_r1'] != PL_DAMAGE:
            ev.append((f, 'mag_block', 0, row['r_atk']))
        if row['r_hp'] < p['r_hp'] and row['r_act'] == W.ACT_GUARD and row['r_r1'] != PL_DAMAGE \
                and not (row['r_gt'] > p['r_gt'] or (row['r_gb'] == 20 and p['r_gb'] != 20)):
            ev.append((f, 'ryu_block', 0, row['m_atk']))
        if row['r_r1'] == PL_CAUGHT and p['r_r1'] != PL_CAUGHT:
            ev.append((f, 'ryu_thrown', 0, 0))
        if row['m_r1'] == PL_CAUGHT and p['m_r1'] != PL_CAUGHT:
            ev.append((f, 'mag_thrown', 0, 0))
        if row['r_act'] == W.ACT_ESCAPE and p['r_act'] != W.ACT_ESCAPE:
            ev.append((f, 'tech', 0, 0))
        if row['r_act'] in (W.ACT_NML, W.ACT_SPECIAL) and row['r_r1'] == 0 and (p['r_act'] != row['r_act'] or p['r_atk'] != row['r_atk']):
            ev.append((f, 'ryu_atk', row['r_act'], row['r_atk']))
        if row['m_act'] in (W.ACT_NML, W.ACT_SPECIAL) and row['m_r1'] == 0 and (p['m_act'] != row['m_act'] or p['m_atk'] != row['m_atk']):
            ev.append((f, 'mag_atk', row['m_act'], row['m_atk']))
        if row['r_y'] > 1 and p['r_y'] <= 1 and row['r_r1'] == 0:
            ev.append((f, 'ryu_air', 0, 0))
        if 'c_r1' in row:
            # the call: Captain Commando hit (an assist can't guard), and his Corridor starting
            if row['c_r1'] == PL_DAMAGE and p.get('c_r1') != PL_DAMAGE:
                ev.append((f, 'cap_hit', 0, row['m_atk']))
            if row['c_hp'] < p.get('c_hp', row['c_hp']):
                ev.append((f, 'cap_dmg', p['c_hp'] - row['c_hp'], row['m_atk']))
            if row['c_act'] == W.ACT_SPECIAL and p.get('c_act') != W.ACT_SPECIAL:
                ev.append((f, 'corridor', 0, 0))
        prev = row
    seen = set()
    ev = [e for e in ev if not ((e[0], e[1]) in seen or seen.add((e[0], e[1])))]
    # chip: health lost on a block (a blocked special) is not a hit
    blk = {(e[0], e[1][:3]) for e in ev if e[1] in ('ryu_block', 'mag_block')}
    ev = [(f, 'ryu_chip' if k == 'ryu_dmg' and any((f + q, 'ryu') in blk for q in (-1, 0, 1)) else
           'mag_chip' if k == 'mag_dmg' and any((f + q, 'mag') in blk for q in (-1, 0, 1)) else k, n, x)
          for f, k, n, x in ev]
    rfree = free_frames(log, 'r_', f1)
    mfree = free_frames(log, 'm_', f1)
    cap = [e for e in ev if e[1] == 'cap_dmg']
    out = {'f1': f1, 'events': ev, 'gap0': round(o['gap0'], 1), 'cap_dmg': sum(e[2] for e in cap) if CALLED(st) else None,
           'damage': o.get('damage'), 'ryu_free': rfree[:1], 'mag_free': mfree[:1]}
    return out, None


def outcome(x, st):
    """The second step's result from the events after the first contact."""
    a, d, c, rf, mf, on_hit = STATES[st]
    ev = x['events']
    first = [e for e in ev if e[0] <= c + 1 and e[1] in ('ryu_dmg', 'ryu_block')]
    later = [e for e in ev if e[0] > c + 1]
    # Ryu's free frames after the first contact: a later hit lands on a free Ryu (a reset)
    # or inside his stun (a combo)
    o = W  # noqa
    res = {'first': [e[1] for e in first]}
    dec = next((e for e in later if e[1] in ('ryu_dmg', 'ryu_thrown', 'mag_dmg', 'mag_thrown', 'tech', 'cap_hit')), None)
    blocks = [e for e in later if e[1] == 'ryu_block']
    mblocks = [e for e in later if e[1] == 'mag_block']
    res['blocks'] = [e[0] for e in blocks]
    res['mag_blocks'] = [e[0] for e in mblocks]
    if dec is None:
        res['k'] = 'blocked' if blocks else ('mblocked' if mblocks else 'none')
        res['side'] = 'N'
    else:
        if dec[1] in ('ryu_thrown', 'mag_thrown'):
            # a throw that is broken (both knocked apart, nobody damaged) is a tech: the knock-apart
            # is logged up to ~25 frames after the grab
            tech = next((e for e in later if e[1] == 'tech' and dec[0] < e[0] <= dec[0] + 30), None)
            hurt = any(e[1] in ('ryu_dmg', 'mag_dmg') and dec[0] < e[0] <= (tech or dec)[0] for e in later)
            if tech and not hurt:
                dec = (dec[0], 'tech') + tuple(dec[2:])
        res['at'] = dec[0]
        res['k'] = {'ryu_dmg': 'hitR', 'ryu_thrown': 'thrR', 'mag_dmg': 'hitM', 'mag_thrown': 'thrM', 'tech': 'tech',
                    'cap_hit': 'hitC'}[dec[1]]
        res['side'] = {'hitR': 'M', 'thrR': 'M', 'hitM': 'R', 'thrM': 'R', 'tech': 'N', 'hitC': 'M'}[res['k']]
    if CALLED(st):
        res['corridor'] = next((e[0] for e in ev if e[1] == 'corridor'), None)
        res['cap_dmg'] = x.get('cap_dmg')
    return res


def combo_of(x, st, res):
    """A hit on Ryu is a combo when he was not free between the first contact and it."""
    if res.get('k') != 'hitR':
        return None
    a, d, c, rf, mf, on_hit = STATES[st]
    if not on_hit:
        return False
    return not any(c < f < res['at'] for f in x['all_rfree'])


def record(st, m, r, x, res, ok, why):
    return {'pair': 'magneto_ryu', 'state': st, 'm': m, 'r': r, 'pass': ok, 'why': why, 'call': CALLED(st),
            'events': x.get('events') if x else None, 'damage': x.get('damage') if x else None,
            'gap0': x.get('gap0') if x else None, 'res': res}


# what the explorer's sub-matrix shows (web/src/design/wakeup2.json, written by wakeup2_results.py
# from these tests' reports): a later run must find the same result in each cell
MEASURED = {}                         # (state, m, r) -> the result judge() found this run
SUB = json.loads((Path(__file__).resolve().parents[2] / 'web/src/design/wakeup2.json').read_text(encoding='utf-8'))['states']


def agrees(st, m, r):
    """The run's result (who is hit or thrown first, or nothing) against the sub-matrix's cell."""
    def chk(rr):
        cell = SUB.get(st, {}).get('cells', {}).get(m, {}).get(r)
        if cell is None:
            return rr.true(False, 'the sub-matrix cell', 'in wakeup2.json', 'missing')
        res = MEASURED.get((st, m, r))
        if res is None:
            return rr.true(False, 'the measured result', 'the first check run', 'none')
        seen = f"{res.get('k')} ({res.get('side')})"
        return rr.true((res.get('k'), res.get('side')) == (cell['k'], cell['side']), 'as the sub-matrix says',
                       f"{cell['k']} ({cell['side']})", seen)
    return chk


def judge(st, m, r):
    a, d, c, rf, mf, on_hit = STATES[st]

    def chk(rr):
        x, err = read(rr, st)
        if x is None:
            return rr.true(False, 'the log', 'frame 1', err)
        log, f1 = W.observe(rr)['log'], x['f1']
        x['all_rfree'] = free_frames(log, 'r_', f1)
        x['all_mfree'] = free_frames(log, 'm_', f1)
        res = outcome(x, st)
        combo = combo_of(x, st, res)
        if combo is not None:
            res['combo'] = combo
        # a jump-out with nothing landing: who is free first from Ryu's landing on
        after = res.get('at', max(res['blocks'] + res['mag_blocks'] + [rf - 1 if JUMPED(st) else c]))
        nf_r = next((f for f in x['all_rfree'] if f > after), None)
        nf_m = next((f for f in x['all_mfree'] if f > after), None)
        res['free'] = {'ryu': nf_r, 'magneto': nf_m}
        res['adv'] = None if nf_r is None or nf_m is None else nf_r - nf_m
        # both positions on each side's free frame (game units): the explorer's neutral rule
        fa = frames(log, f1)
        pos = lambda f: None if f is None or f not in fa else {'rx': fa[f]['r_x'], 'ry': fa[f]['r_y'], 'mx': fa[f]['m_x'], 'my': fa[f]['m_y'],
                                                             'gap': round(abs(fa[f]['m_x'] - fa[f]['r_x']), 1)}
        res['at_ryu'], res['at_mag'] = pos(nf_r), pos(nf_m)
        # Psylocke called in the second step (the tri-jump's cr.LK → cr.MK → assist): her first frame
        # on the screen after the contact, and her blade's first frame
        pin = next((f for f in sorted(fa) if f > c and fa[f].get('p_be') and not fa.get(f - 1, {}).get('p_be')), None)
        if pin is not None:
            res['psy'] = {'in': pin, 'attack': next((f for f in sorted(fa) if f >= pin and fa[f].get('p_act') == W.ACT_SPECIAL), None)}
        if os.environ.get('WAKEUP2_TRACE') == '1':
            print('TRACE2', json.dumps({f: {k: fa[f].get(k) for k in ('m_act', 'm_atk', 'm_y', 'm_x', 'r_act', 'r_x')} for f in sorted(fa) if -4 <= f <= int(os.environ.get('WAKEUP2_TRACE_TO', 40))}))
        # Ryu's landing: the first frame back on the ground after he was off it
        fy = frames(log, f1)
        res['land'] = next((f for f in sorted(fy) if f > 5 and fy[f]['r_y'] <= 0 and fy.get(f - 1, {}).get('r_y', 0) > 0), None)
        # the first step must have happened as the explorer's cell says
        want = 'ryu_dmg' if on_hit else 'ryu_block'
        got = next((e for e in x['events'] if e[1] in ('ryu_dmg', 'ryu_block', 'ryu_thrown')), None)
        good = got is not None and got[1] == want and got[0] <= c + 1
        if JUMPED(st):
            # the jump-out: Ryu off the ground by frame 6 and nothing touching him before Magneto is free
            want = 'the low passing under the jump'
            air = next((e[0] for e in x['events'] if e[1] == 'ryu_air'), None)
            good = air is not None and air <= 6 and (got is None or got[0] > mf)
        spacing = W.SPACING.get(a)
        if spacing is not None and abs(x['gap0'] - spacing) > W.SPACING_TOL:
            good, why = False, f"spacing {x['gap0']} units, target {spacing}"
        else:
            why = None if good else f'first contact {got}, wanted {want} by frame {c + 1}'
        for e in x['events']:
            rr.say(f'  {e[0]}: {e[1]} {e[2]} {e[3]}')
        rr.say(f"outcome: {json.dumps(res)}")
        MEASURED[(st, m, r)] = res if good else None
        rr.say('RESULT ' + json.dumps(record(st, m, r, x, res, good, why)))
        return rr.true(good, 'the first step (else the result does not count)', want, why or 'as planned')

    return chk


# what the explorer leaves out after the front tri-jump's blocked light: the cr.HP launcher
TJ_DROP = {'tjf': ('crhp',)}


def mags(st):
    """Magneto's second choices in a state: with the call, his answers to Captain Commando too"""
    if JUMPED(st):
        return list(JMAG2)
    drop = TJ_DROP.get(STATES[st][0], ())
    return [m for m in MAG2 if m not in drop] + (list(MAG2_CALL) if CALLED(st) else [])


for st in STATES:
    for m in mags(st):
        for r in ryus(st):
            title = f'wakeup2: {st} {m} vs {r}'

            def body(s, st=st, m=m, r=r, title=title):
                play(s, st, mag2(m, st), ryu2(r, st, vs=m), W.slug(title), after_cp=meter if m in MAG2_CALL else None)
                s.check('the second step, measured', judge(st, m, r))
                s.check('as the sub-matrix says', agrees(st, m, r))

            test('wakeup2', title, features=[], p1=W.P1_ASSIST if CALLED(st) else W.P1, p2=W.P2,
                 timeout=2400)(body)


# --- probes: the timings above -------------------------------------------------------------
# Each plays one of Magneto's second choices against a fixed Ryu at a range of frames, to
# set THROW_AT, SHIMMY_*, TJ_* and the chain window.
PROBES = []
for st in ('meaty_blk', 'tjf_blk'):
    for r in ('thr', 'mash', 'sg'):
        PROBES.append((st, 'shimmy', r, None))
# the jump-outs: the landing, the anti-airs' timing, the j.HK's, the walk in to throw
for st in JUMPS:
    PROBES.append((st, 'guard', 'landcg', None))
    PROBES += [(st, 'aashp', 'landcg', k) for k in (-20, -16, -12, -8)]
    PROBES += [(st, 'aacrhp', 'landcg', k) for k in (-20, -16, -12, -8)]
    PROBES += [(st, 'landthr', 'landcg', k) for k in (1, 4, 7, 10)]
JPROBES = [(st, 'guard', 'jhk', k) for st in JUMPS for k in (18, 24, 30, 36)]
JPROBES += [(st, 'aacrhp', 'landsrk', k) for st in JUMPS for k in (0, 1, 2, 3, 4)]

for st, m, r, k in PROBES + JPROBES:
    title = f'wakeup2 probe: {st} {m} vs {r} k={k}'

    def pbody(s, st=st, m=m, r=r, k=k, title=title):
        # k times Magneto's choice, or Ryu's in JPROBES (his j.HK)
        jk = (st, m, r, k) in JPROBES
        play(s, st, mag2(m, st, None if jk else k), ryu2(r, st, k if jk else None), W.slug(title))
        s.check('measured', judge(st, m, r))

    test('wakeup2', title, features=[], p1=W.P1, p2=W.P2, timeout=2400)(pbody)

