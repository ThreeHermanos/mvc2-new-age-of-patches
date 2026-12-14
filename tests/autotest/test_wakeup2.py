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
CAP = W.CAP
GROUND = ('meaty', 'slp')

# --- Magneto's second choice --------------------------------------------------------------
MAG2 = {
    'crmk': ('cr.MK', 'low', 'medium'),
    'crhk': ('cr.HK', 'low', 'heavy'),
    'smk': ('s.MK', 'mid', 'medium'),
    'shk': ('s.HK', 'mid', 'heavy'),
    'shp': ('s.HP', 'high', 'heavy'),
    'crhp': ('cr.HP launcher', 'high', 'heavy'),
    'throw': ('tick throw', 'throw', ''),
    'shimmy': ('shimmy', 'shimmy', ''),
    'tj': ('tri-jump again', 'overhead', ''),
}
# Magneto's answers to the call (only in the '+call' states): see mag2(). Timed by the kill
# probes (test_wakeup_assist.py KILL): Captain Commando lands on 23 and his Corridor is active
# on 37; an assist can't guard
MAG2_CALL = {
    'capmk': ('cr.MK on Captain', 'assist', 'medium'),
    'caphp': ('cr.HP on Captain', 'assist', 'heavy'),
    'shock': ('Magnetic Shockwave', 'assist', 'hyper'),
    'snap': ('snapback (A1)', 'snapback', 'hyper'),
    'guardem': ('block the Corridor, EM Disruptor', 'assist', 'special'),
}
CAP_HIT_AT = 24          # Magneto's normal, pressed as Captain lands: it hits him on 33
SHOCK_AT = 15            # the Shockwave's motion: buttons on 19, the only frames that hit Captain cleanly
EM_AT = 64               # the EM Disruptor's motion, once the Corridor's guard stun is over (free on 68)


def meter(s):
    """Magneto's bars for the hyper and the snapback answers"""
    s.meter(1, bars=3)


# (stick, button) of each attack
ATK = {'crmk': (2, 'LK'), 'crhk': (2, 'HK'), 'smk': (5, 'LK'), 'shk': (5, 'HK'),
       'shp': (5, 'HP'), 'crhp': (2, 'HP')}

# calibrated by the probes (CAL2): frames counted from Magneto's free frame
# →+HP: after a ground light, frames after Magneto's free frame (he walks in from it);
# after a tri-jump, frames after Ryu's free frame (Magneto walks in as he lands)
THROW_AT = {'meaty': 10, 'slp': 10, 'tjf': 7, 'tjx': 7}
TJ_START = {'meaty': 0, 'slp': 0, 'tjf': 0, 'tjx': 12}      # the super jump, after his free frame
TJ_DIR = {'meaty': 3, 'slp': 3, 'tjf': 3, 'tjx': 2}         # the air dash's direction (from on top of Ryu: down)
SHIMMY_PAST = 4          # he walks back until this many frames after Ryu is free, then waits
SHIMMY_SEE = 60          # and for this many frames punishes any attack he sees with s.HK
TJ_DASH, TJ_KICK = 10, 15                                   # air dash, then j.LK


def tap(d, *b, n=1):
    return [(d, list(b), n), (5, [], 1)]


def mag2(opt, st, k=None):
    """Magneto's inputs for his second choice (frames as the explorer counts them)."""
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
            start = f0 = mf if k is None else k
            if opt in ('crmk', 'smk'):
                # the medium is a chain: the light first, then the same button again
                ev += [(f0, 2, 'seq', tap(d, 'LK'))]
                ev += [(f, 2, 'seq', tap(d, 'LK')) for f in range(f0 + 3, f0 + 15, 2)]
            else:
                # pressed on his free frame and twice more: a single press on the first free
                # frame after landing can be lost (measured), and a heavy chains into nothing,
                # so the later presses start nothing once it is out
                ev += [(f, 2, 'seq', tap(d, b)) for f in (f0, f0 + 2, f0 + 4)]
        end = start + 40
    elif opt in ('capmk', 'caphp'):
        # a press as Captain lands, chained into the light where Magneto is still in it, and once more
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
    elif opt == 'guardem':
        # back off guarding, block the Corridor on 37, then ←↙↓↘→ + LP at Captain
        f0 = EM_AT if k is None else k
        ev += [(mf, 2, 'thold', 4)]
        ev += [(f0, 2, 'seq', [(4, [], 1), (1, [], 1), (2, [], 1), (3, [], 1), (6, ['LP'], 2), (5, [], 1)])]
        end = f0 + 40
    elif opt == 'throw':
        t = (mf if a in GROUND else rf) + (THROW_AT[a] if k is None else k)
        ev += [(mf, 2, 'thold', 6)]
        ev += [(t, 2, 'seq', [(6, ['HP'], 2), (5, [], 1)]), (t + 2, 2, 'release')]
        end = t + 30
    elif opt == 'shimmy':
        # walks back out of throw range, then crouch-guards and answers what he sees: Ryu's
        # attack (a throw that misses comes out as a normal) is punished with cr.HK in its
        # recovery; if Ryu only guards, nothing. The runner's pick reads the condition on the
        # frame itself: Ryu in an attack whose hitting frames are over
        stop = rf + (SHIMMY_PAST if k is None else k)
        ev += [(mf, 2, 'hold', 4), (stop, 2, 'thold', 1)]
        ev += [(f, 2, 'pick', 'RYU_RECOVERS', tap(5, 'HK'), []) for f in range(stop, stop + SHIMMY_SEE, 2)]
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
    'srk': 'Shoryuken when free',
    'pb': 'push block (LP+HP)',
}


def ryu2(resp, st, k=None):
    """Ryu's inputs for his second choice, from the frame after the first contact. Holds are
    tracked: ← is away from Magneto wherever he is (after the cross-up, too)."""
    a, _, c, rf, mf, _hit = STATES[st]
    r0 = c + 1
    if resp in ('cg', 'sg', 'ub'):
        return [(r0, 1, 'thold', {'cg': 1, 'sg': 4, 'ub': 7}[resp])]
    if resp == 'mash':
        return [(r0, 1, 'thold', 2)] + [(f, 1, 'seq', tap(5, 'LP')) for f in range(r0, rf + 40, 2)]
    if resp == 'thr':
        return [(r0, 1, 'thold', 4)] + [(f, 1, 'seq', tap(5, 'HP')) for f in range(rf - 2, rf + 30, 2)]
    if resp == 'srk':
        # the motion, LP on his free frame and 2 later (a press in the guard stun is refused
        # and gone), the whole motion again every 8 frames: a player trying until it comes out
        f = rf if k is None else k
        ev = [(r0, 1, 'thold', 1)]
        for t in range(f, f + 32, 8):
            ev += [(t - 4, 1, 'seq', [(6, [], 2), (2, [], 2), (3, ['LP'], 1), (3, [], 1), (3, ['LP'], 1), (5, [], 1)])]
        return ev
    if resp == 'pb':
        return [(r0, 1, 'thold', 1)] + [(f, 1, 'seq', tap(5, 'LP', 'HP')) for f in range(r0, r0 + 24, 2)]
    raise KeyError(resp)


# --- the script ---------------------------------------------------------------------------
def emit(s, events, window):
    """test_wakeup.emit with tracked holds ('thold')."""
    cur = 0
    for f, port, op, *rest in sorted(events, key=lambda e: e[0]):
        t = max(0, W.CAL + f - 1 - W.LAG)
        if t > cur:
            s.wait(t - cur)
            cur = t
        pad = s.p1 if port == 1 else s.p2
        if op == 'seq':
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


def play(s, st, mag_ev, ryu_ev, cell_id, after_cp=None):
    """test_wakeup.setup's knockdown, then the first step and both second choices."""
    a, d, *_ = STATES[st]
    _, first = W.magneto(a)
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
    if hasattr(s, 'checkpoint') and os.environ.get('WAKEUP_NOCP') != '1':
        s.checkpoint()
    s.mark('cell:' + cell_id)
    if after_cp:
        after_cp(s)
    s.until(f'{s.c[RYU].y}<=0', 90, 'the slam lands')
    s.mark('anchor')
    # Ryu's first-step hold, cut where his second choice starts
    r1 = [e for e in W.ryu(d) if e[2] != 'release'] + (W.CALL if CALLED(st) else [])
    emit(s, first + r1 + mag_ev + ryu_ev, WINDOW)
    s.p1.release()
    s.p2.release()
    s.unwatch('w')
    s.unpin(W.SPEED_RATE)


# --- reading the log ------------------------------------------------------------------------
def frames(log, f1):
    """{explorer frame: the watched values on it}: the log holds changes only"""
    out, cur, k = {}, None, 0
    rows = list(log)
    for f in range(-40, WINDOW + 1):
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
        after = res.get('at', max(res['blocks'] + res['mag_blocks'] + [c]))
        nf_r = next((f for f in x['all_rfree'] if f > after), None)
        nf_m = next((f for f in x['all_mfree'] if f > after), None)
        res['free'] = {'ryu': nf_r, 'magneto': nf_m}
        res['adv'] = None if nf_r is None or nf_m is None else nf_r - nf_m
        # the first step must have happened as the explorer's cell says
        want = 'ryu_dmg' if on_hit else 'ryu_block'
        got = next((e for e in x['events'] if e[1] in ('ryu_dmg', 'ryu_block', 'ryu_thrown')), None)
        good = got is not None and got[1] == want and got[0] <= c + 1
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


def mags(st):
    """Magneto's second choices in a state: with the call, his answers to Captain Commando too"""
    return list(MAG2) + (list(MAG2_CALL) if CALLED(st) else [])


for st in STATES:
    for m in mags(st):
        for r in RYU2:
            title = f'wakeup2: {st} {m} vs {r}'

            def body(s, st=st, m=m, r=r, title=title):
                play(s, st, mag2(m, st), ryu2(r, st), W.slug(title), after_cp=meter if m in MAG2_CALL else None)
                s.check('the second step, measured', judge(st, m, r))
                s.check('as the sub-matrix says', agrees(st, m, r))

            test('wakeup2', title, features=[], p1=W.P1_ASSIST if CALLED(st) else W.P1, p2=W.P2,
                 timeout=2400)(body)


# --- probes: the timings above -------------------------------------------------------------
# Each plays one of Magneto's second choices against a fixed Ryu at a range of frames, to
# set THROW_AT, SHIMMY_*, TJ_* and the chain window.
PROBES = []
for st in ('meaty_blk', 'tjf_blk'):
    for r in ('thr', 'mash', 'srk', 'sg'):
        PROBES.append((st, 'shimmy', r, None))

for st, m, r, k in PROBES:
    title = f'wakeup2 probe: {st} {m} vs {r} k={k}'

    def pbody(s, st=st, m=m, r=r, k=k, title=title):
        play(s, st, mag2(m, st, k), ryu2(r, st), W.slug(title))
        s.check('measured', judge(st, m, r))

    test('wakeup2', title, features=[], p1=W.P1, p2=W.P2, timeout=2400)(pbody)

