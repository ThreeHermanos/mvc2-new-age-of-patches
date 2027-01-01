"""How often frame skip makes each setup miss, from test_setup_clock.py's plays (build/sim/clock/<attacker>_<defender>/)
-> web/src/design/clock_measured.json: "attacker|defender" -> {setup: [the places of 8 it misses on, what happens there]}.

  python tests/autotest/setup_clock.py nat                      the get-ups' lengths -> clock_nat.json
  python tests/autotest/setup_clock.py hands                    a timing for each place of the clock -> clock_hands.json
  python tests/autotest/setup_clock.py storm [iron_man ...] [--next N] [--write]

A setup works on a place of the clock when the same thing lands on the same frame as with frame skip off, or on an
earlier one from the defender's first. For the late
low, the mistimed throw and the Psy-Blade after a dash, which are not timed to one frame, the same thing landing is
enough, and a throw may land on frame 5 as well as 4. Among the timings played, the one that works on the most places counts: a player can learn it.
--next N: other timings for the setups that still miss somewhere (build/sim/clock_<att>_<N>.json).
"""
import collections
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SIM, PAGE = ROOT / 'build' / 'sim' / 'clock', ROOT / 'web' / 'src' / 'design' / 'clock_measured.json'
COLS = ('d_act', 'd_r1', 'd_hp', 'd_gb', 'd_x', 'd_y', 'd_hs', 'a_act', 'a_r1', 'a_hp', 'a_x', 'a_y', 'p_act', 'p_x', 'a_gt', 'd_gt')
LOOSE = {'late', 'thr1', 'dashpsy'}
ROOM = {'thr4': 1}                       # frames later that do the same (a throw on 5: the defender could not be thrown before 4)
RATE, GUARD = 4, 0x12


def steps(p, at):
    if not at:
        return (p,)
    f = p + (p - 1 - at + RATE) // RATE
    return (f, f + 1) if p % RATE == at % RATE else (f,)


def contact(rows, start):
    """the first thing that lands on the defender from frame -3 on: (its row, what)"""
    prev = None
    for i, u in enumerate(rows):
        if u['v'] >= start:
            guards = u['d_act'] == GUARD or u['d_gb'] == 20
            if u['d_r1'] == 2:
                return i, 'thrown'
            if u['d_r1'] == 3 or prev and u['d_hp'] < prev['d_hp'] - 1 and not guards:
                return i, 'hit'
            if u['d_gb'] == 20:
                return i, 'block'
            if prev and u['d_hs'] > prev['d_hs'] and u['d_hp'] < prev['d_hp']:
                return i, 'hit'          # (armour: he takes it and his pose does not change)
        prev = u
    return None, None


def load(p):
    t = json.loads(p.read_text(encoding='utf-8'))
    # (a row where something changed: the ones between are the row before)
    rows, prev = [], None
    for r in t['rows']:
        u = {'v': r[0], **dict(zip(COLS, r[1:]))}
        while prev and prev['v'] + 1 < u['v']:
            prev = {**prev, 'v': prev['v'] + 1}
            rows.append(prev)
        if prev and prev['v'] == u['v']:
            rows[-1] = u
        else:
            rows.append(u)
        prev = u
    t['rows'] = rows
    return t


STATE = ('d_act', 'd_r1', 'd_hs', 'a_act')


def seen(t, base=None):
    """-> (what lands, its frame, units from the defender then)"""
    f1, at = t['k'] + t['cal'], t['at']
    rows = t['rows']
    i, kind = contact(rows, next((p for p in range(1, 400) if steps(p, at)[-1] >= f1 - 3), 1))
    if i is None:
        return None, None, None
    v = rows[i]['v']
    can = steps(v, at)
    if len(can) == 2 and base and base[0] == kind:
        # two steps in one picture: the one after which both go on as they do with frame skip off
        after = base[3]

        def fits(c):
            n = 0
            for u in rows[i:i + 14]:
                j = steps(u['v'], at)[-1] - c
                n += j < len(after) and after[j] == tuple(u[q] for q in STATE)
            return n
        can = (max(can, key=fits),)
    u = rows[i]
    return kind, can[-1] - f1 + 1, round(u['a_x'] - u['d_x']), [tuple(x[q] for q in STATE) for x in rows[i:i + 20]]


def on_clock(t):
    """the get-up starts and ends on the pictures that play its steps: the clock was where the test put it"""
    r, at = t['rows'], t['at']
    up = next((u['v'] for u in r if u['d_act'] == 0x11), None)
    end = next((u['v'] for u in r if up is not None and u['v'] > up and u['d_act'] != 0x11), None)
    return up is not None and end is not None and t['k'] in steps(up, at) and t['k'] + t['cal'] in steps(end, at)


def say(kind, f, want):
    if kind is None:
        return 'misses'
    if kind == want[0]:
        return f'lands on frame {f}'
    return {'block': 'blocked', 'hit': 'hits', 'thrown': 'throws'}[kind] + f' on frame {f}'


def hands(d):
    """for each place of the clock, a timing with which the setup lands there as with frame skip off, on its frame where one does ([] where none was found)"""
    HANDS.clear()
    one(d)
    return d.name, dict(HANDS)


HANDS = {}


def one(d):
    out, bad = {}, []
    files = collections.defaultdict(list)
    for p in sorted(d.glob('*.json')):
        files[p.stem.rsplit('_', 2)[0] if not p.stem.endswith('_off') else p.stem[:-4]].append(p)
    for a, l in files.items():
        off = next((p for p in l if p.stem.endswith('_off')), None)
        if off is None:
            bad.append(f'{d.name}|{a}: no play with frame skip off')
            continue
        t = load(off)
        if not on_clock(t):
            bad.append(f'{d.name}|{a}: the get-up is not where it was measured')
            continue
        want = seen(t)
        if want[0] is None:
            bad.append(f'{d.name}|{a}: nothing lands with frame skip off')
            continue
        by, soon = collections.defaultdict(dict), set()
        for p in l:
            if p is off:
                continue
            t = load(p)
            if not on_clock(t):
                bad.append(f'{d.name}|{p.stem}: off the clock')
                continue
            kind, f, *_ = seen(t, want)
            if a in LOOSE and kind == want[0] and f < want[1]:
                soon.add((t['hand'], t['late'], t['at'], t['first']))
            by[t['hand'], t['late']][t['at'], t['first']] = (kind == want[0] and f is not None and (a in LOOSE or (want[1] if a == 'thr4' else 1) <= f <= want[1] + ROOM.get(a, 0)), say(kind, f, want), f == want[1])
        HANDS[a] = {f'{at}{fi}': sorted(([h, l_] for (h, l_), v in by.items() if v.get((at, fi), (False,))[0]), key=lambda q: ((*q, at, fi) in soon, not by[tuple(q)][at, fi][2], q != [at, 0], abs(q[1]), q))[:1]
                    for at in (1, 2, 3, 4) for fi in (0, 1)}
        # (a loose setup is never given a frame it doesn't have: where only a sooner timing was played, the next picture's)
        for q, l_ in HANDS[a].items():
            if l_ and (*l_[0], int(q[0]), int(q[1])) in soon:
                HANDS[a][q] = [[l_[0][0] + 1, l_[0][1]]]
        res = {k: (sum(q[0] for q in v.values()), len(v), [f'{at}{fi} {s}' for (at, fi), (ok, s, _) in sorted(v.items()) if not ok]) for k, v in by.items()}
        out[a] = {'want': want[:3], 'by': {f'{h}+{l_}': r for (h, l_), r in res.items()}}
    return d.name, out, bad


def main():
    if sys.argv[1] == 'nat':
        nat = json.loads((HERE / 'clock_nat.json').read_text()) if (HERE / 'clock_nat.json').exists() else {}
        for p in (SIM / 'nat').glob('*.json'):
            t = json.loads(p.read_text())
            nat[t['key']] = {'k': t['k'], 'cal': t['cal']}
        (HERE / 'clock_nat.json').write_text('{\n' + ',\n'.join(f'{json.dumps(k)}: {json.dumps(v)}' for k, v in sorted(nat.items())) + '\n}\n', encoding='utf-8', newline='\n')
        print(len(nat), 'get-ups', collections.Counter((k.split('|')[0], v['k'], v['cal']) for k, v in nat.items()).most_common(12))
        return
    if sys.argv[1] == 'hands':
        out = {}
        with ProcessPoolExecutor(14) as ex:
            for name, h in ex.map(hands, sorted(p for p in SIM.iterdir() if p.is_dir() and p.name != 'nat'), chunksize=4):
                att = next(a for a in ('iron_man', 'magneto', 'sentinel', 'cable', 'storm') if name.startswith(a + '_'))
                out.update({f'{att}|{name[len(att) + 1:]}|{a}': v for a, v in h.items()})
        (HERE / 'clock_hands.json').write_text('{\n' + ',\n'.join(f'{json.dumps(k)}: {json.dumps(v, separators=(",", ":"))}' for k, v in sorted(out.items())) + '\n}\n', encoding='utf-8', newline='\n')
        lost = collections.Counter(k.split('|')[0] + ' ' + k.split('|')[2] for k, v in out.items() for q in v.values() if not q)
        print(len(out), 'setups,', sum(lost.values()), 'of', len(out) * 8, 'places without a timing:', lost.most_common(20))
        return
    args = [a for a in sys.argv[1:] if not a.startswith('--') and not a.isdigit()]
    page = json.loads(PAGE.read_text(encoding='utf-8')) if PAGE.exists() else {}
    for att in args:
        dirs = sorted(SIM.glob(f'{att}_*'))
        tot, nxt, bad, wants = collections.defaultdict(collections.Counter), {}, [], collections.defaultdict(collections.Counter)
        with ProcessPoolExecutor(6) as ex:
            for name, res, b in ex.map(one, dirs):
                slug = name[len(att) + 1:]
                bad += b
                cell = {}
                for a, r in res.items():
                    wants[a][str(r['want'][:2])] += 1
                    full = {k: v for k, v in r['by'].items() if v[1] == 8}
                    if not full:
                        bad.append(f'{name}|{a}: not all 8 places')
                        continue
                    best = max(full, key=lambda k: full[k][0])
                    n, _, why = full[best]
                    tot[a][8 - n] += 1
                    cell[a] = [8 - n, dict(collections.Counter(w.split(' ', 1)[1] for w in why))]
                    if n < 8:
                        # (the hands as they are first, then the last button a picture early, then late)
                        left = [[[h, l] for h in (1, 2, 3, 4) if f'{h}+{l}' not in r['by']] for l in (0, -1, 1)]
                        go = next((x for x in left if x), None)
                        if go:
                            nxt[f'{slug}|{a}'] = go
                page[f'{att}|{slug}'] = cell
        print(f'== {att}: {sum(sum(v.values()) for v in tot.values())} setups; places of 8 missed:')
        for a, c in sorted(tot.items()):
            print(f'   {a:8}', dict(sorted(c.items())), '  skip off:', dict(wants[a].most_common(3)))
        print('  ', len(bad), 'not read', bad[:6])
        if '--next' in sys.argv:
            n = sys.argv[sys.argv.index('--next') + 1]
            (ROOT / 'build' / 'sim' / f'clock_{att}_{n}.json').write_text(json.dumps(nxt), encoding='utf-8')
            print('   to try next:', len(nxt), 'setups,', sum(len(v) for v in nxt.values()) * 8, 'plays')
    if '--write' in sys.argv:
        PAGE.write_text('{\n' + ',\n'.join(f'{json.dumps(k)}:{json.dumps(v, separators=(",", ":"))}' for k, v in sorted(page.items())) + '\n}\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
