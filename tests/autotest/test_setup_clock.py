"""How often frame skip makes a setup miss: every setup of an attacker on every defender, from the real knockdown
(real_kd.py) with the page's timing (att_tune.json), on each of the 8 places of the game's clocks at turbo.

At turbo the game plays a second step on every 4th picture, and reads no pad for it. A press meant for that step comes a
step early or late. The attacker's presses here are a player's: always the same pictures after the defender comes down
from the knockdown, whatever the clock. The clock is set on that picture: the extra step's place (1 to 4), and the side
that moves first (it swaps every picture).

HAND: the place of the extra step the presses are timed for (1 to 4), which gives a setup's four natural timings.

  CLOCK_ROUND=nat  PAIR_ATT=storm python tools/autotest/run.py --file setup_clock     (the get-up's length in steps: once an attacker)
  CLOCK_ROUND=1    PAIR_ATT=storm python tools/autotest/run.py --file setup_clock     (skip off, and the 8 places with the first hand)
  CLOCK_ROUND=<n>  ...   build/sim/clock_<att>_<n>.json's plays: {"defender|setup": [[hand, late], ...]}  (setup_clock.py --next)

setup_clock.py reads build/sim/clock/<attacker>_<defender>/.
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
_att, os.environ['PAIR_ATT'] = os.environ.get('PAIR_ATT', ''), ''
import test_pair_att as P  # noqa: E402
import test_att_tune as T  # noqa: E402
os.environ['PAIR_ATT'] = _att
del dsl.REGISTRY[_n:]
WA, R = P.WA, P.R
OUT = P.ROOT / 'build' / 'sim' / 'clock'
ROUND = os.environ.get('CLOCK_ROUND', '1')
NAT = HERE / 'clock_nat.json'
RATE = 4                               # turbo: an extra step every 4 pictures


def picture(n, at):
    """the picture (from 1) that plays step n, the first doubled one being at; at 0: no extra steps"""
    if not at:
        return n
    c, r = divmod(n - 1, RATE + 1)
    return c * RATE + r + (r < at)


def steps(p, at):
    """the steps picture p plays"""
    if not at:
        return (p,)
    f = p + (p - 1 - at + RATE) // RATE
    return (f, f + 1) if p % RATE == at % RATE else (f,)


def presses(todo, k):
    """the steps (from the reference) on which the attacker's buttons and dash directions are to be read"""
    out = []
    for t, _, e in todo:
        if e[1] != 2 or e[2] != 'seq':
            continue
        n = k + t + WA.LAG
        for d, b, m in e[3]:
            if b or d not in (5,):
                out.append((n, bool(b)))
            n += m
    return out


def best_hand(todo, k):
    """the hand whose presses fall on their own step on the most places: buttons first, then the directions"""
    l = presses(todo, k)

    def score(h):
        ok = [[steps(picture(n, h), at)[0] == n for n, _ in l] for at in (1, 2, 3, 4)]
        return sum(all(v for v, (_, b) in zip(o, l) if b) for o in ok), sum(all(o) for o in ok), sum(map(sum, ok))
    return max((1, 2, 3, 4), key=score)


def first_hand(a, todo, k):
    """the timing tried first. A meaty has active frames to spare: early is safe and late is not, so the earliest (1);
    a jump-in or an air dash needs its presses on their own steps"""
    return best_hand(todo, k) if a in ('tjf', 'tjx', 'tje', 'ji', 'ioh', 'ioh2', 'flyhi') else 1


def on_clock(k, end, at, first, hand, late):
    """-> real_kd.py setup()'s clock hook: plays its inputs (ticks from the get-up's start) from the picture the defender
    comes down on. k: the steps from there to the get-up's start; late: the last button's pictures later"""
    def play(s, todo, act):
        s.until(f'{s.c[WA.DEF].y}>20', 160, 'the knockdown lifts him')
        s.until(f'{s.c[WA.DEF].y}<=0', 160, 'he comes down')
        s.mark('fell')
        s.unpin(WA.SPEED_RATE)
        # (the pictures from here on: 1 is the next)
        s.poke(WA.GAME_TIMER, 32, 0x10000 + ((first + 1) & 1))
        s.poke(WA.SPEED_RATE, 8, RATE if at else 0)
        # (counted down a picture at a time: the extra step comes on picture at; setup_clock.py holds the get-up to it)
        s.poke(dsl.SPEED_CNT, 8, at or 1)
        last = max((k + t for t, _, e in todo if e[1] == 2 and e[2] == 'seq' and any(x[1] for x in e[3])), default=None)
        out = []
        for i, (t, _, e) in enumerate(todo):
            shift = late if last is not None and e[1] == 2 and k + t >= last else 0
            p = picture(max(1, k + t + WA.LAG), hand) + shift
            if e[2] == 'seq':
                n, on, to = k + t + WA.LAG, [], None
                for d, b, m in e[3]:
                    q = picture(max(1, n), hand) + shift
                    on.append(q if to is None else max(q, to + 1))
                    to, n = on[-1], n + m
                on.append(max(picture(max(1, n), hand) + shift, to + 1))
                e = (*e[:3], [(d, b, on[j + 1] - on[j]) for j, (d, b, m) in enumerate(e[3])])
                p = on[0]
            out.append((max(0, p - WA.LAG), i, e))
        for t, _, e in sorted(out, key=lambda q: q[:2]):
            s.until(f'VBL() - MARKS.fell >= {t}', 400, 'the picture')
            act(e)
        s.until(f'VBL() - MARKS.fell >= {picture(k + end, at) + 1}', 400, 'the end')
    return play


def add(att, d, a, doc, A, D, plays, nat):
    show = P.TUNES.get(f'{att}|{d}|{a}', {}).get('show') or T.SHOWS.get(a, 'cg')
    # (from in front the shots and the flight are shown against a crouching guard; where the crouch is passed over, a standing one)
    show = SHOW.get(f'{att}|{d}|{a}', show)
    pair = dict(doc['pair'], de=d, own={o['id']: o for o in P.own_of(att, d, doc)})
    kd = P.kd_of(att, d, a)
    gap, ev = P.attacker_events(a, A, pair)
    if gap is None:
        return
    n = R.nat(att, d, kd)
    if R.first_input(ev) is not None and R.first_input(ev) < n['free'] - 4:
        return
    m = nat[f'{att}|{d}|{kd}']
    k, cal = m['k'], m['cal']

    def events(a_, c, p):
        g, e_ = P.attacker_events(a_, c, p)
        last = max((e[0] + (sum(x[2] for x in e[3]) if e[2] == 'seq' else 0) for e in e_ if e[2] != 'release'), default=0)
        return g, [e for e in e_ if e[2] != 'release'] + [(max(20, last + 2), 2, 'guard', 1)]

    for at, first, hand, late in plays:
        title = f'clock {att} {d}: {a} ' + (f'at {at} first {first} hand {hand or "best"} +{late}' if at else 'skip off')

        def body(s, at=at, first=first, hand=hand, late=late):
            chosen = {}

            def hook(s_, todo, act):
                h = hand or (first_hand(a, todo, k) if at else 0)
                chosen['hand'] = h
                # (skip off: the move order the matrix is played with)
                f = first if at else (R.ANCHOR_ORDER(n, kd) - k + 1) & 1
                on_clock(k, cal + 34, at, f, h, late)(s_, todo, act)
            WA.attacker_events = events
            try:
                g, a_ev = events(a, A, pair)
                R.setup(s, a, show, A, D, None if a in P.STAY else g, a_ev, WA.defender_events(show, D, False), None, 34, kd, clock=hook)
            finally:
                WA.attacker_events = P._events

            def save(r):
                f0 = r.marks.get('fell', (None,))[0]
                if f0 is None:
                    return r.true(False, 'he comes down', 'seen', None)
                cur, rows = {}, []
                for v, _, x in r.watches.get('w', []):
                    cur = {**cur, **x}
                    if v >= f0:
                        rows.append([v - f0, *[round(cur[q], 1) if isinstance(cur.get(q), float) else cur.get(q) for q in COLS]])
                name = f"{at}{first}_{chosen['hand']}{late}" if at else 'off'
                p = OUT / f'{att}_{d}' / f'{a}_{name}.json'
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps({'att': att, 'def': d, 'a': a, 'kd': kd, 'show': show, 'at': at, 'first': first, 'hand': chosen['hand'], 'late': late,
                                         'k': k, 'cal': cal, 'rows': rows}, separators=(',', ':')), encoding='utf-8')
                return True
            s.check('played', save)
        test('setup_clock', title, features=[], p1=WA.team(d), p2=P.team_of(att), timeout=900)(body)


COLS = ('d_act', 'd_r1', 'd_hp', 'd_gb', 'd_x', 'd_y', 'd_hs', 'a_act', 'a_r1', 'a_hp', 'a_x', 'a_y', 'p_act', 'p_x', 'a_gt', 'd_gt')
SHOW = json.loads((HERE / 'clock_show.json').read_text(encoding='utf-8')) if (HERE / 'clock_show.json').exists() else {}


def add_nat(att, d, kd, A, D, doc):
    def body(s):
        def hook(s_, todo, act):
            s_.until(f'{s_.c[WA.DEF].y}>20', 160, 'the knockdown lifts him')
            s_.until(f'{s_.c[WA.DEF].y}<=0', 160, 'he comes down')
            s_.mark('fell')
            s_.until(f'{s_.c[WA.DEF].act}=={WA.ACT_GET_UP} and {WA.pt(s_, WA.DEF, WA.R1)}==0', 400, 'gets up')
            s_.mark('anchor')
            s_.until(f'{s_.c[WA.DEF].act}~={WA.ACT_GET_UP}', 200, 'free')
            s_.mark('free')
        R.setup(s, 'shk', 'sg', A, D, None, [], [], None, 34, kd, clock=hook)

        def save(r):
            f, a, g = (r.marks.get(x, (None,))[0] for x in ('fell', 'anchor', 'free'))
            if None in (f, a, g):
                return r.true(False, 'the marks', 'seen', None)
            p = OUT / 'nat' / f'{att}_{d}_{kd}.json'
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({'key': f'{att}|{d}|{kd}', 'k': a - f, 'cal': g - a}), encoding='utf-8')
            return True
        s.check('played', save)
    test('setup_clock', f'clocknat {att} {d}: {kd}', features=[], p1=WA.team(d), p2=P.team_of(att), timeout=900)(body)


for att in [x for x in _att.split(',') if x]:
    cells = P._f(HERE / 'att_cells' / f'{att}.json')
    doc_ = {p.stem: P._f(p)['character'] for p in WA.WAKE.glob('*.json') if p.stem != 'index'}
    nat = P._f(NAT)
    more = P._f(P.ROOT / 'build' / 'sim' / f'clock_{att}_{ROUND}.json') if ROUND not in ('nat', '1') else None
    for key, doc in cells.items():
        d = key.split('|')[1]
        has = sorted({c['a'] for c in doc['cells']} - {'bait'})
        for kd in sorted({P.kd_of(att, d, a) for a in has}) if ROUND == 'nat' else ():
            add_nat(att, d, kd, doc_[att], doc_[d], doc)
        for a in has if ROUND != 'nat' else ():
            # (a throw may land on frame 5 as well as 4: the later press has a frame to spare)
            hands = [(1, 1) if a == 'thr4' else (0, 0)] if more is None else more.get(f'{d}|{a}', [])
            # ([0, 0] in a later round's list: with frame skip off)
            plays = ([(0, 0, 0, 0)] if more is None or [0, 0] in hands else []) + [
                (at, first, h, l) for h, l in hands if more is None or h for at in (1, 2, 3, 4) for first in (0, 1)]
            try:
                add(att, d, a, doc, doc_[att], doc_[d], plays, nat)
            except (WA.Skip, KeyError, TypeError) as e:
                dsl.manual('setup_clock', f'clock {att} {d}: {a}', f'not playable: {type(e).__name__} {e}')
