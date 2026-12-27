"""Writes web/src/design/wakeup_tag.json: the raw tag's scenes, as Flycast played them
(test_wakeup_tag.py's traces, build/sim/tag_*.json).

The explorer plays these cells from their traces, the hit stops, pushes and the camera included, so
nothing of them goes through the contact rules (engine.ts tagScene). Each fighter is a list of runs
[frame, length, group, animation, frames into it, still, facing, x0, x1, y0, y1]: frames as the
explorer counts them (1: Ryu's first free frame), places in its dots (3/5 of a game unit across, 7/15
up, Ryu's knockdown place at -40), still where a hit stop holds the animation.

  python tools/autotest/run.py --file wakeup_tag -k "tag on 1" -k guard
  python tests/autotest/wakeup_tag_scenes.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import simulate as M  # noqa: E402

SIM = ROOT / 'build' / 'sim'
OUT = ROOT / 'web' / 'src' / 'design' / 'wakeup_tag.json'
FIRST, LAST = -41, 100
RX, X0 = -40, -310.1                  # Ryu's knockdown place, in the scene's dots and the game's units
SLACK = 0.3                           # how far a run's straight line may be from the trace, dots
WHO = {'r': 0x00, 'c': 0x38, 'm': 0x2C, 'p': 0x08}
KNOCK, FALL = (11, 2), (1, 10)
SETUPS = ('meaty', 'crhp', 'slp', 'tjf', 'tjx', 'thr4', 'bait', 'dashpsy', 'late', 'thr1')


def fighter(rows, ix, w, misses):
    """one fighter's frames -> [frame, g, i, e, still, face, x, y]"""
    out, prev = [], None
    for r in rows:
        d = {k: r[ix[f'{w}_{k}']] for k in ('be', 'g', 'i', 'spr', 'x', 'y', 'dd', 'hs')}
        if not d['be']:
            prev = None
            continue
        spr, key = d['spr'] & 0x7FFF, (d['g'], d['i'])
        if w == 'm' and r[0] < -24 and key == KNOCK:
            # the knockdown's j.HP, drawn as his fall: an option shows no attack but its own (engine.ts comeDown)
            key = FALL
            spr = M._anim(WHO[w], *FALL).sprite(prev['e'] + 1 if prev and prev['key'] == FALL else 0)
        an = M._anim(WHO[w], *key)
        same = prev and prev['key'] == key
        e = prev['e'] + (1 if d['hs'] == 0 or spr != prev['spr'] else 0) if same else 0
        if an.sprite(e) != spr:       # (the animation cut in, or a hit stop's jump code)
            at = [k for k in range(len(an) + sum(f[0] for f in an.loop) * 2 + 1) if an.sprite(k) == spr]
            if at:
                e = min(at, key=lambda k: (abs(k - e), -k))
            else:
                misses.append([w, r[0], *key, spr])
        out.append([r[0], *key, e, 1 if d['dd'] else -1, (d['x'] - X0) * M.DOT_X + RX, max(0, d['y']) * M.DOT_Y])
        prev = {'key': key, 'e': e, 'spr': spr}
    return out


def runs(fr):
    """the frames as straight runs, the animation going on by one a frame or holding"""
    out, k = [], 0
    while k < len(fr):
        t, g, i, e, f, x, y = fr[k]
        n, still = 1, None
        while k + n < len(fr):
            q = fr[k + n]
            if q[0] != t + n or q[1:3] != [g, i] or q[4] != f:
                break
            step = q[3] - fr[k + n - 1][3]
            if step not in (0, 1) or (still is not None and still != (step == 0)):
                break
            m = n + 1                 # the line from the first to this frame, over those between
            if any(abs(fr[k + j][c] - (fr[k][c] + (q[c] - fr[k][c]) * j / n)) > SLACK for j in range(1, n) for c in (5, 6)):
                break
            still = step == 0
            n = m
        last = fr[k + n - 1]
        slope = [(last[c] - fr[k][c]) / (n - 1) if n > 1 else 0 for c in (5, 6)]
        out.append([t, n, g, i, e, int(bool(still)), f] + [round(v, 1) for v in (x, x + slope[0] * n, y, y + slope[1] * n)])
        k += n
    return out


def scene(path, misses):
    d = json.loads(path.read_text(encoding='utf-8'))
    ix = {c: k for k, c in enumerate(d['cols'])}
    rows = [r for r in d['rows'] if FIRST <= r[0] <= LAST]
    out = {}
    for w in WHO:
        fr = fighter(rows, ix, w, misses)
        if fr:
            out[w] = runs(fr)
    # the camera's eye, in dots: across as the fighters are, and how far it is above its lowest (95 units)
    out['cam'] = [[round((r[ix['cam_x']] - X0) * M.DOT_X + RX, 1), round(max(0, r[ix['cam_y']] - 95) * M.DOT_Y, 1)] for r in rows]
    return out


def main():
    cells, misses = {}, []
    for a in SETUPS:
        for tr in (False, True):
            p = SIM / (f'tag_tag-on-1-{a}-true-reversals.json' if tr else f'tag_tag-{a}-guard.json')
            if not tr and a in ('meaty', 'crhp', 'slp', 'tjf', 'tjx'):
                continue              # (hit on frame 1: no tag)
            m = []
            cells[a + ('.tr' if tr else '')] = scene(p, m)
            misses += [[a, tr, *z] for z in m]
    OUT.write_text(json.dumps({'note': 'Made by tests/autotest/wakeup_tag_scenes.py from the Flycast traces of test_wakeup_tag.py. Do not edit by hand.',
                               'first': FIRST, 'cells': cells}, separators=(',', ':')) + '\n', encoding='utf-8')
    print(len(cells), 'scenes,', OUT.stat().st_size // 1024, 'KB; sprites not found:', len(misses), misses[:12])


if __name__ == '__main__':
    main()
