import os
"""Ryu calls Captain Commando as an assist on waking up, against Magneto (probes).

An assist call (pl_com.c partner_ck): the press starts a 16-frame counter, and on a later
frame with the button still held the call goes through, unless the caller is lying down
(STANCE_DOWN) or in a super jump. act_get_up_rise sets the standing stance, so a press in
the get-up's last frames may carry into frame 1.

  python tools/autotest/run.py --file wakeup_assist -k "assist probe"

The probes: which move each of Captain Commando's assist types (:a, :b, :g) is, and on
which frame the assist comes out for an A1 press on frames -16 to 2 of the get-up.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import dsl  # noqa: E402
from dsl import test  # noqa: E402

_n = len(dsl.REGISTRY)
import test_wakeup as W  # noqa: E402
del dsl.REGISTRY[_n:]

CAP = 2                      # side 1's first assist's struct slot
SP_ID = 0x1E9                # special id (the move being started)


def watch_cap(s):
    s.watch('cap', c_be=s.c[CAP].be, c_act=s.c[CAP].act, c_sp=W.pt(s, CAP, SP_ID), c_x=s.c[CAP].x,
            c_y=s.c[CAP].y, c_r1=W.pt(s, CAP, W.R1), c_hp=s.c[CAP].health, r_act=s.c[W.RYU].act, r_r1=W.pt(s, W.RYU, W.R1),
            c_hs=s.c[CAP].hitstop, m_hs=s.c[W.MAG].hitstop, m_act=s.c[W.MAG].act)


def show(s_name):
    def chk(r):
        o = W.observe(r)
        f1 = o.get('f1') if o else None
        rows = [(v, d) for v, _, d in r.watches.get('cap', [])]
        if f1 is None:
            return r.true(False, 'frame 1', 'seen', None)
        first = next((v for v, d in rows if d['c_be']), None)
        r.say(f"assist in on frame {None if first is None else first - f1 + 1}")
        seen = []
        for v, d in rows:
            f = v - f1 + 1
            if -20 <= f <= 80 and d['c_be']:
                seen.append(f"{f}:act{d['c_act']} sp{d['c_sp']} y{d['c_y']:.0f}")
        r.say('assist: ' + ' '.join(seen[:40]))
        return r.true(first is not None, 'the assist came in', 'yes', first)
    return chk


for typ in ('a', 'b', 'g'):
    for k in (-16, -12, -8, -6, -4, -3, -2, -1, 0, 1, 2):
        if typ != 'g' and k not in (-4, 1):
            continue
        title = f'assist probe: type {typ} press {k}'

        def body(s, typ=typ, k=k, title=title):
            watch_cap(s)
            # Magneto waits (bait: he holds back, out of reach); Ryu presses A1 once on frame k
            _, mev = W.magneto('bait')
            W.setup(s, 'bait', 'cg', mag_ev=mev,
                    follow=[(k, 1, 'seq', [(5, ['A1'], 3), (5, [], 1)])], cell_id=W.slug(title))
            s.check('assist', show(title))

        test('wakeup_assist', title, features=[], p1=f'ryu+captain_commando:{typ}+akuma', p2=W.P2,
             timeout=2400)(body)


# --- the cells: Ryu calls Captain Commando (Captain Corridor, :b) while guarding -------------
# A1 pressed on frame -4 (buffered: he flies in on frame 1 and starts the Corridor on 23),
# with ↙ (crouch guard) or ← (stand guard) held from -10 as the matrix's guard rows do.
# Magneto plays his setup, then guards crouching (tracked), as the matrix's cells do after
# his part: the cell shows what the assist does to him.
ASSIST = 'b'
ATTACKS = ['meaty', 'crhp', 'slp', 'tjf', 'tjx', 'thr4', 'bait', 'dashpsy', 'late', 'thr1']
GUARDS = {'acg': ('cg', 'crouch guard'), 'asg': ('sg', 'stand guard')}


def judge_cell(a, d):
    def chk(r):
        o = W.observe(r)
        if not o or o.get('f1') is None:
            return r.true(False, 'frame 1', 'seen', None)
        f1 = o['f1']
        rows = [(v, x) for v, _, x in r.watches.get('cap', [])]
        cap_in = next((v - f1 + 1 for v, x in rows if x['c_be']), None)
        cap_hit = next((v - f1 + 1 for v, x in rows if x['c_r1'] == W.PL_DAMAGE), None)
        corridor = next((v - f1 + 1 for v, x in rows if x['c_act'] == W.ACT_SPECIAL), None)
        ev = dict((k, f) for f, k in o['events'])
        # the Corridor's contact: its hit stop on Captain (HIT_OWNER) and on Magneto starting together
        # after it starts, a hit inside a combo too (Magneto's mag_hit event only sees a hit from free)
        prev, cor_at, cor_guard = None, None, None
        for v, x in rows:
            if corridor is not None and v - f1 + 1 >= corridor and x['c_hs'] and x['m_hs'] and not (prev and prev['c_hs']):
                cor_at, cor_guard = v - f1 + 1, x['m_act'] == W.ACT_GUARD
                break
            prev = x
        rec = {'a': a, 'd': d, 'events': o['events'], 'damage': o.get('damage'), 'cap_in': cap_in,
               'corridor': corridor, 'cap_hit': cap_hit, 'gap0': round(o['gap0'], 1),
               'cor_at': cor_at, 'cor_guard': cor_guard}
        r.say(f"events: {o['events']}; damage {o.get('damage')}; captain in {cap_in}, corridor {corridor}, hit {cap_hit}")
        r.say('RESULT ' + __import__('json').dumps(rec))
        r.say('captain: ' + ' '.join(f"{v - f1 + 1}:be{x['c_be']} act{x['c_act']} r1{x['c_r1']} y{x['c_y']:.0f}"
                                     for v, x in rows if -5 <= v - f1 + 1 <= 60)[:900])
        if os.environ.get('ASSIST_DBG'):
            cx = {v - f1 + 1: x['c_x'] for v, x in rows}
            r.say('trace: ' + ' '.join(f"{v - f1 + 1}:m{d.get('m_act')} r{d.get('r_act')} mx{d.get('m_x', 0):.0f} rx{d.get('r_x', 0):.0f} cx{cx.get(v - f1 + 1, 0):.0f}"
                                       for v, d in o['log'] if 0 <= v - f1 + 1 <= 40))
        good, why = W.setup_ok(r, o, a)
        return r.true(good, 'the setup (else the result does not count)', 'as planned', why or 'ok')
    return chk


for a in ATTACKS:
    for d, (g, gname) in GUARDS.items():
        title = f'assist: {d} vs {a}'

        def cbody(s, a=a, d=d, g=g, title=title):
            watch_cap(s)
            _, mev = W.magneto(a)
            # Magneto plays the guard row's own follow-up where it has one (test_wakeup.CONSEQ:
            # the low he goes for after a blocked tri-jump, say), else he guards
            conseq = W.CONSEQ.get((g, a, False))
            if conseq and conseq[0] == 'M':
                follow = list(conseq[2])
            else:
                last = max(e[0] for e in mev)
                follow = [(max(20, last + 2), 2, 'hold', 1)]
            W.setup(s, a, g, mag_ev=mev, follow=follow + [(-4, 1, 'seq', [(5, ['A1'], 3), (5, [], 1)])],
                    cell_id=W.slug(title))
            s.check('measured', judge_cell(a, d))

        test('wakeup_assist', title, features=[], p1=f'ryu+captain_commando:{ASSIST}+akuma', p2=W.P2,
             timeout=2400)(cbody)


# --- every defence with the call: A1 on frames -12 and -11 (Captain in on frame 1), clear of the
# defences' own inputs (the Shoryuken's motion starts on -8, the mash on -4) -------------------
CALL = W.CALL                 # A1 on -12 and -11, clear of True Reversals' last 10 frames
DEFENCES = ['sg', 'cg', 'xg', 'ub', 'nj', 'fj', 'cnj', 'cfj', 'tech', 'pb', 'srk', 'mash', 'roll']

for tr in (False, True):
    for d in DEFENCES:
        if tr and d != 'srk':
            continue
        for a in ATTACKS:
            title = f'call: {d} vs {a}' + (' (True Reversals)' if tr else '')

            def kbody(s, a=a, d=d, tr=tr, title=title):
                watch_cap(s)
                _, mev = W.magneto(a)
                conseq = W.CONSEQ.get((d, a, tr))
                if conseq and conseq[0] == 'M':
                    follow = list(conseq[2])
                else:
                    last = max(e[0] for e in mev)
                    follow = [(max(20, last + 2), 2, 'hold', 1)]
                W.setup(s, a, 'srk_f2' if d == 'srk' and not tr else d, follow=follow + CALL,
                        cell_id=W.slug(title))
                s.check('measured', judge_cell(a, d))

            test('wakeup_assist', title, features=['true_reversal'] if tr else [],
                 p1=f'ryu+captain_commando:{ASSIST}+akuma', p2=W.P2, timeout=2400)(kbody)


# --- Magneto against the call (probes): hit Captain Commando as an assist, or snap Ryu out -------
# Ryu guards the meaty cr.LK (or stand-guards it and is hit, for the snapback) and calls (CALL).
# Magneto has 3 bars. Each probe writes its whole per-frame log to build/kill/<title>.txt
# (explorer frames; the super flashes stop the game while the frames keep counting).
#
#   python tools/autotest/run.py --file wakeup_assist -k "kill probe" --jobs 3
AKU = 4                      # side 1's second assist's struct slot
GAME_STOP = 0x8C2895F0 + 6   # vs_sys_work.game_stop
BE_CNT0 = 0x8C2895F0 + 0x34  # vs_sys_work.be_cnt[0]: side 1's players in the fight
KILL_DIR = HERE.parent.parent / 'build' / 'kill'


def qcf(f, btns, hold=2):
    """↓↘→ + buttons from frame f: the buttons on f + 4"""
    return [(f, 2, 'seq', [(2, [], 2), (3, [], 2), (6, list(btns), hold), (5, [], 1)])]


def btn(f, b, d=5, n=2):
    """a normal: direction d (2 = crouching) held a frame before and with the button, pressed on f"""
    return [(f - 1, 2, 'seq', [(d, [], 1), (d, [b], n), (d, [], 1)])]


def dash(f):
    return [(f, 2, 'seq', [(6, [], 1), (5, [], 1), (6, [], 3), (5, [], 1)])]


def guard(f, d=1):
    return [(f, 2, 'hold', d)]


def watch_kill(s):
    c = s.c
    f = lambda slot, off, t='u8': W.pt(s, slot, off, t)
    s.watch('k',
            r_be=c[W.RYU].be, r_act=c[W.RYU].act, r_r1=f(W.RYU, W.R1), r_hp=c[W.RYU].health,
            r_x=c[W.RYU].x, r_y=c[W.RYU].y, r_tn=f(W.RYU, 0x411), r_dm=f(W.RYU, 0x233),
            r_disp=f(W.RYU, 0x12C, 's8'), r_gt=c[W.RYU].guard_timer, r_hs=f(W.RYU, 0x1A0, 's8'),
            m_act=c[W.MAG].act, m_r1=f(W.MAG, W.R1), m_hp=c[W.MAG].health, m_x=c[W.MAG].x,
            m_y=c[W.MAG].y, m_sp=f(W.MAG, SP_ID), m_ch=f(W.MAG, 0x158), m_grp=f(W.MAG, 0x159),
            m_gt=c[W.MAG].guard_timer, m_hs=f(W.MAG, 0x1A0, 's8'), m_hstop=f(W.MAG, 0x248), m_af=c[W.MAG].atck_flag,
            c_be=c[CAP].be, c_act=c[CAP].act, c_r1=f(CAP, W.R1), c_hp=c[CAP].health, c_x=c[CAP].x,
            c_y=c[CAP].y, c_tn=f(CAP, 0x411), c_ct=f(CAP, 0x256), c_disp=f(CAP, 0x12C, 's8'),
            c_ch=f(CAP, 0x158), c_hs=f(CAP, 0x1A0, 's8'),
            a_be=c[AKU].be, a_act=c[AKU].act, a_r1=f(AKU, W.R1), a_hp=c[AKU].health, a_x=c[AKU].x,
            a_y=c[AKU].y, a_tn=f(AKU, 0x411),
            bars=s.bars(1), gstop=f'u8({GAME_STOP:#x})', becnt=f'u8({BE_CNT0:#x})')


def kill_check(title):
    def chk(r):
        o = W.observe(r)
        if not o or o.get('f1') is None:
            return r.true(False, 'frame 1', 'seen', None)
        f1 = o['f1']
        rows = [(v - f1 + 1, g, x) for v, g, x in r.watches.get('k', [])]
        KILL_DIR.mkdir(parents=True, exist_ok=True)
        with open(KILL_DIR / (W.slug(title) + '.txt'), 'w', encoding='utf-8') as fh:
            for fr, g, x in rows:
                if fr >= -3:
                    fh.write(f'{fr} g{g} ' + ' '.join(f'{k}={round(v, 1) if isinstance(v, float) else v}'
                                                       for k, v in x.items()) + '\n')
        rows = [(fr, x) for fr, g, x in rows if fr >= -1]

        def drops(key, who_r1=None):
            out, prev = [], None
            for fr, x in rows:
                if prev is not None and x[key] < prev:
                    out.append((fr, prev - x[key]))
                prev = x[key]
            return out

        first = lambda pred, after=-99: next((fr for fr, x in rows if fr >= after and pred(x)), None)
        free = lambda p: lambda x: x[p + 'r1'] == 0 and (x[p + 'act'] in W.FREE_ACTS or (x[p + 'act'] == W.ACT_GUARD and x[p + 'gt'] == 0))
        cap_in = first(lambda x: x['c_be'] == 1)
        cap_hit = first(lambda x: x['c_r1'] == W.PL_DAMAGE)
        ryu_out = first(lambda x: x['r_be'] == 0)
        # Magneto's last attack (normal, special or hyper) before Captain is hit or leaves
        ref = cap_hit or first(lambda x: x['m_gt'] > 0 or x['m_r1'] == W.PL_DAMAGE, 2) or 1
        mag_att = max((fr for fr, x in rows if fr <= ref and x['m_act'] in (W.ACT_NML, W.ACT_SPECIAL, 0x1D)), default=None)
        inc = None
        if ryu_out:
            k = 'a_' if first(lambda x: x['a_be'] == 1, ryu_out) == ryu_out else 'c_'
            inc = {'who': 'akuma' if k == 'a_' else 'captain', 'in': ryu_out,
                   'land': first(lambda x: x[k + 'act'] == 4, ryu_out),
                   'hit': first(lambda x: x[k + 'r1'] == W.PL_DAMAGE, ryu_out)}
        rec = {'t': title, 'events': [e for e in o['events'] if e[0] <= 400],
               'cap_hit': cap_hit, 'cap_drops': drops('c_hp'),
               'cap_hp_min': min((x['c_hp'] for _, x in rows), default=None),
               'corridor': first(lambda x: x['c_act'] == W.ACT_SPECIAL),
               'cap_leaves': first(lambda x: x['c_act'] == 28 and x['c_ct'] == 2, (cap_in or 0) + 2),
               'cap_gone': first(lambda x: x['c_be'] == 0, (cap_in or 0) + 1),
               'ryu_drops': [d for d in drops('r_hp') if d[1] > 0], 'mag_drops': drops('m_hp'),
               'flash': [fr for fr, x in rows if x['m_hstop'] or x['gstop']][:1],
               'mag_free': first(free('m_'), (mag_att or 0) + 1) if mag_att else None,
               'ryu_free': first(free('r_'), max(2, (cap_hit or 0))),
               'ryu_out': ryu_out, 'incoming': inc}
        r.say('RESULT ' + __import__('json').dumps(rec))
        return r.true(True, 'measured', '-', '-')
    return chk


def hcf(f, btns):
    """←↙↓↘→ + buttons from frame f (the EM Disruptor): the buttons on f + 4"""
    return [(f, 2, 'seq', [(4, [], 1), (1, [], 1), (2, [], 1), (3, [], 1), (6, list(btns), 2), (5, [], 1)])]


# name: (Magneto's setup, Ryu's guard, Magneto's events after it, the last frame logged, side 1's
# team, Ryu keeps guarding to the end). Ryu's guard is held again on 80 and 141 (setup() lets go of
# it at the cell's end); without it the port is left neutral after the cell's end (the snapback's
# incoming partner gets no input).
TEAM = f'ryu+captain_commando:{ASSIST}+akuma'
KILL = {
    # K1: hit Captain as he lands (23) and starts the Corridor (active 37). Magneto's meaty cr.LK
    # is blocked on 1; he is in it until 23 and free on 24
    'base': ('meaty', 'cg', [], 140),
    'crlk 24': ('meaty', 'cg', btn(24, 'LK', 2) + guard(70), 140),           # cr.LK, cr.MK (chain)
    'crhp 24': ('meaty', 'cg', btn(24, 'HP', 2) + guard(80), 140),           # cr.LK, cr.HP (chain)
    'crhp 24 sj': ('meaty', 'cg', btn(24, 'HP', 2) + [(34, 2, 'hold', 9), (48, 2, 'release')]
                   + btn(50, 'LK') + btn(54, 'LK') + btn(58, 'HK') + guard(110), 140),
    'shp 24': ('meaty', 'cg', btn(24, 'HP') + guard(45), 140),
    'shk 24': ('meaty', 'cg', btn(24, 'HK') + guard(45), 140),
    'crhk 24': ('meaty', 'cg', btn(24, 'HK', 2) + guard(45), 140),
    'emd 20': ('meaty', 'cg', hcf(20, ['LP']) + guard(60), 140),
    'shock 10': ('meaty', 'cg', qcf(10, ['LP', 'HP']) + guard(200), 220),   # buttons on 14
    'shock 13': ('meaty', 'cg', qcf(13, ['LP', 'HP']) + guard(200), 220),   # 17
    'shock 15': ('meaty', 'cg', qcf(15, ['LP', 'HP']) + guard(200), 220),   # 19
    'shock 20': ('meaty', 'cg', qcf(20, ['LP', 'HP']) + guard(200), 220),   # 24
    # K4: Magneto walks back, blocks the Corridor on 37
    'bait': ('bait', 'cg', [], 200),
    'bait emd 68': ('bait', 'cg', hcf(64, ['LP']) + guard(110), 200),
    'bait dash crhp': ('bait', 'cg', dash(68) + btn(80, 'HP', 2) + guard(130), 200),
    'bait shock 68': ('bait', 'cg', qcf(64, ['LP', 'HP']) + guard(260), 300),
    # K3: the snapback (Ryu stand-guards the meaty cr.LK, is hit, and it cancels into the snapback)
    'snap cg 1': ('meaty', 'cg', qcf(1, ['A1']), 160),
    'snap sg 1': ('meaty', 'sg', qcf(1, ['A1']), 300, TEAM, False),
    'snap a2 sg 1': ('meaty', 'sg', qcf(1, ['A2']), 300, TEAM, False),
    'snap sg 1 crlk 101': ('meaty', 'sg', qcf(1, ['A1']) + btn(101, 'LK', 2), 300, TEAM, False),
    'snap sg 1 shock 100': ('meaty', 'sg', qcf(1, ['A1']) + qcf(96, ['LP', 'HP']), 360, TEAM, False),
    'snap walk crhp 200': ('meaty', 'sg', qcf(1, ['A1']) + [(101, 2, 'hold', 6), (160, 2, 'release')]
                           + btn(200, 'HP', 2), 300, TEAM, False),
    'snap walk crhp 200 hb': ('meaty', 'sg', qcf(1, ['A1']) + [(101, 2, 'hold', 6), (160, 2, 'release')]
                              + btn(200, 'HP', 2), 300, TEAM, True),   # the incoming Captain holds back
    'snap a2 walk crhp 200': ('meaty', 'sg', qcf(1, ['A2']) + [(101, 2, 'hold', 6), (160, 2, 'release')]
                              + btn(200, 'HP', 2), 300, TEAM, False),
    'snap emd 200': ('meaty', 'sg', qcf(1, ['A1']) + hcf(196, ['LP']), 300, TEAM, False),
    'snap shock 175': ('meaty', 'sg', qcf(1, ['A1']) + qcf(171, ['LP', 'HP']), 400, TEAM, False),
}
for name, (a, d, ev, end, *more) in KILL.items():
    team, keep = (more + [TEAM, True][len(more):])[:2]
    title = f'kill probe: {name}'
    hold = W.ryu(d)[0][3]
    # setup() logs to 60 frames past the last input (at most 140): wait out the rest
    evs = W.magneto(a)[1] + [e for e in W.ryu(d) if e[2] != 'release'] + CALL + ev + [(80, 1, 'hold', hold)]
    extra = max(0, end - min(W.WINDOW, max(e[0] for e in evs) + 60))

    def pbody(s, a=a, d=d, ev=ev, extra=extra, title=title, hold=hold, keep=keep):
        watch_kill(s)
        keep_ev = [(80, 1, 'hold', hold), (W.WINDOW + 1, 1, 'hold', hold)] if keep else []
        W.setup(s, a, d, follow=CALL + ev + keep_ev, cell_id=W.slug(title), after_cp=lambda s: s.meter(1, bars=3))
        if extra:
            s.pin(W.SPEED_RATE, 8, 0)
            s.wait(extra)
            s.unpin(W.SPEED_RATE)
        s.check('measured', kill_check(title))

    test('wakeup_assist', title, features=[], p1=team, p2=W.P2, timeout=3000)(pbody)
