"""The wake-up explorer's neutral rule, applied to measured end states (Magneto vs Ryu).

A cell ends neutral, terminal or open:
  terminal  someone is hit, thrown or knocked down (the knockdown loops back to the wake-up);
  neutral   nobody is hit and either the two are free within NEAR frames of each other, or the
            side free first (the leader) can't touch the other before the other is free: no move
            of his, walked into reach from where he stands, is active before then;
  open      otherwise: the other must react on his free frame (guard a frame trap, or be punished
            in his recovery), so the explorer opens the next decision step (at most 3 in all).

'Touch' uses the disc's boxes: a move reaches when its attack box's front edge (REACH, dots from
the attacker's origin) plus the other's hurt box front (HURT) covers the gap between them. The
leader's move is active on lead_free + walk + startup - 1, where walk is the frames to walk the
rest of the gap at WALK dots a frame; it touches when that is before the other's free frame:
lead >= startup + walk.

    python tests/autotest/wakeup_neutral.py REPORT.json ...    the open cells, with their end states
"""
import json
import math
import sys
from pathlib import Path

U = 5 / 3                                   # game units per dot
NEAR = 3                                    # frames: a smaller lead is neutral
# (startup, reach in dots) of each side's quickest normals, from the disc (docs/sprites boxes).
# No mediums: MvC2 has no medium button, a medium comes only chained from its light
MOVES = {
    'magneto': [('cr.LK', 2, 62), ('s.LP', 3, 102), ('cr.LP', 4, 101), ('s.HP', 6, 140), ('cr.HP', 7, 64)],
    'ryu': [('cr.LP', 4, 70), ('s.LP', 4, 67), ('SRK', 4, 61), ('cr.LK', 5, 80), ('s.HP', 9, 82)],
}
HURT = {'ryu': 30, 'magneto': 37}           # the standing hurt box's front edge (crouching 32, 43)
WALK = {'ryu': 4.0, 'magneto': 3.0}         # dots a frame walking forward (measured: 6.67 and 5 game units)


def touch(who, gap_units):
    """(frames from his free frame to his first move that reaches the other, that move)"""
    other = 'ryu' if who == 'magneto' else 'magneto'
    gap = gap_units / U
    best = None
    for name, su, reach in MOVES[who]:
        walk = max(0, math.ceil((gap - reach - HURT[other]) / WALK[who]))
        t = su + walk
        if best is None or t < best[0]:
            best = (t, name, walk)
    return best


def classify(k, free, at_ryu, at_mag):
    """-> ('terminal' | 'neutral' | 'open', note). k: the cell's result kind; free: each side's
    first free frame after the last contact; at_*: positions on each side's free frame."""
    if k in ('hitR', 'hitM', 'thrR', 'thrM', 'trade', 'hitC', 'hitPsy', 'punish'):
        return 'terminal', 'a hit or throw'
    fr, fm = (free or {}).get('ryu'), (free or {}).get('magneto')
    if fr is None or fm is None:
        return 'unknown', 'a side never free in the window'
    lead = abs(fr - fm)
    if lead <= NEAR:
        return 'neutral', f'free within {lead} frames'
    who = 'magneto' if fm < fr else 'ryu'
    pos = at_mag if who == 'magneto' else at_ryu
    if not pos:
        return 'unknown', 'no position'
    if max(pos.get('ry', 0), pos.get('my', 0)) > 8:
        air = 'Ryu' if pos.get('ry', 0) > 8 else 'Magneto'
        return 'open', f'{who.capitalize()} +{lead}, {air} in the air'
    t, name, walk = touch(who, pos['gap'])
    if lead >= t:
        return 'open', f"{who.capitalize()} +{lead}: his {name}{f' after {walk} frames of walking' if walk else ''} is active in {t}, gap {pos['gap'] / U:.0f} dots"
    return 'neutral', f"{who.capitalize()} +{lead} but nothing reaches in time ({name} needs {t}), gap {pos['gap'] / U:.0f} dots"


DEC = json.JSONDecoder()


def results(report):
    out = []
    for t in json.loads(Path(report).read_text(encoding='utf-8')):
        det = t.get('detail') or ''
        i = det.find('RESULT {')
        if i >= 0:
            out.append((t['test'], DEC.raw_decode(det, i + 7)[0]))
    return out


def main_class(r):
    """a main-matrix cell's RESULT record: the explorer's verdict, the end state"""
    e = r.get('end') or {}
    k = (r.get('explorer') or {}).get('ev', {}).get('k')
    side = (r.get('explorer') or {}).get('side')
    return classify('hitR' if side in ('M', 'R') and k not in ('blk', 'none', 'esc') else k, e.get('free'), e.get('at_ryu'), e.get('at_mag'))


def main():
    for rep in sys.argv[1:]:
        for name, r in results(rep):
            if 'res' in r:              # a second-step cell
                res = r['res']
                c = classify(res.get('k'), res.get('free'), res.get('at_ryu'), res.get('at_mag'))
            else:
                c = main_class(r)
            print(f'{c[0]:8} {name}: {c[1]}')


if __name__ == '__main__':
    main()
