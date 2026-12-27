"""Keeps, for each setup of an attacker on each defender, the timing that lands on its frame from the real knockdown
(test_att_tune.py's plays, build/sim/tune/<attacker>_<defender>/) -> att_tune.json and the page's att_setups.json, and says which setups never do.

  python tests/autotest/att_tune.py magneto [--write] [--next N]     (--next: the shifts to try in round N)
"""
import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SIM, OUT = ROOT / 'build' / 'sim' / 'tune', HERE / 'att_tune.json'
WANT = {'swp': None, 'late': None, 'thr4': (4, 'def_thrown'), 'thr1': None, 'dashpsy': None}      # the frame it is for; else 1
HIT = ('def_hit', 'def_thrown', 'def_dmg', 'def_block')
BEHIND = ('tjx', 'dashpsy', 'jx')
TURN = 14 * 5 / 3                        # the opponent must be this far past for a fighter to turn (pl_turn_ck, 14 dots)
PAGE = ROOT / 'web' / 'src' / 'design' / 'att_setups.json'      # the setups a defender lacks, and each one's timing (ownsets.ts)
WHY = {'tjf': 'no super jump, dash and j.LK timing of {n} tried lands on him: he is too small', 'tjx': 'none of {n} timings tried hits him from behind on frame 1 or 2',
       'dashpsy': 'none of {n} timings tried brings the blade to him'}


def jump_in(l):
    """Iron Man's: his jump is long"""
    t = min(l, key=lambda t: t['tune']['ev'][0][0])
    x, y = t['at']['1']
    late = min((first(u)[0] for u in l if first(u)), default=None)
    way = 'it hits, but from behind, as the cross-up tri-jump does' if late == 1 else f'its first hit is on frame {late}' if late else 'it hits nothing'
    return f"he jumps on frame {t['tune']['ev'][0][0]}, a frame after his sweep is over, and is still {y / (5 / 3):.0f} dots up and {'past' if x < 0 else 'over'} him on frame 1: {way}"


REASON = {('iron_man', 'ji'): jump_in, ('iron_man', 'proj'): lambda l: f'the beam passes over his head, standing or crouching: none of {len(l)} timings touches him'}


def first(t):
    return next(((f, k) for f, k in t['events'] if f >= -4 and k in HIT), None)


def good(t):
    a, c = t['a'], first(t)
    if a == 'bait':
        return True
    if c is None or a in BEHIND and (t['at'].get('1') or [0])[0] >= 0:
        return False
    if a in ('tjx', 'jx') and (t['at'].get('1') or [0])[0] > -TURN:
        return False                            # (not far enough past him: he doesn't turn, and holding back still guards)
    if a not in BEHIND and a not in ('late', 'thr1') and (t['at'].get('1') or [1])[0] < 0:
        return False
    if a == 'flylo' and t['show'] == 'sg' and ((t['at'].get('1') or [0, 0])[1] > 0 or c[1] == 'def_block'):
        return False                            # (still in the air, that is an air normal: a standing guard takes it)
    if a == 'late' and dashed(t['tune']):
        return c[0] >= 6                        # (his cr.LK pressed on 5: a defender out by then is out in time)
    if a in WANT and WANT[a] is None:
        return True
    at, kind = WANT.get(a, (1, None))
    if a in ('tjx', 'jx', 'ji', 'ioh', 'ioh2', 'tjf') and any(f <= 1 and k == 'def_block' for f, k in t['events']):
        return False                            # (guarded crouching: no cross-up, no overhead)
    return c[0] == at and (kind is None or c[1] == kind)


BEAM = {'cable': '↓↘→ + LP'}               # an attacker's projectile, by its input: its timing is said as the button's frame
JUMP = {'cable': "his sweep leaves him free on frame {free}: jumping at once, he is still {y} units up on frame 1, and {hit} (tested)"}


def no_jump(att, l, nat):
    """why no jump-in of his lands on frame 1: how high the earliest jump still is, and when its attack does hit"""
    lows = [t for t in l if (t['at'].get('1') or [0])[0] >= 0 and t['tune'].get('ev')]
    y = min((t['at']['1'][1] for t in lows if t['at'].get('1')), default=0)
    hits = sorted(first(t)[0] for t in lows if first(t))
    return JUMP[att].format(free=nat['free'], y=y, hit=f'his j.HK hits on frame {hits[0]} at the earliest' if hits else f'none of {len(l)} timings tried hits him')


DASH = [6, 6]                            # forward tapped twice
GROUND = ('shk', 'meaty', 'slp', 'late', 'thr4', 'thr1')          # (the button is a ground normal or a throw)
U = 5 / 3                                # game units a dot


def dashed(tune):
    return any(e[1] == 'seq' and [x[0] for x in e[2] if x[0] != 5 and not x[1]] == DASH for e in tune.get('ev') or [])


def say_dash(tune, a):
    """a setup that dashes in: the dash, what stops it, and the button"""
    out, ev = [], tune['ev']
    for i, (f, op, *r) in enumerate(ev):
        if op == 'release':
            continue
        if op == 'hold':
            nxt = ev[i + 1][0] if i + 1 < len(ev) else None
            out += {2: [f'↓ on frame {f} to stop it'], 4: [f'walking back from frame {f}'], 6: [f'walking in from frame {f}'], 5: []}[r[0]]
            continue
        d, b = next(((x[0], x[1]) for x in r[0] if x[1]), (None, None))
        if not b:
            out.append(f'the dash (→ →) on frame {f}' if len(r[0]) > 3 else f'the jump on frame {f}')
            continue
        at = f + next(sum(x[2] for x in r[0][:k]) for k, x in enumerate(r[0]) if x[1])
        name = f'→ + {b[0]}' if d == 6 else ('cr.' if d == 2 else 's.' if a in GROUND else 'j.') + b[0]
        out.append(f'{name} on frame {at}')
    return ', '.join(out)


def near(a, l, pair):
    """of the dash-ins that land, the one that ends nearest the pair's own spacing; for the bait, the nearest that is still out of
    the defender's throw reach on his first free frame"""
    at = lambda t: t['at']['1'][0]
    if a == 'bait':
        far = [t for t in l if at(t) > pair['thrD'] * U + 1]
        return min(far, key=at, default=None)
    want = (pair.get({'shk': 'gShk', 'slp': 'gSlp', 'ioh': 'gIoh'}.get(a, 'gLow')) or pair['gLow'] or 72) * U
    return min(l, key=lambda t: (abs(at(t) - want), t['name']), default=None)


def say(tune, a):
    """the timing in words, for the page"""
    if dashed(tune):
        return say_dash(tune, a)
    out, flown = [], False
    for f, op, *r in tune.get('ev') or []:
        if op == 'hold':                        # (held through his recovery: test_att_tune.py cable)
            out.append({8: 'a jump straight up', 9: 'the jump'}[r[0]] + ' as soon as he is free (held through his recovery)')
            continue
        steps = r[0] if op == 'seq' else []
        d, b = next(((x[0], x[1]) for x in steps if x[1]), (None, None))
        if a == 'la' and b:
            name = 'Lightning Attack'
        elif b == ['A1']:
            name = 'the call'
        elif b and len(b) == 2 and 'LK' in b:
            name, flown = 'the flight off' if flown else 'the flight', True
        elif b and len(b) == 2:
            name = 'the air dash' + (' straight down' if d == 2 else '')
        elif b:
            name = ('cr.' if a == 'flylo' else 'j.') + ('↓+' if d == 2 and a != 'flylo' else '') + b[0]
        elif flown and steps:
            out.append(f'flying ↘ from frame {f} for {steps[0][2]} frames')
            continue
        else:
            if len(steps) > 2 and steps[0][0] == 4:
                out.append(f'walking back from frame {f} for {steps[0][2]} frames')
                f, steps = f + steps[0][2], steps[1:]
            name = 'the super jump' if len(steps) > 2 and steps[0][0] == 2 else 'the jump'
        out.append(f'{name} on frame {f}')
    return ', '.join(out)


PICK = {('iron_man', 'flyhi'): 'm-36k8p-11',      # (of those that land on all 56, the one that leaves him highest)
        ('iron_man', 'servbot', 'tjf'): 'j-25w4n3p-2cg'}      # (from nearer, the kick passes over him standing)


def main():
    att, write = sys.argv[1], '--write' in sys.argv
    his, he = ('her', 'she') if att == 'storm' else ('his', 'he')
    cells = json.loads((HERE / 'att_cells' / f'{att}.json').read_text(encoding='utf-8'))
    listed = {(k.split('|')[1], c['a']) for k, v in cells.items() for c in v['cells']}
    press = {k.split('|')[1]: o['press'] for k, v in json.loads((HERE / 'att_cells' / f'{att}.json').read_text(encoding='utf-8')).items() for o in v['own'] if o['id'] == 'proj'}
    by = collections.defaultdict(list)
    for p in sorted(SIM.glob(f'{att}_*/*.json')):
        t = json.loads(p.read_text(encoding='utf-8'))
        by[t['def'], t['a']].append(t)
    tunes = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    page = json.loads(PAGE.read_text(encoding='utf-8')) if PAGE.exists() else {}
    nat = json.loads((HERE / 'real_nat.json').read_text(encoding='utf-8'))
    # (shown against a standing guard: the setup is the same)
    for l in by.values():
        for t in l:
            t['tune'] = {k: v for k, v in t['tune'].items() if k != 'show'}
    res, nxt, mine = collections.defaultdict(lambda: collections.defaultdict(list)), collections.defaultdict(list), {}
    nums = lambda n: [int(x) for x in re.findall(r'-?\d+', n)]
    for (d, a), l in sorted(by.items()):
        ok = [t for t in l if good(t)]
        if a == 'thr1' and not any(good(t) for t in by.get((d, 'thr4'), [])):
            ok = []                             # (no throw from there: nothing to mistime)
        if not ok:                              # (a frame late, on the right side)
            ok = [t for t in l if (first(t) or (0,))[0] == 2 and first(t)[1] != 'def_block' and ((t['at'].get('1') or [0])[0] < (-TURN if a == 'tjx' else 0)) == (a in BEHIND)] if a in ('tjx', 'tjf') else []
        if not ok and a == 'shk':               # (the end of its reach comes out on a later active frame)
            seen_on = [f for t in l for f, k in [first(t) or (99, None)] if 1 < f <= 3]
            ok = [t for t in l if (first(t) or (99,))[0] == min(seen_on, default=0)]
        base = next((t for t in ok if not t['tune']), None)
        # (among several, the one in the middle of what works: the most room for a real press)
        room = lambda t: sum(1 for u in ok if len(nums(u['name'])) == len(nums(t['name'])) and sum(abs(x - y) for x, y in zip(nums(u['name']), nums(t['name']))) == 1)
        # (a beam: the latest press, so that the most of it is left)
        best = base or max(ok, key=lambda t: (room(t), t['tune'].get('shift', 0) if a == 'proj' else 0, t['name']), default=None)
        best = next((t for t in ok if t['name'] == PICK.get((att, d, a), PICK.get((att, a)))), best)
        if ok and all(dashed(t['tune']) for t in l):
            best = near(a, ok, cells[f'{att}|{d}']['pair'])
        k = f'{att}|{d}|{a}'
        kd = {'kd': 'slam'} if best and att == 'magneto' and a == 'tjf' and best.get('kd') == 'slam' else {}
        if best is None:
            seen = collections.Counter(str(first(t)) for t in l)
            res[a]['never' if (d, a) in listed else 'not on the page either'].append(f"{d}({', '.join(f'{x}x{n}' for x, n in seen.most_common(3))})")
            tunes.pop(k, None)
            said = page.get(att, {}).get(d, {}).get(a, {})
            if (d, a) not in listed and said.get('why'):      # (dropped from the list by an earlier writing)
                mine.setdefault(d, {})[a] = said
            elif (d, a) in listed and a in ('tjf', 'tjx', 'dashpsy'):
                mine.setdefault(d, {})[a] = {'why': WHY[a].format(n=len(l)) + ' (tested)'}
            elif (d, a) in listed and a == 'ji' and att in JUMP:
                mine.setdefault(d, {})[a] = {'why': no_jump(att, l, nat[f'{att}|{d}|sweep'])}
            elif (d, a) in listed and a == 'proj' and att in BEAM:
                mine.setdefault(d, {})[a] = {'why': f'it passes over him, standing or crouching: none of {len(l)} timings tried touches him (tested)'}
            elif (d, a) in listed and (att, a) in REASON:
                mine.setdefault(d, {})[a] = {'why': REASON[att, a](l) + ' (tested)'}
            elif (d, a) in listed and att != 'magneto':
                far = f"{nat[f'{att}|{d}|sweep']['dist']:.0f} units"
                mine.setdefault(d, {})[a] = {'why': (f'the throw can\'t come out on frame 1, and {his} s.HP, which does, passes over him' if a == 'thr1' and any(good(t) for t in by.get((d, 'thr4'), [])) else f'{his} sweep leaves them {far} apart, and {he} can\'t get into throw range by frame 4' if a in ('thr4', 'thr1') else f'dashing in from where {his} sweep leaves him, it passes over them: none of {len(l)} timings tried touches them' if all(dashed(t['tune']) for t in l) else f'{his} sweep leaves them {far} apart: from as near as {he} gets in time, it misses') + ' (tested)'}
            c = first(l[0])
            if c and len(l) == 1 and a not in WANT:
                nxt[d].append([a, f's{1 - c[0]}', {**l[0]['tune'], 'shift': l[0]['tune'].get('shift', 0) + 1 - c[0]}])
            continue
        res[a]['as it was' if best is base else 'tuned'].append(d if best is base else f"{d} {best['name']}")
        tunes.pop(k, None)
        if best is not base:
            tunes[k] = best['tune']
            mine.setdefault(d, {})[a] = {**kd, **({'how': say(best['tune'], a)} if best['tune'].get('ev') else {'how': f"{BEAM[att]}, the button on frame {press[d] + best['tune'].get('shift', 0)}"} if a == 'proj' and att in BEAM else {'shift': best['tune'].get('shift', 0)}), **({} if (first(best) or (1,))[0] == 1 else {'at': first(best)[0]})}
        elif kd:
            mine.setdefault(d, {})[a] = kd
    for a, r in sorted(res.items()):
        print(a, {k: len(v) for k, v in r.items()})
        for k in ('tuned', 'never'):
            if r.get(k):
                print('    ', k, '; '.join(r[k]))
    if write:
        dump = lambda o: '{\n' + ',\n'.join(f'{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in sorted(o.items())) + '\n}\n'
        OUT.write_text(dump(tunes), encoding='utf-8', newline='\n')
        page[att] = dict(sorted(mine.items()))
        PAGE.write_text(dump(page), encoding='utf-8', newline='\n')
    if '--next' in sys.argv:
        n = sys.argv[sys.argv.index('--next') + 1]
        (ROOT / 'build' / 'sim' / f'tune_{att}_{n}.json').write_text(json.dumps(nxt), encoding='utf-8')
        print('to try next:', sum(len(v) for v in nxt.values()))


if __name__ == '__main__':
    main()
