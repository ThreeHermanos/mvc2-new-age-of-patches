"""What Flycast showed of every option with Captain Commando called: web/src/design/call_measured.json,
read from test_pair_call.py's traces (build/sim/call/<attacker>_<defender>/).

  python tests/autotest/call_measured.py [--show] [attacker_defender ...]     (pairs named: only those are read again)

"attacker|defender" -> {"setup|defence|tr": verdict}. A verdict is the explorer's cell (side, short, title, ev)
(in: he came in on frame 2, not 1; land: his landing where a hyper's flash held him past 23) and cap, what the assist did: 'leave' (the defender was hit or thrown as he landed), 'hit', 'block', 'whiff' (his
attack met nobody) or 'none' (he never attacked, though nothing had hit the defender). The rules:
  - the first thing that lands decides, as without the call, and what the assist does is said after it;
  - where nothing had landed on either side, or the defender only blocked, an assist that hits makes the cell the
    defender's, and one that is blocked leaves it even with him ahead;
  - where the attacker hit first and the assist then hit him, the cell goes to the side that can act first after it (the
    damage counts for nothing).
Every attacker's but Sentinel's come from the real knockdowns (CALL_REAL, build/sim/call_real; Magneto against Ryu has its own matrix, test_wakeup.py's),
Sentinel's from build/sim/call. His cr.HK (swp) and Fly j.LK (flk) follow his real sweep: played with CALL_REAL=sentinel and CALL_OUT set to build/sim/call.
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

SIM, REAL, OUT = ROOT / 'build' / 'sim' / 'call', ROOT / 'build' / 'sim' / 'call_real', ROOT / 'web' / 'src' / 'design' / 'call_measured.json'
NAMES = {p.stem: json.loads(p.read_text(encoding='utf-8'))['character']['name'] for p in (HERE / 'wakeup').glob('*.json') if p.stem != 'index'}
ROWS = {f'{s}|{r["id"]}': r for s, l in json.loads((ROOT / 'web/src/design/truelow.json').read_text(encoding='utf-8'))['rows'].items() for r in l}
CHARS = json.loads((ROOT / 'web/src/design/profiles.json').read_text(encoding='utf-8'))['chars']
CHARS = {c['slug']: c for c in CHARS}
LAND, SPECIAL = 23, 0x15                # the frame an assist called into frame 1 lands, and looks at its point
MOVES = {'meaty': 'low', 'late': 'low', 'crhp': 'crHP', 'slp': 'sLP', 'shk': 'sHK', 'thr1': 'sHP', 'thr4': 'sHP'}
OWN = {'proj': {'magneto': 'EM Disruptor', 'sentinel': 'Rocket Punch', 'cable': 'Viper Beam', 'iron_man': 'Unibeam', 'storm': 'Typhoon'}, 'tjf': 'air attack', 'tjx': 'cross-up', 'ioh': 'instant overhead',
       'ioh2': 'instant overhead', 'ji': 'jump-in', 'air0': {'magneto': '↓+LK', 'sentinel': '↓+LK', 'iron_man': 'j.↓+HP'}, 'la': 'Lightning Attack', 'flylo': 'cr.LK', 'jx': 'cross-up', 'flyhi': 'j.HK', 'psy': 'Psy-Blade', 'dashpsy': 'Psy-Blade', 'bait': 'punish',
       'swp': 'cr.HK', 'flk': 'j.LK'}
DOES = {'mash': 'jab', 'pb': 'cr.HP', 'tech': 'heavy punch'}


def names_of(cell):
    a, d, att, de = cell['a'], cell['d'], cell['att'], cell['def']
    o = OWN.get(a)
    move = o.get(att) if isinstance(o, dict) else o
    if move is None:
        m = CHARS[att].get(MOVES[a]) or {}
        move = m.get('name', 'attack')
    if d.startswith('up_'):
        mine = ROWS[f'{de}|{d}']['move']
    elif d == 'srk':
        mine = (CHARS[de].get('rev') or {}).get('name', 'special')
    else:
        mine = DOES.get(d, 'attack')
    return NAMES[att], NAMES[de], move, mine


def read(t):
    """-> the exchanges [frame, by, whom, kind], the frame the assist's attack starts, the life each side lost, the frame he lands"""
    cell, fr = t['cell'], C.frames_of(t)
    who = [w for w in 'rmpc' if any(u.get(f'{w}_be') for u in fr.values())]
    cs = [c[:4] for c in C.struck(C.contacts(fr, who, cell['def'], cell['d'].startswith('up_') and cell['def'] == 'zangief', cell['att']), t) if -1 <= c[0]]
    end, punish = C.call_ends(t, fr, cs)
    last = max(end + 26, punish or 0)
    cs = [c for c in cs if c[0] <= last]
    # a block that leaves no hit stop (a projectile's), and a throw broken: the test's own events
    for f, k in t['events']:
        w = {'def_block': 'r', 'att_block': 'm'}.get(k)
        if w and not any(c[2] == w and abs(c[0] - f) <= 1 for c in cs):
            by = 'c' if w == 'm' and fr.get(f, {}).get('c_act') == SPECIAL and f > LAND else {'r': 'p' if cell['a'] in ('psy', 'dashpsy') else 'm', 'm': 'r'}[w]
            cs.append([f, by, w, 'guard'])
        if k == 'tech' and f <= last:
            cs.append([f, 'r', 'm', 'tech'])
    cs.sort(key=lambda c: c[0])
    go = next((f for f in sorted(fr) if f >= 1 and fr[f].get('c_be') and fr[f].get('c_act') == SPECIAL), None)
    # (he lands on 23, later where a hyper's flash held him: his jump in, 0x1C, ends)
    land = next((f for f in sorted(fr) if f >= 1 and fr[f].get('c_be') and fr[f].get('c_act') != 0x1C), LAND)
    lost = {w: sum(n for f, k, n in t['hp'] if k == h and -1 <= f <= last and not (h == 'd' and n == 1)) for w, h in (('r', 'd'), ('m', 'a'))}
    return cs, go, lost, land


def acts_first(t, at):
    """the defender is free before the attacker after the assist's hit on at"""
    import att_measured as M  # (it reads this file's names)
    fr = C.frames_of(t)
    free = lambda w, a: next((f for f in sorted(fr) if f > a and M.able(fr[f], w)), 999)
    return free('r', at) <= free('m', at + 3)


def split(name):
    """<attacker>_<defender>, where either may have a _ of its own"""
    return next((a, name[len(a) + 1:]) for a in NAMES if name.startswith(a + '_') and name[len(a) + 1:] in NAMES)


def pairs(only):
    """the folders of traces to read, by pair"""
    d = {p.name: p for p in SIM.glob('*_*')} | {p.name: p for p in REAL.glob('*_*') if p.name != 'magneto_ryu'}
    return [d[n] for n in sorted(d) if not only or n in only]


def verdict(t):
    cell = t['cell']
    A, D, move, mine = names_of(cell)
    P, cor = ('Ryu', 'Shoryuken') if cell['def'] == 'captain_commando' else ('Captain Commando', 'Corridor')
    cs, go, lost, land = read(t)
    c1 = next((c for c in cs if c[1] == 'c' and c[2] == 'm'), None) or next((c for c in cs if c[1] == 'c' and c[2] == 'p'), None)
    fate = 'leave' if go is None else 'whiff' if c1 is None else 'block' if c1[3] == 'guard' else 'hit'
    pre = [c for c in cs if c[1] != 'c' and c[2] != 'c' and (c1 is None or c[0] <= c1[0])]
    hurt = next((c for c in pre if c[2] == 'r' and c[3] in ('hit', 'throw')), None)
    dealt = next((c for c in pre if c[2] in 'mp' and c[3] in ('hit', 'throw', 'armour')), None)
    first = pre[0] if pre else None
    if fate == 'leave' and not (hurt and hurt[0] <= land):
        fate = 'none'
    # (a throw he breaks is no throw)
    tech = next((c for c in pre if c[3] == 'tech'), None)
    if tech and hurt and hurt[3] == 'throw':
        hurt = next((c for c in pre if c[2] == 'r' and c[3] in ('hit', 'throw') and c[0] > tech[0]), None)
    # (an assist hit before it could attack)
    killed = next((c for c in cs if c[2] == 'c' and (go is None or c[0] <= (c1 or [go + 13])[0])), None)
    on = '' if c1 is None else 'Psylocke' if c1[2] == 'p' else A
    tail = {'leave': f'{P} leaves', 'none': f'{P} is hit on frame {killed[0]}' if killed else f'{P} does not attack', 'whiff': f"{P}'s {cor} misses" if not killed else f'{P} is hit on frame {killed[0]}',
            'block': f'{A} blocks the {cor} on frame {c1[0]}' if c1 else '', 'hit': f'the {cor} hits {on} on frame {c1[0]}' if c1 else ''}[fate]
    V = lambda side, short, title, ev: {'side': side, 'short': short, 'title': title[0].upper() + title[1:], 'ev': ev, 'cap': fate}
    corhit = {'k': 'hitM', 'at': c1[0], 'by': 'cap'} if c1 else None
    say = lambda s: f'{s}; {tail}'
    by = lambda c: {'p': 'psy'}.get(c[1], 'att')
    the = lambda c: 'the Psy-Blade' if c[1] == 'p' else 'the punish' if t.get('follow') is not None and c[0] >= t['follow'] else f'the {move}'
    armour = next((c for c in pre if c[2] == 'r' and c[3] == 'armour'), None)
    pre_txt = f'the armour takes {the(armour)} on frame {armour[0]}, then ' if armour and first is armour else ''
    # an attacker's armour (Sentinel's) takes the defender's move and his own hits after: his hit
    took = dealt if dealt and dealt[3] == 'armour' else None
    if took and hurt and hurt[0] > took[0]:
        pre_txt = f'{A}\'s armour takes the {mine} on frame {took[0]}, then '
        # (a later hit of the defender's still counts, before his or with it)
        took, dealt = None, next((c for c in pre if c[2] == 'm' and c[3] in ('hit', 'throw') and c[0] <= hurt[0]), None)
    if hurt and dealt and hurt[0] == dealt[0]:
        side = 'R' if fate == 'hit' else 'N'
        return V(side, 'trade', say(f'{pre_txt}they hit each other on frame {hurt[0]}'), {'k': 'trade', 'at': hurt[0], 'then': c1[0] if side == 'R' else hurt[0]})
    if dealt and (hurt is None or dealt[0] < hurt[0]):
        rev = 'rev' if cell['d'] == 'srk' or cell['d'].startswith('up_') else 'jab' if cell['d'] == 'mash' else 'chp'
        if dealt[2] == 'p' and not any(c[2] == 'm' and c[3] != 'guard' for c in pre):
            return V('R', 'hits Psylocke', say(f'{pre_txt}the {mine} hits Psylocke on frame {dealt[0]}'), {'k': 'hitPsy', 'at': dealt[0], 'then': 0})
        if dealt[3] == 'throw':
            return V('R', 'throws', say(f'{pre_txt}{D} throws {A} on frame {dealt[0]}'), {'k': 'thrM', 'at': dealt[0]})
        return V('R', 'reversal' if rev == 'rev' else 'hits', say(f'{pre_txt}the {mine} hits {A} on frame {dealt[0]}' + (', his armour takes it' if took else '')), {'k': 'hitM', 'at': dealt[0], 'by': rev})
    if hurt:
        blocked = next((c for c in pre if c[2] == 'm' and c[3] == 'guard' and c[0] < hurt[0]), None)
        saw = next((c for c in pre if c[2] == 'r' and c[3] == 'guard' and c[0] < hurt[0]), None)
        head = f'{A} blocks the {mine} on frame {blocked[0]} and hits {D} on {hurt[0]}' if blocked else \
            f'thrown on frame {hurt[0]}' if hurt[3] == 'throw' else f'{D} blocks on {saw[0]}, then is hit on frame {hurt[0]}' if saw else f'{pre_txt}{the(hurt)} hits on frame {hurt[0]}'
        if fate == 'hit' and c1[2] == 'm' and acts_first(t, c1[0]):
            return V('R', 'Corridor' if cor == 'Corridor' else 'assist', say(head), {'k': 'trade', 'at': hurt[0], 'then': c1[0]})
        if hurt[3] == 'throw':
            return V('M', 'thrown', say(head), {'k': 'thrR', 'at': hurt[0]})
        if blocked:
            return V('M', 'punished', say(head), {'k': 'punish', 'at': hurt[0], 'blocked': blocked[0]})
        return V('M', 'hit', say(head), {'k': 'hitR', 'at': hurt[0], 'how': 'hi', 'by': by(hurt)})
    # nobody was hit before the assist's attack
    held = next((c for c in pre if c[2] == 'r' and c[3] == 'guard'), None)
    met = next((c for c in pre if c[2] == 'm' and c[3] == 'guard'), None)
    head = f'the throw is broken on frame {tech[0]}' if tech else f'{pre_txt}{D} blocks {the(held)} on frame {held[0]}' if held else \
        f'{pre_txt}{A} blocks the {mine} on frame {met[0]}' if met else (f'the armour takes {the(armour)} on frame {armour[0]}' if armour else 'nothing lands')
    if fate == 'hit':
        if c1[2] == 'p':
            return V('R', 'hits Psylocke', say(head), {'k': 'hitPsy', 'at': c1[0], 'then': 0})
        return V('R', 'Corridor' if cor == 'Corridor' else 'assist', say(head), corhit)
    # (after the assist: a hit in its guard stun, or on the assist itself)
    late = next((c for c in cs if c1 and c[0] > c1[0] and c[2] == 'm' and c[1] == 'r' and c[3] in ('hit', 'throw')), None)
    if fate == 'block' and late:
        # (his hit on the assist in between is said with it)
        off = next((c for c in cs if c1[0] < c[0] < late[0] and c[2] == 'c' and c[1] in 'mp' and c[3] in ('hit', 'throw')), None)
        return V('R', 'hits', say(head) + (f'; then {A} hits {P} on {off[0]}, and the {mine} hits {A} on {late[0]}' if off else f'; then the {mine} hits on {late[0]}'), {'k': 'hitM', 'at': late[0], 'by': 'step' if cell['d'] == 'tech' else 'jab' if cell['d'] == 'mash' else 'rev' if cell['d'] == 'srk' else 'chp'})
    back = next((c for c in cs if c1 and c[0] > c1[0] and c[2] == 'r' and c[1] in 'mp' and c[3] in ('hit', 'throw')), None)
    if fate == 'block' and back:          # (his punish, still in time after the assist's attack)
        return V('N', f'block, {A} ahead', say(head) + f'; then {A} {"throws" if back[3] == "throw" else "hits"} {D} on {back[0]}', {'k': 'punish', 'at': back[0], **({'blocked': met[0]} if met else {})})
    grab = next((c[0] for c in pre if tech and c[2] == 'r' and c[3] == 'throw' and c[0] <= tech[0]), None)
    ev = {'k': 'tech', 'at': tech[0], **({'grab': grab} if grab is not None else {})} if tech else {'k': 'blk', 'at': held[0], 'from': held[0], 'crouch': cell['d'] in ('cg', 'pb'), 'by': by(held)} if held else {'k': 'none', **({'blocked': met[0]} if met else {})}
    return V('N', f'block, {D} ahead' if fate == 'block' else 'tech' if tech else 'block' if held or met else 'neutral', say(head), ev)


def pair(d):
    """one pair's verdicts, and the traces that weren't set up"""
    cells, odd = {}, []
    for p in sorted(d.glob('trace_*.json')):
        t = json.loads(p.read_text(encoding='utf-8'))
        c = t['cell']
        key = f"{c['a']}|{c['d']}|{int(c['tr'])}"
        if t.get('in') not in (1, 2) or not t['space'][0]:
            odd.append(f"{d.name} {key}: assist in on {t.get('in')}, {t['space'][1]}")
            continue                                      # (not the cell: it isn't said to be played)
        land = read(t)[3]
        cells[key] = {**verdict(t), **({'in': 2} if t['in'] == 2 else {}), **({'land': land} if land > t['in'] + 22 else {})}
    return d.name, cells, odd


def main():
    show, only = '--show' in sys.argv, [a for a in sys.argv[1:] if not a.startswith('--')]
    out = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    n, odd = collections.Counter(), []
    with ProcessPoolExecutor(4) as ex:
        for name, cells, bad in ex.map(pair, pairs(only)):
            att, slug = split(name)
            out[f'{att}|{slug}'] = cells
            odd += bad
            for key, v in cells.items():
                a, d = key.split('|')[:2]
                n[f"{a:8} {d if not d.startswith('up_') else 'up_':5} {v['side']} {v['short'].replace(NAMES[slug], 'D')} [{v['cap']}]"] += 1
    OUT.write_text(json.dumps(out, separators=(',', ':'), sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    print(sum(n.values()), 'cells read;', len(odd), 'not set up')
    if show:
        for k, x in sorted(n.items()):
            print(f'{x:4} {k}')
    for o in odd[:40]:
        print('  !', o)


if __name__ == '__main__':
    main()
