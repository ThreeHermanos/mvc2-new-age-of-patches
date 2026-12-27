"""Every option a defender has as he wakes up against an attacker's setups (Magneto, Sentinel, Cable, Iron Man, Storm),
played and traced from the knockdown as a match gives it (real_kd.py: nobody placed, nobody held down, the attacker
walks to his spot), with test_wakeup_all.py's defences, the attacker's own setups below, and the raw tag
(test_pair_tag.py's). The cells come from att_cells/<attacker>.json (att_cells.ts).

Two passes. In the first both sides play their option and then guard, so the trace shows who is free first and by
how much. att_measured.py reads it and writes att_plans/<attacker>.json: the cells where one side is free with time
for one of his normals. In the second (ATT_PASS=2) that side tries to punish, chosen at run time (s.punish), while the
other keeps guarding; what happens is the cell's verdict.

  PAIR_ATT=sentinel python tools/autotest/run.py --file pair_att -k "att sentinel zangief:" --jobs 3
  PAIR_ATT=sentinel ATT_PASS=2 python tools/autotest/run.py --file pair_att --jobs 3

Traces: build/sim/att/<attacker>_<defender>/trace_<setup>_<defence>[_tr].json, the second pass's in build/sim/att2.
att_tune.json holds calibrations: {"attacker|defender or *|setup": {"gap": dots, "shift": frames, "ev": [...]}}.
"""
import collections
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
import test_sim_trace as ST  # noqa: E402
import test_pair_tag as TG  # noqa: E402
import test_pair_own as PO  # noqa: E402
import real_kd as R  # noqa: E402
import att_measured as AM  # noqa: E402
del dsl.REGISTRY[_n:]

_f = lambda p: json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
ATTACKERS = [x for x in os.environ.get('PAIR_ATT', '').split(',') if x]
SECOND = os.environ.get('ATT_PASS') == '2'
ONLY = set(_f(Path(os.environ['ATT_ONLY']))) if os.environ.get('ATT_ONLY') else None     # a JSON list of 'defender|setup|defence|tr' to play again
ROOT = HERE.parents[1]
OUT = Path(os.environ.get('ATT_OUT') or ROOT / 'build' / 'sim' / ('att2' if SECOND else 'att'))
TUNES = _f(HERE / 'att_tune.json')
_events = WA.attacker_events             # (test_pair_own.py's: Magneto's own setups too)
SLAM = ('tjx', 'dashpsy', 'ji')          # Magneto's setups that need the slam's earlier free frame
STAY = ('tjf', 'tjx', 'dashpsy', 'ji', 'jx', 'thr4', 'thr1', 'proj', 'air0', 'flyhi', 'flylo', 'flk', 'swp', 'la')      # no walk to a spacing first
MAG_OWN = _f(PO.SETUPS)
seq = lambda f, *steps: (f, 2, 'seq', list(steps) + [(5, [], 1)])
WA.SPACE_RULE.update({'flyhi': ('front', 0), 'flylo': ('front', 0), 'proj': ('gap', 8), 'ji': ('front', 0), 'air0': ('front', 0), 'ioh2': ('gap', 8)})
# the motions: (the button's frame) -> its inputs, the button last
QCF = lambda f, btns: seq(f - 4, (2, [], 2), (3, [], 2), (6, btns, 2))
QCB = lambda f, btns: seq(f - 4, (2, [], 2), (1, [], 2), (4, btns, 2))
PROJ = {'sentinel': ['LP'], 'cable': ['LP'], 'iron_man': ['LP'], 'storm': ['LK']}


def own_events(att, o):
    """the attacker's own setups (ownsets.ts): press = the attack's button, first = the setup's first input, up = the jump's"""
    p, k = o['press'], o['kind']
    btn = (o.get('btn') or {})
    if o['id'] == 'swp':                 # Sentinel's sweep again: a press on his first free frame is lost, so on the next
        return [seq(o['first'], (2, [], 1), (2, ['HK'], 2))]
    if o['id'] == 'la':                  # Storm's Lightning Attack: a forward jump, then ↘ + HP + LK
        return [seq(o['first'], (9, [], 3)), seq(o['first'] + 11, (3, ['LK', 'HP'], 2))]
    if k == 'proj':
        return [QCF(p, PROJ[att])]
    if k == 'ji':
        return [seq(o['up'], (9, [], 3)), seq(p, (btn['stick'] if btn['stick'] != 2 else 5, btn['btns'], 2))]
    if k == 'dive':
        return [seq(o['up'], (9, [], 3)), seq(p, (2, ['HP'], 2))]
    if k == 'flyhi':
        f = o['first'] - 3                # the kicks land three frames after the motion starts
        return [(f, 2, 'seq', [(2, [], 1), (1, [], 1), (4, [], 1), (4, ['LK', 'HK'], 2), (5, [], 1)]),
                seq(f + 11, (5, btn['btns'], 1)), seq(p, (5, btn['btns'], 2))]
    if k == 'flylo':
        f = o['first'] - 3
        fly = [(2, [], 1), (1, [], 1), (4, [], 1), (4, ['LK', 'HK'], 2), (5, [], 1)]
        return [(f, 2, 'seq', fly), (f + 12, 2, 'seq', fly), seq(p, (2, btn['btns'], 2))]
    raise KeyError(k)


def tuned(a, c, pair, t):
    """a setup's (spacing, inputs) with a calibration: shift moves it whole, ev replaces its inputs"""
    if t.get('ev'):
        return t.get('gap', 72), [(e[0] + t.get('shift', 0), 2, e[1], *([[tuple(x) for x in e[2]]] if e[1] == 'seq' else e[2:])) for e in t['ev']]
    o = (pair.get('own') or {}).get(a)
    gap, ev = _events(a, c, pair) if not o or c['slug'] == 'magneto' else (o['gap'] or 180, own_events(c['slug'], o))
    return t.get('gap', gap), [(e[0] + t.get('shift', 0),) + tuple(e[1:]) for e in ev]


def attacker_events(a, c, pair):
    return tuned(a, c, pair, TUNES.get(f"{c['slug']}|{pair.get('de')}|{a}") or TUNES.get(f"{c['slug']}|*|{a}") or {})


def kd_of(att, d, a):
    """the knockdown a setup is played after: Magneto's slam where it needs the earlier free frame or, for the tri-jump, where
    his sweep slides through the defender (turning round costs him the super jump)"""
    if att != 'magneto':
        return 'sweep'
    crossed = R.NAT.get(f'{att}|{d}|sweep', {}).get('cross') and f'{att}|{d}|slam' in R.NAT
    return 'slam' if a in SLAM or a == 'tjf' and crossed else 'sweep'


def team_of(att):
    return WA.team(att, 'psylocke', 'storm' if att != 'storm' else 'magneto')


def real_setup(s, a, d, att, de, pair, tr=False, follow=None, window=110, kd='sweep'):
    """test_wakeup_all.py setup()'s place in the tests: the same setup and defence from the real knockdown"""
    gap, a_ev = WA.attacker_events(a, att, pair)
    R.setup(s, a, d, att, de, None if a in STAY else gap, a_ev, WA.defender_events(d, de, tr), follow, window, kd)


def setup_ok(o, a, c, pair):
    """where he stands on frame 0: past the defender only for the setups that go there"""
    rel = o.get('rel0')
    if rel is None:
        return False, 'no frame 0'
    behind = a in ('tjx', 'dashpsy', 'jx')
    return True, f"{abs(rel):.0f} units {'behind' if rel < 0 else 'in front'}" + ('' if behind == (rel < 0) else ', the other side')


def own_of(att, slug, doc):
    return MAG_OWN.get(slug, []) if att == 'magneto' else doc['own']


OVERHEAD = {'up_senen_shuu', 'up_juggernaut_body_press'}      # the reversals that hit through a crouched guard (traced), and are blocked standing


def add(att, slug, cell, doc, A, D, plan=None, out=OUT):
    a, d, tr = cell['a'], cell['d'], cell['tr']
    pair = dict(doc['pair'], de=slug, own={o['id']: o for o in own_of(att, slug, doc)})
    kd = kd_of(att, slug, a)
    title = f'att {att} {slug}: {d} vs {a}' + (' (True Reversals)' if tr else '') + (f", then {plan['bait']}" + (f" ({plan.get('dash', 0)}, {plan['land'] + 1})" if plan.get('land') else '') if plan and plan.get('bait') else '')
    feats = ['true_reversal'] if tr else []
    try:
        gap, ev = attacker_events(a, A, pair)
        if gap is None:
            raise WA.Skip('no spacing for this setup')
        n = R.nat(att, slug, kd)
        if R.first_input(ev) is not None and R.first_input(ev) < n['free'] - 4:
            raise WA.Skip(f"his inputs start on {R.first_input(ev)}, and he is free on {n['free']}")
        WA.defender_events(d, D, tr)
    except WA.Skip as e:
        dsl.manual('pair_att', title, f'not playable: {e}', features=feats)
        return

    # (crouched, but standing against an overhead: Ryu's and Akuma's stepping punch, and the reversals in OVERHEAD)
    stand = 4 if d in OVERHEAD or d == 'tech' and (D['moves'].get('stepHP') or {}).get('guard') == 'overhead' else 1

    def events(a_, c, p):
        gap_, ev_ = attacker_events(a_, c, p)
        last = max((e[0] + (sum(x[2] for x in e[3]) if e[2] == 'seq' else 0) for e in ev_ if e[2] != 'release'), default=0)
        # his setup over, he guards (the shimmy walks back till then); a follow-up of his starts from that guard
        return gap_, [e for e in ev_ if e[2] != 'release'] + [(max(20, last + 2), 2, 'guard', stand)]

    def body(s):
        up = WA.up_row(slug, d)
        s.watch('sim', **ST_fields(s))
        s.watch('cap', d_hp=s.c[WA.DEF].health, a_hp=s.c[WA.ATT].health, p_hp=s.c[WA.PSY].health)
        soft_until(s)
        fo = None
        if plan:
            if plan.get('hold'):
                late_walk(s)
            g = plan['gainer']
            fo = (g, plan['start'], {'port': 2 if g == 'M' else 1, 'side': WA.ATT if g == 'M' else WA.DEF, 'other': WA.DEF if g == 'M' else WA.ATT,
                                     'table': doc['magOnDef' if g == 'M' else 'defOnMag'], 'pose': plan.get('pose'), 'by': plan['by'], 'hold': plan.get('hold'),
                                     'probe': not plan.get('keeps'), **{q: plan[q] for q in ('bait', 'dash', 'land', 'guard') if plan.get(q)}})
        WA.attacker_events = events
        try:
            real_setup(s, a, d, A, D, pair, tr, fo, window=330 if up else 110, kd=kd)
        finally:
            WA.attacker_events = _events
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
                    hp += [[v - f1 + 1, k[0], prev[k] - dd[k]] for k in ('d_hp', 'a_hp', 'p_hp') if dd[k] < prev[k]]
                prev = dict(dd)
            ok, why = setup_ok(o, a, A, pair)
            f = r.marks.get('follow')
            p = out / f'{att}_{slug}' / (f'trace_{a}_{d}' + ('_tr' if tr else '') + '.json')
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({'cell': {'att': att, 'def': slug, 'a': a, 'd': d, 'tr': tr}, 'title': title, 'anchor': r.marks['anchor'][0], 'f1': f1,
                                     'follow': f[0] - f1 + 1 if f else None, 'plan': plan, 'pick': r.get('follow.index') if plan else None, 'space': [ok, why], 'hp': hp,
                                     'events': [[x, k] for x, k in o['events']], 'rows': rows}, separators=(',', ':')), encoding='utf-8')
            r.say(f"seen: {', '.join(f'{x}: {k}' for x, k in o['events']) or 'nothing'}")
            return r.true(ok, 'the setup in place', 'yes', why)
        s.check('played', save)

    test('pair_att', title, features=feats, p1=WA.team(slug), p2=team_of(att), timeout=2600)(body)


def ST_fields(s):
    was, ST.SIDES = ST.SIDES, PT.SIDES
    try:
        # (his guard timer tells the end of a guard stun)
        return {**ST.fields(s), 'r_gt': s.c[WA.DEF].guard_timer, 'm_gt': s.c[WA.ATT].guard_timer}
    finally:
        ST.SIDES = was


WALK_AFTER_GUARD = 13                 # out of a guard stun he can attack at once, but not walk for 13 frames (his guard's lowering, 5/2)


def late_walk(s):
    """the walked-in choices of s.punish count that wait"""
    real = s.punish
    s.punish = lambda pad, cands, *a, **k: real(pad, [{**c, 'startup': c['startup'] + WALK_AFTER_GUARD} if (c.get('approach') or {}).get('kind') == 'walk' else c for c in cands], *a, **k)


WAITS = ("the move's last hit is blocked", 'the guard stun is over', 'the gainer can start a move', 'he comes down', "the reversal's landing or last frames")


def soft_until(s):
    """act_out()'s waits give up instead of failing the test: what happened is read either way"""
    until = s.until

    def soft(cond, timeout=600, label=None, *a, **k):
        if label not in WAITS:
            return until(cond, timeout, label, *a, **k)
        until('(function() SOFT_N = 0; return true end)()', 2, 'clear')
        return until(f'(function() SOFT_N = SOFT_N + 1; return ({cond}) or SOFT_N >= {timeout - 5} end)()', timeout, label, *a, **k)
    s.until = soft


TRY = os.environ.get('ATT_TRY') in ('1', '2')    # the second pass with each of the gainer's normals in turn, plain and out of a dash
TRIES = ROOT / 'build' / 'sim' / 'att_try'
DASHES = _f(HERE / 'dash_speed.json') if (HERE / 'dash_speed.json').exists() else {}      # units a frame, measured from the traces
TIMED = os.environ.get('ATT_TRY') == '2'
ONE = ROOT / 'build' / 'sim' / 'att'       # the first pass
NEAR, DASHED = 60, 300                    # units (a dash's first 9 frames move nobody 300)
DASH = 9                                  # the frames a dash puts before its attack (test_wakeup_all.py act_out)


def timed(plan, doc, trace):
    """ATT_TRY=2: started as soon as his own guard stun is over, out of longer dashes, and against a move that leaves the
    ground timed to be active as the loser lands, or a little before: [(name, plan)]"""
    t = json.loads(trace.read_text(encoding='utf-8'))
    fr, cs = AM.exchange(t)
    x, y = ('m', 'r') if plan['gainer'] == 'M' else ('r', 'm')
    held = [c[0] for c in cs if c[2] == x and c[0] < plan['by']]
    if any(c[2] == x and c[3] != 'guard' for c in cs):
        return []
    last = max(held, default=0)
    go = next((f for f in sorted(fr) if f > max(last, 1) and f < plan['by'] and AM.able(fr[f], x)), None)
    if go is None:
        return []
    up = [f for f in fr if go - 30 <= f < plan['by'] and fr[f][f'{y}_y'] > 0]
    land = max(up) + 1 if up and max(up) + 1 > go else None
    speed = max(10, 1.1 * DASHES.get(t['cell']['att' if x == 'm' else 'def'], 20))
    out = []
    for m in doc['magOnDef' if plan['gainer'] == 'M' else 'defOnMag']['normals']:
        r = max([v for v in m['reach'].values() if v is not None], default=999) * WA.U
        tried = collections.Counter()
        for n in (0, 7, 13, 19, 25):
            lead = m['startup'] + (n + 2 if n else 0)
            for w, at in enumerate([land, land - 5, land - 10] if land else [go + lead]):
                at = max(at, go + lead)
                gap = abs(fr[at]['m_x'] - fr[at]['r_x']) if at in fr else 999
                if at > plan['by'] or gap > r + NEAR + n * speed or tried[w] == 2:
                    continue
                tried[w] += 1                 # (the two shortest dashes that get there)
                name, p = ('dash ' if n else '') + m['name'], {**plan, 'pose': None, 'hold': last or None, 'start': max(plan['start'], last + 1), 'guard': 1 if last and fr[last][f'{x}_st'] == 1 else 4, **({'dash': n} if n else {}), 'land': at - 1}
                out.append((name, p, f"{name} {n} {at}".replace(' ', '_')))
    return [*{o[2]: o for o in out}.values()]


def tries(plan, doc, trace):
    # (those that can't reach are left out: from the nearest the two stand in the first pass while there is time, with
    # NEAR units to spare, or DASHED more out of a dash)
    fr = json.loads(trace.read_text(encoding='utf-8'))
    f1 = fr['f1']
    near = min((abs(q[2]['m_x'] - q[2]['r_x']) for q in fr['rows'] if (plan.get('go') or 1) - 2 <= q[0] - f1 + 1 <= (plan.get('by') or 999)), default=0)
    room = plan['by'] - plan['go'] if plan.get('by') and plan.get('go') else 99
    names = [(pre + m['name'], m['startup'] + (DASH if pre else 0)) for m in doc['magOnDef' if plan['gainer'] == 'M' else 'defOnMag']['normals'] for pre in ('', 'dash ')]
    far = {pre + m['name']: max([v for v in m['reach'].values() if v is not None], default=999) * WA.U + (DASHED if pre else 0) + NEAR for m in doc['magOnDef' if plan['gainer'] == 'M' else 'defOnMag']['normals'] for pre in ('', 'dash ')}
    return [n for n, st in names if st <= room + 1 and far[n] >= near]


_doc = {p.stem: _f(p)['character'] for p in WA.WAKE.glob('*.json') if p.stem != 'index'} if ATTACKERS else {}
for att in ATTACKERS:
    plans = _f(HERE / 'att_plans' / f'{att}.json') if SECOND else {}
    cells = _f(HERE / 'att_cells' / f'{att}.json')
    who = _f(WA.WAKE / f'{att}.json')['character']
    for key, doc in cells.items():
        slug = key.split('|')[1]
        half = dict(doc, pair=dict(doc['pair'], de=slug, own={o['id']: o for o in own_of(att, slug, doc)}))
        for cell in doc['cells']:
            if cell['d'] == 'roll' and (SECOND or kd_of(att, slug, cell['a']) != 'slam'):      # after a sweep he rolls as he lands, before the attacker recovers: no row on the page
                continue
            k = f"{slug}|{cell['a']}|{cell['d']}|{int(cell['tr'])}"
            if ONLY is not None and k not in ONLY:
                continue
            if cell['d'] == 'tag':
                if not SECOND:
                    p = 'ryu' if slug == 'captain_commando' else 'captain_commando'
                    TG.add(slug, cell['a'], cell['tr'], half, who, _doc[slug], cells[f'{att}|{p}']['magOnDef'],
                           kd_of(att, slug, cell['a']), att=att, events=attacker_events, out=OUT, feature='pair_att', play=real_setup)
            elif not SECOND:
                add(att, slug, cell, doc, _doc[att], _doc[slug])
            elif k in plans and TIMED:
                for name, p, folder in timed(plans[k], doc, ONE / f'{att}_{slug}' / (f"trace_{cell['a']}_{cell['d']}" + ('_tr' if cell['tr'] else '') + '.json')):
                    add(att, slug, cell, doc, _doc[att], _doc[slug], {**p, 'bait': name}, TRIES / folder)
            elif k in plans and TRY:
                for name in tries(plans[k], doc, ONE / f'{att}_{slug}' / (f"trace_{cell['a']}_{cell['d']}" + ('_tr' if cell['tr'] else '') + '.json')):
                    add(att, slug, cell, doc, _doc[att], _doc[slug], {**plans[k], 'bait': name}, TRIES / name.replace(' ', '_'))
            elif k in plans:
                add(att, slug, cell, doc, _doc[att], _doc[slug], plans[k])
