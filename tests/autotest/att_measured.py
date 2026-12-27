"""What Flycast showed of an attacker's setups (Sentinel, Cable, Iron Man, Storm) against every defender:
docs/wakeup/<attacker>_cells.js (loaded by the page with the attacker, ownsets.ts loadAttCells) and the second pass's plans, from test_pair_att.py's traces.

  python tests/autotest/att_measured.py sentinel --plans      first pass -> att_plans/sentinel.json
  python tests/autotest/att_measured.py sentinel [--show]     both passes -> the verdicts

A verdict is the first thing that lands. Where nothing does, or it is guarded, each side's free frame decides: a side
free while the other is still in a move of his has a try at it in the second pass (every normal of his, walked in
where it must be), and the cell is his only where that hit lands on the other, who guards from the moment he can.
"{defender}" -> {"setup|defence|tr": 1 (as worked out, att_cells/) or {side, short, title, ev}}
"""
import collections
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'tools' / 'autotest')]
import cast_scenes as C  # noqa: E402
import call_measured as CM  # noqa: E402
from tag_read import reread  # noqa: E402

ONE, TWO = ROOT / 'build' / 'sim' / 'att', ROOT / 'build' / 'sim' / 'att2'
OUT = ROOT / 'docs' / 'wakeup'
CM.OWN['proj'].update({'cable': 'Viper Beam', 'iron_man': 'Unibeam', 'storm': 'Typhoon'})
CM.OWN.update({'thr1': {'cable': '→+s.HK'}, 'thr4': {'cable': '→+s.HK'}, 'jx': 'cross-up', 'swp': 'cr.HK', 'flk': 'j.LK', 'flylo': 'cr.LK', 'la': 'Lightning Attack', 'air0': {'iron_man': 'j.↓+HP'}})
FREE, AIR_FREE, GUARD, PREJUMP, AIR_GUARD = {0, 1, 4, 5, 6, 7, 8, 9}, {3, 14}, 0x12, {2, 13}, 0x13
FLYING = 24                              # in flight, between moves: he can attack or fly off, not guard
ATTACKING = {20, 21, 29, 30, 34}         # a normal, a special, a hyper, a throw, a command attack
WALK_AFTER_GUARD = 13                    # (test_pair_att.py)
WALK_IN = 40                             # the most frames a punish may spend walking in


def able(u, w):
    """he can start a move on the ground"""
    return u[f'{w}_r1'] == 0 and u[f'{w}_y'] <= 0 and (u[f'{w}_act'] in FREE or u[f'{w}_act'] == GUARD and u.get(f'{w}_gt', 0) == 0)


def open_(u, w):
    """he is in a move, or landing out of it, and can't guard (a flier's ends as he can act again in flight)"""
    return u[f'{w}_r1'] == 0 and not able(u, w) and u[f'{w}_act'] not in AIR_FREE | PREJUMP | {GUARD, AIR_GUARD, FLYING}


def stuck(t, at, w):
    """hit on `at`, he was still in his move the frame before"""
    u = C.frames_of(t).get(at - 1)
    return u is not None and open_(u, w)


def exchange(t):
    fr = C.frames_of(t)
    who = [w for w in 'rmp' if any(u.get(f'{w}_be') for u in fr.values())]
    cs = [c[:4] for c in C.struck(C.contacts(fr, who, t['cell']['def'], t['cell']['d'].startswith('up_') and t['cell']['def'] == 'zangief', t['cell']['att']), t) if c[0] >= -1]
    for f, k in t['events']:
        w = {'def_block': 'r', 'att_block': 'm'}.get(k)
        if w and not any(c[2] == w and abs(c[0] - f) <= 1 for c in cs):
            cs.append([f, 'm' if w == 'r' else 'r', w, 'guard'])
        if k == 'tech':
            cs.append([f, 'r', 'm', 'tech'])
    return fr, sorted(cs, key=lambda c: c[0])


def free_on(fr, w, after):
    return next((f for f in sorted(fr) if f > after and able(fr[f], w)), None)


def in_air(fr, w, after, land):
    """a fighter who comes down after his move: out of it in the air from this frame, well before the ground frame"""
    up = land and next((k for k in range(after + 1, land) if all(q in fr and fr[q][f'{w}_y'] > 0 and fr[q][f'{w}_r1'] == 0 and fr[q][f'{w}_act'] in AIR_FREE for q in range(k, land - 1))), None)
    return f' (out of the move in the air from {up})' if up and land - up >= 4 else ''


LOW_IN = 8                               # a low from his first free frame is out by here


def under(t, fr, cs):
    """a standing guard held on (toward him too, against a cross-up): free first, the attacker goes low under it"""
    d = t['cell']['d']
    if d not in ('sg', 'ub', 'xg', 'tech', 'fj') or not cs or cs[0][2:] != ['r', 'guard'] or t['cell']['a'] in ('meaty', 'late', 'swp'):
        return None
    met = cs[0][0]
    for c in cs:                                 # (the blocked hits in a row)
        if c[2:] != ['r', 'guard']:
            break
        met = c[0]
    fa, fd, rest = free_on(fr, 'm', met), free_on(fr, 'r', met), [c for c in cs if c[0] > met]
    if fa is None or rest and rest[0][0] <= fa + LOW_IN or not (fd is None or fa < fd + (20 if d == 'sg' else 0)):
        return None
    return {'gainer': 'M', 'start': max(2, fa - 2), 'by': None, 'hold': None, 'pose': None, 'keeps': True}


# the frame a shot has passed over an attacker who ducks it: he keeps his crouch till then (it reaches a standing Cable on 30)
DUCKED = {'cable|roll|srk': 32}


def plan(t, doc):
    """the side with time for a punish: {gainer, start, by, hold, pose}, else None"""
    fr, cs = exchange(t)
    d, last = t['cell']['d'], max(fr)
    low = under(t, fr, cs)
    if any(c[3] in ('hit', 'throw', 'tech') for c in cs):
        return low
    best = None
    for g, x, y, table in (('M', 'm', 'r', doc['magOnDef']), ('R', 'r', 'm', doc['defOnMag'])):
        if g == 'R' and (d == 'mash' or d.startswith('up_')):
            continue                            # (the jabs go on by themselves; the move is what he does)
        # (his option comes first: a defender, or a shimmy, that blocks something punishes only after it, and a jump only after its landing;
        # so does an attacker who blocks the reversal, and one whose own setup is pressed after frame 1 plays it out)
        met = next((c[0] for c in cs if c[2] == x and c[3] in ('guard', 'armour')), None) if g == 'R' or t['cell']['a'] == 'bait' or d.startswith('up_') else None
        lands = 0
        if g == 'R' and d in ('ub', 'nj', 'fj'):
            up = next((k for k in sorted(fr) if k >= 1 and fr[k]['r_y'] > 0), None)
            if up is not None and (met is None or up < met):
                lands = next((k for k in sorted(fr) if k > up and fr[k]['r_y'] <= 0), last + 1)
        if g == 'M' and t['cell']['a'] in ('late', 'thr4'):
            own = next((k for k in range(1, 13) if k in fr and fr[k]['m_act'] in ATTACKING), None)
            if own is not None:
                lands = next((k for k in sorted(fr) if k > own and able(fr[k], 'm')), last + 1)
        f = 1
        while f <= last:
            if f not in fr or not open_(fr[f], y):
                f += 1
                continue
            end = f
            while end + 1 in fr and open_(fr[end + 1], y):
                end += 1
            end += 1                            # his first frame out of it
            begun = next((k for k in range(f, end) if k in fr and fr[k][f'{y}_act'] in ATTACKING), f + 6 if fr[f][f'{y}_act'] in (10, 11) else f)      # (past a dash into it)
            # (from after each thing he has to guard: between two jabs too)
            # (the loser guards from 'start' on: not before his own move has begun, or it never comes)
            # (a shimmy that crouches under the move, and blocks only after it, crouches in the punish play too)
            after = next((c for c in cs if c[2] == x), None)
            low_later = t['cell']['a'] == 'bait' and after is not None and after[0] > end and after[3] == 'guard' and fr[after[0]][f'{x}_st'] == 1
            for held in sorted({c[0] for c in cs if c[2] == x and c[0] < end} | ({0} if not any(c[2] == x and c[0] <= f for c in cs) and not (met is not None and met < end) else set())):
                go = next((k for k in range(max(1, f, held + 1, lands), end) if k in fr and able(fr[k], x)), None)
                if go is None or end > last:
                    continue
                room, dist = end - go, abs(fr[go]['m_x'] - fr[go]['r_x'])
                for m in table['normals']:
                    r = max([v for v in list(m['reach'].values()) + [m.get('rev'), m.get('step')] if v is not None], default=None)
                    if r is None:
                        continue
                    far = max(0, dist - r * 5 / 3)
                    slack = room - m['startup'] - far / max(table['walk'], .1) - (WALK_AFTER_GUARD if far and held else 0)
                    if slack >= -1 and dist - r * 5 / 3 <= WALK_IN * table['walk'] and (best is None or slack > best[0]):
                        air = any(fr[k][f'{y}_y'] > 0 for k in range(f, end))
                        best = (slack, {'gainer': g, 'start': max(2, held + 1, go - 6 if not held else 0, begun + 2, lands - 6 if g == 'M' else 0), 'by': end, 'go': go, 'hold': held or None, 'pose': 'rev' if air or d == 'srk' and g == 'M' else None,
                                        **({'guard': 1} if (held and fr[held][f'{x}_st'] == 1) or low_later else {})})
                        if low_later:
                            best[1].update({'hold': DUCKED.get('|'.join(str(t['cell'][q]) for q in ('att', 'def', 'd'))), 'pose': None})
            f = end + 1
    return best[1] if best else low


def strays(t, t2):
    """the first frame the loser of the second pass does something else than he did in the first, before the punish: the
    play answers nothing then (None: the same all the way)"""
    if t2.get('follow') is None or t2['plan'].get('keeps'):
        return None
    y, one, two = 'r' if t2['plan']['gainer'] == 'M' else 'm', C.frames_of(t), C.frames_of(t2)
    struck = min([c[0] for c in exchange(t2)[1] if c[2] == y and c[3] != 'guard'], default=999)
    for f in range(1, min(t2['follow'], struck, max(one))):
        u, v = one.get(f), two.get(f)
        if u and v and (u[f'{y}_r1'], u[f'{y}_act']) != (v[f'{y}_r1'], v[f'{y}_act']) and open_(u, y):
            return f
    return None


def upset(t, t2):
    """the punisher is hit before his punish by something he guarded or that missed him in the first pass: his guard changed,
    and the play answers nothing (one his armour takes stops nobody)"""
    x, fo = 'm' if t2['plan']['gainer'] == 'M' else 'r', t2.get('follow') or 999
    was, now = [c for c in exchange(t)[1] if c[2] == x], exchange(t2)[1]
    # (what he blocks first he blocks here too: a hit before it, or his armour instead of his guard, is another option)
    # (one that comes only after the time to punish says nothing about the punish)
    block = next((c for c in was if c[3] == 'guard' and c[0] <= (t2['plan'].get('by') or 999)), None)
    # (after a setup of his own the attacker may well beat the defender's next move to it)
    if block and block == was[0] and (x == 'r' or t['cell']['a'] == 'bait') and not t2['plan'].get('keeps') and not any(c[2] == x and c[3] == 'guard' and abs(c[0] - block[0]) <= 1 for c in now):
        return True
    return any(c[2] == x and c[0] <= fo and c[3] in ('hit', 'throw') and not any(c[3] == q[3] and abs(c[0] - q[0]) <= 1 for q in was) for c in now)


KEEPS_FOR = 8                            # a walked-in low counts while he has been free no longer than this


def goes_low(t, t2):
    """the second pass's low landed under the standing guard, before he had time to see it come"""
    if not t2 or t2.get('follow') is None or not (t2['plan'] or {}).get('keeps'):
        return False
    late = [c for c in exchange(t2)[1] if c[0] >= t2['follow'] and c[3] in ('hit', 'throw', 'armour')]
    if not late or late[0][2] != 'r':
        return False
    fr, cs = exchange(t)
    fd = free_on(fr, 'r', max([c[0] for c in cs if c[2:] == ['r', 'guard'] and c[0] < t2['follow']], default=0))
    return fd is None or late[0][0] <= fd + KEEPS_FOR


# the special a punch pressed over and over, or two together, gives these once nothing was blocked: it comes out of the normal, or in its place
PRESSED = {'zangief': 'Double Lariat', 'sonson': 'Fuusetsu Zan', 'silver_samurai': 'Hyakuretsutou'}


def verdict(t, t2, cell):
    """t: the first pass; t2: the second, if the cell had one"""
    A, D, move, mine = CM.names_of(t['cell'])
    fr, cs = exchange(t)
    a, d = t['cell']['a'], t['cell']['d']
    first = next((c for c in cs if c[1] == 'r'), None)
    if d in ('mash', 'pb', 'tech') and first and fr[first[0]]['r_act'] == CM.SPECIAL:
        mine = PRESSED.get(t['cell']['def'], mine)
    V = lambda side, short, title, ev: {'side': side, 'short': short, 'title': title[0].upper() + title[1:], 'ev': ev}
    the = lambda c: 'the Psy-Blade' if c[1] == 'p' else f'the {move}'
    by = lambda c: 'psy' if c[1] == 'p' else 'att'
    lows = goes_low(t, t2)
    if lows:
        cs = [c for c in cs if c[0] < t2['follow']]             # (he goes low before what came after)
    hurt = next((c for c in cs if c[2] == 'r' and c[3] in ('hit', 'throw')), None)
    dealt = next((c for c in cs if c[2] in 'mp' and c[3] in ('hit', 'throw', 'armour')), None)
    tech = next((c for c in cs if c[3] == 'tech'), None)
    armour = next((c for c in cs if c[2] == 'r' and c[3] == 'armour'), None)
    grab = hurt[0] if tech and hurt and hurt[3] == 'throw' and hurt[0] <= tech[0] else None
    if grab is not None:
        hurt = next((c for c in cs if c[2] == 'r' and c[3] in ('hit', 'throw') and c[0] > tech[0]), None)
    pre = f'the armour takes {the(armour)} on frame {armour[0]}; ' if armour and (not hurt or armour[0] < hurt[0]) and (not dealt or armour[0] <= dealt[0]) else ''
    # an attacker's armour (Sentinel's) takes the move, and his own hits after: his hit
    if dealt and dealt[3] == 'armour' and hurt and hurt[0] > dealt[0]:
        pre = f"{A}'s armour takes the {mine} on frame {dealt[0]}; "
        dealt = next((c for c in cs if c[2] == 'm' and c[3] in ('hit', 'throw') and c[0] <= hurt[0]), None)
    # and with nothing of his after it: the armour's hit is no lead, unless a later one goes through (sentinel.ts)
    took = dealt if dealt and dealt[3] == 'armour' else None
    if took:
        pre = f"the {mine} hits {A} on frame {took[0]}, and his armour takes it; "
        dealt = next((c for c in cs if c[2] in 'mp' and c[3] in ('hit', 'throw')), None)
    if hurt and dealt and hurt[0] == dealt[0]:
        return V('N', 'trade', f'{pre}they hit each other on frame {hurt[0]}', {'k': 'trade', 'at': hurt[0], 'then': hurt[0]})
    if dealt and (hurt is None or dealt[0] < hurt[0]):
        rev = 'rev' if d == 'srk' or d.startswith('up_') else 'jab' if d == 'mash' else 'chp'
        if dealt[2] == 'p' and not any(c[2] == 'm' and c[3] != 'guard' for c in cs):
            return V('R', 'hits Psylocke', f'{pre}the {mine} hits Psylocke on frame {dealt[0]}', {'k': 'hitPsy', 'at': dealt[0], 'then': 0})
        if dealt[3] == 'throw':
            return V('R', 'throws', f'{pre}{D} throws {A} on frame {dealt[0]}', {'k': 'thrM', 'at': dealt[0]})
        return V('R', 'reversal' if rev == 'rev' else 'hits', f'the {mine} hits {A} on frame {dealt[0]}, after his armour took it on {took[0]}' if took else f'{pre}the {mine} hits {A} on frame {dealt[0]}',
                 {'k': 'hitM', 'at': dealt[0], 'by': rev})
    if hurt:
        saw = next((c for c in cs if c[2] == 'r' and c[3] == 'guard' and c[0] < hurt[0]), None)
        if hurt[3] == 'throw':
            return V('M', 'thrown', f'{pre}thrown on frame {hurt[0]}', {'k': 'thrR', 'at': hurt[0]})
        ev = {'k': 'hitR', 'at': hurt[0], 'how': 'hi', 'by': by(hurt)}
        if armour and pre:
            ev = {'k': 'arm', 'at': armour[0], 'how': 'hi', 'by': 'att', 'brk': hurt[0]}
        return V('M', 'hit', f'{pre}{the(hurt)} hits on frame {hurt[0]}' if not saw else f'{D} blocks on {saw[0]}, then is hit on frame {hurt[0]}', ev)
    if tech:
        return V('N', 'tech', f'the throw is broken on frame {tech[0]}', {'k': 'tech', 'at': tech[0], **({'grab': grab} if grab is not None else {})})
    held = next((c for c in cs if c[2] == 'r' and c[3] == 'guard'), None)
    met = next((c for c in cs if c[2] == 'm' and c[3] == 'guard'), None)
    head = pre + (f'{D} blocks {the(held)} on frame {held[0]}' if held else f'{A} blocks the {mine} on frame {met[0]}' if met else '')
    head = head or (pre if took else '') or ('they miss each other' if any(open_(u, 'r') or open_(u, 'm') for f, u in fr.items() if f >= 1) else 'nothing happens')
    head = head.removesuffix('; ')
    jumps = d in ('ub', 'nj', 'fj') and not cs
    if jumps:
        head = f'{D} jumps clear'
    # the second pass: the hit on the side still in his move
    soaked, tail0 = None, ''
    if t2 and t2.get('follow') is not None:
        g = t2['plan']['gainer']
        x, y = ('m', 'r') if g == 'M' else ('r', 'm')
        _, c2 = exchange(t2)
        late = [c for c in c2 if c[0] >= t2['follow'] and c[3] in ('hit', 'throw', 'armour')]
        # (what the punisher's own armour takes doesn't stop him: he hits through it)
        through = next((c for c in c2 if c[2] == x and c[3] == 'armour' and not any(q[2] == x and q[3] == 'armour' and abs(q[0] - c[0]) <= 1 for q in cs)), None)
        late = [c for c in late if not (c[2] == x and c[3] == 'armour')]
        if late and late[0][2] == y and late[0][3] == 'armour':
            # (it is a punish only if a later hit goes through the armour)
            soaked = late[0]
            late = [c for c in late if c[3] != 'armour']
            if not late or late[0][2] != y:
                late, tail0 = [], f"; {D if y == 'm' else A} hits {A if y == 'm' else D} on {soaked[0]}, and the armour takes it"
        if late and late[0][2] == y and not t2['plan'].get('keeps') and not stuck(t2, late[0][0], y):
            late = []                            # (free by then, he only didn't guard)
        if late and late[0][2] == y and (lows or not t2['plan'].get('keeps')):
            at, tail = late[0][0], f', after the armour took it on {soaked[0]}' if soaked else ''
            if through and through[0] < at and not lows:
                who, foe = (A, D) if g == 'M' else (D, A)
                return V(g, 'punished', f"{who}'s armour takes the {mine if g == 'M' else move} on frame {through[0]}, and {who} hits {foe} on {at}{tail}",
                         {'k': 'punish', 'at': at, 'from': t2['follow']} if g == 'M' else {'k': 'hitM', 'at': at, 'by': 'step'})
            if g == 'M':
                if t2['plan'].get('keeps'):
                    return V('M', 'blocked, then low', f'{head}; {A} goes low under the standing guard on {at}', {'k': 'blk', 'at': held[0], 'from': held[0], 'crouch': False, 'by': by(held), 'then': at})
                if met and at <= met[0] or took and at <= took[0]:
                    return V('M', 'punished', f'{A} hits {D} on {at}{tail}, before the {mine} comes out', {'k': 'punish', 'at': at, 'from': t2['follow']})
                return V('M', 'punished', f'{head}; {A} hits {D} on {at}{tail}', {'k': 'punish', 'at': at, **({'blocked': met[0]} if met else {'from': t2['follow']})})
            return V('R', 'punished', f'{head}; {D} hits {A} on {at}{tail}', {'k': 'hitM', 'at': at, 'by': 'step', **({'blocked': held[0]} if held else {})})
    after = max([c[0] for c in cs if c[0] <= 60], default=cs[0][0] if cs else 1)
    fa, fd = free_on(fr, 'm', after), free_on(fr, 'r', after)
    da, dd = in_air(fr, 'm', after, fa), in_air(fr, 'r', after, fd)
    tail = '' if fa is None or fd is None or not (held or met) else f'; both are free on {fa}' if fa == fd else f'; {D} is free on {fd}{dd}, {A} on {fa}{da}'
    flies = next((f for f in sorted(fr) if f > after and fr[f]['m_act'] == FLYING), None) if fa is None and fd is not None and (held or met) else None
    if flies is not None:
        tail = f'; {D} is free on {fd}, and {A} can act again on {flies}, still in flight'
    tail += tail0
    if t2 and not tail0:
        tail += f", and none of {(A if t2['plan']['gainer'] == 'M' else D)}'s normals lands in time"
    ev = {'k': 'blk', 'at': held[0], 'from': held[0], 'crouch': d in ('cg', 'pb'), 'by': by(held)} if held else {'k': 'esc'} if jumps else {'k': 'arm', 'at': armour[0], 'how': 'hi', 'by': 'att'} if armour else {'k': 'none', **({'blocked': met[0]} if met else {'took': took[0]} if took else {})}
    return V('N', 'block' if held or met else 'armour' if armour or took or tail0 else 'escapes' if jumps else 'neutral', head + tail, ev)


def tag(slug, v, att):
    P = 'Ryu' if slug == 'captain_commando' else 'Captain Commando'
    say = lambda s: s.replace('{D}', CM.NAMES[slug]).replace('{P}', P).replace('{A}', CM.NAMES[att])
    return {**v, 'short': say(v['short']), 'title': say(v['title'])}


NAT = json.loads((HERE / 'real_nat.json').read_text(encoding='utf-8'))


def turned(att, slug, a):
    """his sweep slid through the defender, who turns round on frame 1"""
    return bool(NAT.get(f'{att}|{slug}|sweep', {}).get('cross')) and a not in ('tjx', 'dashpsy', 'ji', 'tjf')


def same(v, cell):
    """it came out as worked out: the rule's own words stay"""
    e, w = v['ev'], cell['ev']
    return v['side'] == cell['side'] == 'M' and e['k'] == w['k'] and e.get('at') == w.get('at') and e['k'] in ('hitR', 'thrR')


def pair(q):
    att, slug, doc, plans = q
    out, bad, n = {}, [], collections.Counter()
    cells = {f"{c['a']}|{c['d']}|{int(c['tr'])}": c for c in doc['cells']}
    for key, cell in cells.items():
        a, d, tr = key.split('|')
        name = f'trace_{a}_{d}' + ('_tr' if tr == '1' else '') + '.json'
        p = ONE / f'{att}_{slug}' / name
        if d == 'roll':
            # (played after the slam only, where no roll comes; after a sweep he is gone before anything is ready)
            if p.exists() and not plans:
                v = verdict(json.loads(p.read_text(encoding='utf-8')), None, cell)
                out[key] = {**v, 'title': 'No roll: ' + v['title'][0].lower() * (not v['title'].startswith(CM.NAMES[slug])) + v['title'][0 if v['title'].startswith(CM.NAMES[slug]) else 1:]}
            continue
        if not p.exists():
            bad.append(f'{slug}|{key}: not played')
            continue
        t = json.loads(p.read_text(encoding='utf-8'))
        if d == 'tag':
            if not plans:
                out[key] = tag(slug, reread(t), att)
            continue
        if not t['space'][0]:
            bad.append(f"{slug}|{key}: {t['space'][1]}")
            continue
        if plans:
            q2 = plan(t, doc)
            if q2:
                out[f'{slug}|{key}'] = q2
            continue
        p2 = TWO / f'{att}_{slug}' / name
        t2 = json.loads(p2.read_text(encoding='utf-8')) if p2.exists() else None
        off = t2 and strays(t, t2)
        if off or t2 and upset(t, t2):
            bad.append(f'{slug}|{key}: not set up, ' + (f'the punish play strays on {off}' if off else 'the punisher is hit, or drops his guard, before his punish'))
            t2 = None
        v = verdict(t, t2, cell)
        if d == 'srk' and not any(k == 'def_attacks' for _, k in t['events']) and v['side'] != 'R' and v['ev']['k'] != 'none' and not same(v, cell):
            # (what the motion's own directions do)
            turns = v['ev'].get('k') == 'blk' and turned(att, slug, a)
            v['title'] = 'No reversal: ' + ("the motion's last ↘ is ↙ once {D} turns, and " if turns else '') + v['title'][0].lower() * (not v['title'].startswith(CM.NAMES[slug])) + v['title'][0 if v['title'].startswith(CM.NAMES[slug]) else 1:]
        if d == 'fj' and turned(att, slug, a) and v['side'] == 'M' and v['ev'].get('at') == 1:
            # (act_turn asks for a walk before a jump)
            v['title'] = '{D} turns round and steps for a frame before the jump: ' + v['title'][0].lower() + v['title'][1:]
            v['title'] = v['title'].replace('{D}', CM.NAMES[slug])
            out[key] = v
            n[f"{a:7} {d:5} {cell['side']} {cell['ev']['k']:6} -> {v['side']} {v['ev']['k']:6} he turns first"] += 1
            continue
        dd = 'up_' if d.startswith('up_') else d
        n[f"{a:7} {dd:5} {cell['side']} {cell['ev']['k']:6} -> {v['side']} {v['ev']['k']:6}" + ('' if v['ev'].get('at') == cell['ev'].get('at') or v['ev']['k'] == 'none' else ' other frame')] += 1
        v['title'] = v['title'].replace('{D}', CM.NAMES[slug])
        out[key] = 1 if same(v, cell) else v
    return slug, out, bad, n


def main():
    att, plans, show = sys.argv[1], '--plans' in sys.argv, '--show' in sys.argv
    docs = json.loads((HERE / 'att_cells' / f'{att}.json').read_text(encoding='utf-8'))
    only = [x for x in sys.argv[2:] if not x.startswith('--')]
    all_, bad, n = {}, [], collections.Counter()
    with ProcessPoolExecutor(6) as ex:
        for slug, out, b, c in ex.map(pair, [(att, k.split('|')[1], d, plans) for k, d in docs.items() if not only or k.split('|')[1] in only]):
            all_.update(out if plans else {slug: out})
            bad += b
            n += c
    p = HERE / 'att_plans' / f'{att}.json' if plans else OUT / f'{att}_cells.js'
    p.parent.mkdir(parents=True, exist_ok=True)
    if not only or plans:
        js = json.dumps(all_, separators=(',', ':'), sort_keys=True, ensure_ascii=False)
        if not plans:
            js = f'/* Made by tests/autotest/att_measured.py from Flycast traces. Do not edit by hand. */\n(window.MVC2_ATT=window.MVC2_ATT||{{}}).{att}={js};'
        p.write_text(js + '\n', encoding='utf-8', newline='\n')
    print(len(all_) if plans else sum(len(x) for x in all_.values()), 'plans' if plans else 'cells read;', len(bad), 'not played or not set up')
    if show:
        for k, x in sorted(n.items()):
            print(f'{x:5} {k}')
    c = collections.Counter(b.split('|')[1] + (' not played' if 'not played' in b else ' not set up') for b in bad)
    print(dict(c))
    for b in bad[:30]:
        print('  !', b)


if __name__ == '__main__':
    main()
