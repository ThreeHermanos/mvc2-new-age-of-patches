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
LAST_HIT = {'dashpsy': 9}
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
    'pfu': 'dash cr.LK as Ryu lands',
}
HRYU = ['cg', 'sg', 'ub', 'mash', 'thr', 'fb']
# where Ryu is still in the air on his free frame, with time there (measured: the cr.HP's launch,
# Magneto shimmying, Ryu free on 52 and down on 60), any back held is the same air guard and high
# or low counts only from the landing: his answers are the jump-out's (test_wakeup2 JRYU2). (After
# the s.HP hits the jump he is free on 62 and down on 63 or 64: the ground answers, held on landing)
AIR_RYU = ['jhk', 'chicken', 'landsrk', 'landcg', 'jnone']
AIR_ROWS = {(st, 'shimmy'): (52, 60) for st in ('crhp_cr', 'crhp_hi', 'crhp_cr+call', 'crhp_hi+call')}


def row_ryus(st, m):
    """Ryu's answers to Magneto's follow-up m in state st"""
    return AIR_RYU if (st, m) in AIR_ROWS else HRYU


def state_ryus(st):
    """every answer of Ryu's in state st"""
    return HRYU + (AIR_RYU if any(k[0] == st for k in AIR_ROWS) else [])


# the j.HK pressed on 54 hits Magneto's shimmy on 61; on 50 he blocks it, on 52 or from 56 it misses
# (measured, the 'air probe' tests)
AIR_JHK = {k: 54 for k in AIR_ROWS}


def air_ryu(r, st, m, k=None):
    """Ryu's answer in the air (AIR_ROWS): j.HK from his free frame, the air guard (← from it, as
    any back) then the Shoryuken on landing, the Shoryuken on landing, nothing then a crouch guard
    from the landing, or nothing at all (the bad one)"""
    rf, land = AIR_ROWS[(st, m)]
    r0 = T2.STATES[st][2] + 1
    srk = T2.srk_when(land - 4, 44, ground=True)
    srk[0] = srk[0] + (True,)
    if r == 'jhk':
        f0 = k if k is not None else AIR_JHK.get((st, m), rf)
        return [(r0, 1, 'hold', 5), (f0, 1, 'seq', T2.tap(5, 'HK', n=2)), (land, 1, 'thold', 1)]
    if r == 'chicken':
        return [(r0, 1, 'thold', 4)] + srk + [(land + 40, 1, 'thold', 1)]
    if r == 'landsrk':
        return [(r0, 1, 'hold', 5)] + srk + [(land + 40, 1, 'thold', 1)]
    if r == 'landcg':
        return [(r0, 1, 'hold', 5), (land - 1, 1, 'thold', 1)]
    if r == 'jnone':
        return [(r0, 1, 'hold', 5)]
    raise KeyError(r)
# with the call, Captain Commando is on screen through the follow-up (he lands on 23; where Ryu is
# hit then he walks off, and can still be hit): the follow-ups that can reach Ryu and Captain
# both, for a happy birthday (one bar for the hypers and the snapback)
HB_MAG = {
    'snap': 'snapback (↓↘→ + A1)',
    # (the EM Disruptor, 'em', is left out of the explorer for now: hmag() still plays it)
    'crmpsnap': 'cr.MP chained, cancelled into the snapback',
}
HB_DK = (0, 8, 16)      # the timing probes: frames after his first chance
# Magneto's follow-up once Psylocke's blade has launched Ryu (measured, the 'pfu probe' tests): close,
# a super jump after him and j.LK; far, a dash and cr.LK as he comes down (an OTG). The super jump
# needs the lever let go first: the A1 chain's ↓ is still held, and ↓ ↗ from it is a plain jump.
# PSY_FREE: Magneto's first free frame after his A1 + light chain, by the first step's attack (the
# psy cells' free frames); after a state whose own hit was Psylocke's (PSY_HIT), his first frame
# on the ground. PSY_FU: by attack, (kind, the button this many frames after he is free, frames he
# waits first). The front tri-jump with the call has none: the blade doesn't launch Ryu there
PSY_FREE = {'meaty': 45, 'slp': 45, 'late': 50, 'tjf': 59, 'tjx': 62}
PSY_HIT = ('psy', 'dashpsy')
PSY_FU = {'meaty': ('sj', 8, 0), 'slp': ('sj', 8, 0), 'late': ('sj', 8, 0), 'tjf': ('sj', 8, 0), 'tjx': ('sj', 8, 0),
          'dashpsy': ('dash', 12, 0), 'psy': ('dash', 16, 20)}
NO_PSY_FU = ('tjf_cr+call', 'tjf_hi+call')
# after a tri-jump's light (its j.LK or j.HK hit) no raw heavy: only a heavy chained from a light.
# After Psylocke's own hit (his Psylocke setups) none either: her blade launches Ryu, and the
# follow-up is the dash cr.LK as he comes down ('pfu')
NO_RAW_HEAVY = ('tjf', 'tjx') + PSY_HIT


def hmags(st):
    """Magneto's follow-ups in a state (every state has the tri-jump again, a read)"""
    a = HIT_STATES[st][0]
    return ([m for m in HMAG if m != 'pfu' and not (a in NO_RAW_HEAVY and m in ('crhp', 'crhk'))] + (['pfu'] if a in PSY_HIT else [])
            + (list(HB_MAG) if T2.CALLED(st) else []))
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
            'psy': ('Psylocke (A1), cr.MK chained' if a in CHAIN_LK else 'Psylocke (A1), cr.LK → cr.MK')
                   + ((', snapback' if psy_snap(st) else ', super jump j.LK') if a in PSY_FU and a not in PSY_HIT and st not in NO_PSY_FU else ''),
            'pfu': 'wait, dash cr.LK as Ryu lands' if a == 'psy' else 'dash cr.LK as Ryu lands',
            'crhp': 'cr.HP launcher, chained' if a in CHAIN_H else 'cr.HP launcher',
            'crhk': 'cr.HK, chained' if a in CHAIN_H else 'cr.HK'}


def ground(st):
    """Magneto's first frame free on the ground (after a tri-jump he is free in the air first)"""
    a, _, c, rf, mf, _ = T2.STATES[st]
    # after the front tri-jump he is free in the air on 12 and lands on 14 (test_wakeup2.TJ_GROUND):
    # a button on 12 is an air normal
    return max(FREE.get(st, {}).get('mland') or mf, T2.TJ_GROUND.get(a, 0) if a == 'tjf' else 0)


def hryu(r, st, m=None):
    """Ryu's second choice (test_wakeup2.ryu2) after a hit. Inputs lead the game by W.LAG frames,
    so a condition set from c + 1 is read on c - 1: the Shoryuken's tries start once that read is
    after the contact (a try read while he is still free before the hit is spent by the hit), with
    a fresh count apart from the first step's own Shoryuken. The mash goes on through the hit stun
    (mash_cond's hit), so a long stun doesn't outlast it."""
    if (st, m) in AIR_ROWS:
        return air_ryu(r, st, m)
    ev, c = T2.ryu2(r, st), T2.STATES[st][2]
    if r == 'mash':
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


# the snapback after the cr.LP → cr.MP, by attack: pressed this many frames after Magneto's first
# frame on the ground, once. After the front tri-jump's hit the cr.MP hits Ryu and Captain together
# on 37 and pops them up; the snapback pressed on 24 or 25 cancels it and hits both on 99-100
# (pressed from 28, after its recovery, too). On 23 it reaches only Captain against a crouching
# Ryu, and on 26-27 the motion is lost (measured, 'cms probe'; against a standing Ryu 18-28 all work)
CRMP_SNAP = {'tjf': 24}


def hmag(opt, st, k=None, dk=0, plain=False):
    """Magneto's inputs for his follow-up (frames as the explorer counts them); dk delays it.
    The A1 chain goes on into his follow-up after Psylocke's launch (psy_fu) unless plain; 'pfu' is
    that follow-up alone, after a state whose own hit was Psylocke's"""
    a, _, c, rf, mf, _hit = T2.STATES[st]
    if opt == 'pfu':
        return psy_follow(st, *psy_fu(st))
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
        ev += [(f, 2, 'seq', SNAP) for f in ([f0 + CRMP_SNAP[a]] if a in CRMP_SNAP else (s0, s0 + 4, s0 + 8))]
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
        if not plain and a not in PSY_HIT and psy_fu(st):
            return ev + psy_follow(st, *psy_fu(st))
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


def trace(st, upto=None):
    """The per-frame log the explorer's scene and the results need: each side's state, attack
    and position, and Psylocke's and Captain's (an assist's hits are told apart by who is out)"""
    def chk(rr):
        o = W.observe(rr)
        if not o or o.get('f1') is None:
            return rr.true(False, 'frame 1', 'seen', None)
        keys = ['r_r1', 'r_act', 'r_hp', 'r_x', 'r_y', 'm_act', 'm_atk', 'm_r1', 'm_x', 'm_y', 'p_be', 'p_act', 'p_x',
                'c_be', 'c_act', 'c_x', 'c_hp', 'c_r1', 'stop', 'bg']
        fa = T2.frames(o['log'], o['f1'], upto or T2.WINDOW)
        rows = [[f] + [round(fa[f][k], 1) if isinstance(fa[f].get(k), float) else fa[f].get(k) for k in keys]
                for f in sorted(fa) if -2 <= f <= (upto or T2.WINDOW)]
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
        for r in row_ryus(st, m):
            title = f'hit2: {st} {m} vs {r}'

            def body(s, st=st, m=m, r=r, title=title):
                watch_who(s)
                if SIM:
                    s.watch('sim', **ST.fields(s))
                # (the snapback's happy birthday: played and traced on through its flight)
                win = SNAP_WINDOW if m == 'psy' and psy_snap(st) else None
                T2.play(s, st, hmag(m, st, dk=HB_AT.get((st, m), 0)), hryu(r, st, m), W.slug(title),
                        after_cp=bar1 if m in HB_MAG or (m == 'psy' and psy_snap(st)) else None, window=win or T2.WINDOW)
                if SIM:
                    s.unwatch('sim')
                s.check('the second step, measured', T2.judge(st, m, r))
                s.check('trace', trace(st, win))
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

# the follow-up probes (PSY_FU's measurements)
SJ_AT = (5, 6, 7, 8, 9, 10, 11, 12)                # the probes: LK this many frames after he is free
DASH_AT = (4, 8, 12, 16, 20, 24, 28, 32, 36, 40)   # cr.LK this many frames after the dash's start
DASH_WAIT = (16, 20, 24, 28, 32, 36)                # after his own A1 setup: the dash waits for Ryu


# where her blade hits Ryu and Captain Commando both (the happy birthday: the close setups with his
# call), Magneto snaps out instead of the super jump: the snapback cancels the cr.MK and hits the
# two together after its hyper freeze. It starts the frame after her last blade hit, k frames before
# his free frame (measured, 'snp probe': on 38 after the meaty and the slp, her last hit on 37, on 43
# after the late, 42, on 53 after the cross-up tri-jump, 52). Started a frame later it hits Ryu alone
# after the late, two later after the meaty and the slp; a frame later after the tri-jump it misses
SNAP_K = {'meaty': -19, 'slp': -19, 'late': -19, 'tjx': -21}
SNAP_WINDOW = 130   # its cells are played and traced to here: the launch after the cross-up's hit on 110


def psy_snap(st):
    """the psy row's follow-up is the snapback: a happy birthday from her blade"""
    fu = None if st in NO_PSY_FU else PSY_FU.get(HIT_STATES[st][0])
    return bool(fu) and fu[0] == 'sj' and T2.CALLED(st)


def psy_fu(st):
    """the state's follow-up after Psylocke's launch, (kind, k, wait), or None"""
    if psy_snap(st):
        return ('snap', SNAP_K[HIT_STATES[st][0]], 0)
    return None if st in NO_PSY_FU else PSY_FU.get(HIT_STATES[st][0])


def psy_free(st):
    """Magneto's first free frame on the ground with Ryu in the air from Psylocke's blade"""
    a = HIT_STATES[st][0]
    return ground(st) if a in PSY_HIT else PSY_FREE[a]


def psy_follow(st, kind, k, wait=0):
    """the follow-up's inputs from Magneto's free frame (after waiting): kind 'sj' (let go, ↓ ↗,
    LK on k), 'dash' (→ →, ↓+LK on k) or 'snap' (the snapback from k); then a crouch guard"""
    mf = psy_free(st) + wait
    if kind == 'snap':
        # the snapback (↓↘→ + A1, a bar), tried three times from k frames after he is free (k < 0: a
        # hyper cancel of the cr.MK)
        return [(f, 2, 'seq', SNAP) for f in (mf + k, mf + k + 4, mf + k + 8)] + [(mf + k + 70, 2, 'thold', 1)]
    if kind == 'sj':
        ev = [(mf - 6, 2, 'release'), (mf, 2, 'seq', [(2, [], 2), (9, [], 3), (5, [], 1)]), (mf + k, 2, 'seq', T2.tap(5, 'LK'))]
    else:
        ev = [(mf - 1, 2, 'seq', [(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)]), (mf + k, 2, 'seq', [(2, ['LK'], 2), (5, [], 1)])]
    return ev + [(mf + max(k, 30) + 30, 2, 'thold', 1)]


PSY_PROBE = ('meaty_lo', 'slp_hi', 'late_lo', 'tjf_cr', 'tjx_cr', 'dashpsy_cr', 'dashpsy_hi',
             'meaty_lo+call', 'tjf_cr+call', 'tjx_cr+call')
PROBES = [(st, kind, k, 0) for st in PSY_PROBE for kind, ks in (('sj', SJ_AT), ('dash', DASH_AT)) for k in ks]
# the snapback after the A1 chain where the blade hits Ryu and Captain both (the happy birthday)
for st in ('meaty_lo+call', 'slp_hi+call', 'late_lo+call', 'tjx_cr+call'):
    for k in (-30, -26, -22, -21, -20, -19, -18, -17, -14, -10, -6, -2, 2):
        title = f'snp probe: {st} @{k} vs cg'

        def sbody(s, st=st, k=k, title=title):
            watch_who(s)
            ev = hmag('psy', st, plain=True)[:-1] + psy_follow(st, 'snap', k)
            T2.play(s, st, ev, hryu('cg', st), W.slug(title), after_cp=bar1)
            s.check('trace', trace(st))

        test('wakeup_hit', title, features=[], timeout=2400, **players(st))(sbody)
# the launcher's confirm as the infinite's setup: ↑ held through the cr.HP's hit stop, j.HK on k,
# the air dash ↘ (LP+HP) d frames later
for k in (17, 18, 19, 20, 22):
    for d in (4, 6, 8, 10, 12, 14):
        title = f'hk probe: crhp_hi +{k} ad{d} vs cg'

        def kbody(s, k=k, d=d, title=title):
            watch_who(s)
            ev = [(2, 2, 'hold', 8), (k, 2, 'seq', [(8, ['HK'], 2), (8, [], 1)]),
                  (k + d, 2, 'seq', [(3, ['LP', 'HP'], 2), (3, [], 2), (5, [], 1)]), (k + d + 8, 2, 'release')]
            T2.play(s, 'crhp_hi', ev, hryu('cg', 'crhp_hi'), W.slug(title))
            s.check('trace', trace('crhp_hi'))

        test('wakeup_hit', title, features=[], timeout=2400, **players('crhp_hi'))(kbody)
for st, kind, k, wait in PROBES:
    title = f'pfu probe: {st} {kind}{f"@{wait}" if wait else ""} +{k} vs cg'

    def fbody(s, st=st, kind=kind, k=k, wait=wait, title=title):
        watch_who(s)
        a = HIT_STATES[st][0]
        chain = [] if a in PSY_HIT else hmag('psy', st, plain=True)[:-1]
        T2.play(s, st, chain + psy_follow(st, kind, k, wait), hryu('cg', st), W.slug(title))
        s.check('trace', trace(st))

    test('wakeup_hit', title, features=['true_reversal'] if TR[st] else [], timeout=2400, **players(st))(fbody)

# the free frames: Magneto waits (crouch guard) after the hit, Ryu stand-guards
for st in HIT_STATES:
    title = f'hit2 probe: {st} wait vs sg'

    def pbody(s, st=st, title=title):
        T2.play(s, st, hmag('wait', st), T2.ryu2('sg', st), W.slug(title))
        s.check('measured', T2.judge(st, 'wait', 'sg'))
        s.check('trace', trace(st))

    test('wakeup_hit', title, features=['true_reversal'] if TR[st] else [], timeout=2400, **players(st))(pbody)


# --- probe: when the j.HK in the air (AIR_ROWS) reaches Magneto
for k in (50, 52, 54, 56, 58):
    title = f'air probe: crhp_hi shimmy jhk @{k}'

    def body(s, k=k, title=title):
        watch_who(s)
        T2.play(s, 'crhp_hi', hmag('shimmy', 'crhp_hi'), air_ryu('jhk', 'crhp_hi', 'shimmy', k), W.slug(title))
        s.check('the second step, measured', T2.judge('crhp_hi', 'shimmy', 'jhk'))

    test('hit2probe', title, features=[], **dict(p1=W.P1, p2=W.P2), timeout=2400)(body)


