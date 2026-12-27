"""What Flycast showed of every cell of Magneto's pages: web/src/design/cast_measured.json, which
web/src/design/ownsets.ts puts over the worked-out verdicts.

  python tests/autotest/cast_measured.py [--show]      (after the pair_trace, pair_own and pair_tag tests)

Read from the tests' traces (build/sim/pairs/magneto_<defender>/), held against the cell each was played
for (wakeup/<defender>.json, pair_rolls.json). For each defender, 'setup|defence|tr':
  1                 the verdict and its frame are what happened
  a verdict         the same exchange on another frame (his punish's own frame, most often), or another one;
                    every raw tag's is the test's own (test_pair_tag.py verdict)
An "up on frame 1, then a move" row (truelow.json) has no worked-out verdict: each cell's is read from its trace
(up_seen), Ryu's from his page's own tests. Magneto's own setups' other cells are pair_own_measured.py's. A cell whose trace shows an exchange this file has
no wording for is left as it was and listed: it needs looking at."""
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'tools' / 'autotest')]
import dsl  # noqa: E402
import bait_punish  # noqa: E402
import up_punish  # noqa: E402
import test_wakeup_all as WA  # noqa: E402

SIM = ROOT / 'build' / 'sim' / 'pairs'
OUT = ROOT / 'web' / 'src' / 'design' / 'cast_measured.json'
NAMES = {p.stem: json.loads(p.read_text(encoding='utf-8'))['character']['name'] for p in WA.WAKE.glob('*.json') if p.stem != 'index'}


def trace(slug, c):
    p = SIM / f'magneto_{slug}' / f"trace_{c['a']}_{c['d']}{'_tr' if c['tr'] else ''}.json"
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else None


def tag(slug, v):
    who = {'D': NAMES[slug], 'P': 'Ryu' if slug == 'captain_commando' else 'Captain Commando', 'A': 'Magneto'}
    return {**v, 'short': v['short'].format(**who), 'title': v['title'].format(**who)}


BAIT = json.loads(bait_punish.OUT.read_text(encoding='utf-8')) if bait_punish.OUT.exists() else {}


def seen(c, t, slug=None):
    """-> 1, the verdict it came out as, or a word for what isn't handled"""
    ev, first, fo = dict(c['ev']), {}, t.get('follow') or 999
    for f, k in t['events']:
        first.setdefault(k, f)
    want, never, at = WA.expected(c)
    want = [k for k in want if k != 'push']          # (test_wakeup_all.py's own key, not an event: the test checks it)
    late = {k: f for k, f in first.items() if f < fo}
    if ev['k'] == 'punish' and 'att_hit' in late:
        f, b = first['att_hit'], first.get('att_block', 999)
        return {'side': 'R', 'short': 'reversal' if c['d'] == 'srk' else 'hits back', 'title': f'Blocked on frame {b}, then hits Magneto on {f}' if b < f else f'It hits Magneto on frame {f}',
                'ev': {'k': 'hitM', 'at': f, 'by': {'mash': 'jab', 'pb': 'chp'}.get(c['d'], 'rev')}}
    if any(k not in first for k in want) or any(k in late for k in never):
        return 'other: ' + ' '.join(f'{k}@{f}' for k, f in sorted(first.items(), key=lambda q: q[1])[:6])
    if ev['k'] == 'punish':
        hit = min((f for k, f in first.items() if k in ('def_hit', 'def_dmg') and f >= min(fo, 999)), default=None)
        blocked = first.get('att_block') if ev.get('blocked') else None
        head = c['title'].split(';')[0].removesuffix(': punished') if c['a'] == 'bait' else c['title'].split(':')[0]
        if c['a'] == 'bait' and bait_punish.punish_at(t) is None:
            hit = None                                 # (he was free: no punish)
        if hit is None:
            if blocked is None:
                return {'side': 'N', 'short': 'whiffs', 'title': 'It misses, and nothing of Magneto\'s reaches in time', 'ev': {'k': 'none'}}
            return {'side': 'N', 'short': 'block', 'title': f"{head}; nothing of Magneto's reaches in time", 'ev': {'k': 'none'}}
        won = BAIT.get(f"{slug}|{c['d']}|{int(c['tr'])}") if c['a'] == 'bait' else None
        if won:
            how = f"a dash and his {won['move'][5:]}" if won['move'].startswith('dash ') else f"his {won['move']}"
            return {'side': 'M', 'short': 'punished', 'title': f"{head}; Magneto is free in time, and {how} {'hit' if won['move'].startswith('dash ') else 'hits'} the recovery", 'ev': {**ev, 'at': hit, **({'blocked': blocked} if blocked else {})}}
        if hit == ev['at'] and blocked == ev.get('blocked'):
            return 1
        return {k: c[k] for k in ('side', 'short', 'title')} | {'ev': {**ev, 'at': hit, **({'blocked': blocked} if blocked else {})}}
    if at is None or not want:
        return 1
    key = 'brk' if ev['k'] == 'arm' and ev.get('brk') else 'at'
    if any(first[k] == at for k in want):
        return 1
    return {k: c[k] for k in ('side', 'short', 'title')} | {'ev': {**ev, key: min((first[k] for k in want), key=lambda f: abs(f - at))}}


UP_OUT = ROOT / 'web' / 'src' / 'design' / 'up_measured.json'
HITS = {'meaty': 'cr.LK', 'late': 'cr.LK', 'crhp': 'cr.HP', 'slp': 's.LP', 'tjf': '↓+LK', 'tjx': 'j.HK', 'thr4': 's.HP', 'thr1': 's.HP', 'dashpsy': 'Psy-Blade',
        'proj': 'EM Disruptor', 'ioh': 'instant overhead', 'ioh2': 'instant overhead', 'ji': 'jump-in', 'air0': '↓+LK', 'flyhi': 'j.HK'}
UP_PUNISH = json.loads(up_punish.OUT.read_text(encoding='utf-8')) if up_punish.OUT.exists() else {}


def up_seen(t, r, slug, foe='Magneto', hits=None):
    """An "up, then a move" cell's verdict: the first thing that lands. foe: the attacker's name; hits: his attacks' names"""
    a, mv, who = t['cell']['a'], r['move'], NAMES[slug]
    ev, first = up_punish.events(t), {}
    for f, k in ev:
        first.setdefault(k, f)
    at = {k: first[k] for k in ('def_hit', 'def_thrown', 'att_hit', 'att_thrown', 'att_block', 'psy_hit') if k in first}
    if up_punish.punish_at(t):                       # (what comes from his follow-up on is the punish: below)
        at = {k: f for k, f in at.items() if f < t['follow']}
    hit, by = (hits or HITS).get(a, 'attack'), 'psy' if a == 'dashpsy' else 'att'
    V = lambda side, short, title, ev: {'side': side, 'short': short, 'title': title, 'ev': ev}
    f = min(at.values(), default=None)
    now = {k for k, x in at.items() if x == f}
    fr = up_punish.frames(t)
    if 'def_hit' in now and not any(fr[x]['r_r1'] in (2, 3) for x in (f, f + 1) if x in fr):
        # life lost and no flinch: his move goes on
        back = min((first[k] for k in ('att_hit', 'att_thrown') if k in first), default=None)
        how = 'throws' if back and first.get('att_thrown') == back else 'hits'
        return V('R' if back else 'N', 'armour', f'Armour takes the {hit} on frame {f}; the {mv} ' + (f'{how} {foe} on {back}' if back else f"is blocked on {first['att_block']}" if 'att_block' in first else f'misses {foe}'),
                 {'k': 'arm', 'at': f, 'how': 'hi', 'by': by, **({'back': {'at': back, 'by': 'rev'}} if back else {})})
    if {'def_hit', 'att_hit'} <= now:
        return V('N', 'trade', f'The {hit} and the {mv} hit each other on frame {f}', {'k': 'trade', 'at': f, 'then': f})
    if 'def_hit' in now:
        return V('M', 'hit', f'The {hit} hits on frame {f}, ' + ('in the jump\'s start-up' if f < r['starts'] else f'out of the {mv}'), {'k': 'hitR', 'at': f, 'how': 'hi', 'by': by})
    if 'def_thrown' in now:
        return V('M', 'thrown', f'Thrown on frame {f}, out of the {mv}', {'k': 'thrR', 'at': f})
    if 'att_thrown' in now:
        return V('R', 'throws', f'The {mv} throws {foe} on frame {f}', {'k': 'thrM', 'at': f})
    if 'att_hit' in now:
        return V('R', 'reversal', f'The {mv} hits {foe} on frame {f}', {'k': 'hitM', 'at': f, 'by': 'rev'})
    if 'psy_hit' in now:
        return V('R', 'hits Psylocke', f'The {mv} hits Psylocke on frame {f}', {'k': 'hitPsy', 'at': f, 'then': 0})
    # nobody is hit first: blocked, or a miss, then Magneto's punish where one reaches (up_punish.py)
    o, b = UP_PUNISH.get(f"{slug}|{a}|{r['id']}") or {}, at.get('att_block')
    out = any(u['r_act'] in up_punish.SPECIAL for x, u in fr.items() if x >= 1)
    head = f'{foe} blocks the {mv} on frame {b}' if b else f'The {mv} misses' if out else f'With no one in reach the {mv} doesn\'t come out, and {who} jumps'
    if foe != 'Magneto':
        return V('N', 'block' if b else 'whiffs' if out else '—', head, {'k': 'none'})
    if slug == 'ryu':
        # (his page's first step ends at the block)
        q = up_punish.timing(t)
        if b:
            lead = q['free'] - q['mag']
            return V('N', 'block, Magneto ahead' if lead > 0 else 'block', f"{head} and is free on {q['mag']}, Ryu on {q['free']}", {'k': 'none', 'blocked': b})
        return V('N', 'whiffs', head, {'k': 'none'})
    q = up_punish.punish_at(t) if o.get('move') else None
    if q:
        m = o['move'].split('@')[0]
        his = 'his' if b else "Magneto's"
        how = f'a dash and {his} {m[5:]} hit' if m.startswith('dash ') else f'{his} {m} hits'
        return V('M', 'punished', f"{head}; {how} {who}{chr(39)}s {'landing' if o['move'].endswith('@land') else 'recovery'} on {q}",
                 {'k': 'punish', 'at': q, **({'blocked': b} if b else {'from': t['follow']})})
    late = o.get('mag') and o.get('free') and o['mag'] - up_punish.EARLY >= o['free']
    tail = (f"; {'he' if b else 'Magneto'} is free on {o['mag']}, {who} on {o['free']}, so there is no punish" if late else f"; nothing of {'his' if b else 'Magneto' + chr(39) + 's'} reaches in time") if out else ''
    return V('N', 'block' if b else 'whiffs' if out else '—', head + tail, {'k': 'none', **({'blocked': b} if b else {})})


def others(show=False):
    """everyone else's setups against Ryu's rows (test_pair_trace.py, "att <character>") -> up_measured.json, "attacker|defender" """
    out, n = {}, collections.Counter()
    chars = json.loads((ROOT / 'web' / 'src' / 'design' / 'profiles.json').read_text(encoding='utf-8'))['chars']
    chars = {c['slug']: c for c in (chars.values() if isinstance(chars, dict) else chars)}
    for slug, l in up_punish.ROWS.items():
        for r in l:
            for p in sorted(SIM.glob(f"*_{slug}/trace_*_{r['id']}.json")):
                t = json.loads(p.read_text(encoding='utf-8'))
                att = t['cell']['att']
                if att == 'magneto':
                    continue
                c = chars[att]
                btn = c['sHK' if c.get('throwBtn') == 'HK' else 'sHP']['name']
                hits = {**HITS, 'meaty': c['low']['name'], 'late': c['low']['name'], 'thr1': btn, 'thr4': btn, 'shk': 's.HK', 'ovh': (c.get('ovh') or {}).get('name'),
                        'tjf': 'tri-jump attack', 'tjx': 'cross-up'}
                v = up_seen(t, r, slug, NAMES[att], hits)
                out.setdefault(f'{att}|{slug}', {})[f"{t['cell']['a']}|{r['id']}"] = v
                n[f"{t['cell']['a']} {r['id'][3:]} -> {v['side']} {v['short']}"] += 1
    # the first frame each row's move reaches a Magneto standing still at the low's and the throw's spacing (UP_IDLE)
    first = {}
    for p in sorted((ROOT / 'build' / 'sim' / 'upidle').glob('*/trace_*_up_*.json')):
        t = json.loads(p.read_text(encoding='utf-8'))
        ev = [(f, k) for f, k in up_punish.events(t) if k in ('att_hit', 'att_thrown')]
        if ev:
            first.setdefault(f"{t['cell']['def']}|{t['cell']['d']}", {})[t['cell']['a']] = [ev[0][0], 'throw' if any(k == 'att_thrown' and f == ev[0][0] for f, k in ev) else 'hit']
    out['first'] = first
    UP_OUT.write_text(json.dumps(out, separators=(',', ':'), ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    print(sum(n.values()), "of the others' cells against an up row")
    if show:
        for k, x in sorted(n.items()):
            print(f'  {x:3} {k}')


def main():
    others('--show' in sys.argv)
    out, n, off, odd = {}, collections.Counter(), collections.defaultdict(list), {}
    rolls = json.loads((HERE / 'pair_rolls.json').read_text(encoding='utf-8'))
    for p in sorted(WA.WAKE.glob('*.json')):
        slug = p.stem
        if slug in ('index', 'ryu'):
            continue
        cells = json.loads(p.read_text(encoding='utf-8'))['asDefender']['cells']
        tags = {(q.stem[6:].removesuffix('_tr').removesuffix('_tag'), q.stem.endswith('_tr')) for q in (SIM / f'magneto_{slug}').glob('trace_*_tag*.json')}
        for c in [c for c in cells if c['d'] != 'tag' and c['short'] not in ('n/a', '?')] + rolls[slug] + [{'a': a, 'd': 'tag', 'tr': tr} for a, tr in tags]:
            t = trace(slug, c)
            key = f"{c['a']}|{c['d']}|{int(c['tr'])}"
            if c['d'].startswith('up_'):
                continue                                   # (below)
            if t is None or t.get('f1') is None:
                n['not played'] += 1
                off['not played'].append(f'{slug} {key}')
                continue
            v = tag(slug, reread(t)) if c['d'] == 'tag' else seen(c, t, slug)
            if isinstance(v, str):
                n['left'] += 1
                off[f"{c['a']} {c['d']} {c['ev']['k']} {v}"].append(slug)
                continue
            n['as judged' if v == 1 else 'raw tags' if c['d'] == 'tag' else 'corrected'] += 1
            if v != 1 and c['d'] != 'tag':
                off[f"{c['a']} {c['d']} {c['short']} -> {v['short']}{'' if v['short'] != c['short'] else ' on its own frame'}"].append(slug)
            out.setdefault(slug, {})[key] = v
    for slug, l in up_punish.ROWS.items():
        for r in l:
            for p in sorted((SIM / f'magneto_{slug}').glob(f"trace_*_{r['id']}.json")) + (sorted((ROOT / 'build' / 'sim').glob(f"trace_*_{r['id']}.json")) if slug == 'ryu' else []):
                t = json.loads(p.read_text(encoding='utf-8'))
                v = up_seen(t, r, slug)
                n['up, then a move'] += 1
                off[f"{t['cell']['a']} up_ -> {v['side']} {v['short']}"].append(f"{slug}/{r['id'][3:]}")
                out.setdefault(slug, {})[f"{t['cell']['a']}|{r['id']}|0"] = v
    OUT.write_text(json.dumps(out, separators=(',', ':'), sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    print(dict(n))
    if '--show' in sys.argv:
        for k, l in sorted(off.items(), key=lambda q: -len(q[1])):
            print(f'{len(l):4} {k}: {" ".join(l[:6])}')


if __name__ == '__main__':
    main()
