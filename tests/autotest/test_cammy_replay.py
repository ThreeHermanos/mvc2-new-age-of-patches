"""Cammy's air Killer Bee Assault against Doom, played back from the user's own take
(build/autotest/rec_cammy/take2_doom.csv, tools/autotest/record_play.py).

The take's last attempt, from neutral (Cammy at x -98.5, Doom at -5.2, both at full
health): Cammy's ground and air chain up to the top of the screen, the air Cannon
Drill, then the air Killer Bee Assault with Doom about at Cammy's height near the top.
The first dive hits; the second sends Doom above the screen's top edge, where the
dives (which turn back at center_y + 102.9) can't reach him; the rest miss and the
combo ends while Doom falls to the ground.

The test puts both points where the attempt started and feeds side 1 the recorded
pad, frame by frame, as recorded (Flycast's button bits, absolute directions).
"""
import csv
import sys
from pathlib import Path

from dsl import test

ROOT = Path(__file__).resolve().parents[2]
TAKE = ROOT / 'build' / 'autotest' / 'rec_cammy' / 'take2_doom.csv'
START_X = (-98.5, -5.2)          # Cammy, Doom where the attempt starts
FIRST_ROW, LAST_ROW = 4768, 5200  # the attempt: from just before Cammy's first input to past Doom's landing


def take_entries():
    """[(mask, vblanks)] of side 1's pad for the attempt."""
    if not TAKE.exists():
        return []
    rows = list(csv.DictReader(open(TAKE, newline='')))
    out = []
    for r in rows[FIRST_ROW:LAST_ROW]:
        m = (~int(r['b1'])) & 0xFFFF
        if out and out[-1][0] == m:
            out[-1] = (m, out[-1][1] + 1)
        else:
            out.append((m, 1))
    return out


ENTRIES = take_entries()


def replay(s):
    s.place(*START_X)
    s.wait(40)                     # the camera settles on the two points
    s.clip_start()
    s.watch('w', vbl='VBL()', act=s.pt[0].act, x=s.pt[0].x, y=s.pt[0].y, oact=s.pt[1].act, ox=s.pt[1].x,
            oy=s.pt[1].y, hp=s.pt[1].health, cc=s.pt[0].combo_cnt, hs=s.pt[1].hitstop)
    s.p1.raw(ENTRIES, wait=False)
    s.until(f'{s.pt[0].act}==0x1D', 400, 'the Killer Bee Assault')
    s.mark('h')
    s.until(f'{s.pt[1].hitstop}>0', 100, 'the first dive hits')
    s.shot('first_dive')
    s.until(f'{s.pt[0].act}~=0x1D', 300, 'the hyper is over')
    s.mark('end')
    s.shot('end')
    s.wait(40)
    s.unwatch('w')


@test('cammy_kba', "Cammy's air Killer Bee Assault from the user's take vs Doom: the first dive hits, then the "
      "combo drops (not with the fix)", p1='cammy+ken+akuma', p2='doom+ken+akuma', original=True, timeout=3000)
def _(s):
    replay(s)

    def rows(r):
        return [d for _, _, d in r.watches.get('w', [])]

    def hyper(r):
        h = r.marks.get('h')
        e = r.marks.get('end')
        return [d for d in rows(r) if h and d['vbl'] >= h[0] and (not e or d['vbl'] <= e[0] + 40)]

    def hits(r):
        rs = hyper(r)
        h0 = r.marks['h'][0] if r.marks.get('h') else 0
        return [(b['vbl'] - h0, b, rs[k + 2] if k + 2 < len(rs) else b)
                for k, (a, b) in enumerate(zip(rs, rs[1:])) if b['hp'] < a['hp']]

    def report(r):
        rs = hyper(r)
        if not rs:
            return r.true(False, 'the hyper', 'starts', None)
        h0 = rs[0]
        r.say(f"hyper start: Cammy x {round(h0['x'])} y {round(h0['y'])}, Doom x {round(h0['ox'])} "
              f"y {round(h0['oy'])}, combo {h0['cc']}")
        for t, d, nxt in hits(r)[:7]:
            r.say(f"hit at {t}: Doom {round(d['oy'] - d['y'])} above Cammy, {round(abs(d['ox'] - d['x']))} across, "
                  f"y {round(d['oy'])}, combo {d['cc']}")
        resets = [b['vbl'] - r.marks['h'][0] for a, b in zip(rs, rs[1:]) if a['cc'] > 0 and b['cc'] == 0]
        r.say(f"combo resets in the hyper at {resets}; Doom's top {round(max(d['oy'] for d in rs))}")
        return r.true(True, 'report', '-', None)

    def first(r):
        hs = hits(r)
        return r.true(bool(hs) and 70 <= hs[0][0] <= 90, 'the first dive', 'hits Doom 70-90 frames into the hyper',
                      hs[0][0] if hs else None)

    def drop(r):
        rs = hyper(r)
        h0 = r.marks['h'][0] if r.marks.get('h') else 0
        first_hit = hits(r)[0][0] if hits(r) else None
        resets = [b['vbl'] - h0 for a, b in zip(rs, rs[1:]) if a['cc'] > 0 and b['cc'] == 0]
        in_hyper = [t for t in resets if first_hit is not None and t > first_hit
                    and any(d['act'] == 0x1D for d in rs if d['vbl'] - h0 == t)]
        n = len(hits(r))
        if s.original:
            return r.true(bool(in_hyper) and n < 6, 'the combo in the hyper',
                          'drops after the first dive (resets while Cammy is still diving; no grab)', (in_hyper, n))
        return r.true(not in_hyper and n >= 4, 'the combo in the hyper',
                      'holds to the grab (no reset in the hyper)', (in_hyper, n))
    s.check('route', report)
    s.check('first dive', first)
    s.check('drop', drop)
