"""Parity video v4 clips: the back dash out of proximity guard (Cyclops under a jumping
Zangief) and the half dizzy (infinite_rework on both builds, ground_normal_weights on
the right only)."""
import os
import sys
from pathlib import Path

from dsl import test

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_base import soft, free_spans_rows, WOLV_DASH_AT, WOLV_SERIES  # noqa: E402,F401

_ctl = {}


def env_ints(name, default):
    v = os.environ.get(name)
    return [int(x) for x in v.split(',')] if v else default


# --- probe: Cyclops wave-dashes under Zangief's normal jump --------------------------
JUMP_INS = {0: (2, ['HP']), 1: (5, ['HP']), 2: (5, ['HK']), 3: (5, ['MK']), 4: (2, ['HK'])}


def cyc_probe(s, gap, splash_at, atk, wd_at, cancel_at, back_at, bd_at, bcancel_at, lnch_at, back_dir=4):
    s.close_in(gap)
    s.watch('t', vbl='VBL()', ca=s.pt[0].act, cdir=s.pt[0].field(0x1D2), cx=s.pt[0].x,
            za=s.pt[1].act, zx=s.pt[1].x, zy=s.pt[1].y, zhp=s.pt[1].health, chp=s.pt[0].health,
            gt=s.pt[0].field(0x1DD, 's8'), chs=s.pt[0].hitstop, zhs=s.pt[1].hitstop)
    s.p2.seq([(9, [], 3), (5, [], 1)])                                   # Zangief: normal jump forward
    s.until(f'{s.pt[1].y}>5', 20, 'Zangief leaves the ground')
    s.mark('up')
    s.until(f'VBL()-MARKS.up>={wd_at}', 60, 'wave dash')
    s.p1.seq([(6, ['LP', 'HP'], 2), (5, [], 1)], wait=False)             # dash
    if splash_at >= 0:
        s.until(f'VBL()-MARKS.up>={splash_at}', 60, 'jump-in')
        d, b = JUMP_INS[atk]
        s.p2.seq([(d, b, 2), (5, [], 1)], wait=False)                    # the jump-in
    s.until(f'VBL()-MARKS.up>={cancel_at}', 60, 'down: the dash cancelled')
    s.p1.hold(2)
    s.until(f'VBL()-MARKS.up>={back_at}', 60, 'hold back')
    s.p1.hold(back_dir)
    s.until(f'VBL()-MARKS.up>={bd_at}', 60, 'back dash input')
    s.mark('bd')
    s.p1.seq([(back_dir, ['LP', 'HP'], 3)])
    s.p1.release()
    if bcancel_at >= 0:
        s.until(f'VBL()-MARKS.up>={bcancel_at}', 60, 'down: the back dash cancelled')
        s.p1.hold(2)
    s.until(f'VBL()-MARKS.up>={lnch_at}', 60, 'launcher')
    s.mark('ln')
    s.p1.release()
    s.p1.seq([(3, ['HK'], 3), (5, [], 1)])
    s.wait(60)
    s.unwatch('t')

    def tl(r):
        up = r.marks['up'][0]
        out, prev = [], None
        for _, _, d in r.watches.get('t', []):
            f = d['vbl'] - up
            if -1 <= f <= lnch_at + 30:
                out.append(f"{f}:{d['ca']:x}/{d['cdir']}/{round(d['cx'])}/{round(d['zx']-d['cx'])}/{round(d['zy'])}/{d['za']:x}"
                           + f"/{d['chs']}/{d['zhs']}/{d['chp']}" + ('/HIT' if prev is not None and d['zhp'] < prev else ''))
            prev = d['zhp']
        return ' '.join(out)
    s.check('timeline', lambda r: r.true(True, 'f:cyc act/facing/cx/zx-cx/zy/zang act/cyc hitstop/zang hitstop/cyc hp', '-', tl(r)))


for _p in os.environ.get('CYC_PROBE', '').split(';'):
    if _p:
        _a = [int(x) for x in _p.split(',')]

        @test('proximity_guard_backdash', f'probe cyc {_p}', p1='cyclops+ken+akuma', p2='zangief+ken+akuma',
              original=True)
        def _(s, a=_a):
            cyc_probe(s, *a)


# The back dash out of proximity guard, acted out (Cyclops on the left, Zangief 200
# away). Every input below is on the same frame on both builds, counted from the frame
# Zangief leaves the ground (CYC_T), from fixed places (CYC_X):
#  - Zangief jumps forward (a normal jump) and does j.HK 8 frames up.
#  - Cyclops dashes (forward + LP+HP), then down cancels the dash: the wave dash
#    takes him under Zangief, still facing his starting way.
#  - He holds back (screen-left): the jump-in puts him in proximity guard (0x12, frames
#    16-22), nothing blocked (+0x1DD = 0), Zangief right over him. At 23 the guard
#    ends and he turns round, so the input comes before: an action starts 4 frames
#    after its input.
#  - Back + LP+HP: the fix back-dashes (0x0B) in his own facing, under Zangief to his
#    starting side (frame 21); down cancels it (crouch-down, 0x05), so he stays close.
#  - Down-forward + HK, his launcher, as Zangief lands: it launches him.
# The original turns back + LP+HP into a standing HP (0x14) in his starting facing,
# away from Zangief: it whiffs, and Cyclops is still in it when Zangief lands and
# recovers, so nothing lands. (Pressed at 19, the HP comes out at 23 after the turn
# and hits Zangief's landing: not a launch.)
CYC_X = (20.0, 213.0)                # Cyclops, Zangief
CYC_T = {'dash': 8, 'down': 13, 'back': 14, 'back_dash': 17, 'down2': 22, 'launcher': 28}


def cyc_backdash(s, T=CYC_T):
    s.place(*CYC_X)
    s.wait(20)
    s.clip_start()
    s.wait(30)
    s.watch('t', vbl='VBL()', ca=s.pt[0].act, cdir=s.pt[0].field(0x1D2), cx=s.pt[0].x,
            za=s.pt[1].act, zx=s.pt[1].x, zy=s.pt[1].y, zhp=s.pt[1].health, chp=s.pt[0].health,
            gt=s.pt[0].field(0x1DD, 's8'))
    s.p2.seq([(9, [], 3), (5, [], 1)])                                   # Zangief: normal jump forward
    s.until(f'{s.pt[1].y}>5', 20, 'Zangief leaves the ground')
    s.mark('up')

    def at(k, label):
        s.until(f'VBL()-MARKS.up>={T[k]}', 60, label)
        s.mark(k)
    at('dash', 'the dash and the jump-in')
    s.p2.seq([(5, ['HK'], 2), (5, [], 1)], wait=False)                  # j.HK
    s.p1.seq([(6, ['LP', 'HP'], 2), (5, [], 1)])                         # forward + LP+HP
    at('down', 'down: the wave dash')
    s.p1.hold(2)
    at('back', 'hold back')
    s.p1.hold(4)
    at('back_dash', 'back + LP+HP')
    s.shot('guard')
    s.p1.seq([(4, ['LP', 'HP'], 3)])
    s.p1.release()
    at('down2', 'down: the back dash cancelled')
    s.p1.hold(2)
    at('launcher', 'the launcher')
    s.p1.release()
    s.p1.seq([(3, ['HK'], 3), (5, [], 1)])                               # down-forward + HK
    s.wait(2)
    s.shot('launcher')
    s.wait(150)                                                          # the launch plays out
    s.unwatch('t')

    def rows(r):
        return [d for _, _, d in r.watches.get('t', [])]

    def frame(r, d):
        return d['vbl'] - r.marks['up'][0]

    def timing(r):
        got = {k: r.marks[k][0] - r.marks['up'][0] for k in T if r.marks.get(k)}
        return r.true(got == T, 'the inputs', 'on their frames after Zangief leaves the ground', got)

    def setup(r):
        rs = [d for d in rows(r) if frame(r, d) < T['back_dash']]
        acts = []
        for d in rs:
            if not acts or acts[-1] != d['ca']:
                acts.append(d['ca'])
        last = rs[-1] if rs else None
        ok = (last is not None and 0x0A in acts and 5 in acts and last['ca'] == 0x12 and last['cdir'] == 1
              and abs(last['zx'] - last['cx']) <= 30 and last['zy'] > 0 and last['gt'] == 0)
        return r.true(ok, 'Cyclops at back + LP+HP',
                      'the wave dash (0x0A, 0x05) took him under Zangief; proximity guard (0x12), nothing blocked, '
                      'facing his starting way, Zangief over him in the air',
                      ([hex(a) for a in acts], last and (hex(last['ca']), last['cdir'], round(last['zx'] - last['cx']),
                                                         round(last['zy']), last['gt'])))

    def dash(r):
        rs = [d for d in rows(r) if T['back_dash'] < frame(r, d) <= T['launcher']]
        nxt = next((d['ca'] for d in rs if d['ca'] != 0x12), None)
        acts = sorted({hex(d['ca']) for d in rs})
        if s.original:
            return r.true(nxt == 0x14 and all(d['ca'] != 0x0B for d in rs), 'out of proximity guard',
                          'a standing HP (0x14), no back dash', acts)
        return r.true(nxt == 0x0B, 'out of proximity guard', 'the back dash (0x0B)', acts)

    def punish(r):
        rs = [d for d in rows(r) if frame(r, d) >= T['launcher']]
        hit = next((frame(r, b) for a, b in zip(rs, rs[1:]) if b['zhp'] < a['zhp']), None)
        top = max((d['zy'] for d in rs), default=0)
        landed = next((frame(r, d) for d in rows(r) if frame(r, d) > 0 and d['zy'] <= 0), None)
        hurt = any(b['chp'] < a['chp'] for a, b in zip(rows(r), rows(r)[1:]))
        after = [d for d in rows(r) if frame(r, d) > T['back_dash']]
        c_free = next((frame(r, d) for d in after if d['ca'] in (0, 1, 2) and frame(r, d) > T['back_dash'] + 6), None)
        z_free = next((frame(r, d) for d in rows(r) if frame(r, d) > (landed or 999) and d['za'] == 0), None)
        r.say(f'Cyclops free again (action 0-2) at frame {c_free}; Zangief back to standing (0) at frame {z_free}')
        r.say(f"Zangief lands at frame {landed}; the launcher {'hits at frame ' + str(hit) if hit else 'never hits'}; "
              f"Zangief's highest point after it {round(top)}; Cyclops hit: {hurt}")
        if s.original:
            ca = next((d['ca'] for d in rs), None)
            return r.true(hit is None and ca == 0x14, 'the punish',
                          'none: Cyclops is still in the standing HP (0x14) at the launcher input', (hit, ca))
        return r.true(hit is not None and hit <= T['launcher'] + 8 and top > 150 and not hurt, 'the punish',
                      'down-forward + HK launches Zangief as he lands', (hit, round(top)))
    def timeline(r):
        out = []
        for d in rows(r):
            f = frame(r, d)
            if 12 <= f <= T['launcher'] + 12:
                out.append(f"{f}:{d['ca']:x}/{d['cdir']}/{round(d['zx'] - d['cx'])}/{round(d['zy'])}/{d['za']:x}/{d['zhp']}")
        r.say('frame: Cyclops action/facing/Zangief x - Cyclops x/Zangief y/Zangief action/Zangief health: ' + ' '.join(out))
        return True
    s.check('timeline', timeline)
    s.check('inputs', timing)
    s.check('set-up', setup)
    s.check('back dash', dash)
    s.check('punish', punish)


@test('proximity_guard_backdash', "Cyclops wave-dashes under Zangief's jump-in, back-dashes out of proximity "
      "guard and launches him (not on the original)", p1='cyclops+ken+akuma', p2='zangief+ken+akuma',
      original=True)
def _(s):
    cyc_backdash(s)


for _p in os.environ.get('CYC_SWEEP', '').split(';'):
    if _p:
        _b, _d, _l = (int(x) for x in _p.split(','))

        @test('proximity_guard_backdash', f'probe cycT {_p}', p1='cyclops+ken+akuma', p2='zangief+ken+akuma',
              original=True)
        def _(s, b=_b, d=_d, l=_l):
            cyc_backdash(s, dict(CYC_T, back_dash=b, down2=d, launcher=l))


# --- the half dizzy: infinite_rework on both builds, ground_normal_weights on the right
# Wolverine's corner loop under Berserker Charge (test_base's ground_normal_weights test:
# s.LP, s.LK, s.MP, s.MK, a dash 11 frames after the MK hits, repeated: one true combo).
# infinite_rework refills the dizzy counter +0x1E1 to 40, so with the original ground
# normals' weights the loop spins Ryu out after a few hits; with ground_normal_weights the
# same inputs keep the combo going.
@test('ground_normal_weights', "infinite_rework on both: Wolverine's corner loop spins Ryu out early, "
      "and goes on much longer with ground_normal_weights",
      features=['infinite_rework', 'ground_normal_weights', 'quick_training'],
      p1='wolverine+ken+akuma', original=True, timeout=3500)
def _(s):
    from test_base import wolv_string
    s.p1.hold(6)                                     # Ryu into the corner
    s.until(f'{s.pt[1].x}>1240', 700, 'corner')
    s.p1.hold(4)                                     # back off: the Charge's activation is itself a hit
    s.wait(30)
    s.p1.release()
    s.wait(5)
    s.clip_start()
    s.watch('o', oact=s.pt[1].act, stun=s.pt[1].stun, dz=s.pt[1].dizzy, hp=s.pt[1].health)
    wolv_string(s, WOLV_SERIES, WOLV_DASH_AT, 16, place=None, near=200, lead_dash=True, gap=0)
    s.unwatch('o')

    def rows(r):
        return [d for _, _, d in r.watches.get('w', [])]

    def hit_rows(r):
        rs = rows(r)
        return [i for i in range(1, len(rs)) if rs[i]['hp'] < rs[i - 1]['hp']]

    def report(r):
        rs, hits = rows(r), hit_rows(r)
        dzi = next((i for i, d in enumerate(rs) if d['dz']), None)
        n = sum(1 for h in hits if dzi is None or h <= dzi)
        o = [d for _, _, d in r.watches.get('o', [])]
        r.say(f"dizzy counter at the start {o[0]['stun'] if o else None}; hits {len(hits)}; "
              f"spin-out {'at hit ' + str(n) if dzi is not None else 'none'}; "
              f"Ryu's actions at the end {sorted(set(d['oact'] for d in o[-80:]))}")
        return r.true(True, 'the loop', '-', (len(hits), n if dzi is not None else None))

    def left(r):
        rs, hits = rows(r), hit_rows(r)
        dzi = next((i for i, d in enumerate(rs) if d['dz']), None)
        if dzi is None:
            return r.true(False, 'the spin-out', 'happens', None)
        n = sum(1 for h in hits if h <= dzi)
        low = min(d['stun'] for d in rs[:dzi + 1])
        cc = max(d['cc'] for d in rs[:dzi + 1])
        _ctl['half'] = n
        return r.true(5 <= n <= 20 and low <= 2 and cc >= n, 'the spin-out',
                      'the counter runs out (+0x1E1 to 0) and Ryu spins out (+0x233) in one combo, '
                      'after 5-20 hits', (n, low, cc))

    def right(r):
        n = _ctl.get('half')
        rs, hits = rows(r), hit_rows(r)
        if n is None or len(hits) < n:
            return r.true(False, 'the combo', f'reaches hit {n}', (n, len(hits)))
        at = rs[hits[n - 1]]
        upto = rs[:hits[n - 1] + 1]
        more = len(hits) - n
        return r.true(not any(d['dz'] for d in upto) and at['stun'] > 0 and at['cc'] >= n and more >= 8,
                      f"at hit {n}, the left side's spin-out",
                      'no spin-out, the counter still above 0, the combo goes on 8+ hits more',
                      (at['stun'], at['cc'], more))
    s.check('report', report)
    s.check('spin-out' if s.original else 'goes on', left if s.original else right)
