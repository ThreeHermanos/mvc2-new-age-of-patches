"""How often frame skip makes the defender's wake-up option fail, from test_def_clock.py's plays (build/sim/defclock/).

  python tests/autotest/def_clock.py table        when each option comes out, by the step its button is read on, and how many
                                                  pictures later the extra step falls
                                                  -> build/sim/defclock/when.json
  python tests/autotest/def_clock.py timings      the one timing that comes out as planned on the most of the 8 places,
                                                  for every attacker and defender -> build/sim/defclock/best.json

  python tests/autotest/def_clock.py cells [--sample N]   the cells to play -> build/sim/defclock/cells.json, for test_def_clock.py:
                                                  those the defender wins or gets out of, on the places where his option does not come
                                                  out as planned, and on all 8 for the mashed ones, with one timing. N others are
                                                  played as a check
  python tests/autotest/def_clock.py again        the mashed cells that go worse somewhere, with a second timing -> cells2.json
  python tests/autotest/def_clock.py rehand       the plays whose attacker's timing has changed -> cells3.json
  python tests/autotest/def_clock.py rest         the timed options on the places where they are in time -> cells4.json
  python tests/autotest/def_clock.py redo         the cells whose press has changed -> cells5.json
  python tests/autotest/def_clock.py read [--write]       what happened in them -> web/src/design/defclock.json

The get-up's length after each knockdown is clock_nat.json's. A press is read on the first step of its picture.
"""
import collections
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SIM = ROOT / 'build' / 'sim' / 'defclock'
RATE = 4
SAME = .9           # of the next 16 pictures' actions: under it another move came out first
# not the option yet: standing, walking, crouching, jumping off, in the air, landing, getting up, guarding
IDLE = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 13, 14, 17, 18, 19}
COLS = ('d_act', 'd_r1', 'd_hp', 'd_gb', 'd_x', 'd_y', 'd_hs', 'a_act', 'a_r1', 'a_hp', 'a_x', 'a_y', 'a_gb', 'p_act', 'p_hp', 'a_gt', 'd_gt', 'c_r1', 'c_hp', 'c_gb')


def steps(p, at):
    """the game steps picture p plays, the first doubled picture being at (0: none)"""
    if not at:
        return (p,)
    f = p + (p - 1 - at + RATE) // RATE
    return (f, f + 1) if p % RATE == at % RATE else (f,)


def rows_of(t):
    """every picture's state: the plays keep a row only where something changed"""
    out, prev = [], None
    for r in t['rows']:
        u = {'v': r[0], **dict(zip(COLS, r[1:]))}
        while prev and prev['v'] + 1 < u['v']:
            prev = {**prev, 'v': prev['v'] + 1}
            out.append(prev)
        out.append(u)
        prev = u
    return out


def on_clock(t, rows):
    """the get-up starts and ends on the pictures that play its steps: the clock was where the test put it"""
    up = next((u['v'] for u in rows if u['d_act'] == 0x11), None)
    end = next((u['v'] for u in rows if up is not None and u['v'] > up and u['d_act'] != 0x11), None)
    return up is not None and end is not None and t['k'] in steps(up, t['at']) and t['k'] + t['cal'] in steps(end, t['at'])


def state(u):
    return u['d_act'], round(u['d_y'])


def came_out(t, ref=None):
    """-> (the step the option starts on, by the matrix's frames; its states from there), or None. In a doubled picture
    the step that goes on as the play with frame skip off does"""
    rows, f1, at = rows_of(t), t['k'] + t['cal'], t['at']
    i = next((i for i, u in enumerate(rows) if steps(u['v'], at)[-1] >= f1 and u['d_act'] not in IDLE and u['d_r1'] == 0), None)
    if i is None:
        return None
    can = steps(rows[i]['v'], at)

    def fit(c, height=True):
        n = m = 0
        for u in rows[i:i + 16]:
            j = steps(u['v'], at)[-1] - c
            if 0 <= j < len(ref):
                m += 1
                n += ref[j][0] == state(u)[0] and (not height or abs(ref[j][1] - state(u)[1]) <= 2)
        return n / max(1, m)
    best = max(can, key=fit) if ref else can[-1]
    # (the same move by its actions: at turbo its height can be a step off)
    return best - f1 + 1, [state(u) for u in rows[i:i + 40]], fit(best, False) if ref else 1


def one(files):
    plays = [json.loads(p.read_text(encoding='utf-8')) for p in files]
    off = next((t for t in plays if not t['at']), None)
    key = f"{plays[0]['def']}|{plays[0]['d']}|{int(plays[0]['tr'])}"
    if off is None or not on_clock(off, rows_of(off)):
        return key, None, [f'{key}: no good play with frame skip off']
    base = came_out(off)
    if base is None:
        return key, None, [f'{key}: nothing comes out with frame skip off']
    when, bad = {}, []
    for t in plays:
        if not t['at']:
            continue
        if not on_clock(t, rows_of(t)):
            bad.append(f"{key}: off the clock at {t['at']}")
            continue
        c = came_out(t, base[1])
        x = steps(t['pic'], t['at'])[0] - t['press']
        if t['gap'] != 1 or t['first']:
            continue
        k = f"{x}|{(t['at'] - t['pic']) % RATE}"
        when[k] = None if c is None else [c[0], round(c[2], 2)]
    return key, {'starts': base[0], 'when': when}, bad


def table():
    by = collections.defaultdict(list)
    for p in (SIM / 'table').glob('*/*.json'):
        by[p.parent.name, p.stem.rsplit('__', 1)[0]].append(p)
    out, bad = {}, []
    with ProcessPoolExecutor(8) as ex:
        for key, r, b in ex.map(one, by.values(), chunksize=4):
            bad += b
            if r:
                out[key] = r
    (SIM / 'when.json').write_text(json.dumps(out, separators=(',', ':')), encoding='utf-8')
    print(len(out), 'options,', len(bad), 'not read', bad[:8])
    seen = collections.defaultdict(collections.Counter)
    for key, r in out.items():
        kind = key.split('|')[1]
        kind = ('up' if kind.startswith('up_') else kind) + ('_tr' if key.endswith('1') else '')
        for k, v in r['when'].items():
            x, pos = k.split('|')
            seen[kind, int(x)]['none' if v is None else f"{v[0] - r['starts']:+d}" + ('' if v[1] >= SAME else '?')] += 1
    for k, c in sorted(seen.items()):
        print('  ', k, dict(c.most_common(6)))


def timings():
    when, nat = json.loads((SIM / 'when.json').read_text(encoding='utf-8')), json.loads((HERE / 'clock_nat.json').read_text())
    press = {}
    for p in (SIM / 'table').glob('*/*__off.json'):
        t = json.loads(p.read_text(encoding='utf-8'))
        press[f"{t['def']}|{t['d']}|{int(t['tr'])}"] = t['press'] - t['k'] - t['cal']      # from frame 1
    out, tot = {}, collections.defaultdict(collections.Counter)
    for nk, m in nat.items():
        att, d, kd = nk.split('|')
        for key, r in when.items():
            if key.split('|')[0] != d or key not in press:
                continue
            n = m['k'] + m['cal'] + press[key]
            best = None
            for pic in range(max(1, n - 24), n + 4):
                got = {}
                for at in (1, 2, 3, 4):
                    x = steps(pic, at)[0] - n
                    v = r['when'].get(f'{x}|{(at - pic) % RATE}', 'unknown')
                    if v == 'unknown':
                        # (a place the table's own knockdown never gives: known where the others with that step agree)
                        l = [u for q, u in r['when'].items() if q.split('|')[0] == str(x)]
                        if l and len({None if u is None else u[0] for u in l}) == 1:
                            v = l[0]
                    got[at] = 'unknown' if v == 'unknown' else None if v is None else v[0] - r['starts'] if v[1] >= SAME else 'other'
                ok = 2 * sum(isinstance(v, int) and v <= 0 for v in got.values())      # (sooner is no failure)
                late = sum(isinstance(v, int) and v > 0 for v in got.values())
                if ok and (best is None or (ok, late) > best[0]):
                    best = (ok, late), pic, got
            if best:
                out[f'{nk}|{key.split("|", 1)[1]}'] = {'ok': best[0][0], 'pic': best[1], 'got': best[2]}
                o = key.split('|')[1]
                tot[('up' if o.startswith('up_') else o) + ('_tr' if key.endswith('1') else '')][8 - best[0][0]] += 1
    (SIM / 'best.json').write_text(json.dumps(out, separators=(',', ':')), encoding='utf-8')
    print(len(out), 'timings; places of 8 on which the option does not come out as planned:')
    for k, c in sorted(tot.items()):
        print('  ', k, dict(sorted(c.items())))


ATTACKERS = ('magneto', 'sentinel', 'cable', 'iron_man', 'storm')
# mashed options: the frame the first press is meant for, and the timings tried (pictures from it)
MASH = {'mash': (-4, (0, 1)), 'pb': (3, (0, 1)), 'tech': (5, (0, -1))}
NEAR = {'zangief|up_launching_throw|0': 'zangief|up_spinning_pile_driver|0'}      # comes out only beside the opponent: timed as his others


def matrix(att):
    """the page's verdicts of an attacker's cells: {defender: {setup|option|tr: verdict}}"""
    s = (ROOT / 'docs' / 'wakeup' / f'{att}_cells.js').read_text(encoding='utf-8')
    m = json.loads(s[s.index(f').{att}=') + len(f').{att}='):].rstrip().rstrip(';'))
    out = {}
    for key, doc in json.loads((HERE / 'att_cells' / f'{att}.json').read_text(encoding='utf-8')).items():
        d = key.split('|')[1]
        out[d] = {}
        for c in doc['cells']:
            k = f"{c['a']}|{c['d']}|{int(c['tr'])}"
            v = m.get(d, {}).get(k)
            if v:
                out[d][k] = c if v == 1 else v
    return out


def kd_of(att, d, a, real):
    """test_pair_att.py kd_of: the knockdown a setup is played after"""
    if att != 'magneto':
        return 'sweep'
    crossed = real.get(f'{att}|{d}|sweep', {}).get('cross') and f'{att}|{d}|slam' in real
    return 'slam' if a in SLAM or a == 'tjf' and crossed else 'sweep'


def slam_setups():
    import re
    s = (HERE / 'test_pair_att.py').read_text(encoding='utf-8')
    return set(re.findall(r"'(\w+)'", re.search(r'^SLAM\s*=\s*[({](.*?)[)}]', s, re.M).group(1)))


SLAM = slam_setups()


def cells():
    import random
    best = json.loads((SIM / 'best.json').read_text(encoding='utf-8'))
    nat, real = json.loads((HERE / 'clock_nat.json').read_text()), json.loads((HERE / 'real_nat.json').read_text())
    hands = json.loads((HERE / 'clock_hands.json').read_text())
    todo, n, why, rest = collections.defaultdict(list), collections.Counter(), collections.Counter(), []
    for att in ATTACKERS:
        for d, l in matrix(att).items():
            for k, v in l.items():
                a, o, tr = k.split('|')
                if v['side'] == 'M':
                    why['the defender loses it anyway'] += 1
                    continue
                if a == 'bait' and v['side'] == 'N':
                    why['the attacker presses nothing, and nobody wins it'] += 1
                    continue
                kd = kd_of(att, d, a, real)
                m = nat.get(f'{att}|{d}|{kd}')
                if m is None:
                    why['no knockdown'] += 1
                    continue
                if o in MASH:
                    pics = [(at, first, shift) for shift in MASH[o][1][:1] for at in (1, 2, 3, 4) for first in (0, 1)]
                else:
                    b = best.get(f'{att}|{d}|{kd}|{NEAR.get(f"{d}|{o}|{tr}", f"{d}|{o}|{tr}").split("|", 1)[1]}')
                    if b is None:
                        why['held, or nothing to time: ' + ('up' if o.startswith('up_') else o)] += 1
                        rest.append((att, d, a, o, tr, None))
                        continue
                    pics = [(int(at), first, b['pic']) for at, g in b['got'].items() if not (isinstance(g, int) and g <= 0) for first in (0, 1)]
                    rest.append((att, d, a, o, tr, b['pic']))
                    if not pics:
                        why['always in time'] += 1
                        continue
                h = hands.get(f'{att}|{d}|{a}', {})
                plays = [[a, o, int(tr), 0, 0, None, 1, 0, 0]]
                for at, first, pic in pics:
                    hand, late = (h.get(f'{at}{first}') or [[at, 0]])[0]
                    plays.append([a, o, int(tr), at, first, pic, 1, hand, late])
                todo[f'{att}|{d}'] += plays
                n[('up' if o.startswith('up_') else o) + ('_tr' if tr == '1' else '')] += len(plays)
    print('to play', sum(n.values()), dict(n))
    print('left out', dict(why))
    (SIM / 'cells.json').write_text(json.dumps(todo), encoding='utf-8')
    if '--sample' in sys.argv:
        random.seed(7)
        pick, chk = random.sample(rest, int(sys.argv[sys.argv.index('--sample') + 1])), collections.defaultdict(list)
        for att, d, a, o, tr, pic in pick:
            b = best.get(f'{att}|{d}|{kd_of(att, d, a, real)}|{o}|{tr}')
            good = [int(at) for at, g in b['got'].items() if isinstance(g, int) and g <= 0] if b else [1, 2, 3, 4]
            h = hands.get(f'{att}|{d}|{a}', {})
            chk[f'{att}|{d}'] += [[a, o, int(tr), 0, 0, None, 1, 0, 0]] + [[a, o, int(tr), at, f, pic, 1, *(h.get(f'{at}{f}') or [[at, 0]])[0]] for at in good for f in (0, 1) if h.get(f'{at}{f}') != []]
        (SIM / 'check.json').write_text(json.dumps(chk), encoding='utf-8')
        print('check', len(pick), 'cells,', sum(map(len, chk.values())), 'plays')


GUARD = 0x12
GOOD = {'hits the assist': 2, 'hits him': 2, 'throws him': 2, 'trade': 1, 'tech': 1, 'gets away': 1, 'blocked': 1, 'he blocks it': 1, 'is hit': 0, 'is thrown': 0}


def first_contact(t):
    """what decides the exchange, for the defender, and its frame: the first hit or throw from his first free frame on;
    where none lands, the first guarded one. A hit that armour takes decides nothing"""
    rows, f1, at = rows_of(t), t['k'] + t['cal'], t['at']
    prev, held = None, None
    for u in rows:
        f = steps(u['v'], at)[-1] - f1 + 1
        if prev and f >= -1:
            new = lambda q, x: u.get(q) == x and prev.get(q) != x
            if new('d_act', 0x1B) or new('a_act', 0x1B):
                return 'tech', f
            if new('d_r1', 2):
                # (a throw can still be broken)
                broken = any(w['d_act'] == 0x1B or w['a_act'] == 0x1B for w in rows if u['v'] <= w['v'] <= u['v'] + 30)
                return 'tech' if broken else 'is thrown', f
            if new('a_r1', 2):
                return 'throws him', f
            if new('d_r1', 3) and new('a_r1', 3):
                return 'trade', f
            if new('d_r1', 3) or new('c_r1', 3):
                return 'is hit', f
            if new('a_r1', 3):
                return 'hits him', f
            if u['p_hp'] < prev['p_hp']:
                return 'hits the assist', f
            if held is None and (new('d_gb', 20) or new('c_gb', 20)):
                held = 'he blocks it', f
            if held is None and new('a_gb', 20):
                held = 'blocked', f
        prev = u
    return held or ('gets away', None)


def apart(t):
    """units between the two as the defender gets up"""
    return next((abs(u['a_x'] - u['d_x']) for u in rows_of(t) if steps(u['v'], t['at'])[-1] >= t['k'] + t['cal']), 0)


FAR = 20            # units: the attacker's dash or jump took him somewhere else on this place


def told(files):
    """one cell: with frame skip off, and on each place: {timing: {place: (what, frame, the attacker is somewhere else)}}"""
    off, on, bad, want = None, collections.defaultdict(dict), 0, None
    for p in files:
        t = json.loads(p.read_text(encoding='utf-8'))
        if not on_clock(t, rows_of(t)):
            bad += 1
        elif not t['at']:
            off, want = first_contact(t), apart(t)
        else:
            on[t['pic']][f"{t['at']}{t['first']}"] = *first_contact(t), apart(t)
    on = {pic: {q: (w, f, want is not None and abs(x - want) > FAR) for q, (w, f, x) in l.items()} for pic, l in on.items()}
    t = json.loads(files[0].read_text(encoding='utf-8'))
    return f"{t['att']}|{t['def']}|{t['a']}|{t['d']}|{int(t['tr'])}", off, on, bad


def played(folder):
    by = collections.defaultdict(list)
    for p in (SIM / folder).glob('*/*.json'):
        by[p.parent.name, p.stem.rsplit('__', 1)[0]].append(p)
    with ProcessPoolExecutor(8) as ex:
        return list(ex.map(told, by.values(), chunksize=16))


def read():
    out, look = {}, collections.defaultdict(collections.Counter)
    verdict = {f'{att}|{d}|{k}': v for att in ATTACKERS for d, l in matrix(att).items() for k, v in l.items()}
    rounds = {f: {q[0]: q for q in played(f)} for f in ('cells', 'cells2', 'cells3', 'cells4', 'cells5', 'check') if (SIM / f).exists()}
    for f in ('cells2', 'cells3', 'cells4', 'cells5'):          # (the same place with the same timing again: the later play counts)
        for key, (_, off, on, bad) in rounds.pop(f, {}).items():
            _, off0, on0, bad0 = rounds['cells'].get(key, (key, off, {}, 0))
            for pic, l in on.items():
                on0.setdefault(pic, {}).update(l)
                if key.split('|')[3] == 'tag':
                    on0[pic].update({f'{at}1': on0[pic][f'{at}0'] for at in '1234' if f'{at}0' in on0[pic]})
            rounds['cells'][key] = key, off0 or off, on0, bad0 + bad
    for folder, plays in rounds.items():
        agree = collections.Counter()
        for key, off, on, bad in plays.values():
            agree['off the clock'] += bad
            if off is None:
                agree['no play with frame skip off'] += 1
                continue
            for pic, l in on.items():
                worse = {q: w for q, w in l.items() if GOOD[w[0]] < GOOD[off[0]]}
                agree['cells'] += 1
                agree['with a place that goes worse'] += bool(worse)
                o = key.split('|')[3]
                look[folder, 'up' if o.startswith('up_') else o + '_' + key[-1], off[0]][len(worse)] += 1
                out.setdefault(('check' if folder == 'check' else 'cells', key), []).append((len(worse), pic, off, l))
        print(folder, dict(agree))
    for k, c in sorted(look.items()):
        print('  ', k, dict(sorted(c.items())))
    if '--write' in sys.argv:
        write(out, verdict)


def again():
    """the mashed cells that go worse somewhere with the first timing, with the other one"""
    todo, n = collections.defaultdict(list), 0
    first = json.loads((SIM / 'cells.json').read_text(encoding='utf-8'))
    for key, off, on, bad in played('cells'):
        att, d, a, o, tr = key.split('|')
        if o not in MASH or off is None or not any(GOOD[w[0]] < GOOD[off[0]] for l in on.values() for w in l.values()):
            continue
        mine = [p for p in first[f'{att}|{d}'] if p[0] == a and p[1] == o and p[2] == int(tr)]
        todo[f'{att}|{d}'] += [p if not p[3] else [*p[:5], MASH[o][1][1], *p[6:]] for p in mine]
        n += 1
    (SIM / 'cells2.json').write_text(json.dumps(todo), encoding='utf-8')
    print(n, 'cells,', sum(map(len, todo.values())), 'plays')


def rehand():
    """the plays whose attacker's timing in clock_hands.json has changed since -> cells3.json"""
    hands, todo, n = json.loads((HERE / 'clock_hands.json').read_text()), collections.defaultdict(dict), collections.Counter()
    for f in ('cells', 'cells2'):
        for pair, l in json.loads((SIM / f'{f}.json').read_text(encoding='utf-8')).items():
            for p in l:
                h = p[3] and hands.get(f'{pair}|{p[0]}', {}).get(f'{p[3]}{p[4]}')
                if h and h[0] != p[7:9]:
                    off = [*p[:3], 0, 0, None, 1, 0, 0]
                    todo[pair][str(off)] = off
                    q = [*p[:7], *h[0]]
                    todo[pair][str(q)] = q
                    n[pair.split('|')[0], p[0]] += 1
    todo = {k: list(v.values()) for k, v in todo.items()}
    (SIM / 'cells3.json').write_text(json.dumps(todo), encoding='utf-8')
    print(sum(map(len, todo.values())), 'plays', dict(n))


def rest():
    """the timed options on the places where they are in time -> cells4.json. (A raw tag with one side moving first: in 2,236 pairs
    of plays the other order never changed who wins.) Zangief's Launching Throw, which the table can't time, with three timings"""
    best, real = json.loads((SIM / 'best.json').read_text(encoding='utf-8')), json.loads((HERE / 'real_nat.json').read_text())
    hands, todo, n = json.loads((HERE / 'clock_hands.json').read_text()), collections.defaultdict(list), collections.Counter()
    for att in ATTACKERS:
        for d, l in matrix(att).items():
            for k, v in l.items():
                a, o, tr = k.split('|')
                near = NEAR.get(f'{d}|{o}|{tr}')
                b = best.get(f'{att}|{d}|{kd_of(att, d, a, real)}|{near.split("|", 1)[1] if near else f"{o}|{tr}"}')
                if v['side'] == 'M' or a == 'bait' and v['side'] == 'N' or o in MASH or b is None:
                    continue
                if near:
                    pics = [(at, f, b['pic'] + x) for x in (-1, 0, 1) for at in (1, 2, 3, 4) for f in (0, 1)]
                else:
                    pics = [(int(at), f, b['pic']) for at, g in b['got'].items() if isinstance(g, int) and g <= 0 for f in ((0,) if o == 'tag' else (0, 1))]
                if not pics:
                    continue
                h = hands.get(f'{att}|{d}|{a}', {})
                todo[f'{att}|{d}'] += [[a, o, int(tr), 0, 0, None, 1, 0, 0]] + [[a, o, int(tr), at, f, pic, 1, *(h.get(f'{at}{f}') or [[at, 0]])[0]] for at, f, pic in pics]
                n['up' if o.startswith('up_') else o + tr] += len(pics) + 1
    (SIM / 'cells4.json').write_text(json.dumps(todo), encoding='utf-8')
    print(sum(n.values()), 'plays', dict(n))


def redo():
    """cells whose press in best.json has changed since their plays, on all 8 places, and the ones an option loses everywhere by coming
    out sooner than planned, with the next picture's press -> cells5.json"""
    best, real = json.loads((SIM / 'best.json').read_text(encoding='utf-8')), json.loads((HERE / 'real_nat.json').read_text())
    hands, todo, n = json.loads((HERE / 'clock_hands.json').read_text()), collections.defaultdict(list), collections.Counter()
    seen = {}
    for f in ('cells', 'cells4'):
        for pair, l in json.loads((SIM / f'{f}.json').read_text(encoding='utf-8')).items():
            for p in l:
                if p[3] and p[1] not in MASH:
                    seen.setdefault(f'{pair}|{p[0]}|{p[1]}|{p[2]}', set()).add(p[5])
    page = json.loads(PAGE.read_text(encoding='utf-8'))
    for key, pics in seen.items():
        att, d, a, o, tr = key.split('|')
        b = best.get(f'{att}|{d}|{kd_of(att, d, a, real)}|{o}|{tr}')
        if f'{d}|{o}|{tr}' in NEAR or b is None:
            continue
        pair, pic = f'{att}|{d}', None
        if b['pic'] not in pics:
            pic = b['pic']
        elif b['ok'] == PLACES and page[pair]['c'].get(f'{a}|{o}|{tr}', [0])[0] == PLACES:
            pic = b['pic'] + 1
        if pic is not None:
            h = hands.get(f'{pair}|{a}', {})
            todo[pair] += [[a, o, int(tr), 0, 0, None, 1, 0, 0]] + [[a, o, int(tr), at, f, pic, 1, *(h.get(f'{at}{f}') or [[at, 0]])[0]] for at in (1, 2, 3, 4) for f in (0, 1)]
            n[f'{d} {o}'] += 1
    (SIM / 'cells5.json').write_text(json.dumps(todo), encoding='utf-8')
    print(sum(map(len, todo.values())), 'plays', dict(n))


PLACES = 8
PAGE = ROOT / 'web' / 'src' / 'design' / 'defclock.json'


def write(out, verdict):
    best, page = json.loads((SIM / 'best.json').read_text(encoding='utf-8')), {}
    for k, v in best.items():
        att, d, kd, o, tr = k.split('|')
        if kd == 'sweep' or f'{att}|{d}|sweep|{o}|{tr}' not in best:
            page.setdefault(f'{att}|{d}', {'o': {}, 'c': {}})['o'][f'{o}|{tr}'] = 8 - v['ok']
    n, left, real = collections.Counter(), [], json.loads((HERE / 'real_nat.json').read_text())
    again5 = {f'{pair}|{p[0]}|{p[1]}|{p[2]}': p[5] for pair, l in json.loads((SIM / 'cells5.json').read_text()).items() for p in l if p[3]}
    for key, v in verdict.items():
        att, d, a, o, tr = key.split('|')
        if v['side'] == 'M' or f'{att}|{d}' not in page or not (o in MASH or o in ('srk', 'tag') or o.startswith('up_')) or o == 'srk' and tr == '0':
            continue
        plays = [q for q in out.get(('cells', key), []) if len(q[3]) == PLACES]
        b = best.get(f'{att}|{d}|{kd_of(att, d, a, real)}|{o}|{tr}')
        if b and o not in MASH:             # (not the presses played before best.json changed)
            plays = [q for q in plays if q[1] in (b['pic'], again5.get(key))]
        if not plays or GOOD[plays[0][2][0]] == 0:
            if a != 'bait' or v['side'] != 'N':
                n['no play' if not out.get(('cells', key)) else 'not every place' if not plays else 'the play with frame skip off is not the matrix\'s'] += 1
                left.append(key)
            continue
        off = plays[0][2]
        # (a loss where the attacker stands somewhere else is not the option's)
        plays = [q for q in plays if not any(w[2] and GOOD[w[0]] < GOOD[off[0]] for w in q[3].values())]
        if not plays:
            n['the attacker ends up somewhere else'] += 1
            continue
        bad, _, off, l = min(plays, key=lambda q: q[0])
        by = collections.defaultdict(list)
        for w in l.values():
            if GOOD[w[0]] < GOOD[off[0]]:
                by[w[0]].append(w[1])
        said = [[w, collections.Counter(f).most_common(1)[0][0], len(f)] for w, f in sorted(by.items(), key=lambda q: -len(q[1]))]
        page[f'{att}|{d}']['c'][f'{a}|{o}|{tr}'] = [bad, said]
        n[bad] += 1
    PAGE.write_text('{\n' + ',\n'.join(f'{json.dumps(k)}:{json.dumps(v, separators=(",", ":"))}' for k, v in sorted(page.items())) + '\n}\n', encoding='utf-8', newline='\n')
    print('page:', dict(n), PAGE.stat().st_size, 'bytes; left out', left[:12])


if __name__ == '__main__':
    {'table': table, 'timings': timings, 'cells': cells, 'read': read, 'again': again, 'rehand': rehand, 'rest': rest, 'redo': redo}[sys.argv[1]]()
