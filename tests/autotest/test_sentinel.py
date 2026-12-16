"""Sentinel's wake-up options against Magneto, played in the game: one test per cell of
sentinel_matrix.json (written by sentinel_matrix.ts from web/src/design/sentinel.ts), to the
standard of test_wakeup.py (Magneto against Ryu).

Magneto is side 1 (he wakes up), Sentinel side 2 with Psylocke (alpha, the Psy-Blade) second.
Each test:
  1. Sentinel's sweep (cr.HK) knocks Magneto down; the game is saved there (s.checkpoint), so
     the knockdown plays once a session.
  2. The anchor is a game event: the frame Magneto's get-up starts (act 0x11; after this sweep he
     rises straight from the hit, no lying down). Frame 1, his first free frame, is CAL frames on.
  3. speed_rate is pinned to 0, so each vblank is one game frame; an input shows LAG frames on.
  4. Both points, Sentinel's armour count and Psylocke are logged; the checks find frame 1 and
     compare what happened with the cell's verdict and frame.
  5. The setup must have happened (the spacing at the get-up and on frame 0, Sentinel free before
     his first press, his attack out, airborne for the flight setups, Psylocke in for the assist),
     or the cell fails as "does not count".
  6. Where a side comes out ahead without a hit, it acts on it: the follow-up is chosen at run time
     by the runner's s.punish (act_out), from every plain normal in that side's data (the all-pairs
     tables, tests/autotest/wakeup/sentinel.json), and it must land.

SENTINEL_NOFOLLOW=1 plays the first exchange only (wakeup_results.py --first).
Run:  run.py --file sentinel
"""
import json
import os
import re
from pathlib import Path

from dsl import test, VS

HERE = Path(__file__).resolve().parent
MATRIX = json.loads((HERE / 'sentinel_matrix.json').read_text(encoding='utf-8'))
TABLES = json.loads((HERE / 'wakeup' / 'sentinel.json').read_text(encoding='utf-8'))['punish']

P1 = 'magneto+ryu+ken'
P2 = 'sentinel+psylocke+storm'          # Psylocke's assist type: alpha (the default), the Psy-Blade
MAG, SEN, PSY = 0, 1, 3                 # slots: side 1 point (wakes up), side 2 point, side 2's 2nd
SPEED_RATE = VS + 0x30
GAME_TIMER = 0x8C26825C                 # game_timer0: its parity picks which side moves first
U = 5 / 3                               # game x units per sprite dot

R1, GUARD_BACK = 0x005, 0x1DD
ARMOR_CNT, ARMOR_HIT, FLYING = 0x280, 0x281, 0x201
ACT_GET_UP, ACT_GUARD, ACT_NML, ACT_SPECIAL, ACT_ESCAPE = 0x11, 0x12, 0x14, 0x15, 0x1F
FLY_IDLE = 0x18
PL_CAUGHT, PL_DAMAGE = 2, 3
FREE_ACTS = (0x00, 0x01, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0E)
LAG = 2                                 # an input shows in the game 2 frames on (test_wakeup.py, measured)
CAL = 30                                # the get-up start to frame 1 (measured: Magneto's get-up is 29 frames)
WINDOW = 140
FREE = -20                              # Sentinel's first free frame after his sweep (measured)
KD_GAP = 120                            # units between them for the knockdown sweep
NOFOLLOW = os.environ.get('SENTINEL_NOFOLLOW') == '1'


def press(*b, n=2):
    return [(5, list(b), n)]


def mash(btns, first, last, every=2, port=1):
    return [(f, port, 'seq', press(*btns, n=1)) for f in range(first, last + 1, every)]


# down, down-back, back + LK+HK: the flight, Sentinel's or Magneto's (both kicks: com_fly's
# COM_ALL_SW). The kicks land 3 frames after the motion starts.
FLY = [(2, [], 1), (1, [], 1), (4, [], 1), (4, ['LK', 'HK'], 2), (5, [], 1)]
LOW = [(2, ['LK'], 3), (2, [], 1)]
UNFLY_OFF = int(os.environ.get('UNFLY_OFF', '-2'))
UNFLY_LOW = int(os.environ.get('UNFLY_LOW', '12'))     # he lands on 11; a press on the landing frame is lost


def sentinel(a):
    """-> [events] for Sentinel (port 2), frames as the matrix counts them (Magneto's frame 1)."""
    walk = [(-20, 2, 'hold', 6), (-9, 2, 'release')]      # 11 frames forward: 290 -> 250 units
    if a == 'sweep':
        # down on -20, HK on -19 (a press on -20 itself is lost: measured)
        return [(-20, 2, 'seq', [(2, [], 1), (2, ['HK'], 3), (2, [], 1)]), (-15, 2, 'hold', 1), (WINDOW, 2, 'release')]
    if a == 'slp':
        return walk + [(-8, 2, 'seq', press('LP'))]
    if a == 'late':
        return walk + [(5, 2, 'seq', press('LP'))]
    if a == 'shk':
        return [(-13, 2, 'seq', press('HK'))]
    if a == 'flk':
        return [(-23, 2, 'seq', FLY), (-12, 2, 'seq', press('LK', n=1)), (-4, 2, 'seq', press('LK'))]
    if a == 'fhk':
        return [(-23, 2, 'seq', FLY), (-12, 2, 'seq', press('HK', n=1)), (-9, 2, 'seq', press('HK'))]
    if a == 'unfly':
        # the take-off cut on -12, forward through the air, the flight command again (its kicks
        # 3 frames after UNFLY_OFF) and the cr.LK pressed as he lands (UNFLY_LOW)
        return [(-23, 2, 'seq', FLY), (-12, 2, 'seq', press('LK', n=1)), (-11, 2, 'hold', 6),
                (UNFLY_OFF, 2, 'release'), (UNFLY_OFF, 2, 'seq', FLY), (UNFLY_LOW, 2, 'seq', LOW)]
    if a == 'bait':
        return [(-20, 2, 'hold', 1), (WINDOW, 2, 'release')]
    if a == 'psy':
        return [(-20, 2, 'seq', press('A1')), (-18, 2, 'hold', 4), (40, 2, 'release')]
    raise KeyError(a)


def magneto(d):
    """-> [events] for Magneto (port 1)."""
    held = {'sg': 4, 'cg': 1, 'xg': 6, 'ub': 7, 'nj': 8, 'fj': 9}
    if d in held:
        return [(-10, 1, 'hold', held[d]), (WINDOW, 1, 'release')]
    if d == 'tech':
        return [(-10, 1, 'hold', 6)] + mash(['HP'], 5, 29) + [(30, 1, 'hold', 4), (WINDOW, 1, 'release')]
    if d == 'pb':
        return [(-10, 1, 'hold', 1)] + mash(['LP', 'HP'], 1, 29) + [(WINDOW, 1, 'release')]
    if d == 'mash':
        return [(-10, 1, 'hold', 2)] + mash(['LK'], -4, 30) + [(WINDOW, 1, 'release')]
    if d == 'fly':
        # the motion in the get-up's last frames, the kicks on -3; then back held (a guard, when
        # the press is refused)
        return [(-6, 1, 'seq', FLY), (-1, 1, 'hold', 4), (WINDOW, 1, 'release')]
    if d == 'hyp':
        # down, down-forward, forward + LP+HP, the buttons on -3; then forward held
        return [(-6, 1, 'seq', [(2, [], 1), (3, [], 1), (6, [], 1), (6, ['LP', 'HP'], 2), (6, [], 1)]),
                (-1, 1, 'hold', 6), (WINDOW, 1, 'release')]
    raise KeyError(d)


def pt(s, slot, off, typ='u8'):
    return s.c[slot].field(off, typ)


def emit(s, events, window=WINDOW):
    """The events in frame order, with waits between: frame f happens CAL + f - 1 - LAG
    vblanks after the anchor. Ends about `window` frames after frame 1."""
    cur = 0
    for f, port, op, *rest in sorted(events, key=lambda e: e[0]):
        t = max(0, CAL + f - 1 - LAG)
        if t > cur:
            s.wait(t - cur)
            cur = t
        pad = s.p1 if port == 1 else s.p2
        if op == 'seq':
            pad.seq(rest[0], wait=False)
        elif op == 'hold':
            pad.hold(rest[0])
        elif op == 'release':
            pad.release()
    end = CAL + window - 1 - LAG
    if end > cur:
        s.wait(end - cur)


def knockdown(s):
    """Sentinel's cr.HK on Magneto."""
    s.place(-KD_GAP / 2, KD_GAP / 2)
    s.wait(10)
    # pl_list_set moves side game_timer0 & 1 first, and the order swaps every frame: line it up
    s.until(f'u32({GAME_TIMER:#x}) % 2 == 0', 5, 'the move order')
    s.p2.seq([(2, [], 2), (2, ['HK'], 3), (5, [], 1)])
    s.until(f'{pt(s, MAG, R1)}=={PL_DAMAGE}', 40, 'the sweep connects')


def free_expr(s, slot):
    c = s.c[slot]
    acts = ' or '.join(f'{c.act}=={a}' for a in FREE_ACTS + ((FLY_IDLE,) if slot == SEN else ()))
    return (f'({pt(s, slot, R1)}==0 and ({acts} or '
            f'({c.act}=={ACT_GUARD} and {c.guard_timer}==0)))')


BEATS = {'low': ['stand'], 'overhead': ['crouch']}


def act_out(s, plan):
    """The gainer's follow-up, chosen at run time by the runner's s.punish (as test_wakeup_all.py's
    act_out): he guards through his own guard stun, lets go, and on his first frame that can start
    a move the runner takes the soonest normal in his data that reaches the loser's stance, gets
    through his guard and is active before the deadline (walking in first if it must). None fits:
    the quickest one, mashed. Then he crouch-guards, so the advantage afterwards is the follow-up's."""
    pad = s.p2 if plan['port'] == 2 else s.p1
    t = plan['table']
    units = lambda d: None if d is None else round(d * U, 1)
    cands = []
    for m in t['normals']:
        st = 1 if m['input']['stick'] == 2 else 5
        seq = [(st, m['input']['btns'], 1), (st, [], 1)] * 6
        reach = {k: units(v) for k, v in m['reach'].items() if v is not None}
        if not reach:
            continue
        c = {'name': m['name'], 'seq': seq, 'startup': m['startup'], 'reach': reach}
        if m['guard'] in BEATS:
            c['beats'] = BEATS[m['guard']]
        cands.append(c)
        cands.append({**c, 'name': m['name'] + ' (walked in)', 'approach': {'kind': 'walk', 'speed': t['walk'], 'timeout': 90}})
    if plan.get('approach') and plan['approach'] != 'walk':
        cands = approach_cands(plan)
    side = s.c[plan['side']]
    # the loser guards as soon as he can (low and mid crouching, overheads from the air standing),
    # in place of whatever his option left held: a held → walked him unguarded into a late hit. The
    # lead is real only if a hit lands before he is free
    (s.p1 if plan['port'] == 2 else s.p2).hold(4 if plan.get('approach') in ('fly', 'airdash') else 1)
    pad.release()
    pad.hold(plan.get('guard', 4))       # crouching against a low (the sweep's later hits), else standing
    s.until(f"{side.guard_timer}<={LAG - 1} or {free_expr(s, plan['side'])}", 150, 'the guard stun is over')
    pad.release()
    s.until(f"({side.act}=={ACT_GUARD} and {side.guard_timer}<={LAG - 1}) or {free_expr(s, plan['side'])}", 150,
            'the gainer can start a move')
    now = f'(VBL() - MARKS.anchor - {CAL} + 1)'
    left = None if plan.get('by') is None else f"{plan['by']} - {now}"
    quick = min(t['normals'], key=lambda m: m['startup'])

    def fallback(f):
        p = f.p2 if plan['port'] == 2 else f.p1
        if plan.get('approach') and plan['approach'] != 'walk':
            # nothing fits in time (or gets past the guard): the closest call played out, the
            # soonest move that reaches from `apart` units after this approach (its reach on either
            # stance), so the clip shows how near it comes; with no `apart`, the approach all the way
            near = [c for c in cands if plan.get('apart') is not None
                    and min(c['reach'].values()) + c['approach']['dist'] >= plan['apart']]
            if near:
                far = min(near, key=lambda c: c['approach']['frames'] + c['startup'])
            else:
                far = max(cands, key=lambda c: (c['approach'] or {}).get('frames', 0))
            p.seq(far['approach']['seq'] + far['seq'] * 3, wait=False)
            return
        st = 1 if quick['input']['stick'] == 2 else 5
        p.seq([(st, quick['input']['btns'], 1), (st, [], 1)] * 30, wait=False)
    s.punish(pad, cands, left, fallback=fallback, name='follow', lag=LAG, wait=False)
    loser = MAG if plan['port'] == 2 else SEN
    s.mark('follow')
    # the follow-up ends at the press that hits (a hit on Sentinel's armour counts: it was a hit)
    s.until(f"(VBL() - MARKS.follow >= 3 and ({pt(s, loser, R1)} == {PL_DAMAGE} or {pt(s, loser, ARMOR_HIT)} ~= 0))"
            f" or VBL() - MARKS.follow >= 100", 110, 'the follow-up hits, or its time is up')
    pad.hold(1)
    s.wait(120)                          # long enough to see both sides free after the hit


# measured by the approach probes (sentinel_approach.py writes it): the distance each approach has
# covered n vblanks after its first input is sent
APPROACH_PATH = HERE / 'sentinel_approach.json'
MEASURED = json.loads(APPROACH_PATH.read_text(encoding='utf-8')) if APPROACH_PATH.exists() else {}
# moves the punish tables leave out, from profiles.json (dots: the box's front plus the target's
# hurt box front, Magneto 36 standing and 43 crouching, Sentinel 57 and 43): Sentinel's sweep,
# and the air normals a flight or an air dash ends in
EXTRA = {'M': [{'name': 'cr.HK', 'startup': 12, 'reach': {'stand': 221, 'crouch': 228}, 'guard': 'low', 'stick': 2, 'btns': ['HK']}]}
AIR = {'M': [{'name': 'j.LK', 'startup': 6, 'reach': {'stand': 217, 'crouch': 224}, 'guard': 'overhead', 'btns': ['LK']},
             {'name': 'j.HK', 'startup': 11, 'reach': {'stand': 193, 'crouch': 200}, 'guard': 'overhead', 'btns': ['HK']}],
       'R': [{'name': 'j.HK', 'startup': 7, 'reach': {'stand': 140, 'crouch': 126}, 'guard': 'overhead', 'btns': ['HK']}]}
KINDS = {'M': ('walk', 'dash', 'fly'), 'R': ('walk', 'dash', 'fly', 'airdash')}
DASH_TAP = [(6, [], 1), (5, [], 1), (6, [], 1)]


def approach_seq(kind, k):
    """-> the inputs of an approach whose move is pressed k frames on (None: k is too soon)."""
    if kind == 'dash':
        return DASH_TAP + [(5, [], k - 3)] if k > 3 else (DASH_TAP if k == 3 else None)
    if kind == 'fly':
        # the motion, forward; a button on the take-off's 9th frame ends it, then forward again
        base = FLY + [(6, [], 5), (6, ['LK'], 1), (6, [], 1)]
    elif kind == 'airdash':
        base = [(9, [], AIRDASH_AT), (6, ['LP', 'HP'], 1), (6, [], 1)]
    else:
        return None
    n = sum(e[2] for e in base)
    return None if k < n else base + ([(6, [], k - n)] if k > n else [])


def approach_cands(plan):
    """s.punish candidates for one approach: each move it can end in, pressed k frames on."""
    who = 'sentinel' if plan['gainer'] == 'M' else 'magneto'
    D = (MEASURED.get(who) or {}).get(plan['approach'])
    if not D:
        raise RuntimeError(f'no measured {who} {plan["approach"]} (run the approach probes first)')
    U_ = lambda v: {k: round(x * U, 1) for k, x in v.items() if x is not None}
    if plan['approach'] == 'dash':
        moves = [{'name': m['name'], 'startup': m['startup'], 'reach': m['reach'], 'guard': m['guard'],
                  'stick': m['input']['stick'], 'btns': m['input']['btns']} for m in plan['table']['normals']]
        moves += EXTRA.get(plan['gainer'], [])
    else:
        moves = [dict(m, stick=6) for m in AIR[plan['gainer']]]
    out = []
    for m in moves:
        st = m['stick'] if m['stick'] in (2, 6) else 5
        seq = [(st, m['btns'], 1), (st, [], 1)] * 6
        for k in range(3, 60):
            ap = approach_seq(plan['approach'], k)
            if ap is None:
                continue
            c = {'name': f"{m['name']} ({plan['approach']} {k})", 'seq': seq, 'startup': m['startup'], 'reach': U_(m['reach']),
                 'approach': {'kind': 'dash', 'seq': ap, 'frames': k, 'dist': D[min(k + LAG, len(D) - 1)]}}
            if m['guard'] in BEATS:
                c['beats'] = BEATS[m['guard']]
            out.append(c)
    return out


def setup(s, a, d, follow=None, cell_id=None):
    s.pin(SPEED_RATE, 8, 0)
    s.neutral()
    s.watch('w', d_act=s.c[MAG].act, d_r1=pt(s, MAG, R1), d_hp=s.c[MAG].health, d_x=s.c[MAG].x, d_y=s.c[MAG].y,
            d_gb=pt(s, MAG, GUARD_BACK, 's8'), d_gt=s.c[MAG].guard_timer,
            a_act=s.c[SEN].act, a_r1=pt(s, SEN, R1), a_hp=s.c[SEN].health, a_x=s.c[SEN].x, a_y=s.c[SEN].y,
            a_gb=pt(s, SEN, GUARD_BACK, 's8'), a_gt=s.c[SEN].guard_timer, a_fly=pt(s, SEN, FLYING),
            a_arm=pt(s, SEN, ARMOR_CNT),
            p_be=s.c[PSY].be, p_act=s.c[PSY].act, p_r1=pt(s, PSY, R1), p_hp=s.c[PSY].health, p_x=s.c[PSY].x)
    knockdown(s)
    if hasattr(s, 'clip_start'):
        s.clip_start()           # with --video, film from the knockdown in every test
    if hasattr(s, 'checkpoint'):
        s.checkpoint()
    if cell_id:
        s.mark('cell:' + cell_id)
    s.until(f'{s.c[MAG].act}=={ACT_GET_UP}', 300, 'the get-up starts')
    s.mark('anchor')
    ev = sentinel(a) + magneto(d)
    if follow:
        # the cell's own inputs stop where the follow-up takes over; the gainer's hold ends there
        start = follow['start']
        ev = [e for e in ev if e[0] < start and not (e[2] == 'release' and e[1] == follow['port'])]
        emit(s, ev, start)
        act_out(s, follow)
    else:
        # the Shockwave comes late (75 or later) and recovers long: both free frames need more
        emit(s, ev, WINDOW + 160 if d == 'hyp' else WINDOW)
    s.unwatch('w')
    s.unpin(SPEED_RATE)


# --- reading the log ------------------------------------------------------------------
ASCII = str.maketrans({'←': '<-', '→': '->', '↑': 'up', '↓': 'down', '↖': 'up-back', '↗': 'up-fwd',
                       '↙': 'down-back', '↘': 'down-fwd', '—': '-', '–': '-', 'α': 'alpha'})


def asc(t):
    return str(t).translate(ASCII)


def rows(r):
    return [(v, d) for v, _, d in r.watches.get('w', [])]


def observe(r):
    """What happened, by the matrix's frame numbers (frame 1 = Magneto's first free frame). Events
    are named as the all-pairs test names them (def_ Magneto, att_ Sentinel), for wakeup_results.py."""
    log = rows(r)
    anchor = r.marks.get('anchor', (None,))[0]
    if not log or anchor is None:
        return None
    f1, up = None, False
    for v, d in log:
        if v < anchor:
            continue
        if d['d_act'] == ACT_GET_UP and d['d_r1'] == 0:
            up = True
        elif up:
            f1 = v
            break
    if f1 is None:
        return {'f1': None}
    base, at_anchor = {}, {}
    for v, d in log:
        if v <= f1 - 1:
            base = d
        if v <= anchor:
            at_anchor = d
    fr = lambda v: v - f1 + 1
    o = {'f1': f1, 'cal': f1 - anchor, 'events': [], 'log': log, 'fr': fr, 'anchor': anchor,
         'gap0': abs(base.get('a_x', 0) - base.get('d_x', 0)),
         'gap_anchor': abs(at_anchor.get('a_x', 0) - at_anchor.get('d_x', 0))}

    def first(pred, key, start=1):
        prev = None
        for v, d in log:
            if fr(v) < start or fr(v) > WINDOW:
                prev = d
                continue
            if pred(d, prev):
                o[key] = fr(v)
                o['events'].append((fr(v), key))
                return
            prev = d

    first(lambda d, p: d['d_r1'] == PL_DAMAGE, 'def_hit')
    first(lambda d, p: d['d_r1'] == PL_CAUGHT, 'def_thrown')
    first(lambda d, p: d['d_gb'] == 20 and (p is None or p['d_gb'] != 20), 'def_block')
    first(lambda d, p: d['a_r1'] == PL_DAMAGE, 'att_hit')
    # a hit on the armour: the count goes up and he takes it without the hit reaction
    first(lambda d, p: p is not None and d['a_arm'] > p['a_arm'] and d['a_r1'] != PL_DAMAGE, 'att_armour')
    first(lambda d, p: d['a_gb'] == 20 and (p is None or p['a_gb'] != 20), 'att_block')
    first(lambda d, p: d['p_r1'] == PL_DAMAGE, 'psy_hit')
    first(lambda d, p: d['d_act'] == ACT_ESCAPE or d['a_act'] == ACT_ESCAPE, 'tech')
    first(lambda d, p: d['d_act'] in (ACT_NML, ACT_SPECIAL) and d['d_r1'] == 0, 'def_attacks')
    first(lambda d, p: d['a_act'] in (ACT_NML, ACT_SPECIAL) and d['a_r1'] == 0, 'att_attacks', -25)
    first(lambda d, p: d['d_y'] > 1 and d['d_r1'] == 0, 'def_airborne')
    if 'def_block' in o:
        b = o['def_block'] + f1 - 1
        g0 = next((abs(d['a_x'] - d['d_x']) for v, d in log if v >= b), None)
        later = [abs(d['a_x'] - d['d_x']) for v, d in log if b < v <= b + 45]
        if g0 is not None and later and max(later) - g0 > 100:
            o['push'] = o['def_block']
            o['events'].append((o['push'], 'push'))
    o['events'].sort()

    def lost(k):
        hp = [base.get(k)] + [d[k] for v, d in log if v > f1 - 1]
        hp = [x for x in hp if isinstance(x, (int, float))]
        return sum(max(0, a - b) for a, b in zip(hp, hp[1:]))
    o['damage'] = {who: lost(k) for who, k in (('magneto', 'd_hp'), ('sentinel', 'a_hp'), ('psylocke', 'p_hp')) if k in base}
    hits = [f for f, k in o['events'] if k in ('def_hit', 'def_block', 'def_thrown', 'att_hit', 'att_armour', 'att_block', 'psy_hit')]
    o['adv'] = None
    if hits:
        o['adv'], o['free'] = advantage(o, hits[0])
    return o


def free_after(log, pre, c):
    """the first vblank after c a press starts a move (guarding: the frame after the guard timer
    reads 0, test_wakeup.py)"""
    acts = FREE_ACTS + ((FLY_IDLE,) if pre == 'a_' else ())
    for v, d in log:
        if v > c and d[pre + 'r1'] == 0:
            if d[pre + 'act'] in acts:
                return v
            if d[pre + 'act'] == ACT_GUARD and d[pre + 'gt'] == 0:
                return v + 1
    return None


def advantage(o, frame):
    """-> (Magneto's free frame - Sentinel's: positive, Sentinel is free first; {who: frame})"""
    c = frame + o['f1'] - 1
    df, af = free_after(o['log'], 'd_', c), free_after(o['log'], 'a_', c)
    if df is None or af is None:
        return None, None
    return df - af, {'magneto': o['fr'](df), 'sentinel': o['fr'](af)}


def expected(cell):
    """The matrix's event -> (what must be seen, what must not, the frame it gives)."""
    ev = cell['ev']
    k, at = ev['k'], ev.get('at')
    if k == 'hitD':
        return ['def_hit'], ['def_block'], at
    if k == 'blk':
        return (['def_block', 'push'] if ev.get('pb') else ['def_block']), ['def_hit', 'def_thrown'], at
    if k == 'thrD':
        return ['def_thrown'], [], at
    if k == 'tech':
        return ['tech'], ['def_hit'], at
    if k == 'hitA':
        return (['att_armour'] if ev.get('arm') else ['att_hit']), ['def_hit'], at
    if k == 'arm':
        return ['att_armour', 'def_hit'], ['att_hit'], at
    if k == 'blkA':
        return ['att_block'], ['att_hit', 'def_hit'], at
    if k == 'trade':
        return ['def_hit', 'att_hit'], [], at
    return [], ['def_hit', 'def_thrown', 'att_hit'], None      # esc, none


DAMAGE_OF = {'hitD': 'magneto', 'thrD': 'magneto', 'arm': 'magneto', 'hitA': 'sentinel'}


def slug(title):
    return re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')[:70]


def moments(o):
    vbl = lambda f: None if f is None else o['f1'] + f - 1
    contact = next((f for f, k in o['events'] if k in ('def_hit', 'def_block', 'def_thrown', 'att_hit', 'att_armour',
                                                       'att_block', 'psy_hit')), None)
    c = o.get('conseq') or {}
    after = c.get('hit') or o.get('push') or None
    return {'anchor': o.get('anchor'), 'f1': o['f1'], 'contact': vbl(contact), 'consequence': vbl(after),
            'end': o['log'][-1][0] if o['log'] else None}


def record(cell, o, ok, on_frame):
    return {'attacker': 'sentinel', 'assist': 'psylocke', 'defender': 'magneto',
            'a': cell['a'], 'd': cell['d'], 'tr': cell['tr'],
            'explorer': {'side': cell['side'], 'short': cell['short'], 'title': cell['title'], 'ev': cell['ev']},
            'events': o['events'], 'damage': o.get('damage'), 'adv': o.get('adv'), 'free': o.get('free'),
            'consequence': o.get('conseq'), 'vbl': moments(o), 'setup': o.get('setup'),
            'gap0': round(o['gap0'], 1), 'pass': bool(ok), 'on_frame': on_frame}


# The setup guards: the knockdown's spacing at the get-up, the spacing on frame 0 (Magneto's last
# get-up frame), Sentinel free before his first press, and his attack out (airborne for the flight
# setups, Psylocke in for the assist). A miss fails the cell as "does not count".
SPACING_KD = 290
SPACING = {'sweep': 290, 'shk': 290, 'flk': 290, 'fhk': 290, 'bait': 290, 'slp': 250, 'late': 250, 'psy': 330, 'unfly': 206}   # units, measured
SPACING_TOL = 4
FLIES = ('flk', 'fhk', 'unfly')


def first_press(a):
    """the frame of Sentinel's first button press (a motion before it may be buffered while he
    is still recovering: the flight's kicks are its 4th input)"""
    fs = []
    for e in sentinel(a):
        if e[2] == 'seq':
            t = e[0]
            for _, b, n in e[3]:
                if b:
                    fs.append(t)
                    break
                t += n
    return min(fs) if fs else None


def setup_ok(o, a):
    why = []
    if abs(o['gap_anchor'] - SPACING_KD) > SPACING_TOL:
        why.append(f"spacing at the get-up {o['gap_anchor']:.0f} units, the knockdown's {SPACING_KD}")
    want = SPACING.get(a)
    if want is not None and abs(o['gap0'] - want) > SPACING_TOL:
        why.append(f"spacing on frame 0 {o['gap0']:.0f} units, target {want} +-{SPACING_TOL}")
    # his sweep's recovery must be over by his first press (a motion before it is buffered): the
    # first frame from the get-up on where he is no longer in the sweep
    f = first_press(a)
    free = next((o['fr'](v) for v, d in o['log'] if v >= o['anchor'] and d['a_act'] != ACT_NML), None)
    o['sen_free'] = free
    if f is not None and (free is None or free > f or free != FREE):
        why.append(f"Sentinel's sweep ended on {free} (measured {FREE}), his first press is on {f}")
    if a in FLIES and not any(d['a_fly'] for v, d in o['log'] if o['fr'](v) <= 0):
        why.append('Sentinel never flew')
    if a in ('sweep', 'slp', 'shk', 'flk', 'fhk', 'late', 'unfly') and 'att_attacks' not in o:
        why.append("Sentinel's attack never came out")
    if a == 'psy' and not any(d['p_be'] for v, d in o['log'] if -20 <= o['fr'](v) <= 12):
        why.append('Psylocke never came in')
    return not why, '; '.join(why)


def hit_after(o, who, start):
    """the first frame from `start` on that `who` ('d_' Magneto, 'a_' Sentinel) takes a hit: the hit
    reaction, or for Sentinel one on his armour"""
    prev = None
    for v, d in o['log']:
        if o['fr'](v) >= start and (d[who + 'r1'] == PL_DAMAGE or (who == 'a_' and prev and d['a_arm'] > prev['a_arm'])):
            return o['fr'](v)
        prev = d
    return None


def follow_plan(cell):
    """The cell's gain acted out: a side the matrix has ahead without a hit follows up. The matrix
    names it in ev.follow {side, start, by}, or it is a blocked hit it can punish (ev.punish)."""
    if NOFOLLOW:
        return None
    ev = cell['ev']
    g = ev.get('follow')
    if not g and ev['k'] == 'blk' and ev.get('punish') and cell['side'] in ('M', 'R'):
        g = {'side': cell['side'], 'start': ev['at'] + 2, 'by': ev.get('by')}
    if not g:
        return None
    return {'gainer': g['side'], 'port': 2 if g['side'] == 'M' else 1, 'side': SEN if g['side'] == 'M' else MAG,
            'guard': 1 if cell['a'] in ('sweep', 'unfly') or g['side'] == 'M' else 4,
            'table': TABLES['defOnMag' if g['side'] == 'M' else 'magOnDef'], 'start': g['start'], 'by': g.get('by'),
            'miss': bool(g.get('miss')), 'apart': g.get('apart')}


def judge(cell, plan):
    want, never, at = expected(cell)

    def matches(r):
        o = observe(r)
        if o is None:
            return r.true(False, 'the log', 'a watch log and the anchor', 'none')
        if o['f1'] is None:
            return r.true(False, "Magneto's frame 1", 'the get-up ending', 'never seen')
        good, why = setup_ok(o, cell['a'])
        o['setup'] = {'ok': good, 'why': why or None}
        r.say(f"seen (frame: event): {', '.join(f'{f}: {k}' for f, k in o['events']) or 'nothing'}")
        r.say(f"frame 1 came {o['cal']} frames after the anchor (CAL {CAL}); spacing at the get-up "
              f"{o['gap_anchor']:.0f}, on frame 0 {o['gap0']:.0f} units; damage {o['damage']}; adv {o['adv']} {o.get('free')}")
        if os.environ.get('SENTINEL_TRACE'):
            last = None
            for v, d in o['log']:
                if -22 <= o['fr'](v) <= 45:
                    line = (f"d {d['d_act']:#x}/{d['d_r1']} x{d['d_x']:.0f} y{d['d_y']:.0f} gb{d['d_gb']} | a {d['a_act']:#x}/{d['a_r1']} "
                            f"x{d['a_x']:.0f} y{d['a_y']:.0f} fly{d['a_fly']} arm{d['a_arm']} | p {d['p_be']} {d['p_act']:#x} x{d['p_x']:.0f}")
                    if line != last:
                        r.say(f"TRACE {o['fr'](v)}: {line}")
                    last = line
        if not good:
            r.say('RESULT ' + json.dumps(record(cell, o, False, None)))
            return r.true(False, 'the setup (the result does not count)', 'the planned setup', why)
        r.say(f"matrix: {asc(cell['short'])}: {asc(cell['title'])}")
        seen = lambda k: f'frame {o[k]}' if k in o else 'not seen'
        ok = all([r.true(k in o, k, 'seen', seen(k)) for k in want])
        cut = plan['start'] if plan else None
        before = lambda k: k in o and (cut is None or o[k] < cut)
        ok = all([r.true(not before(k), k, 'not seen' + (f' before frame {cut}' if cut else ''), seen(k)) for k in never]) and ok
        victim = DAMAGE_OF.get(cell['ev']['k'])
        if victim:
            got = (o.get('damage') or {}).get(victim, 0)
            ok = r.true(got > 0, f'damage to {victim}', '> 0', got) and ok
        o['conseq'] = None
        if plan:
            who, loser = ('d_', 'magneto') if plan['gainer'] == 'M' else ('a_', 'sentinel')
            f = hit_after(o, who, plan['start'])
            o['conseq'] = {'gainer': 'sentinel' if plan['gainer'] == 'M' else 'magneto', 'from': plan['start'], 'hit': f,
                           'damage': (o.get('damage') or {}).get(loser), 'pick': r.get('follow.index'),
                           'dist': r.get('follow.dist'), 'left': r.get('follow.left'), 'miss': plan['miss']}
            if f is not None:
                o['adv'], o['free'] = advantage(o, f)
            if plan.get('approach') not in (None, 'walk'):
                o['conseq']['approach'] = plan['approach']
                o['conseq']['frames'] = r.get('follow.frames')
                o['conseq']['contact'] = next((f for f, k in o['events'] if f >= plan['start'] and k in (
                    'def_block', 'att_block', 'def_hit', 'att_hit', 'att_armour')), None)
                # (a hit after that is the guess the guarding loser lost, e.g. a flight carried over
                # him, not the lead)
                ok = r.true(f is None or f > plan['by'], f"the consequence: {o['conseq']['gainer']}'s {plan['approach']} lands "
                            f"nothing by the other's free frame ({plan['by']})", f"no hit by {plan['by']}", f) and ok
            elif plan['miss']:
                # the lead played out reaches nothing: no hit, and the runner found them out of reach
                reach = max(v for m in plan['table']['normals'] for v in m['reach'].values() if v is not None) * U
                dist = o['conseq']['dist']
                ok = r.true(f is None, f"the consequence: {o['conseq']['gainer']}'s lead reaches nothing", 'no hit', f) and ok
                ok = r.true(dist is not None and dist > reach, 'the gap when he can move', f'> his longest reach ({reach:.0f} units)', dist) and ok
            else:
                ok = r.true(f is not None, f"the consequence: {o['conseq']['gainer']} hits from frame {plan['start']}", 'a hit', f) and ok
        got = o.get(want[0]) if want else None
        on_frame = None if not (at is not None and want) else (got is not None and abs(got - at) <= 1)
        r.say('RESULT ' + json.dumps(record(cell, o, ok, on_frame)))
        return ok

    def frame(r):
        o = observe(r)
        if not o or o.get('f1') is None or not want:
            return r.true(True, 'frame', 'nothing to time', '-')
        got = o.get(want[0])
        return r.true(got is not None and abs(got - at) <= 1, f'{want[0]} frame', f'{at} (+-1)', got)

    return matches, frame, at is not None and bool(want)


for cell in MATRIX['cells']:
    a, d, tr = cell['a'], cell['d'], cell['tr']
    title = f"{d} vs {a}" + (' (True Reversals)' if tr else '')

    def body(s, a=a, d=d, cell=cell, title=title):
        plan = follow_plan(cell)
        setup(s, a, d, follow=plan, cell_id=slug('sentinel ' + title))
        matches, frame, timed = judge(cell, plan)
        s.check(f"as the matrix says: {asc(cell['short'])}", matches)
        if timed:
            s.check("on the matrix's frame", frame)

    test('sentinel', title, features=['true_reversal'] if tr else [], p1=P1, p2=P2, timeout=2400)(body)


# ---- approach probes: how far each way of closing in carries, frame by frame -----------------
# (the leads the matrix calls out of reach must have been tried with every approach the leading
# side has: Magneto's walk, dash, flight and jumping air dash; Sentinel's walk, dash and flight)
AIRDASH_AT = int(os.environ.get('SENTINEL_AIRDASH_AT', '12'))
APPROACHES = {
    ('magneto', 'walk'): [(6, [], 60)],
    ('magneto', 'dash'): [(6, [], 1), (5, [], 1), (6, [], 1), (5, [], 60)],
    ('magneto', 'fly'): FLY + [(6, [], 5), (6, ['LK'], 1), (6, [], 60)],     # the take-off cut, as approach_seq
    ('magneto', 'airdash'): [(9, [], AIRDASH_AT), (6, ['LP', 'HP'], 1), (6, [], 60)],
    ('sentinel', 'walk'): [(6, [], 60)],
    ('sentinel', 'dash'): [(6, [], 1), (5, [], 1), (6, [], 1), (5, [], 60)],
    ('sentinel', 'fly'): FLY + [(6, [], 5), (6, ['LK'], 1), (6, [], 60)],     # the take-off cut, as approach_seq
}
PROBE_APART = 600


def probe_body(who, kind):
    def body(s):
        s.pin(SPEED_RATE, 8, 0)
        s.neutral()
        s.watch('w', d_act=s.c[MAG].act, d_x=s.c[MAG].x, d_y=s.c[MAG].y,
                a_act=s.c[SEN].act, a_x=s.c[SEN].x, a_y=s.c[SEN].y, a_fly=pt(s, SEN, FLYING))
        s.place(-PROBE_APART / 2, PROBE_APART / 2)
        s.wait(30)
        s.mark('go')
        (s.p1 if who == 'magneto' else s.p2).seq(APPROACHES[(who, kind)], wait=False)
        s.wait(70)
        s.unwatch('w')
        s.unpin(SPEED_RATE)

        def report(r):
            log, go = rows(r), r.marks.get('go', (None,))[0]
            if not log or go is None:
                return r.true(False, 'the log', 'rows and the go mark', 'none')
            k = 'd_' if who == 'magneto' else 'a_'
            sign = 1 if who == 'magneto' else -1          # Magneto starts on the left
            x0 = next(d[k + 'x'] for v, d in reversed(log) if v <= go)
            out = []
            for v, d in log:
                if v > go:
                    out.append([v - go, round(sign * (d[k + 'x'] - x0), 1), round(d[k + 'y'], 1), d[k + 'act']])
            r.say('APPROACH ' + json.dumps({'who': who, 'kind': kind, 'rows': out}))
            return r.true(bool(out), 'rows after the press', 'some', len(out))
        s.check('the approach is logged', report)
    return body


for cell in MATRIX['cells']:
    g = (cell['ev'].get('follow') or {})
    if not g.get('miss') or NOFOLLOW:
        continue
    for kind in KINDS[g['side']][1:]:
        title = f"{cell['d']} vs {cell['a']}" + (' (True Reversals)' if cell['tr'] else '') + f' [lead by {kind}]'

        def body(s, cell=cell, kind=kind, title=title):
            plan = dict(follow_plan(cell), approach=kind)
            setup(s, cell['a'], cell['d'], follow=plan, cell_id=slug('sentinel ' + title))
            matches, _, _ = judge(cell, plan)
            s.check(f'the {kind} lands nothing in time', matches)

        test('sentinel', title, features=['true_reversal'] if cell['tr'] else [], p1=P1, p2=P2, timeout=2400)(body)


for (who, kind) in APPROACHES:
    test('sentinel', f'approach probe {who} {kind}', features=[], p1=P1, p2=P2, timeout=600)(probe_body(who, kind))
