"""The wake-up explorer's second step after a hit, played in the game: Magneto vs Ryu.

The first step is one of test_wakeup.py's cells where Magneto's side hits Ryu (wakeup_matrix.json,
ev.k 'hitR'). Cells whose first exchange is the same (the same attack meeting Ryu in the same
posture on the same frame) share one hit state (HIT), played from one representative cell up to
the hit (test_wakeup2.play stops the first step's inputs there). True Reversals only buffers
get-up specials, so cells with it on and off share a state unless the hit itself differs. With
Ryu's call the state is '<id>+call': Captain Commando lands on 23 and looks at Ryu only then
(act_change_assist_move), so the follow-up decides whether his Corridor comes.

Magneto's follow-ups (HMAG), from his first frame free on the ground unless chained:
  - tj: the tri-jump (test_wakeup2's): the front one, or from above where he is behind Ryu;
  - shimmy: test_wakeup2's shimmy;
  - psy: A1 (Psylocke, the Psy-Blade; Magneto always has her) with LK: after his own cr.LK the
    LK is the chain's cr.MK; otherwise the cr.LK, then LK again for the cr.MK. MvC2 has no
    medium button;
  - crhp, crhk: the heavy, chained to his light where it hit (meaty, late cr.LK, s.LP), else
    pressed on his first frame on the ground. Not after a tri-jump's light (tjf, tjx): a raw
    heavy after a light jump-in is no follow-up a player makes (hmags).
Ryu's answers are test_wakeup2's (RYU2) less the push block, which needs a block to start from.

Every pair is read as test_wakeup2 reads it (judge: the first step must be the hit, then the
follow-up's result, a combo when Ryu was not free between the hits, Captain's Corridor).
wakeup_hit_results.py collects them into web/src/design/wakeup2.json.

  python tools/autotest/run.py --file wakeup_hit -k "hit2 probe"   the free frames after the hit
  python tests/autotest/wakeup_hit_results.py --free REPORT        -> wakeup_hit_free.json
  python tools/autotest/run.py --file wakeup_hit -k "hit2:"        the second step
  python tests/autotest/wakeup_hit_results.py REPORT ...           -> wakeup2.json

With HIT_SIM=1 each pair also logs test_sim_trace.py's fields every frame (what each side shows
and where) and writes build/sim/trace_hit2_<state>_<follow-up>_<answer>.json in that file's
format, for tools/simulate.py to set the game beside the explorer's scene (with --video and
WAKEUP_NOCP=1, the game's own footage too).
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

_n = len(dsl.REGISTRY)
import test_wakeup as W  # noqa: E402
import test_wakeup2 as T2  # noqa: E402
import test_sim_trace as ST  # noqa: E402
del dsl.REGISTRY[_n:]
SIM = os.environ.get('HIT_SIM') == '1'


def sim_trace(st, m, r, title):
    """the run's test_sim_trace log, written as that file writes its traces"""
    def save(res):
        o = W.observe(res)
        ST.OUT.mkdir(parents=True, exist_ok=True)
        rows = [[v, g, dd] for v, g, dd in res.watches.get('sim', [])]
        (ST.OUT / f'trace_hit2_{st}_{m}_{r}.json').write_text(json.dumps({
            'cell': {'state': st, 'm': m, 'r': r, 'call': T2.CALLED(st)}, 'title': title, 'slug': W.slug(title),
            'anchor': res.marks.get('anchor', (None,))[0], 'f1': o and o.get('f1'), 'clip': res.clip, 'rows': rows}),
            encoding='utf-8')
        return res.true(bool(rows) and o is not None and o.get('f1') is not None, 'the sim trace', 'a log with frame 1',
                        f'{len(rows)} rows')
    return save

# --- the hit states ------------------------------------------------------------------------
# Each groups the main matrix's cells (tests/autotest/wakeup_matrix.json) where Magneto's side
# hits Ryu (ev.k 'hitR') with the same attack, on the same frame, in the same posture (ev.how:
# lo/hi/cr/air): KEY. A state is played from one representative cell, REP: Ryu's first-step
# defence as test_wakeup.ryu names it ('srk_f2' is the Shoryuken without True Reversals) and
# whether True Reversals is on. Without the call the state is '<id>', with it '<id>+call'; a state
# with no rep there has no cells there.
HIT = {
    #  id            attack     how   at   rep without the call   rep with the call
    'meaty_lo':   ('meaty',   'lo',  1, ('sg', False),       ('sg', False)),
    'meaty_cr':   ('meaty',   'cr',  1, ('mash', False),     ('mash', False)),
    'meaty_hi':   ('meaty',   'hi',  1, None,                ('pb', False)),
    'crhp_hi':    ('crhp',    'hi',  1, ('xg', False),       ('xg', False)),
    'crhp_cr':    ('crhp',    'cr',  1, ('mash', False),     ('mash', False)),
    'slp_hi':     ('slp',     'hi',  1, ('xg', False),       ('xg', False)),
    'tjf_cr':     ('tjf',     'cr',  1, ('cg', False),       ('cg', False)),
    'tjf_hi':     ('tjf',     'hi',  1, ('xg', False),       ('xg', False)),
    'tjx_cr':     ('tjx',     'cr',  1, ('cg', False),       ('cg', False)),
    'tjx_hi':     ('tjx',     'hi',  1, ('sg', False),       ('sg', False)),
    'psy_cr':     ('psy',     'cr',  2, ('mash', False),     ('mash', False)),
    'psy_hi':     ('psy',     'hi',  2, ('xg', False),       ('xg', False)),
    'dashpsy_cr': ('dashpsy', 'cr',  2, ('cg', False),       ('cg', False)),
    'dashpsy_hi': ('dashpsy', 'hi',  2, ('sg', False),       ('sg', False)),
    'late_lo':    ('late',    'lo',  6, ('sg', False),       ('sg', False)),
    'late_cr':    ('late',    'cr',  6, ('pb', False),       None),
    'thr1_air':   ('thr1',    'air', 6, ('nj', False),       ('nj', False)),
    'thr1_cr':    ('thr1',    'cr',  6, ('pb', False),       None),
    'thr1_hi':    ('thr1',    'hi',  6, ('xg', False),       ('xg', False)),
    'thr4_air':   ('thr4',    'air', 12, ('nj', False),      ('nj', False)),
    'thr4_hi':    ('thr4',    'hi',  14, None,               ('pb', False)),
}
# No state for a standing Ryu hit on 2 by a tri-jump or on 6 by the late attack, with the call: the
# matrix's only such cells were the True Reversals Shoryuken, which beats both (Magneto hit on 4)
KEY = {(a, at, how): k for k, (a, how, at, *_r) in HIT.items()}
# the first step's last hit, where it hits more than once: Psylocke's blade hits on 2 and 9 (measured),
# so the follow-up is judged from after the second
LAST_HIT = {'psy': 9, 'dashpsy': 9}
# Ryu's and Magneto's free frames after the hit alone (the probes: Magneto crouch-guards, Ryu
# stand-guards); mland: Magneto's first frame free on the ground. Measured
FREE = {}
FREE_FILE = HERE / 'wakeup_hit_free.json'
if FREE_FILE.exists():
    FREE = json.loads(FREE_FILE.read_text(encoding='utf-8'))
HIT_STATES, TR = {}, {}
for k, (a, how, at, rd, rc) in HIT.items():
    for st, rep in ((k, rd), (k + '+call', rc)):
        if rep:
            d, tr = rep
            f = FREE.get(st, {'ryu': at + 22, 'magneto': at + 23, 'mland': at + 23})
            HIT_STATES[st] = (a, d, LAST_HIT.get(a, at), f['ryu'], f['magneto'], True)
            TR[st] = tr
T2.STATES.update(HIT_STATES)


def covers(st):
    """the explorer cells state st stands for: Ryu's first-step defences, 'T' added where True
    Reversals is on (the matrix's cells with this attack, hit frame and posture)"""
    m = json.loads((HERE / 'wakeup_matrix.json').read_text(encoding='utf-8'))
    call = T2.CALLED(st)
    return sorted({c['d'] + ('T' if c['tr'] else '') for c in m['cells'] if c.get('ev', {}).get('k') == 'hitR'
                   and bool(c.get('call')) == call
                   and KEY.get((c['a'], c['ev'].get('at'), c['ev'].get('how'))) == st.replace('+call', '')})


HMAG = {
    'tj': 'tri-jump again',
    'shimmy': 'shimmy',
    'psy': 'Psylocke (A1), cr.LK → cr.MK',
    'crhp': 'cr.HP',
    'crhk': 'cr.HK',
}
HRYU = ['cg', 'sg', 'ub', 'mash', 'thr', 'srk']
# with the call, Captain Commando is on screen through the follow-up (he lands on 23; where Ryu is
# hit then he walks off, and can still be hit): the follow-ups that can reach Ryu and Captain
# both, for a happy birthday (one bar for the hypers and the snapback)
HB_MAG = {
    'snap': 'snapback (↓↘→ + A1)',
    'shock': 'Magnetic Shockwave',
    'em': 'EM Disruptor',
    'crmpsnap': 'cr.MP chained, cancelled into the snapback',
}
HB_DK = (0, 8, 16)      # the timing probes: frames after his first chance
# after a tri-jump's light (its j.LK or j.HK hit) no raw heavy: only a heavy chained from a light
NO_RAW_HEAVY = ('tjf', 'tjx')


def hmags(st):
    """Magneto's follow-ups in a state (every state has the tri-jump again, a read)"""
    a = HIT_STATES[st][0]
    return [m for m in HMAG if not (a in NO_RAW_HEAVY and m in ('crhp', 'crhk'))] + (list(HB_MAG) if T2.CALLED(st) else [])
# his own light hit Ryu and he is still in it: LK chains the cr.MK (the call with it; after the
# s.LP too, measured: the chain gives the medium of the button pressed), and a heavy chains to any
# light (Magneto's chain table, +0x1E8)
CHAIN_LK = ('meaty', 'late', 'slp')
CHAIN_H = ('meaty', 'late', 'slp')
# Magneto behind Ryu after the hit: his tri-jump goes up first and dashes down on him (test_wakeup2's
# cross-up parameters); in front, the front one
BEHIND = ('tjx', 'dashpsy')


def names(st):
    """the rows as state st plays them"""
    a = T2.STATES[st][0]
    return {**HB_MAG, 'crmpsnap': 'cr.MP chained, cancelled into the snapback' if a in CHAIN_LK else 'cr.LP → cr.MP, cancelled into the snapback','tj': 'cross-up tri-jump again' if a in BEHIND else 'front tri-jump again',
            'psy': 'Psylocke (A1), cr.MK chained' if a in CHAIN_LK else 'Psylocke (A1), cr.LK → cr.MK',
            'crhp': 'cr.HP launcher, chained' if a in CHAIN_H else 'cr.HP launcher',
            'crhk': 'cr.HK, chained' if a in CHAIN_H else 'cr.HK'}


def ground(st):
    """Magneto's first frame free on the ground (after a tri-jump he is free in the air first)"""
    a, _, c, rf, mf, _ = T2.STATES[st]
    # after the front tri-jump he is free in the air on 12 and lands on 14 (test_wakeup2.TJ_GROUND):
    # a button on 12 is an air normal
    return max(FREE.get(st, {}).get('mland') or mf, T2.TJ_GROUND.get(a, 0) if a == 'tjf' else 0)


def hryu(r, st):
    """Ryu's second choice (test_wakeup2.ryu2) after a hit. Inputs lead the game by W.LAG frames,
    so a condition set from c + 1 is read on c - 1: the Shoryuken's tries start once that read is
    after the contact (a try read while he is still free before the hit is spent by the hit), with
    a fresh count apart from the first step's own Shoryuken. The mash goes on through the hit stun
    (mash_cond's hit), so a long stun doesn't outlast it."""
    ev, c = T2.ryu2(r, st), T2.STATES[st][2]
    if r == 'srk':
        ev = [e for e in ev if e[2] != 'srk' or e[0] > c + W.LAG]
        i = next(i for i, e in enumerate(ev) if e[2] == 'srk')
        ev[i] = ev[i] + (True,)
    elif r == 'mash':
        ev = [e + ('hit',) if e[2] == 'mash' else e for e in ev]
    return ev


def bar1(s):
    """Magneto's one bar, for a hyper or the snapback"""
    s.meter(1, bars=1)


SNAP = [(2, [], 2), (3, [], 2), (6, ['A1'], 2), (5, [], 1)]           # ↓↘→ + A1: the snapback (1 bar)
SHOCK = [(2, [], 2), (3, [], 2), (6, ['LP', 'HP'], 2), (5, [], 1)]    # ↓↘→ + LP+HP: Magnetic Shockwave (1 bar)


# the delay each happy-birthday follow-up is played at (the probes' best): (state, row) -> dk
HB_AT = {}
HB_AT_FILE = HERE / 'wakeup_hb_at.json'
if HB_AT_FILE.exists():
    HB_AT = {tuple(k.split(' ')): v for k, v in json.loads(HB_AT_FILE.read_text(encoding='utf-8')).items()}


def hmag(opt, st, k=None, dk=0):
    """Magneto's inputs for his follow-up (frames as the explorer counts them); dk delays it."""
    a, _, c, rf, mf, _hit = T2.STATES[st]
    if opt == 'wait':
        return [(c + 1, 2, 'thold', 1)]
    if opt == 'shimmy':
        return T2.mag2(opt, st, k)
    chained = (opt in ('psy', 'crmpsnap', 'snap', 'shock', 'em') and a in CHAIN_LK) or (opt in ('crhp', 'crhk') and a in CHAIN_H)
    f0 = (c + 1 if chained else ground(st)) + dk if k is None else k
    if opt in ('snap', 'shock'):
        # the motion, then the buttons, tried three times (one the game takes is enough: a hyper
        # cancels his light where it hit, or starts from neutral)
        ev = [(f, 2, 'seq', SNAP if opt == 'snap' else SHOCK) for f in (f0, f0 + 6, f0 + 12)]
        return ev + [(f0 + 60, 2, 'thold', 1)]
    if opt == 'em':
        # the EM Disruptor (a special): test_wakeup2's motion, tried three times
        ev = [(f, 2, 'seq', T2.EM_MOTION) for f in (f0, f0 + 8, f0 + 16)]
        return ev + [(f0 + 60, 2, 'thold', 1)]
    if opt == 'crmpsnap':
        # cr.MP from a chain, never a raw MP: after his own light (cr.LK, s.LP) LP is the chain's
        # medium, the cr.MP; otherwise cr.LP, then LP again. Then the snapback, cancelling it
        ev = [(f0, 2, 'hold', 2)] + [(f, 2, 'seq', [(2, ['LP'], 1), (2, [], 1)]) for f in range(f0, f0 + (6 if chained else 12), 2)]
        s0 = f0 + (8 if chained else 14)
        ev += [(f, 2, 'seq', SNAP) for f in (s0, s0 + 4, s0 + 8)]
        return ev + [(f0 + 60, 2, 'thold', 1)]
    if opt in ('crhp', 'crhk'):
        b = 'HP' if opt == 'crhp' else 'HK'
        if a in CHAIN_H:
            # pressed again and again from the frame after the contact: the chain comes out on the
            # first press the game takes (presses during the hit stop count, pl_stop_now)
            ev = [(f, 2, 'seq', T2.tap(2, b)) for f in range(f0, f0 + 12, 2)]
        else:
            # on his first frame on the ground and twice more (a single press there can be lost)
            ev = [(f, 2, 'seq', T2.tap(2, b)) for f in (f0, f0 + 2, f0 + 4)]
    elif opt == 'psy':
        # A1 with LK: the call is a special's start, allowed in a normal's cancel window
        # (sp_ok_ck); ↓ held, then LK again and again. After his cr.LK the LK is the chain's
        # cr.MK; otherwise the cr.LK, then the cr.MK chained to it
        ev = [(f0, 2, 'hold', 2), (f0, 2, 'seq', [(2, ['A1', 'LK'], 2), (2, [], 1)])]
        ev += [(f, 2, 'seq', [(2, ['LK'], 1), (2, [], 1)]) for f in range(f0 + 3, f0 + (15 if a in CHAIN_LK else 19), 2)]
    elif opt == 'tj':
        # test_wakeup2's tri-jump: a super jump, the air dash, j.LK
        j0 = f0 + (12 if a in BEHIND else 0)
        dd = (2 if a in BEHIND else 3) if k is None else k
        ev = [(j0, 2, 'seq', [(2, [], 2), (8, [], 3), (5, [], 1)]),
              (j0 + T2.TJ_DASH, 2, 'seq', [(dd, ['LP', 'HP'], 2), (5, [], 1)]),
              (j0 + T2.TJ_DASH + 5, 2, 'seq', T2.tap(5, 'LK', n=2))]
        f0 = j0 + T2.TJ_DASH
    else:
        raise KeyError(opt)
    return ev + [(f0 + 40, 2, 'thold', 1)]


def who(s, slot):
    """the side's slot whose work hit this one (+0x1B8, the object that hit it: the attacker's
    work for a body hit): 1 Magneto, 2 Captain Commando, 3 Psylocke, 0 Ryu, -1 anything else"""
    hw = W.pt(s, slot, 0x1B8, 'u32')
    out = '-1'
    for k in (W.RYU, W.MAG, W.CAP, W.PSY):
        out = f'(({hw}==0x{dsl.slot_base(k):08X}) and {k} or {out})'
    return out


def watch_who(s):
    s.watch('h', r_by=who(s, W.RYU), m_by=who(s, W.MAG), c_by=who(s, W.CAP))
    # Ryu's facing (+0x1D2) and the buffered Shoryuken's state (test_wakeup2.srk_cond: tries, done)
    s.watch('q', r_face=W.pt(s, W.RYU, 0x1D2), r_srk='((Gsrkn or 0) + (Gsrkd and 10 or 0))')


def trace(st):
    """The per-frame log the explorer's scene and the results need: each side's state, attack
    and position, and Psylocke's and Captain's (an assist's hits are told apart by who is out)"""
    def chk(rr):
        o = W.observe(rr)
        if not o or o.get('f1') is None:
            return rr.true(False, 'frame 1', 'seen', None)
        keys = ['r_r1', 'r_act', 'r_hp', 'r_x', 'r_y', 'm_act', 'm_atk', 'm_r1', 'm_x', 'm_y', 'p_be', 'p_act', 'p_x',
                'c_be', 'c_act', 'c_x', 'c_hp', 'c_r1', 'stop', 'bg']
        fa = T2.frames(o['log'], o['f1'])
        rows = [[f] + [round(fa[f][k], 1) if isinstance(fa[f].get(k), float) else fa[f].get(k) for k in keys]
                for f in sorted(fa) if -2 <= f <= T2.WINDOW]
        # who hit whom: the slot in each side's 'hit with' pointer, on each frame it changes
        for w, ks in (('h', ['r_by', 'm_by', 'c_by']), ('q', ['r_face', 'r_srk'])):
            by = [[v - o['f1'] + 1] + [x.get(n) for n in ks] for v, _, x in rr.watches.get(w, [])]
            keys += ks
            cur, k = [None] * len(ks), 0
            for row in rows:
                while k < len(by) and by[k][0] <= row[0]:
                    cur = by[k][1:]
                    k += 1
                row += cur
        rr.say('TRACE ' + json.dumps({'keys': ['f'] + keys, 'rows': rows}))
        return rr.true(True, 'traced', '-', '-')
    return chk


def players(st):
    return dict(p1=W.P1_ASSIST if T2.CALLED(st) else W.P1, p2=W.P2)


for st in HIT_STATES:
    for m in hmags(st):
        for r in HRYU:
            title = f'hit2: {st} {m} vs {r}'

            def body(s, st=st, m=m, r=r, title=title):
                watch_who(s)
                if SIM:
                    s.watch('sim', **ST.fields(s))
                T2.play(s, st, hmag(m, st, dk=HB_AT.get((st, m), 0)), hryu(r, st), W.slug(title),
                        after_cp=bar1 if m in HB_MAG else None)
                if SIM:
                    s.unwatch('sim')
                s.check('the second step, measured', T2.judge(st, m, r))
                s.check('trace', trace(st))
                if SIM:
                    s.check('sim trace', sim_trace(st, m, r, title))

            test('wakeup_hit', title, features=['true_reversal'] if TR[st] else [], timeout=2400, **players(st))(body)

# the happy-birthday follow-ups' timing: each at three delays, against Ryu's stand guard
for st in HIT_STATES:
    if not T2.CALLED(st):
        continue
    for m in HB_MAG:
        for dk in HB_DK:
            title = f'hb probe: {st} {m} +{dk} vs sg'

            def hbody(s, st=st, m=m, dk=dk, title=title):
                watch_who(s)
                T2.play(s, st, hmag(m, st, dk=dk), hryu('sg', st), W.slug(title), after_cp=bar1)
                s.check('the second step, measured', T2.judge(st, m, 'sg'))
                s.check('trace', trace(st))

            test('wakeup_hit', title, features=['true_reversal'] if TR[st] else [], timeout=2400, **players(st))(hbody)

# the free frames: Magneto waits (crouch guard) after the hit, Ryu stand-guards
for st in HIT_STATES:
    title = f'hit2 probe: {st} wait vs sg'

    def pbody(s, st=st, title=title):
        T2.play(s, st, hmag('wait', st), T2.ryu2('sg', st), W.slug(title))
        s.check('measured', T2.judge(st, 'wait', 'sg'))
        s.check('trace', trace(st))

    test('wakeup_hit', title, features=['true_reversal'] if TR[st] else [], timeout=2400, **players(st))(pbody)
