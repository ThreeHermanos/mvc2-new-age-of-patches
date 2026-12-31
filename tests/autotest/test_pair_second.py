"""The second step, for every defender: after one of Magneto's setups from the real knockdown (test_pair_att.py) is hit or
blocked, he goes on with a follow-up while the defender answers. second_plan.py writes what to play
(build/second/<round>.json), this plays it and keeps each play's trace (build/sim/second/<round>/).

  SEC_ROUND=probe python tools/autotest/run.py --file pair_second --jobs 2

A job: {def, a, d, tr: the first step's cell; cut: the frame its setup connects on (both sides' first inputs end there); m, r: the
follow-up's and the answer's names; mag, dfn: their inputs [frame, op, ...]; window: the last frame}. Beside real_kd.py's ops:
'rev' (the defender's reversal, buffered over the last frames of his stun: test_wakeup2.srk_cond) and 'air' (the launcher's air combo
into the slam, as the knockdown before the tri-jumps plays it). call: the defender's assist (Captain Commando's Corridor; Ryu
for Captain Commando) is called in the get-up, as test_pair_call.py calls it. bars: Magneto's bars, for the snapback;
'snaphit' (n) presses it as his n-th hit from then lands.
"""
import gzip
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
_att, os.environ['PAIR_ATT'] = os.environ.get('PAIR_ATT', ''), ''
import test_pair_att as P  # noqa: E402
import test_wakeup2 as T2  # noqa: E402
_none, os.environ['CALL_CELLS'] = os.environ.get('CALL_CELLS', ''), 'none'
import test_pair_call as PC  # noqa: E402
os.environ['PAIR_ATT'], os.environ['CALL_CELLS'] = _att, _none
del dsl.REGISTRY[_n:]
WA, R, ATT = P.WA, P.R, os.environ.get('SEC_ATT', 'magneto')
ROUND = os.environ.get('SEC_ROUND', '')
_own = '' if ATT == 'magneto' else ATT
JOBS = P.ROOT / 'build' / 'second' / _own / f'{ROUND}.json'
OUT = P.ROOT / 'build' / 'sim' / 'second' / _own / ROUND
_act = R.act


def soft(s, cond, n, label):
    """a wait that gives up instead of failing the test: the play is read either way"""
    s.until('(function() SOFT_M = 0; return true end)()', 2, 'clear')
    s.until(f'(function() SOFT_M = SOFT_M + 1; return ({cond}) or SOFT_M >= {n} end)()', n + 10, label)


def air_combo(s, way, y, w=1):
    """real_kd.py slam() from the launcher's hit on: up after him, j.LK, the air dash, j.LP w frames into it, j.HP"""
    act = s.c[WA.ATT].act
    s.p2.hold(9)
    soft(s, f'{s.c[WA.ATT].y}>{y}', 70, 'he follows him up')
    s.p2.hold(2)
    mash = [(5, ['HP'], 1), (5, [], 1)] * 8
    if way == 'early':                      # (from far: the air dash first, then j.LK into j.HP)
        s.p2.release()
        s.p2.seq([(6, ['LP', 'HP'], 2), (6, [], 1)])
        soft(s, f'{act}=={WA.ACT_AIR_DASH}', 12, 'air dash')
        s.wait(w)
        s.p2.release()
        s.p2.seq([(5, ['LK'], 2), (5, [], 3)] + mash)
    elif way == 'magic':
        s.p2.seq([(5, ['LP'], 2), (5, [], 4)] + [(5, ['LK'], 2), (5, [], 4)] * 2 + mash * 2)
    else:
        s.p2.seq([(2, ['LK'], 2), (2, [], 1)])
        soft(s, f'{act}~={WA.ACT_NML}', 40, 'j.LK over')
        s.p2.seq([(6, ['LP', 'HP'], 2), (6, [], 1)])
        soft(s, f'{act}=={WA.ACT_AIR_DASH}', 20, 'air dash')
        s.wait(w)
        s.p2.release()
        s.p2.seq([(5, ['LP'], 2), (5, [], 3)] + mash)
    s.p2.hold(1, track=True)


#: gs + this: set in Training, a KO leaves 1 life (Sys->no_ko_flag, system.h); cleared, the KO happens as in a fight
NO_KO = 0xA6


def relaunch(s, o):
    """the called assist launched over and over: each time he falls to o['y'] with Magneto free, another cr.HP, at most o['n'] times, for as
    long as he is on the stage (an assist can't guard, so one who recovers in the air is hit again as he falls). o['mash']: or the button mashed, this many times 10 frames. o['near']: he walks in to this distance first (None: he stands)"""
    m, c = s.c[WA.ATT], s.c[PC.CAP]
    s.steps.append({'op': 'poke_gs', 'off': NO_KO, 'value': 0})      # (Training leaves the last point of life: dm_vital's Sys->no_ko_flag)
    over = f'({c.act}==28 or {c.be}==0 or {c.health}<=0)'     # (he leaves, or he is KO'd)
    gap = f'math.abs({m.x}-{c.x})'
    b = o.get('btn', [2, 'HP'])
    # (standing: ↓ held to the press would make it the crouching one)
    still = s.p2.release if b[0] == 5 else lambda: s.p2.hold(2)
    if o.get('first'):                      # (how he gets to him the first time: do())
        do(s, o['first'])
    if o.get('mash'):                       # (pressed all along: it comes out on the first frame he is free)
        for i in range(o['mash']):
            s.p2.pick(f'not {over}', [(b[0], [b[1]], 1), (b[0], [], 1)] * 5, [(5, [], 1)], label=f'mash {i}')
        s.wait(60)
        s.p2.hold(1, track=True)
        return
    for i in range(o.get('n', 30)):
        soft(s, f'{over} or {when(s, "free")}' if ATT != 'magneto' else f'{over} or {m.act}~={WA.ACT_NML} and {m.act}~=13', 70, f'free {i}')
        if o.get('near'):
            s.p2.hold(6)
            soft(s, f'{over} or {gap}<{o["near"]} or (function() local y={c.y}; local d=y<(LAST_Y or 0); LAST_Y=y; return d and y<{o["y"]} end)()', 80, f'near {i}')
            still()
        soft(s, f'{over} or (function() local y={c.y}; local d=y<(LAST_Y or 0); LAST_Y=y; return d and y<{o["y"]} end)()', 90, f'falls {i}')
        s.p2.pick(f'not {over}', [(b[0], [], 1), (b[0], [b[1]], 2), (b[0], [], 6)], [(5, [], 1)], label=f'launch {i}')
    s.wait(60)                              # (his fall, KO'd or away)
    s.p2.hold(1, track=True)


#: what a fighter is doing when he can start a move on the ground (att_measured.py FREE)
FREE = (0, 1, 4, 5, 6, 7, 8, 9)


def when(s, cond):
    """a stage's condition (do) in the game's own terms"""
    m, c = s.c[WA.ATT], s.c[WA.DEF]
    k, _, n = cond.partition(':')
    return {'hit': f'(function() local h={c.health}; if h<STG_HP then STG_HP=h; return true end; return false end)()',
            'free': f"({' or '.join(f'{m.act}=={x}' for x in FREE)}) and {WA.pt(s, WA.ATT, WA.R1)}==0 and {m.y}<=0", 'ground': f'{m.y}<=0',
            'up': f'{m.y}>{n}', 'high': f'{c.y}>{n}', 'fall': f'(function() local y={c.y}; local d=y<STG_Y; STG_Y=y; return d and y<{n} end)()',
            'dash': f'{m.act}=={WA.ACT_AIR_DASH}', 'dashing': f'{m.act}==10'}[k]


def do(s, stages):
    """an attacker's follow-up as a player reacts through it (second_any.py): [condition, the most frames to wait for it, what he then does]"""
    s.until(f'(function() STG_HP, STG_Y = {s.c[WA.DEF].health}, 0; return true end)()', 2, 'his life now')
    for cond, n, todo in stages:
        if cond.startswith('wait:'):
            s.wait(int(cond[5:]))
        elif cond != 'now':
            soft(s, when(s, cond), n, cond)
        for t in todo:
            if t[0] == 'seq':
                s.p2.release()
                s.p2.seq([tuple(x) for x in t[1]])
            elif t[0] == 'release':
                s.p2.release()
            elif t[0] == 'press':           # (buffered: every other frame until it comes out. The condition, its input, the most presses)
                s.p2.release()
                for i in range(t[3]):
                    s.p2.pick(f'not ({when(s, t[1])})', [(t[2][0], t[2][1], 1), (t[2][0], [], 1)], [], label=f'{t[1]} {i}')
            else:                           # (guard and walk follow where the defender is)
                s.p2.hold(t[1], track=t[0] != 'hold')


def act(s, e, n, a, d):
    op = e[2]
    if op == 'do':
        return do(s, e[3])
    if op == 'rev':
        s.p1.pick(T2.srk_cond(s, False, e[4]), [tuple(x) for x in e[3]], [], label='rev', wait=False)
    elif op == 'air':
        air_combo(s, *e[3])
    elif op == 'mash':                      # (the defender's side, beside whatever Magneto does)
        s.p1.seq([tuple(x) for x in e[3]], wait=False)
    elif op == 'relaunch':
        relaunch(s, e[3])
    elif op == 'snaphit':
        # the snapback as his next hits land: the presses (if any), n hits from here, then the motion in the last one's hit stop, and once more
        hp = s.c[WA.DEF].health
        s.until(f'(function() SNAP_HP, SNAP_N = {hp}, 0; return true end)()', 2, 'his life now')
        if len(e) > 4:
            s.p2.hold(2)
            s.p2.seq([tuple(x) for x in e[4]], wait=False)
        soft(s, f'(function() local h = {hp}; if h < SNAP_HP then SNAP_N = SNAP_N + 1 end; SNAP_HP = h; return SNAP_N >= {e[3]} end)()', 70, 'the hit to cancel')
        s.p2.release()
        if len(e) > 5:                      # (held back this many frames: a launched defender has to be up in the snapback's way)
            s.wait(e[5])
        s.p2.seq([(2, [], 2), (3, [], 2), (6, [e[6] if len(e) > 6 else 'A1'], 2), (5, [], 1)] * 2)
        s.p2.hold(1, track=True)
    else:
        _act(s, e, n, a, d)


def first_step(job, A, D, pair):
    """-> (spacing, his inputs, the defender's) of the first step, to the contact"""
    c = job['cut']
    gap, ev = P.attacker_events(job['a'], A, pair)
    mag = [e for e in ev if e[0] <= c and e[2] != 'release']
    dfn = []
    for e in PC.with_call(PC.defends(job['d'], D, job['tr']))[0] if job.get('call') else WA.defender_events(job['d'], D, job['tr']):
        if e[0] > c or e[2] == 'release':
            continue
        if e[2] == 'seq':                       # (a mash is one long sequence)
            f, l = e[0], []
            for x in e[3]:
                if f > c:
                    break
                l.append(x)
                f += x[2]
            e = (*e[:3], l, *e[4:])
        dfn.append(e)
    return gap, mag, dfn


def add(job, doc, A, D):
    d, a = job['def'], job['a']
    pair = dict(doc['pair'], de=d, own={o['id']: o for o in P.own_of(ATT, d, doc)})
    kd = P.kd_of(ATT, d, a)
    call = job.get('call')
    title = f"sec {ROUND} {d}: {a} on {job['d']}{' TR' if job['tr'] else ''}, {job['m']} vs {job['r']}" + (f", {job['state']}" if call else '')
    ev = lambda l, port: [(e[0], port, e[1], *([[tuple(x) for x in e[2]]] if e[1] in ('seq', 'mash') else e[2:])) for e in l]

    def body(s):
        s.watch('sim', **({**P.ST_fields(s), **PC.fields(s)} if call else P.ST_fields(s)))
        if any(e[1] == 'relaunch' for e in job['mag']):
            s.watch('meter', c_sm=WA.pt(s, PC.CAP, 0x1E1), c_pop=WA.pt(s, PC.CAP, 0x233), m_cc=s.c[WA.ATT].combo_cnt)
        s.watch('cap', d_hp=s.c[WA.DEF].health, a_hp=s.c[WA.ATT].health, p_hp=s.c[WA.PSY].health, **({'c_hp': s.c[PC.CAP].health} if call else {}))
        if job.get('bars'):
            s.meter(1, bars=job['bars'])
        gap, m1, d1 = first_step(job, A, D, pair)
        R.act = act
        try:
            R.setup(s, a, job['d'], A, D, None if a in P.STAY else gap, m1 + ev(job['mag'], 2), d1 + ev(job['dfn'], 1), None, job['window'], kd)
        finally:
            R.act = _act
        s.unwatch('sim')
        s.unwatch('cap')
        if any(e[1] == 'relaunch' for e in job['mag']):
            s.unwatch('meter')

        def save(r):
            o = WA.observe(r)
            f1 = o and o.get('f1')
            if f1 is None or not r.marks.get('anchor'):
                return r.true(False, 'the trace', 'frame 1', None)
            rows = [[v, g, x] for v, g, x in r.watches.get('sim', []) if v >= r.marks['anchor'][0]]
            hp, prev = [], None
            for v, _, x in r.watches.get('cap', []):
                if prev and v >= f1 - 2:
                    hp += [[v - f1 + 1, k[0], prev[k] - x[k]] for k in ('d_hp', 'a_hp', 'p_hp', 'c_hp') if k in x and x[k] < prev[k]]
                prev = dict(x)
            p = OUT / d / f"{job['id']}.json.gz"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(gzip.compress(json.dumps({'job': job, 'cell': {'att': ATT, 'def': d, 'a': a, 'd': job['d'], 'tr': job['tr']}, 'title': title, 'anchor': r.marks['anchor'][0], 'f1': f1,
                                                    'hp': hp, **({'meter': [[v - f1 + 1, x] for v, _, x in r.watches['meter']]} if r.watches.get('meter') else {}), 'events': [[x, k] for x, k in o['events']], 'rows': rows}, separators=(',', ':')).encode(), 5))
            r.say(f"seen: {', '.join(f'{x}: {k}' for x, k in o['events']) or 'nothing'}")
            return True
        s.check('played', save)
    p1 = '+'.join([d, PC.PARTNER.get(d, 'captain_commando') + ('' if d in PC.PARTNER else ':b')] + [x for x in ('akuma', 'ken') if x != d][:1]) if call else WA.team(d)
    test('pair_second', title, features=['true_reversal'] if job['tr'] else [], p1=p1, p2=P.team_of(ATT), timeout=2600)(body)


if ROUND and JOBS.exists():
    cells = P._f(HERE / 'att_cells' / f'{ATT}.json')
    chars = {p.stem: P._f(p)['character'] for p in WA.WAKE.glob('*.json') if p.stem != 'index'}
    chars[ATT] = P._f(WA.WAKE / f'{ATT}.json')['character']
    for job in P._f(JOBS):
        add(job, cells[f"{ATT}|{job['def']}"], chars[ATT], chars[job['def']])
