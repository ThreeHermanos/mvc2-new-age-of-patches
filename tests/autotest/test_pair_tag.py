"""Every defender's raw tag on wake-up against each of Magneto's setups, played and traced in the game:
the knockdown, placing and setups of test_wakeup_all.py and test_pair_own.py, LP+LK on frame 2 (the
earliest press that counts) or, with True Reversals, on exactly frame 1. The partner is Captain Commando
(Ryu for Captain Commando himself).

Magneto stands guarding once his setup is over. Free before the partner is, he punishes him: the runner
picks what reaches in time (s.punish), a dash in and cr.LK if nothing does.

Each test prints a RESULT line: the tag's start, the partner's first frame, what lands and when, both
sides' free frames and the punish. The traces (build/sim/pairs/magneto_<defender>/trace_<setup>_tag[_tr].json,
test_pair_trace.py's format with the partner as c) are the explorer's scenes, and cast_measured.py turns the
results into its verdicts.

  python tools/autotest/run.py --file pair_tag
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
import test_wakeup_all as WA  # noqa: E402
import test_pair_trace as PT  # noqa: E402
import test_pair_own as PO  # noqa: E402
import test_sim_trace as ST  # noqa: E402
from tag_read import ACT_CHANGE, verdict  # noqa: E402
del dsl.REGISTRY[_n:]

CAP = 2                                # the defender's second slot
SIDES = {**PT.SIDES, 'c': CAP}
PARTNER = {'captain_commando': 'ryu'}
FREE_ON = 89                           # Captain Commando's, his tag attack over (test_wakeup_tag.py)
QUIET = {'dashpsy', 'psy'}             # the kick meets Psylocke: nothing for Magneto to punish
ARMOURED = {'hulk', 'juggernaut', 'sentinel'}
DASH_LK = [(6, [], 1), (5, [], 1), (6, [], 6), (2, ['LK'], 2), (5, [], 1)]


def fields(s):
    was, ST.SIDES = ST.SIDES, SIDES
    try:
        return ST.fields(s)
    finally:
        ST.SIDES = was


def watch(s):
    d, a, c, p = s.c[WA.DEF], s.c[WA.ATT], s.c[CAP], s.c[WA.PSY]
    out = {'p_hp': p.health, 'p_r1': WA.pt(s, WA.PSY, WA.R1)}
    for k, slot, x in (('d', WA.DEF, d), ('a', WA.ATT, a), ('c', CAP, c)):
        out.update({f'{k}_be': x.be, f'{k}_act': x.act, f'{k}_r1': WA.pt(s, slot, WA.R1), f'{k}_hp': x.health, f'{k}_x': x.x, f'{k}_y': x.y,
                    f'{k}_gt': x.guard_timer, f'{k}_gb': WA.pt(s, slot, WA.GUARD_BACK, 's8')})
    s.watch('tag', **out)


def read(r):
    """-> the exchange, by the matrix's frames"""
    o = WA.observe(r)
    if not o or o.get('f1') is None:
        return None
    f1, log = o['f1'], [(v, d) for v, _, d in r.watches.get('tag', [])]
    fr = lambda v: v - f1 + 1
    first = lambda p, a=-3: next((fr(v) for v, d in log if fr(v) >= a and p(d)), None)
    out = {'tag': first(lambda d: d['d_act'] == ACT_CHANGE), 'in': first(lambda d: d['c_be'], 1)}
    seen, prev = [], None
    for v, d in log:
        if prev is not None and fr(v) >= -1:
            for k, who in (('d', 'def'), ('c', 'cap'), ('a', 'att'), ('p', 'psy')):
                if d[f'{k}_hp'] < prev[f'{k}_hp'] and not (k == 'd' and prev['d_hp'] - d['d_hp'] == 1 and d['d_r1'] not in (WA.PL_DAMAGE, WA.PL_CAUGHT)):
                    seen.append([fr(v), who, 'dmg', prev[f'{k}_hp'] - d[f'{k}_hp']])
                if d[f'{k}_r1'] in (WA.PL_DAMAGE, WA.PL_CAUGHT) and prev[f'{k}_r1'] != d[f'{k}_r1']:
                    seen.append([fr(v), who, 'hit' if d[f'{k}_r1'] == WA.PL_DAMAGE else 'thrown', 0])
                if k != 'p' and d[f'{k}_gb'] == 20 != prev[f'{k}_gb']:
                    seen.append([fr(v), who, 'block', 0])
        prev = d
    out['seen'] = seen
    kick = next((f for f, w, k, _ in seen if out['in'] and f > out['in'] and w in ('att', 'psy')), None)
    free = lambda p, a: first(lambda d: d[p + 'r1'] == 0 and d[p + 'y'] <= 0 and (d[p + 'act'] in WA.FREE_ACTS or d[p + 'act'] == WA.ACT_GUARD and d[p + 'gt'] == 0), a + 1)
    out['kick'] = kick
    out['over'] = first(lambda d: d['c_y'] <= 0, out['in'] + 1) if out['in'] else None
    out['free'] = {'att': free('a_', kick or out['in'] or 1), 'cap': free('c_', (out['in'] or 1) + 5) if out['in'] else None}
    out['rel0'] = o['rel0']
    return out


def add(slug, a, tr, half, mag, de, table, kd, att='magneto', events=None, out=None, feature='pair_tag', play=None):
    """events: the attacker's setups where they aren't Magneto's; out: where the traces go; play: what sets it up (test_pair_att.py: the real knockdown)"""
    pair = dict(half['pair'], de=slug)
    title = (f'tag {slug}: {a}' if feature == 'pair_tag' else f'att {att} {slug}: tag vs {a}') + (' (True Reversals)' if tr else '')

    def body(s):
        watch(s)
        s.watch('sim', **fields(s))
        real, mine = WA.attacker_events, events or WA.attacker_events

        def guarding(a_, c, p):
            gap, ev = mine(a_, c, p)
            last = max((e[0] + (sum(x[2] for x in e[3]) if e[2] == 'seq' else 0) for e in ev if e[2] != 'release'), default=0)
            ev = [e for e in ev if e[2] != 'release']
            return gap, ev + [(max(14, last + 2), 2, 'guard', 4)]
        WA.attacker_events = guarding
        try:
            (play or WA.setup)(s, a, 'tag', mag, de, pair, tr, None, window=50, kd=kd)
        finally:
            WA.attacker_events = real
        now = f'(VBL() - MARKS.anchor - {de["getUp"] + WA.rise_extra(att, kd)} + 1 + {WA.ANCHOR_LATE})'
        free = WA.free_expr(s, WA.ATT)
        if a not in QUIET:
            m = s.c[WA.ATT]
            if slug in ARMOURED and not tr:
                # (a hit his armour takes makes the tag wait, and the kick comes on 45-54: he guards until it reaches him)
                s.until(f'{m.guard_timer} > 0 or {WA.pt(s, WA.ATT, WA.R1)} == {WA.PL_DAMAGE} or {now} > 56', 120, 'the kick reaches him')
            s.until(f'({m.act}=={WA.ACT_GUARD} and {m.guard_timer}<={WA.LAG - 1} and {now} > 40) or ({free} and {now} > 40) or {now} >= 95', 120, 'the attacker is free')
            s.p2.release()
            units, cands = WA.U, []
            for n in table['normals']:
                st = 1 if n['input']['stick'] == 2 else 5
                reach = {k: round(v * units, 1) for k, v in n['reach'].items() if v is not None}
                if reach:
                    c = {'name': n['name'], 'seq': [(st, n['input']['btns'], 1), (st, [], 1)] * 6, 'startup': n['startup'], 'reach': reach}
                    cands += [c, {**c, 'name': n['name'] + ' (walked in)', 'approach': {'kind': 'walk', 'speed': table['walk'], 'timeout': 40}}]
            s.punish(s.p2, cands, f'{FREE_ON} - {now}', fallback=lambda f: f.p2.seq(DASH_LK, wait=False), name='follow', lag=WA.LAG, wait=False)
            s.mark('follow')
            s.until(f'{WA.pt(s, CAP, WA.R1)} == {WA.PL_DAMAGE} or {now} >= 105', 80, 'the punish lands, or its time is up')
            s.p2.hold(1)
        s.wait(30)
        s.unwatch('sim')
        s.unwatch('tag')

        def check(r):
            o = read(r)
            if o is None:
                return r.true(False, 'frame 1', 'seen', None)
            v = verdict(o)
            pick = r.get('follow.index')
            f1, rows = WA.observe(r)['f1'], [[t, g, d] for t, g, d in r.watches.get('sim', []) if t >= r.marks['anchor'][0]]
            res = {'def': slug, 'a': a, 'd': 'tag', 'tr': tr, **{k: o[k] for k in ('tag', 'in', 'kick', 'free', 'seen', 'rel0')}, 'pick': pick, 'verdict': v}
            r.say('RESULT ' + json.dumps(res))
            p = (out or PT.OUT) / f'{att}_{slug}' / (f'trace_{a}_tag' + ('_tr' if tr else '') + '.json')
            p.parent.mkdir(parents=True, exist_ok=True)
            fo = r.marks.get('follow')
            p.write_text(json.dumps({'cell': {'att': att, 'def': slug, 'a': a, 'd': 'tag', 'tr': tr}, 'title': title, 'anchor': r.marks['anchor'][0], 'f1': f1,
                                     'follow': fo[0] - f1 + 1 if fo else None, 'verdict': v, 'events': [[f, f'{w}_{k}'] for f, w, k, _ in o['seen']], 'rows': rows},
                                    separators=(',', ':')), encoding='utf-8')
            # on frame 2 (1) the tag starts, unless something met him on frame 1
            hit1 = any(f <= 1 and w == 'def' for f, w, *_ in o['seen'])
            want = 1 if tr else None if hit1 else 2
            return r.true(o['tag'] == want or (hit1 and not tr), 'the tag starts', want, o['tag'])
        s.check('the raw tag', check)
    p1 = '+'.join([slug, PARTNER.get(slug, 'captain_commando') + (':b' if slug != 'captain_commando' else '')] + [x for x in ('akuma', 'ken') if x != slug][:1])
    test(feature, title, features=['true_reversal'] if tr else [], p1=p1, p2=WA.team(att, 'psylocke', 'storm' if att != 'storm' else 'magneto'), timeout=2600)(body)


_own = json.loads(PO.SETUPS.read_text(encoding='utf-8')) if PO.SETUPS.exists() else {}
_doc = lambda slug: json.loads((WA.WAKE / f'{slug}.json').read_text(encoding='utf-8'))
if (WA.WAKE / 'magneto.json').exists():
    _mag = _doc('magneto')['character']
    # Magneto's normals into the partner's boxes
    _tables = {p: _doc(p)['punish']['magOnDef'] for p in ('captain_commando', 'ryu')}
    for f in sorted(WA.WAKE.glob('*.json')):
        if f.name in ('index.json', 'ryu.json'):
            continue                      # (Ryu's: test_wakeup_tag.py)
        doc, own = json.loads(f.read_text(encoding='utf-8')), _own.get(f.stem, [])
        half = dict(doc['asDefender'], pair=dict(doc['asDefender']['pair'], own={o['id']: o for o in own}))
        kds = {}
        for c in doc['asDefender']['cells'] + [c for o in own for c in o['cells']]:
            if c['short'] not in ('n/a', '?') and c['d'] == 'sg':
                kds.setdefault(c['a'], c.get('kd', 'sweep'))
        for a, kd in kds.items():
            for tr in (False, True):
                add(f.stem, a, tr, half, _mag, doc['character'], _tables[PARTNER.get(f.stem, 'captain_commando')], kd)
