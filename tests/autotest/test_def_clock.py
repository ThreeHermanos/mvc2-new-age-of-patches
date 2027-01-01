"""What frame skip does to the defender's wake-up options.

At turbo the game plays a second step on every 4th picture and reads no pad for it. A press meant for that step is read
a step early or late. The defender's presses here are a player's: always the same pictures, whatever the clock.

  CLOCK_ROUND=table  python tools/autotest/run.py --file def_clock --jobs 3
      every timed option of all 56 (the reversal, the raw tag, up then a move), alone: the attacker walks back and guards.
      Its button is read on each step from a little before the one it is meant for to a little after, with the extra step
      on each of the 4 places after it. (The side that moves first and a picture more between the stick and the button
      change nothing: 738 and 468 plays of Ryu, Guile and Zangief.) def_clock.py table reads build/sim/defclock/table/.
  CLOCK_ROUND=<name> python tools/autotest/run.py --file def_clock --jobs 3
      the cells def_clock.py lists in build/sim/defclock/<name>.json: {"attacker|defender": [[setup, option, tr, at, first,
      the defender's picture, gap, the attacker's hand, late], ...]}, at 0 with frame skip off.

The attacker's presses are fitted to each clock (setup_clock.py hands: the timing that lands there), so what goes wrong is
the defender's.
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
_n, _round = len(dsl.REGISTRY), os.environ.get('CLOCK_ROUND', '')      # (none: no plays, so a full run skips them)
os.environ['CLOCK_ROUND'], _att, os.environ['PAIR_ATT'] = '1', os.environ.get('PAIR_ATT', ''), ''
import test_setup_clock as SC  # noqa: E402
os.environ['CLOCK_ROUND'], os.environ['PAIR_ATT'] = _round, _att
del dsl.REGISTRY[_n:]
P, WA, R, picture, steps = SC.P, SC.WA, SC.R, SC.picture, SC.steps
OUT = P.ROOT / 'build' / 'sim' / 'defclock'
ALONE = 'storm'                        # the attacker of the table round
EARLY, LATE = 3, 4                     # the table's steps before and after the one the button is meant for
BUTTONS = {'srk': (-6, 2)}             # the reversal's motion is taken in the get-up: tried from much sooner


def split(ev, port):
    """one side's events as single inputs: [(frame, kind, stick, buttons, extra)]"""
    out = []
    for e in ev:
        if e[1] != port:
            continue
        if e[2] == 'seq':
            f = e[0]
            for d, b, m in e[3]:
                out.append((f, 'hold', (d, *b), e))
                f += m
        else:
            out.append((e[0], e[2], tuple(e[3:]), e))
    return sorted(out, key=lambda q: q[0])


MASH = {'mash': -4, 'pb': 3, 'tech': 5}      # a mashed option is timed by its first press: the picture is counted from that step's own (def_clock.py)


def press_of(ev):
    """the frame the option's button is meant for: the last new one"""
    f = [q[0] for q in split(ev, 1) if q[1] == 'hold' and len(q[2]) > 1]
    return max(f) if f else None


def play_on(k, end, at, first, press, pic, gap, hand, late):
    """-> real_kd.py setup()'s clock hook. The clock is set on the picture the defender comes down on. press: the step
    (from there) the defender's button is meant for, pic: the picture he presses it on (None: his inputs on their own
    steps), gap: pictures between his stick's last input and the button; hand, late: the attacker's (test_setup_clock.py)"""
    def play(s, todo, act):
        s.until(f'{s.c[WA.DEF].y}>20', 160, 'the knockdown lifts him')
        s.until(f'{s.c[WA.DEF].y}<=0', 160, 'he comes down')
        s.mark('fell')
        s.unpin(WA.SPEED_RATE)
        s.poke(WA.GAME_TIMER, 32, 0x10000 + ((first + 1) & 1))
        s.poke(WA.SPEED_RATE, 8, SC.RATE if at else 0)
        s.poke(dsl.SPEED_CNT, 8, at or 1)
        last = max((k + t for t, _, e in todo if e[1] == 2 and e[2] == 'seq' and any(x[1] for x in e[3])), default=None)
        out, h = [], hand or at

        def mine(n):
            if pic is None:
                return picture(max(1, n), at)
            return max(1, pic + n - press - (gap - 1 if n < press else 0))
        for i, (t, _, e) in enumerate(todo):
            n = k + t + WA.LAG
            if e[1] == 1:
                on = mine
            else:
                shift = late if last is not None and k + t >= last else 0
                on = lambda n, shift=shift: picture(max(1, n), h) + shift
            p = on(n)
            if e[2] == 'seq':
                ps = []
                for d, b, m in e[3]:
                    ps.append(max(on(n), ps[-1] + 1) if ps else on(n))
                    n += m
                ps.append(max(on(n), ps[-1] + 1))
                e, p = (*e[:3], [(d, b, ps[j + 1] - ps[j]) for j, (d, b, m) in enumerate(e[3])]), ps[0]
            out.append((max(0, p - WA.LAG), i, e))
        for t, _, e in sorted(out, key=lambda q: q[:2]):
            s.until(f'VBL() - MARKS.fell >= {t}', 400, 'the picture')
            act(e)
        s.until(f'VBL() - MARKS.fell >= {picture(k + end, at) + 1}', 500, 'the end')
    return play


COLS = ('d_act', 'd_r1', 'd_hp', 'd_gb', 'd_x', 'd_y', 'd_hs', 'a_act', 'a_r1', 'a_hp', 'a_x', 'a_y', 'a_gb', 'p_act', 'p_hp', 'a_gt', 'd_gt',
        'c_r1', 'c_hp', 'c_gb')
PARTNER = 2                            # the defender's second slot: who a raw tag brings in


class Watching:
    """the test's own steps, with the partner in the watch"""
    def __init__(self, s):
        self.s = s

    def __getattr__(self, k):
        return getattr(self.s, k)

    def watch(self, name, **k):
        c = self.s.c[PARTNER]
        return self.s.watch(name, **k, c_r1=WA.pt(self.s, PARTNER, WA.R1), c_hp=c.health, c_gb=WA.pt(self.s, PARTNER, WA.GUARD_BACK, 's8'))


_watch = R.watch
R.watch = lambda s: _watch(Watching(s))


def team(d, o, folder):
    """a cell's raw tag brings in the partner the matrix has (test_pair_tag.py)"""
    if o != 'tag' or folder == 'table':
        return WA.team(d)
    p = P.TG.PARTNER.get(d, 'captain_commando')
    return '+'.join([d, p + (':b' if p == 'captain_commando' else '')] + [x for x in ('akuma', 'ken') if x != d][:1])


def add(att, d, a, o, tr, doc, A, D, plays, folder):
    """plays: [(name, at, first, step or picture, by the step?, gap, hand, late)]"""
    pair = dict(doc['pair'], de=d, own={q['id']: q for q in P.own_of(att, d, doc)})
    kd = P.kd_of(att, d, a)
    gap_, ev = P.attacker_events(a, A, pair)
    n = R.nat(att, d, kd)
    d_ev = WA.defender_events(o, D, tr)
    m = SC.nat[f'{att}|{d}|{kd}']
    k, cal = m['k'], m['cal']
    # (real_kd.py setup() sends the matrix's frame f so that it is read on this step)
    zero = k + D['getUp'] + n['rise'] - 29 - 1 - WA.ANCHOR_LATE
    f = MASH.get(o) or press_of(d_ev)
    press = None if f is None else zero + f
    stand = 4 if o in P.OVERHEAD or o == 'tech' and (D['moves'].get('stepHP') or {}).get('guard') == 'overhead' else 1

    def events(a_, c, p):
        g, e_ = P.attacker_events(a_, c, p)
        last = max((e[0] + (sum(x[2] for x in e[3]) if e[2] == 'seq' else 0) for e in e_ if e[2] != 'release'), default=0)
        return g, [e for e in e_ if e[2] != 'release'] + [(max(20, last + 2), 2, 'guard', stand)]
    end = cal + (90 if a != 'bait' or folder != 'table' else 45)

    for name, at, first, x, by_step, gap, hand, late in plays:
        if x is None or not at:
            pic = None if x is None else x
        elif by_step:
            if press + x < 1:
                continue
            pic = picture(press + x, at)
            if steps(pic, at)[0] != press + x:
                continue                    # the second step of a doubled picture: no press is read there
        else:
            # (a mashed option's: that many pictures from the one that plays its first press on the clock where the extra step comes first)
            pic = picture(press, 1) + x if o in MASH else x
        title = f'defclock {att} {d}: {o}{" tr" if tr else ""} vs {a} {folder} {name}'

        def body(s, name=name, at=at, first=first, pic=pic, gap=gap, hand=hand, late=late):
            def hook(s_, todo, act):
                f_ = first if at else (R.ANCHOR_ORDER(n, kd) - k + 1) & 1
                play_on(k, end, at, f_, press, pic, gap, hand, late)(s_, todo, act)
            WA.attacker_events = events
            try:
                g, a_ev = events(a, A, pair)
                R.setup(s, a, o, A, D, None if a in P.STAY else g, a_ev, d_ev, None, 34, kd, clock=hook)
            finally:
                WA.attacker_events = P._events

            def save(r):
                f0 = r.marks.get('fell', (None,))[0]
                if f0 is None:
                    return r.true(False, 'he comes down', 'seen', None)
                cur, rows, prev = {}, [], None
                for v, _, q in r.watches.get('w', []):
                    cur = {**cur, **q}
                    row = [round(cur[c], 1) if isinstance(cur.get(c), float) else cur.get(c) for c in COLS]
                    if v >= f0 and row != prev:
                        rows.append([v - f0, *row])
                        prev = row
                p = OUT / folder / f'{att}_{d}' / f'{a}__{o}{"_tr" if tr else ""}__{name}.json'
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps({'att': att, 'def': d, 'a': a, 'd': o, 'tr': tr, 'kd': kd, 'at': at, 'first': first, 'press': press, 'pic': pic, 'gap': gap,
                                         'hand': hand, 'late': late, 'k': k, 'cal': cal, 'rows': rows}, separators=(',', ':')), encoding='utf-8')
                return True
            s.check('played', save)
        test('def_clock', title, features=['true_reversal'] if tr else [], p1=team(d, o, folder), p2=P.team_of(att), timeout=1500)(body)


SC.nat = P._f(SC.NAT)
_doc = {p.stem: P._f(p)['character'] for p in WA.WAKE.glob('*.json') if p.stem != 'index'}


def table():
    cells = P._f(HERE / 'att_cells' / f'{ALONE}.json')
    for key, doc in cells.items():
        d = key.split('|')[1]
        for o, tr in sorted({(c['d'], c['tr']) for c in doc['cells'] if c['a'] == 'bait' and (c['d'] in ('srk', 'tag') or c['d'].startswith('up_'))}):
            if o == 'srk' and not (tr and _doc[d]['reversal']):
                continue                    # (nothing comes out of the get-up without True Reversals, whenever it is pressed)
            lo, hi = BUTTONS.get(o, (-EARLY, LATE))
            plays = [('off', 0, 0, None, False, 1, 0, 0)] + [
                (f'{x:+d}_{at}0_1', at, 0, x, True, 1, 0, 0) for x in range(lo, hi + 1) for at in (1, 2, 3, 4)]
            try:
                add(ALONE, d, 'bait', o, tr, doc, _doc[ALONE], _doc[d], plays, 'table')
            except (WA.Skip, KeyError, TypeError) as e:
                dsl.manual('def_clock', f'defclock {d}: {o}', f'not playable: {type(e).__name__} {e}')


def listed(name):
    todo = P._f(OUT / f'{name}.json')
    for att in sorted({k.split('|')[0] for k in todo}):
        cells = P._f(HERE / 'att_cells' / f'{att}.json')
        for key, l in todo.items():
            if key.split('|')[0] != att:
                continue
            d, by = key.split('|')[1], {}
            for a, o, tr, at, first, pic, gap, hand, late in l:
                by.setdefault((a, o, bool(tr)), []).append((f'{at}{first}_{pic}_{gap}_{hand}{late}' if at else 'off', at, first, pic, False, gap, hand, late))
            for (a, o, tr), plays in by.items():
                try:
                    add(att, d, a, o, tr, cells[key], _doc[att], _doc[d], plays, name)
                except (WA.Skip, KeyError, TypeError) as e:
                    dsl.manual('def_clock', f'defclock {att} {d}: {o} vs {a}', f'not playable: {type(e).__name__} {e}')


if _round == 'table':
    table()
elif _round:
    listed(_round)
