"""Every option a defender has as he wakes up, with Captain Commando called as an assist, against each of
Magneto's and Sentinel's setups: test_wakeup_all.py's knockdown, placing, setups and defences (and
test_pair_own.py's own setups), with A1 pressed in the get-up so he jumps in on frame 1 (measured with
Ryu, test_wakeup_assist.py: any press from frame -13 to -2). The assist is the Captain Corridor (type b);
Captain Commando's own partner is Ryu.

The attacker plays the cell's punish where he has one without the call; else he guards once his setup is
over, away from the defender's point. The cells come from call_cells.json (call_cells.ts).

Each test writes its trace (build/sim/call/<attacker>_<defender>/trace_<setup>_<defence>[_tr].json,
test_pair_trace.py's format with the assist as c); call_measured.py reads the results from them and
call_scenes.py makes the explorer's scenes. A test passes when the setup was in place, frame 1 was seen
and the assist came in on frame 1 (or 2); what happened then is read, never judged, here.

  python tools/autotest/run.py --file pair_call -k "call magneto zangief:"

CALL_REAL=<attacker>: that attacker's cells from the knockdown as a match gives it instead (test_pair_att.py's: its cells,
att_cells/<attacker>.json, its setups and calibrations, nobody placed); traces in build/sim/call_real. CALL_CELLS=none: no
tests, for a file that only wants with_call() and defends().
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
import test_wakeup_all as WA  # noqa: E402
import test_pair_trace as PT  # noqa: E402
import test_pair_own as PO  # noqa: E402
import test_sim_trace as ST  # noqa: E402
REAL = os.environ.get('CALL_REAL', '')
if REAL:
    _att, os.environ['PAIR_ATT'] = os.environ.get('PAIR_ATT', ''), ''
    import test_pair_att as P  # noqa: E402
    os.environ['PAIR_ATT'] = _att
del dsl.REGISTRY[_n:]

CELLS = HERE / 'call_cells.json'
TUNE = HERE / 'call_tune.json'         # calibrations: {"attacker|defender|setup": {"gap": dots, "shift": frames}}
OUT = Path(os.environ.get('CALL_OUT') or HERE.parents[1] / 'build' / 'sim' / ('call_real' if REAL else 'call'))
CAP = 2
SIDES = {**PT.SIDES, 'c': CAP}
PARTNER = {'captain_commando': 'ryu'}
CALL_AT = (-12, -13, -11, -10, -9, -8, -7, -6, -5, -4, -3)      # the first whose two frames no motion uses
WINDOW = 110                          # past the Corridor (active from 37) and its block (free on 68)
_magneto_events, _defender_events = WA.attacker_events, WA.defender_events


def fields(s):
    was, ST.SIDES = ST.SIDES, SIDES
    try:
        return ST.fields(s)
    finally:
        ST.SIDES = was


def attacker_events(a, c, pair):
    """the shared setups, Magneto's own, Sentinel's own (test_sentinel.py's flight; the Rocket Punch)"""
    if REAL:
        return P.attacker_events(a, c, pair)
    o = (pair.get('own') or {}).get(a)
    if c['slug'] != 'sentinel' or not o:
        gap, ev = _magneto_events(a, c, pair)
    else:
        seq = lambda f, *steps: (f, 2, 'seq', list(steps) + [(5, [], 1)])
        p, gap = o['press'], o['gap']
        if o['kind'] == 'flyhi':
            f = o['first'] - 3        # the kicks land three frames after the motion starts
            ev = [(f, 2, 'seq', [(2, [], 1), (1, [], 1), (4, [], 1), (4, ['LK', 'HK'], 2), (5, [], 1)]),
                  seq(f + 11, (5, ['HK'], 1)), seq(p, (5, ['HK'], 2))]
        else:
            ev = [seq(p - 4, (2, [], 2), (3, [], 2), (6, ['LP'], 2))]
    t = TUNES.get(f"{c['slug']}|{pair.get('de')}|{a}") or TUNES.get(f"{c['slug']}|*|{a}") or {}
    gap = t.get('gap', gap)
    return gap, [(e[0] + t.get('shift', 0),) + tuple(e[1:]) for e in ev]


OWN = json.loads(PO.SETUPS.read_text(encoding='utf-8')) if PO.SETUPS.exists() else {}
TUNES = json.loads(TUNE.read_text(encoding='utf-8')) if TUNE.exists() else {}


def with_call(ev):
    """the defender's inputs with A1 for two frames in the get-up; a motion entered then keeps its frames"""
    busy = [(e[0], e[0] + sum(x[2] for x in e[3])) for e in ev if e[2] == 'seq']
    f = next((f for f in CALL_AT if not any(a < f + 3 and f < b for a, b in busy)), None)
    if f is not None:
        return ev + [(f, 1, 'seq', [(5, ['A1'], 2)])], f
    # no gap in it: A1 with the motion's own direction on -12
    out, at = [], None
    for e in ev:
        if e[2] == 'seq' and at is None and e[0] <= -4:
            steps = [list(x) for x in e[3]]
            steps[0][1] = list(steps[0][1]) + ['A1']
            e, at = (e[0], 1, 'seq', [tuple(x) for x in steps]), e[0]
        out.append(e)
    return out, at


def defends(d, c, tr=False):
    """test_wakeup_all.py's; the roll row holds nothing after, as without the call (the assist press alone would have
    then_guard() crouch him)"""
    ev = _defender_events(d, c, tr)
    return ev + [(WA.WINDOW, 1, 'release')] if d == 'roll' else ev


PUNISH_WAITS = ("the move's last hit is blocked", 'the guard stun is over', 'the gainer can start a move', 'he comes down', "the reversal's landing or last frames")


def soft_until(s):
    """act_out()'s waits for the attacker's punish give up instead of failing the test: with the call he may be thrown,
    or held in guard by the assist and a hyper, past their time, and there is then no punish (what happened is read)"""
    until = s.until

    def soft(cond, timeout=600, label=None, *a, **k):
        if label not in PUNISH_WAITS:
            return until(cond, timeout, label, *a, **k)
        until('(function() SOFT_N = 0; return true end)()', 2, 'clear')
        return until(f'(function() SOFT_N = SOFT_N + 1; return ({cond}) or SOFT_N >= {timeout - 5} end)()', timeout, label, *a, **k)
    s.until = soft


def setup_ok(r, o, a, c, pair, de):
    """the setup was in place: the spacing on frame 0 (test_wakeup_all.py SPACE_RULE)"""
    if REAL:
        return P.setup_ok(o, a, c, pair)
    kind, tol = WA.SPACE_RULE.get(a, ('gap', 8))
    rel = o.get('rel0')
    if rel is None:
        return False, 'no frame 0'
    gap = attacker_events(a, c, pair)[0]
    if kind == 'gap':
        return abs(rel - gap * WA.U) <= tol, f'{rel:.0f} units on frame 0, wanted {gap * WA.U:.0f}'
    if kind == 'front':
        return rel > 0, f'{rel:.0f} units on frame 0, wanted in front'
    if kind in ('behind', 'near'):
        return rel < 0, f'{rel:.0f} units on frame 0, wanted behind'
    if kind == 'close':
        return 0 < rel <= gap * WA.U + tol, f'{rel:.0f} units on frame 0, wanted at most {gap * WA.U:.0f}'
    return rel > 0, f'{rel:.0f} units on frame 0'


def add(att, slug, cell, doc, A, D):
    a, d, tr = cell['a'], cell['d'], cell['tr']
    # (Magneto's own setups are test_pair_own.py's)
    own = OWN.get(slug, []) if att == 'magneto' else doc['own']
    pair = dict(doc['pair'], de=slug, own={o['id']: o for o in own})
    # (some of Magneto's setups only follow his air-combo slam)
    slam = cell.get('kd') == 'slam' or att == 'magneto' and (a in SLAM.get(slug, ()) or any(c.get('kd') == 'slam' and c['d'] != 'roll' for c in (pair['own'].get(a) or {}).get('cells', [])))
    kd = 'slam' if slam or (pair['own'].get(a) or {}).get('kind') == 'ji' else 'sweep'
    kd = P.kd_of(att, slug, a) if REAL else kd
    tables = {'M': doc['magOnDef'], 'R': doc['defOnMag']}
    title = f'call {att} {slug}: {d} vs {a}' + (' (True Reversals)' if tr else '')
    feats = ['true_reversal'] if tr else []
    WA_real = (WA.attacker_events, WA.defender_events)
    try:
        d_ev, at = with_call(defends(d, D, tr))
        ev = attacker_events(a, A, pair)
        if ev[0] is None:
            raise WA.Skip('no spacing for this setup')
        if at is None:
            raise WA.Skip('no frame for the assist press')
        if REAL:
            n = P.R.nat(att, slug, kd)
            if P.R.first_input(ev[1]) is not None and P.R.first_input(ev[1]) < n['free'] - 4:
                raise WA.Skip(f"his inputs start on {P.R.first_input(ev[1])}, and he is free on {n['free']}")
        else:
            WA.lead_ok(ev[1] + d_ev, D, d == 'roll' and kd != 'slam')
    except WA.Skip as e:
        dsl.manual('pair_call', title, f'not playable: {e}', features=feats)
        return

    def body(s):
        up = WA.up_row(slug, d)
        # (an "up, then a move" row's punish is up_punish.py's, with its own waits; its cell's says 'punish' too, and
        # follow_up() would take it for a bait's s.LP)
        fo = WA.follow_up(dict(cell, ev={'k': 'none'}) if up and att == 'magneto' else cell, A, D, tables, title)
        fo = fo if fo and fo[0] == 'M' and (cell['ev']['k'] == 'punish' or up) else None
        # (a charge reversal comes out on 2 with the call, not on 1: a setup on frame 1 hits him first, so there is no reversal to punish)
        if d == 'srk' and not tr and a != 'bait' and WA.charge_of(D['reversal']):
            fo = None

        def att_events(a_, c, p):
            gap, ev = attacker_events(a_, c, p)
            if fo:
                return gap, ev
            last = max((e[0] + (sum(x[2] for x in e[3]) if e[2] == 'seq' else 0) for e in ev if e[2] != 'release'), default=0)
            # (the shimmy walks back until he guards; after a hit of his he guards at once, as without the call)
            return gap, [e for e in ev if e[2] != 'release'] + [(max(20, last + 2), 2, 'guard', 1)]
        s.watch('sim', **fields(s), **({'r_gt': s.c[WA.DEF].guard_timer, 'm_gt': s.c[WA.ATT].guard_timer} if REAL else {}))
        s.watch('cap', c_hp=s.c[CAP].health, d_hp=s.c[WA.DEF].health, a_hp=s.c[WA.ATT].health, p_hp=s.c[WA.PSY].health)
        soft_until(s)
        WA.attacker_events, WA.defender_events = att_events, lambda d_, c, tr_=False: with_call(defends(d_, c, tr_))[0]
        try:
            (P.real_setup if REAL else WA.setup)(s, a, d, A, D, pair, tr, fo, window=170 if up else WINDOW, kd=kd)
        finally:
            WA.attacker_events, WA.defender_events = WA_real
        s.unwatch('sim')
        s.unwatch('cap')

        def save(r):
            o = WA.observe(r)
            f1 = o and o.get('f1')
            if f1 is None or not r.marks.get('anchor'):
                return r.true(False, 'the trace', 'frame 1', None)
            rows = [[v, g, dd] for v, g, dd in r.watches.get('sim', []) if v >= r.marks['anchor'][0]]
            hp, prev = [], None
            for v, _, dd in r.watches.get('cap', []):
                if prev and v >= f1 - 2:
                    hp += [[v - f1 + 1, k[0], prev[k] - dd[k]] for k in ('d_hp', 'a_hp', 'p_hp', 'c_hp') if dd[k] < prev[k]]
                prev = dict(dd)
            cap_in = next((v - f1 + 1 for v, dd in ((v, dd) for v, _, dd in r.watches.get('sim', [])) if dd.get('c_be')), None)
            ok, why = setup_ok(r, o, a, A, pair, D)
            f = r.marks.get('follow')
            p = OUT / f'{att}_{slug}' / (f'trace_{a}_{d}' + ('_tr' if tr else '') + '.json')
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({'cell': {'att': att, 'def': slug, 'a': a, 'd': d, 'tr': tr}, 'title': title, 'anchor': r.marks['anchor'][0], 'f1': f1,
                                     'follow': f[0] - f1 + 1 if f else None, 'call': at, 'in': cap_in, 'space': [ok, why], 'hp': hp,
                                     'events': [[x, k] for x, k in o['events']], 'rows': rows}, separators=(',', ':')), encoding='utf-8')
            r.say(f"seen: {', '.join(f'{x}: {k}' for x, k in o['events']) or 'nothing'}")
            # (a move that starts on frame 1 from its press there goes first, and the assist comes on 2: Zangief's Double Lariat)
            return r.true(ok and cap_in in (1, 2), 'the setup, and the assist in on 1 or 2', 'yes', f'{why}; assist in on {cap_in}')
        s.check('played', save)

    p1 = '+'.join([slug, PARTNER.get(slug, 'captain_commando') + ('' if slug in PARTNER else ':b')] + [x for x in ('akuma', 'ken') if x != slug][:1])
    test('pair_call', title, features=feats, p1=p1, p2=WA.team(att, 'psylocke', 'storm'), timeout=2600)(body)


if CELLS.exists() and os.environ.get('CALL_CELLS') != 'none':
    # Sentinel's own setups are checked as Magneto's are
    WA.SPACE_RULE.update({'flyhi': ('front', 0), 'proj': ('gap', 8)})
    _doc = {p.stem: json.loads(p.read_text(encoding='utf-8'))['character'] for p in WA.WAKE.glob('*.json') if p.stem != 'index'}
    SLAM = {p.stem: {a['id'] for a in json.loads(p.read_text(encoding='utf-8'))['asDefender']['attacks'] if a.get('kd') == 'slam'} for p in WA.WAKE.glob('*.json') if p.stem != 'index'}
    for key, doc in json.loads((HERE / 'att_cells' / f'{REAL}.json' if REAL else CELLS).read_text(encoding='utf-8')).items():
        att, slug = key.split('|')
        for cell in doc['cells']:
            if REAL:
                if cell['d'] != 'tag' and not (cell['d'] == 'roll' and P.kd_of(att, slug, cell['a']) != 'slam'):
                    add(att, slug, cell, doc, _doc[att], _doc[slug])
                continue
            if key == 'magneto|ryu' and not os.environ.get('CALL_ALL') and not (cell['a'] == 'proj' or cell['d'].startswith('up_')):
                continue                  # (played by test_sim_trace.py: the "(call)" cells)
            add(att, slug, cell, doc, _doc[att], _doc[slug])
