"""New Age of Patches: the [base] features (patches/features.txt).

Every fix runs twice (original=True): on its build, and on the original game (no
features; only quick_start, to boot into the fight) as "original: <title>". The
checks on the original game show the bug is there, so the test can tell the two
apart; a check that passes on both proves nothing. Each test also takes
screenshots (s.shot) where the difference can be seen on screen: the report puts
the original game's and the fix's side by side (build/autotest/shots/pairs). Side 2 is a person who presses
nothing unless the test says so.
"""
import os

from dsl import test, manual, nz, GS_PTR, TRAINING

_ctl = {}           # values measured on the original game, for the fixed build's checks


def acts_hex(r, key='act'):
    return [hex(a) for a in r.values('w', key)]


# --- helpers for the acted-out demos --------------------------------------------
_soft_n = [0]


def soft(s, cond, n, label):
    """Wait for cond, at most n frames, without failing (the checks still report)."""
    _soft_n[0] += 1
    m = f'sw{_soft_n[0]}'
    s.mark(m)
    s.until(f'({cond}) or VBL()-MARKS.{m}>{n}', n + 5, label)


def until_hit(s, label, timeout=30):
    """Side 2's hitstop starts again (a new hit or block)."""
    dz = f'{s.pt[1].dizzy}~=0'
    s.until(f'{s.pt[1].hitstop}==0 or {dz}', timeout, f'{label}: hitstop over')
    s.until(f'{s.pt[1].hitstop}>0 or {dz}', timeout, label)


def free_spans_rows(rows):
    """Each time side 2 gets back to standing (action 0) between the first hit and the last."""
    hit = [i for i in range(1, len(rows)) if rows[i]['hp'] < rows[i - 1]['hp']]
    if len(hit) < 2:
        return []
    return [1 for a, b in zip(rows[hit[0]:hit[-1]], rows[hit[0] + 1:hit[-1] + 1])
            if b['oact'] == 0 and a['oact'] != 0]


# --- quick_training, quick_start (the test set-up itself) -----------------------
@test('quick_training', 'Training starts with the gauge on infinite and 2P on HUMAN', features=[])
def _(s):
    s.snap('t', gauge=f'u8({TRAINING + 13:#x})', gs_gauge=f'u8(u32({GS_PTR:#x})+0xAA)',
           human=f'u8({TRAINING + 4:#x})', mode=f'u8(u32({GS_PTR:#x})+0x4C)')
    s.check('infinite gauge (menu)', lambda r: r.eq(r['t.gauge'], 1, 'training +13'))
    s.check('infinite gauge (game)', lambda r: r.eq(r['t.gs_gauge'], 1, 'game struct +0xAA'))
    s.check('2P control HUMAN', lambda r: r.eq(r['t.human'], 2, 'training +4'))
    s.check('mode is Training', lambda r: r.eq(r['t.mode'], 2, 'game mode'))


@test('quick_start', 'boots into the fight with the six characters chosen', features=[],
      p1='ryu+ken+akuma', p2='guile+storm+cable')
def _(s):
    s.snap('t', **{f'c{k}': s.c[k].type for k in range(6)})
    want = {0: 0, 2: 39, 4: 30, 1: 2, 3: 42, 5: 23}     # slots: P1 1st, P2 1st, P1 2nd ...
    for k, cid in want.items():
        s.check(f'slot {k}', lambda r, k=k, cid=cid: r.eq(r[f't.c{k}'], cid, f'character id in slot {k}'))


# --- incoming_super_jump --------------------------------------------------------
# The routine that brings in a character after a KO or snapback used action 0x03
# (normal jump: one block in the air); the fix uses 0x0E (super jump), +0x1FC = 2.
@test('incoming_super_jump', 'a snapped-in partner drops in with a super jump', isolate=True,
      original=True)
def _(s):
    s.close_in(80)
    s.watch('w', act=s.c[3].act, sj=s.c[3].sjump, be=s.c[3].be, y=s.c[3].y)
    s.p1.motion('236', 'A1')                  # snapback (Ryu): side 2's Ken is forced in
    s.until(f'{s.c[3].be}==1 and {s.c[3].y}>50', 150, 'Ken drops in')
    s.until(f'{s.c[3].vy}<=0', 120, 'the top of his jump')
    s.shot('top')                              # how high he came in
    s.wait(150)
    s.unwatch('w')

    def came_in(r):
        return r.true(1 in r.values('w', 'be') and max(r.values('w', 'y')) > 50, 'Ken (side 2)',
                      'forced in by the snapback, from the air', acts_hex(r))

    def entry(r):
        air = [a for a in r.values('w', 'act') if a in (3, 0x0E)]
        want = 3 if s.original else 0x0E
        return r.true(bool(air) and set(air) == {want}, 'the jump he comes in with',
                      'normal jump (0x03), the bug' if s.original else 'super jump (0x0E) only',
                      [hex(a) for a in air[:6]])
    s.check('snapped in', came_in)
    s.check('entry jump', entry)


# Iron Man against the incoming Ken (side 2 in the corner, holding back). A snapback
# forces Ken in; Iron Man jumps 40 frames after it and does j.u+HP 16 frames after
# leaving the ground, which Ken blocks in the air as he drops in. Ken's block stun
# ends with him still falling. Iron Man lands, jumps again and does j.LK at once:
# it touches Ken in the air. The original brings Ken in with a normal jump (action 3):
# once his air guard has ended he can't guard again in that jump, and the j.LK hits
# him. The fix brings him in with a super jump (0x0E): he guards the j.LK too.
# A second air normal in Iron Man's first jump doesn't come out (one per jump outside
# a chain), and a chain keeps Ken guarding by proximity on both builds, so the
# second touch needs the second jump.
IRON_SNAP_JUMP, IRON_UHP = 40, 16      # frames from the snapback to the jump; from leaving the ground to the j.u+HP


def iron_incoming(s, tail=0):
    s.p1.hold(6)                                         # side 2 into the corner
    s.until(f'{s.pt[1].x}>1240', 700, 'corner')
    s.p1.release()
    s.wait(10)
    s.watch('w', act=s.c[3].act, y=s.c[3].y, hp=s.c[3].health, be=s.c[3].be, me=s.pt[0].act,
            my=s.pt[0].y, hs=s.c[3].hitstop)
    s.p1.motion('236', 'A1')                             # snapback: Ken is forced in
    s.until(f'{s.pt[1].act}~=0', 60, 'snapped')
    s.p2.hold(4)                                         # side 2 guards from here on
    s.wait(IRON_SNAP_JUMP)
    s.p1.seq([(8, [], 3), (5, [], 1)])                   # jump
    s.until(f'{s.pt[0].y}>20', 20, 'Iron Man jumps')
    s.wait(IRON_UHP - 2)
    s.p1.seq([(8, ['HP'], 2), (5, [], 1)])               # j.u+HP
    s.until(f'{s.c[3].hitstop}>0', 25, 'j.u+HP touches Ken')
    s.shot('first_touch')
    s.until(f'{s.pt[0].y}<=0.01', 60, 'Iron Man lands')
    s.p1.seq([(9, [], 3), (5, [], 1)])                   # jump again
    s.until(f'{s.pt[0].y}>0.5', 20, 'Iron Man jumps again')
    s.p1.seq([(5, ['LK'], 2), (5, [], 1)])               # j.LK
    s.until(f'{s.c[3].hitstop}>0', 25, 'j.LK touches Ken')
    s.shot('second_touch')
    s.wait(2)
    s.p2.release()
    s.unwatch('w')
    s.wait(tail)                                         # the clip runs on after the touch


@test('incoming_super_jump', "Iron Man: the incoming Ken blocks j.u+HP in the air, then the j.LK hits him in the air (not with the fix)",
      p1='iron_man+ken+akuma', original=True, timeout=2400)
def _(s):
    iron_incoming(s, tail=180)

    def rows(r):
        return [d for _, _, d in r.watches.get('w', [])]

    def touches(r):
        rs = rows(r)
        return [(i, rs[i]) for i in range(1, len(rs)) if rs[i]['hs'] > 0 and rs[i - 1]['hs'] == 0]

    def entry(r):
        acts = [d['act'] for d in rows(r) if d['act'] in (3, 0x0E)]
        want = 3 if s.original else 0x0E
        return r.true(bool(acts) and acts[0] == want, "Ken's entry jump",
                      'normal jump (3)' if s.original else 'super jump (0x0E)', acts[:4])

    def first(r):
        t = touches(r)
        if not t:
            return r.true(False, 'the j.u+HP', 'touches Ken', None)
        i, d = t[0]
        hp0 = rows(r)[0]['hp']
        return r.true(d['act'] == 0x13 and d['y'] > 0.5 and d['hp'] == hp0, 'the j.u+HP',
                      'blocked by Ken in the air (guard 0x13, no damage)', (hex(d['act']), round(d['y']), d['hp']))

    def out_of_guard(r):
        t = touches(r)
        if len(t) < 2:
            return r.true(False, 'the touches', 'two', len(t))
        rs = rows(r)
        free = [i for i in range(t[0][0], t[1][0]) if rs[i]['act'] != 0x13 and rs[i]['y'] > 0.5]
        return r.true(bool(free), "Ken between the touches", 'out of his guard, still in the air',
                      f'{len(free)} frames')

    def second(r):
        t = touches(r)
        if len(t) < 2:
            return r.true(False, 'the j.LK', 'touches Ken', None)
        i, d = t[1]
        before = rows(r)[i - 1]['hp']
        if s.original:
            return r.true(d['act'] == 0x20 and d['y'] > 0.5 and d['hp'] < before, 'the j.LK',
                          'hits Ken in the air (hitstun 0x20, damage)', (hex(d['act']), round(d['y']), before, d['hp']))
        return r.true(d['act'] == 0x13 and d['y'] > 0.5 and d['hp'] == before, 'the j.LK',
                      'blocked by Ken in the air (guard 0x13, no damage)', (hex(d['act']), round(d['y']), d['hp']))
    s.check('entry', entry)
    s.check('first touch', first)
    s.check('guard ends in the air', out_of_guard)
    s.check('second touch', second)


# --- infinite_rework ------------------------------------------------------------
# The anti-infinite (dizzy) counter +0x1E1 is reset between combos to 80 on the
# original and 40 with the fix, so half as many hits before the spin-out.
@test('infinite_rework', 'between combos the dizzy counter resets to 40, not 80', original=True)
def _(s):
    s.close_in(80)
    s.watch('w', stun=s.pt[1].stun, hp=s.pt[1].health)
    s.p1.press('LP', frames=2)
    s.wait(150)                                # the combo is over: the counter is reset
    s.unwatch('w')
    want = 80 if s.original else 40
    s.check('the jab took some', lambda r: r.true(bool(r.drops('w', 'stun')), 'dizzy counter',
                                                  'lowered by the hit', r.values('w', 'stun')))
    s.check('reset value', lambda r: r.eq(r.values('w', 'stun')[-1], want, 'counter after the combo'))


# Magneto's ROM mid screen, acted out from the user's own play (a recording of them
# doing it): cr.HP (df+HP); super jump; sj.HK at y ~150; air dash down-forward 3
# frames after it hits; df+LK 7 later; MK (the LK again) 15 frames after that hits.
# Then each rep: on landing down, down-forward, up-forward (a super jump 8-9 frames
# later); LK at once and MK 6 frames after it hits (rising); air dash down 16 frames
# after the MK hits and d+LK at once; MK 14 frames after the d+LK hits. Every rep is
# 4 hits in 72 frames, Ryu never out of hitstun. The dizzy counter +0x1E1 falls 1-2 a
# hit; when it reaches 0 it refills and Ryu spins out. The original refills it to 80
# (57 hits); the fix to 40 (30 hits).
def mag_rom(s, reps):
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, cc=s.pt[0].combo_cnt, y=s.pt[0].y,
            oy=s.pt[1].y, act=s.pt[0].act, oact=s.pt[1].act, hs=s.pt[1].hitstop)
    s.close_in(90)
    s.p1.seq([(3, ['HP'], 2), (5, [], 1)])                       # cr.HP (df+HP)
    soft(s, f'{s.pt[1].hitstop}>0', 30, 'cr.HP hits')
    s.wait(2)
    s.p1.seq([(6, [], 3), (9, [], 3), (5, [], 1)])               # super jump
    soft(s, f'{s.pt[0].y}>150', 40, 'up')
    s.p1.seq([(6, ['HK'], 2), (5, [], 1)])                       # sj.HK
    soft(s, f'{s.pt[1].hitstop}>0', 30, 'sj.HK hits')
    s.wait(3)
    s.p1.seq([(3, ['LP', 'HP'], 2), (5, [], 1)])                 # air dash down-forward
    s.wait(7)
    s.p1.seq([(3, ['LK'], 2), (5, [], 1)])                       # df+LK
    soft(s, f'{s.pt[1].hitstop}>0', 30, 'df+LK hits')
    s.wait(14)
    s.p1.seq([(3, ['LK'], 2), (5, [], 1)])                       # MK
    soft(s, f'{s.pt[1].hitstop}>0', 30, 'MK hits')
    over = f'{s.pt[0].combo_cnt}==0'                             # the combo has ended: stop pressing
    idle = [(5, [], 1)]

    def press(seq, label):
        s.p1.pick(over, idle, seq, label=label)

    for k in range(reps):
        soft(s, f'{s.pt[0].y}<=0.01 or {over}', 90, f'rep {k}: landed')
        press([(2, [], 2), (3, [], 2), (9, [], 2), (5, [], 1)], f'sj{k}')     # super jump
        soft(s, f'{s.pt[0].y}>20 or {over}', 30, f'rep {k}: up')
        press([(5, ['LK'], 2), (5, [], 1)], f'lk{k}')                        # rising LK
        soft(s, f'{s.pt[1].hitstop}>0 or {over}', 20, f'rep {k}: LK')
        s.wait(6)
        press([(5, ['LK'], 2), (5, [], 1)], f'mk{k}')                        # rising MK
        soft(s, f'{s.pt[1].hitstop}>0 or {over}', 20, f'rep {k}: MK')
        s.wait(15)
        press([(2, [], 1), (2, ['LP', 'HP'], 2), (2, ['LK'], 2), (5, [], 1)], f'dash{k}')   # dash down, d+LK
        soft(s, f'{s.pt[1].hitstop}>0 or {over}', 20, f'rep {k}: d+LK')
        s.wait(13)
        press([(5, ['LK'], 2), (5, [], 1)], f'dmk{k}')                       # MK
        soft(s, f'{s.pt[1].hitstop}>0 or {over}', 30, f'rep {k}: MK')
    soft(s, f'{s.pt[1].act}~=32', 300, 'Ryu out of hitstun: the spin-out')
    s.wait(4)
    s.shot('spin_out')
    s.wait(90)
    s.unwatch('w')


@test('infinite_rework', "Magneto's ROM mid screen: Ryu spins out at 57 hits on the original, 30 with the fix",
      p1='magneto+ken+akuma', original=True, timeout=6000)
def _(s):
    mag_rom(s, 15)

    def combo(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        start = next((i for i, d in enumerate(rows) if d['cc'] > 0), None)
        if start is None:
            return None
        end = next((i for i in range(start + 1, len(rows)) if rows[i]['cc'] < rows[i - 1]['cc']), len(rows) - 1)
        seg = rows[start:end + 1]
        hits = max(d['cc'] for d in seg)
        free = sum(1 for d in seg[:-1] if d['oact'] != 32)
        return hits, min(d['stun'] for d in seg[:-1]), rows[end]['stun'], rows[end]['oact'], free

    def one_combo(r):
        c = combo(r)
        if c is None:
            return r.true(False, 'the combo', 'starts', None)
        hits, low, after, oact, free = c
        r.say(f'{hits} hits; dizzy counter lowest {low}, then {after}; Ryu then in action {oact}; '
              f'Ryu out of hitstun during it: {free} frames')
        return r.true(hits >= 25 and free == 0, 'the ROM', 'one combo of 25+ hits, Ryu in hitstun throughout',
                      (hits, free))

    def spin_out(r):
        c = combo(r)
        if c is None:
            return r.true(False, 'the combo', 'starts', None)
        hits, low, after, oact, free = c
        want = 80 if s.original else 40
        lo, hi = (50, 64) if s.original else (24, 36)
        return r.true(low <= 2 and after == want and oact != 32 and lo <= hits <= hi,
                      'how the combo ends', f'the counter runs out and refills to {want}, Ryu spins out, '
                      f'at {lo}-{hi} hits', (hits, low, after, oact))
    s.check('one combo', one_combo)
    s.check('spin-out', spin_out)


# --- proximity_guard_backdash ---------------------------------------------------
# In proximity guard (holding back near an attack, nothing blocked yet: +0x1DD = 0)
# every dash input was thrown away, and two punches came out as a punch; the fix
# lets double-tap back and two punches back-dash (action 0x0B). Ryu's heavy punch
# from 220 apart whiffs, so side 2 stays in proximity guard (once it is blocked,
# +0x1DD = 20, two punches push-block as before: not this fix).
def guard_then(s, how):
    s.close_in(220)
    s.p2.hold(4)
    s.watch('w', act=s.pt[1].act, x=s.pt[1].x, gt=s.pt[1].field(0x1DD, 's8'))
    s.p1.seq([(5, ['HP'], 2)], wait=False)    # a whiffed heavy punch: side 2 guards (proximity)
    s.until(f'{s.pt[1].act}==0x12', 40, 'side 2 in proximity guard')
    s.mark('guard')
    if how == 'tap':
        s.p2.release()                         # a seq's 5 doesn't release a held direction
        s.p2.seq([(5, [], 2), (4, [], 3), (5, [], 2), (4, [], 3)])
        s.p2.hold(4)
    else:
        s.p2.seq([(4, ['LP', 'HP'], 3)])
    s.wait(8)
    s.shot('after')                            # dashing away, or still guarding / punching
    s.wait(22)
    s.p2.release()
    s.unwatch('w')


def check_dash(s):
    def after_guard(r):
        g = r.marks.get('guard')
        return [d for v, _, d in r.watches.get('w', []) if g and v >= g[0]]

    def proximity(r):
        rows = after_guard(r)
        upto = []
        for d in rows:
            if d['act'] == 0x0B:
                break
            upto.append(d['gt'])
        return r.true(bool(rows) and all(g == 0 for g in upto), 'guard timer +0x1DD until the dash',
                      'always 0 (proximity guard: nothing blocked)', upto[:8])

    def dashed(r):
        acts = [hex(d['act']) for d in after_guard(r)][:12]
        if s.original:
            return r.true('0xb' not in acts, "side 2's action out of guard", 'no back dash (0x0B)', acts)
        return r.true('0xb' in acts, "side 2's action out of guard", 'a back dash (0x0B)', acts)
    s.check('proximity guard', proximity)
    s.check('back dash', dashed)


@test('proximity_guard_backdash', 'double-tap back dashes out of proximity guard', original=True)
def _(s):
    guard_then(s, 'tap')
    check_dash(s)


@test('proximity_guard_backdash', 'two punches dash out of proximity guard', original=True)
def _(s):
    guard_then(s, 'pp')
    check_dash(s)


# The consequence, acted out (Ryu on the left, Zangief 260 away): Zangief super
# jumps forward with his body splash (j.d+HP 20 frames after leaving the ground);
# Ryu walks under him, then holds screen-left. Zangief's descent puts Ryu in
# proximity guard (0x12) still facing his starting way (+0x1D2 = 1), and Zangief
# drifts over to Ryu's back: the guard doesn't turn him. There Ryu presses <- and
# two punches, a back dash in his own facing, so back under Zangief to his starting
# side. The original turns the input into his standing HP (action 0x14, animation
# group 7 index 2): Ryu stays on the far side. The fix back-dashes (0x0B, group 2)
# and Zangief lands to Ryu's right. Then cr.HP (down + HP, the same input on the same
# frame on both builds, ZG_CRHP frames after Zangief leaves the ground, about 6
# before he lands): with the fix Ryu is out of the dash and it hits Zangief just
# before he lands; on the original Ryu is still in his standing HP and nothing
# comes out in time. The clip runs on while the hit plays out. Once the original's
# standing HP is over (about 50 frames after Zangief leaves the ground) its cr.HP
# reaches him too, except when pressed at 52-54. A double tap doesn't do it: its neutral frame ends the
# guard and Ryu turns first. A Shoryuken isn't the punish: from the far side the
# original's lands too, and with the input while Zangief is still high both builds
# catch him in the air.
ZG_INPUT = 24      # the <- + two punches, frames after Zangief leaves the ground
ZG_CRHP = 48       # cr.HP, frames after Zangief leaves the ground


def zangief_splash(s, crhp_at):
    s.close_in(260)
    s.watch('t', vbl='VBL()', ra=s.pt[0].act, rdir=s.pt[0].field(0x1D2), za=s.pt[1].act,
            dx=f'{s.pt[1].x}-{s.pt[0].x}', zy=s.pt[1].y, zhp=s.pt[1].health, rhp=s.pt[0].health,
            grp=s.pt[0].field(0x159), idx=s.pt[0].field(0x158), zhs=s.pt[1].hitstop)
    s.sync_speed()                                                     # every frame count below is from one turbo step
    s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])                    # Zangief: super jump forward
    s.until(f'{s.pt[1].y}>20', 20, 'Zangief leaves the ground')
    s.mark('up')
    s.p1.hold(6)                                                       # Ryu walks under him
    s.wait(20)
    s.p2.seq([(2, ['HP'], 2), (5, [], 1)], wait=False)                # body splash
    s.until(f'({s.pt[1].x}-{s.pt[0].x})<0', 80, 'Ryu passes under Zangief')
    s.p1.hold(4)                                                       # screen-left: back in his starting facing
    s.until(f'{s.pt[0].act}==0x12', 40, 'Ryu in proximity guard')
    s.until(f'({s.pt[1].x}-{s.pt[0].x})<0 and {s.pt[0].field(0x1D2)}==1', 30,
            'Zangief at his back, Ryu still facing his starting way')
    s.until(f'VBL()-MARKS.up>={ZG_INPUT}', 10, 'the input frame')   # the same frame on both builds
    s.mark('bd')
    s.shot('guard')
    s.p1.seq([(4, ['LP', 'HP'], 3)])                                   # <- + two punches: a back dash
    s.p1.release()
    s.until(f'VBL()-MARKS.up>={crhp_at}', 60, 'the cr.HP frame')       # the same frame on both builds
    s.mark('cr')
    s.p1.seq([(2, ['HP'], 3), (5, [], 1)])                             # cr.HP
    s.wait(11)                                     # the frame the fix's cr.HP hits: both clips stay frame for frame
    s.shot('crhp')
    s.wait(140)                                    # the hit plays out; on the original Zangief lands and stands
    s.unwatch('t')

    def rows(r):
        return [d for _, _, d in r.watches.get('t', [])]

    def after(r, mark):
        m = r.marks.get(mark)
        return [d for d in rows(r) if m and d['vbl'] >= m[0]]

    def setup(r):
        d = after(r, 'bd')[:1]
        return r.true(bool(d) and d[0]['ra'] == 0x12 and d[0]['rdir'] == 1 and d[0]['dx'] < 0 and d[0]['zy'] > 0,
                      'Ryu at the input', 'proximity guard (0x12), facing his starting way, Zangief at his back in the air',
                      d[0] if d else None)

    def dash(r):
        rs = [d for d in after(r, 'bd') if d['vbl'] < r.marks['cr'][0]] if r.marks.get('cr') else []
        seq = []
        for d in rs:
            k = (d['ra'], d['grp'], d['idx'])
            if not seq or seq[-1] != k:
                seq.append(k)
        shown = [f'{a:#x} {g}/{i}' for a, g, i in seq[:4]]
        when = r.marks['bd'][0] - r.marks['up'][0]
        if not r.true(when == ZG_INPUT, 'the input', f'{ZG_INPUT} frames after Zangief leaves the ground', when):
            return False
        guard = seq[:1] == [(0x12, 5, 0)]                  # standing guard: animations 5/0-5/2
        nxt = next((k for k in seq if k[:2] != (0x12, 5)), None)
        if s.original:
            return r.true(guard and nxt == (0x14, 7, 2) and all(a != 0x0B for a, _, _ in seq),
                          'Ryu after <- + two punches',
                          'standing guard (0x12, anim 5), then his standing HP (0x14, anim 7/2); no back dash', shown)
        return r.true(guard and nxt is not None and nxt[0] == 0x0B and nxt[1] == 2,
                      'Ryu after <- + two punches', 'standing guard (0x12, anim 5), then the back dash (0x0B, anim 2)',
                      shown)

    def at_press(r):
        d = after(r, 'cr')[:1]
        if not d:
            return r.true(False, 'the cr.HP press', 'made', None)
        d = d[0]
        when = r.marks['cr'][0] - r.marks['up'][0]
        r.say(f"at the cr.HP press ({when} frames after Zangief leaves the ground): Ryu action {d['ra']:#x}, "
              f"facing {d['rdir']}, Zangief {round(d['dx'])} to his right, Zangief y {round(d['zy'])}, "
              f"Zangief action {d['za']:#x}")
        return r.true(when == crhp_at, 'the cr.HP press', f'{crhp_at} frames after Zangief leaves the ground', when)

    def punish(r):
        rs = after(r, 'cr')[:31]
        hit = next((i for i, (a, b) in enumerate(zip(rs, rs[1:])) if b['zhp'] < a['zhp']), None)
        if s.original:
            ra = rs[0]['ra'] if rs else None
            return r.true(hit is None and ra == 0x14, 'the cr.HP',
                          "doesn't hit Zangief (Ryu still in his standing HP, 0x14, at the press)", (hit, ra))
        return r.true(hit is not None, 'the cr.HP', 'hits Zangief',
                      None if hit is None else (hit + 1, round(rs[hit + 1]['zy'])))
    s.check('set-up', setup)
    s.check('back dash', dash)
    s.check('cr.HP press', at_press)
    s.check('punish', punish)


@test('proximity_guard_backdash', "Zangief's body splash: Ryu back-dashes out of proximity guard under him and "
      "punishes with cr.HP (not on the original)", p2='zangief+ken+akuma', original=True)
def _(s):
    zangief_splash(s, ZG_CRHP)


ZG_SWEEP = [int(x) for x in os.environ.get('ZG_SWEEP', '').split(',') if x]
for _t in ZG_SWEEP:
    @test('proximity_guard_backdash', f'probe zgcr {_t}', p2='zangief+ken+akuma', original=True)
    def _(s, t=_t):
        zangief_splash(s, t)


# --- unfly_refill ---------------------------------------------------------------
# +0x1D6 is the air allotment (0x11 after a normal jump: one string; 0xFF: as
# after an air recovery, the "unfly" allowance). The original game's flight start
# (action 0x18, pl_act.c act_fly) never touches it: only an air recovery gives
# 0xFF, so whether an unfly had the full air set depended on what came before.
# The fix sets 0xFF at a flight start unless the character hasn't landed since a
# normal jump (+0x1D8: 0 at a normal jump's start, 7 on landing). Storm's own
# flight: qcb + both kicks, again to land.
def flight(s, from_jump, land_first=False):
    s.watch('w', act=s.pt[0].act, allot=s.pt[0].jump_atk_cnt, y=s.pt[0].y, mark=s.pt[0].field(0x1D8))
    if land_first:                             # one jump and landing first: +0x1D8 = 7
        s.p1.jump(8)
        s.until(f'{s.pt[0].act}==0', 120, 'landed')
        s.wait(20)
    if from_jump:
        s.p1.jump(8)
        s.wait(8)
    s.p1.motion('214', 'LK', 'HK')
    s.until(f'{s.pt[0].act}==0x18', 60, 'flying')
    s.p1.hold(8)                               # up: height for two air attacks after the unfly
    s.wait(60)
    s.p1.release()
    s.shot('flying')
    s.p1.motion('214', 'LK', 'HK')             # unfly
    s.until(f'{s.pt[0].act}~=0x18', 60, 'flight over')
    # +0x1D6 is a bit per air attack still allowed (0xFF all; a j.LP clears bit 0:
    # 0xFE). Not acted out yet: alone, Storm lands about 23 frames after an unfly
    # from the top of the screen, time for one air attack, and an air chain only
    # continues on contact, so showing the full set needs her to unfly onto the
    # opponent and chain on hit.
    s.until(f'{s.pt[0].y}<=0.01', 200, 'landed')
    s.wait(10)
    s.unwatch('w')


def refilled(r):
    return 0xFF in r.values('w', 'allot')


def after_flight(r):
    """+0x1D6 on the first frame after the flight (action 0x18) ended."""
    flying, allot = False, None
    for _, _, d in r.watches.get('w', []):
        allot = d.get('allot', allot)
        if d.get('act') == 0x18:
            flying = True
        elif flying:
            return allot
    return None


def flight_checks(s, want_refill):
    s.check('flew', lambda r: r.true(0x18 in r.values('w', 'act'), 'action', 'flight (0x18)', acts_hex(r)))
    if want_refill:
        s.check('refill', lambda r: r.true(refilled(r), '+0x1D6 through the flight', '0xFF (a full air set)',
                                           sorted(set(r.values('w', 'allot')))))
    else:
        what = 'never 0xFF (the original: a flight start gives no refill)' if s.original else 'never 0xFF'
        s.check('no refill', lambda r: r.true(not refilled(r), '+0x1D6 through the flight', what,
                                              sorted(set(r.values('w', 'allot')))))


@test('unfly_refill', 'Storm: a flight from the ground gives the full air set', p1='storm+ken+akuma',
      original=True)
def _(s):
    flight(s, False, land_first=True)
    flight_checks(s, not s.original)


@test('unfly_refill', 'Storm: the round\'s first flight, from the ground, gives the full air set',
      p1='storm+ken+akuma', original=True)
def _(s):
    flight(s, False)                           # nobody has landed yet this round: +0x1D8 = 0
    flight_checks(s, not s.original)


@test('unfly_refill', 'Storm: a flight started in a normal jump gives no refill (as before)',
      p1='storm+ken+akuma', original=True)
def _(s):
    flight(s, True)
    flight_checks(s, False)


@test('unfly_refill', 'Ryu (Flight): a flight started in a normal jump gives no refill',
      features=['unfly_refill', 'flight.ryu'], original=True)
def _(s):
    flight(s, True)
    s.check('flew', lambda r: r.true(0x18 in r.values('w', 'act'), 'action', 'flight (0x18)', acts_hex(r)))
    if s.original:
        # without the fix the unfly leaves Mayhem's in-flight 0xFF: a full air set after a
        # flight begun in a normal jump (the exploit)
        s.check('refill (the exploit)', lambda r: r.eq(after_flight(r), 0xFF, '+0x1D6 once the flight has ended'))
    else:
        # Mayhem's Flight gives unlimited air normals while flying (its start sets
        # +0x1D6 = 0xFF, and flight restarts after each attack), so what counts is
        # +0x1D6 once the flight has ended: a flight begun in a normal jump should
        # leave the jump's allotment, not a full set.
        # (the jump's own: 0x11 when nothing was used before the flight)
        s.check('no refill', lambda r: r.true(after_flight(r) not in (None, 0xFF),
                                              '+0x1D6 once the flight has ended', 'not 0xFF',
                                              after_flight(r)))


# Sentinel, acted out: super jump, j.LK, fly (qcb + both kicks), unfly (the
# same), then j.LK at once. A super jump's air normals don't use +0x1D6; after
# the unfly Sentinel is in a normal jump, where they do.
@test('unfly_refill', 'Sentinel: super jump, j.LK, fly, unfly, j.LK at once', p1='sentinel+ken+akuma',
      original=True, timeout=2400)
def _(s):
    s.watch('w', act=s.pt[0].act, allot=s.pt[0].jump_atk_cnt, y=s.pt[0].y, mark=s.pt[0].field(0x1D8),
            r1=s.pt[0].field(0x005))
    s.p1.super_jump(8)
    s.until(f'{s.pt[0].y}>60', 60, 'in the air')
    s.p1.press('LK', frames=2)
    s.until(f'{s.pt[0].act}==0x14', 20, 'the first j.LK')
    s.until(f'{s.pt[0].act}~=0x14', 60, 'the first j.LK over')
    s.p1.motion('214', 'LK', 'HK')            # fly
    s.until(f'{s.pt[0].act}==0x18', 60, 'flying')
    s.wait(30)
    s.shot('flying')
    s.p1.motion('214', 'LK', 'HK')            # unfly
    s.until(f'{s.pt[0].act}~=0x18', 60, 'flight over')
    s.mark('unfly')
    for _ in range(4):                         # j.LK at once (pressed 4 times, 12 frames)
        s.p1.press('LK', frames=2)
        s.wait(1)
    s.wait(4)
    s.shot('after')
    s.until(f'{s.pt[0].y}<=0.01', 300, 'landed')
    s.wait(10)
    s.unwatch('w')

    def after_unfly(r):
        """(actions in the air between the unfly and landing, +0x1D6 at the unfly)"""
        at = r.marks.get('unfly', (None,))[0]
        rows = [d for v, _, d in r.watches.get('w', []) if at is not None and v >= at]
        air = []
        for d in rows:
            if d['y'] <= 0.01:
                break
            air.append(d['act'])
        return air, (rows[0]['allot'] if rows else None)

    def jlk(r):
        return 0x14 in after_unfly(r)[0]
    s.check('set-up: j.LK, flight, unfly', lambda r: r.true(
        0x14 in r.values('w', 'act') and 0x18 in r.values('w', 'act') and r.marks.get('unfly'),
        'actions', 'an air normal (0x14), flight (0x18), then out of it', acts_hex(r)))
    if s.original:
        s.check('no j.LK after the unfly', lambda r: r.true(
            not jlk(r), 'after the unfly, until landing', 'no air normal: +0x1D6 is 0',
            {'actions': sorted(set(after_unfly(r)[0])), '+0x1D6': after_unfly(r)[1]}))
    else:
        s.check('j.LK after the unfly', lambda r: r.true(
            jlk(r), 'after the unfly, until landing', 'an air normal (0x14), +0x1D6 0xFF',
            {'actions': sorted(set(after_unfly(r)[0])), '+0x1D6': after_unfly(r)[1]}))



# Permanent Unfly, Dhalsim's dive kicks (dhalsim_dive_unfly.patch): a dive from a
# super jump drops him into a normal jump, whose air allotment +0x1D6 reads 0 after
# the super jump; the fix gives the full set (0xFF), as an unfly does. Super jump,
# j.LP, then the dive into Ryu (standing, or guarding); then HP every 6 frames: does
# an air normal come out after the dive, before he lands? From a normal jump the
# dive keeps the jump's allotment (0x11).
DHALSIM_CODE = 0x8CE30000                      # his code copy: + work_no (+0x1A4) * 0x8000


def dive(s, button, sjump, block=False):
    d = s.pt[0]
    s.place(-100.0, 100.0)
    s.wait(2)
    s.health(1, 144)
    if block:
        s.p2.hold(4)
    s.watch('w', act=d.act, y=d.y, cnt=d.jump_atk_cnt, hp=s.pt[1].health, guard=s.pt[1].act)
    if sjump:
        s.p1.super_jump(8)
        s.until(f'{d.sjump}~=0', 30, 'super jump')
        s.wait(10)
        s.p1.press('LP')                         # an air normal first
        s.wait(40)
    else:
        s.p1.jump(8, frames=4)
        s.until(f'{d.y}>40', 30, 'jumping')
        s.wait(6)
    s.snap('before', cnt=d.jump_atk_cnt, sj=d.sjump)
    s.p1.press(button, d=2)                      # the dive
    s.until(f'{d.act}==0x14', 20, 'the dive')
    s.until(f'{d.act}~=0x14', 120, 'the dive ended')
    s.snap('after', y=d.y, act=d.act, cnt=d.jump_atk_cnt, sj=d.sjump)
    s.watch('post', act=d.act, y=d.y)
    for _ in range(6):
        s.p1.press('HP', frames=2)
        s.wait(4)
    s.until(f'{d.act}<=1', 300, 'landed')
    s.unwatch('post')
    s.wait(10)
    s.unwatch('w')
    if block:
        s.p2.release()

    def report(r):
        hp = [x['hp'] for _, _, x in r.watches.get('w', []) if x['hp'] is not None]
        blocked = any(x['guard'] in (18, 19) for _, _, x in r.watches.get('w', []))
        r.say(f'dive {"hit" if hp and min(hp) < 144 else "blocked" if blocked else "missed"}; as it ended: action '
              f'{r["after.act"]}, y {r["after.y"]:.0f}, allotment {r["after.cnt"]} (before the dive '
              f'{r["before.cnt"]}); after it: actions {sorted(set(r.values("post", "act")))}')
        return True
    s.check('values', report)


def air_normal_after(r):
    """An air normal (action 0x14) between the dive's end and the landing (action 4; an HP
    pressed after it is a standing one)."""
    for _, _, x in r.watches.get('post', []):
        if x['act'] == 4 or x['act'] <= 1:
            return False
        if x['act'] == 0x14:
            return True
    return False


for button, block in (('HP', False), ('HP', True)):
    @test('unfly_refill', f'Dhalsim: super jump, j.LP, j.2+{button}{", blocked" if block else ", hit"}, '
          'then an air normal', p1='dhalsim+ken+akuma', original=True, timeout=2400)
    def _(s, button=button, block=block):
        dive(s, button, True, block)
        s.check('the dive ended in the air', lambda r: r.true(r['after.y'] > 20, 'height as the dive ended',
                                                              'above 20', round(r['after.y'])))
        if s.original:
            s.check('no air normal after it', lambda r: r.true(not air_normal_after(r), 'action 0x14 after the dive',
                                                               'none (allotment 0)', r['after.cnt']))
        else:
            s.check('an air normal after it', lambda r: r.true(air_normal_after(r), 'action 0x14 after the dive',
                                                               'j.HP', (r['after.cnt'], r.values('post', 'act'))))
            s.check('the full allotment', lambda r: r.eq(r['after.cnt'], 0xFF, '+0x1D6 as the dive ended'))


@test('unfly_refill', 'Dhalsim: super jump, j.LP, j.2+LK lands as before', p1='dhalsim+ken+akuma',
      original=True, timeout=2400)
def _(s):
    dive(s, 'LK', True)
    s.check('no air normal after it', lambda r: r.true(not air_normal_after(r), 'action 0x14 after the dive',
                                                       'none: the dive kick reaches the ground', r.values('post', 'act')))


for button, after in (('HP', 0x10), ('LK', 0x01)):
    @test('unfly_refill', f'Dhalsim: normal jump, j.2+{button} keeps the jump\'s allotment', p1='dhalsim+ken+akuma',
          original=True, timeout=2400)
    def _(s, button=button, after=after):
        dive(s, button, False)
        s.check('allotment', lambda r: r.true((r['before.cnt'], r['after.cnt']) == (0x11, after),
                                              '+0x1D6 before and after the dive', (0x11, after),
                                              (r['before.cnt'], r['after.cnt'])))


@test('unfly_refill', 'Dhalsim: his code holds the dive edit only with Permanent Unfly', p1='dhalsim+ken+akuma',
      original=True)
def _(s):
    d = s.pt[0]
    copy = f'(0x{DHALSIM_CODE:08X}+{d.field(0x1A4)}*0x8000)'
    s.wait(10)
    s.snap('code', hp=f'u32({copy}+0x1488)', lk=f'u32({copy}+0x15F0)')
    want = (0xFEF7E05C, 0xFEF7E05C) if s.original else (0x03EC9027, 0xFEF7E068)
    s.check('the bytes at +0x1488 and +0x15F0', lambda r: r.true((r['code.hp'], r['code.lk']) == want,
                                                                 'his code', [hex(v) for v in want],
                                                                 [hex(r['code.hp']), hex(r['code.lk'])]))

# --- no_preround_movement -------------------------------------------------------
# Both sides hold forward from the round intro on (the runner's preround hold) and
# keep holding as the round goes live. The original lets both walk during the intro
# (173 units each: they meet before the round is live); with the fix neither moves
# until the round is live, then both step on its first frame.
@test('no_preround_movement', 'holding forward during the round intro moves nobody', preround=True,
      original=True)
def _(s):
    s.shot('fight')                            # both walked in from where the round went live
    s.snap('t', moved='PRE_MOVE', moved2='PRE_MOVE2', held='PRE_HELD', live1='LIVE_MOVE1', live2='LIVE_MOVE2')
    s.check('intro seen, forward held', lambda r: r.ge(r['t.held'], 30, 'intro frames with forward held'))

    def intro(r):
        m = (round(r['t.moved'], 1), round(r['t.moved2'], 1))
        if s.original:
            return r.true(min(m) >= 5, 'distance walked during the intro (side 1, side 2)', 'both 5+ (the bug)', m)
        return r.true(max(m) <= 0.5, 'distance walked during the intro (side 1, side 2)', 'none', m)

    def live(r):
        lv = (r['t.live1'], r['t.live2'])
        r.say(f'vblanks from the round going live to the first step (side 1, side 2): {lv}')
        return r.true(all(0 <= v <= 10 for v in lv), 'once the round is live', 'both walk within 10 frames', lv)
    s.check('during the intro', intro)
    if not s.original:                         # the original's pair met during the intro: no step left to take
        s.check('round live', live)


# --- ground_normal_weights ------------------------------------------------------
# Each hit lowers the dizzy counter by its weight (+0-2 at random); the fix makes
# Wolverine's, Rogue's, Spiral's and Silver Samurai's ground normals weigh 1.
@test('ground_normal_weights', "Wolverine's standing LP weighs 1 (+0-2) toward the dizzy",
      p1='wolverine+ken+akuma', original=True)
def _(s):
    s.close_in(80)
    s.watch('w', stun=s.pt[1].stun, hp=s.pt[1].health)
    s.p1.press('LP', frames=2)
    s.wait(40)
    s.unwatch('w')
    lo, hi = (4, 6) if s.original else (1, 3)
    s.check('hit', lambda r: r.true(bool(r.drops('w', 'hp')), 'damage', 'the jab hits', None))
    s.check('weight', lambda r: r.between((r.drops('w', 'stun') or [None])[0], lo, hi,
                                          'dizzy taken by one standing LP'))


# Wolverine, acted out (Ryu walked into the corner first, Wolverine backed off 30
# frames): Berserker Charge (41236 + LK+HK, a bar: +0x200 = 1), then a dash and the
# magic series s.LP, s.LK, s.MP, s.MK (each the frame the previous one's hitstop
# ends), a dash whose first tap comes 11 frames after the MK's hit, over and over.
# Sped up, that keeps Ryu in hitstun: one true combo, 4 hits a rep. The original's
# dizzy counter runs out at 23 hits; the fix's lighter weights take it to 53.
WOLV_DASH_AT = 11       # screen frames from the MK's hit to the dash's first tap
WOLV_CHARGE = [(4, [], 3), (1, [], 3), (2, [], 3), (3, [], 3), (6, [], 3), (6, ['LK', 'HK'], 4), (5, [], 1)]
WOLV_SERIES = ['LP', 'LK', 'LP', 'LK']   # s.LP, s.LK, s.MP, s.MK (a button pressed again is its medium)


def wolv_string(s, btns, dash_at, reps, place=(-300.0, 300.0), near=60, lead_dash=False, gap=1):
    s.meter(0, bars=3)
    if place:
        s.place(*place)
    s.wait(10)
    s.p1.seq(WOLV_CHARGE)
    s.until(f'{s.pt[0].speed_up}==1', 120, 'sped up (+0x200)')
    s.until(f'{s.pt[0].act}<=1', 200, 'free')
    s.close_in(near)
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, dz=s.pt[1].dizzy, act=s.pt[0].act,
            oact=s.pt[1].act, cc=s.pt[0].combo_cnt, su=s.pt[0].speed_up)
    stop = f'{s.pt[1].dizzy}~=0 or {s.pt[0].speed_up}==0'
    if lead_dash:                                   # the first rep from a dash too, as every later one
        s.until(f'{s.pt[0].act}==0', 30, 'standing')     # out of the walk-in: a tap then dashes
        s.wait(2)
        s.p1.seq([(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)])
        s.until(f'{s.pt[0].act}==0x0A', 10, 'dashing')
    for k in range(reps):
        for i, b in enumerate(btns):
            s.p1.pick(stop, [(5, [], 1)], [(5, [b], 2)], label=f'{b}{k}.{i}')
            soft(s, f'{s.pt[1].hitstop}>0 or {stop}', 30, f'rep {k}: {b} hits')
            if i < len(btns) - 1:
                soft(s, f'{s.pt[1].hitstop}==0 or {stop}', 30, 'hitstop over')
                if gap:
                    s.wait(gap)
        soft(s, stop, dash_at - 1, 'the dash is due')      # dash_at frames, none once it has stopped
        s.p1.pick(stop, [(5, [], 1)], [(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)], label=f'dash{k}')
    soft(s, stop, 300, 'the dizzy, or the Charge runs out')
    s.shot('end')
    s.wait(60)
    s.unwatch('w')

@test('ground_normal_weights', 'Wolverine: Berserker Charge, dash, s.LP, s.LK, s.MP, s.MK, repeated: dizzy at 23 hits on the original, 53 with the fix',
      p1='wolverine+ken+akuma', original=True, timeout=3500)
def _(s):
    s.p1.hold(6)                                     # Ryu into the corner: no push away from the series
    s.until(f'{s.pt[1].x}>1240', 700, 'corner')
    s.p1.hold(4)                                     # back off: the Charge's activation is itself a hit
    s.wait(30)
    s.p1.release()
    s.wait(5)
    wolv_string(s, WOLV_SERIES, WOLV_DASH_AT, 16, place=None, near=200, lead_dash=True, gap=0)

    def sped_rows(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        return rows[:next((i for i, d in enumerate(rows) if not d['su']), len(rows))]

    def until_dizzy(r):
        rows = sped_rows(r)
        dzi = next((i for i, d in enumerate(rows) if d['dz']), None)
        return rows[:dzi + 1] if dzi is not None else rows, dzi

    def combo(r):
        upto, dzi = until_dizzy(r)
        hits = sum(1 for a, b in zip(upto, upto[1:]) if b['hp'] < a['hp'])
        cc = max((d['cc'] for d in upto), default=0)
        drops = [a['cc'] for a, b in zip(upto, upto[1:]) if b['cc'] < a['cc']]
        free = free_spans_rows(upto)
        r.say(f'sped up, up to the dizzy: {hits} hits, combo counter {cc}, counter drops {drops}, side 2 free {free}, '
              f'dizzy counter lowest {min((d["stun"] for d in upto), default=None)}')
        return r.true(hits >= 20 and cc >= hits and not drops and not free, 'the loop while sped up',
                      'one true combo (counter = hits, side 2 never free)', (hits, cc, drops, free))

    def dizzy(r):
        upto, dzi = until_dizzy(r)
        n = sum(1 for a, b in zip(upto, upto[1:]) if b['hp'] < a['hp']) if dzi is not None else None
        _ctl[('wolv', s.original)] = n
        lo, hi = (20, 28) if s.original else (46, 60)
        return r.true(n is not None and lo <= n <= hi, 'the combo', f'ends in a dizzy, at {lo}-{hi} hits, '
                      'within the Charge', n)
    s.check('combo', combo)
    s.check('dizzy', dizzy)


# --- tron_ring_assist -----------------------------------------------------------
# The gamma assist fires her crouching MP rings (3 hits) with its own hit record,
# 15 damage a ring; the fix makes it 10.
@test('tron_ring_assist', "Tron's ring assist does 10 a ring (15 before)", p1='ryu+tron:g+ken',
      original=True)
def _(s):
    s.close_in(120)
    s.watch('w', hp=s.pt[1].health, tron=s.c[2].be)
    s.p1.press('A1', frames=3)
    s.wait(150)
    s.shot('after')                            # side 2's health bar after the three rings
    s.unwatch('w')
    want = 15 if s.original else 10

    def rings(r):
        d = r.drops('w', 'hp')
        return r.true(len(d) >= 2 and d[0] == want, 'damage per ring', f'{want} (the first, unscaled)', d)
    s.check('Tron came in', lambda r: r.true(1 in r.values('w', 'tron'), 'Tron', 'called', None))
    s.check('ring damage', rings)


# --- medium_stun ----------------------------------------------------------------
# Strider's standing MK used a light reaction (11 frames of hitstun); the fix gives
# it a medium one (18).
@test('medium_stun', "Strider's standing MK stuns like a medium", p1='strider+ken+akuma',
      original=True)
def _(s):
    s.close_in(80)
    s.watch('w', act=s.pt[1].act, stop=s.pt[1].hitstop, hp=s.pt[1].health)
    s.p1.press('LK', frames=2)
    s.wait(6)
    s.p1.press('LK', frames=2)                 # chains to the standing MK
    s.wait(60)
    s.unwatch('w')

    def hitstun(r):
        rows = r.watches.get('w', [])
        hits = [i for i in range(1, len(rows)) if rows[i][2]['hp'] < rows[i - 1][2]['hp']]
        if len(hits) < 2:
            return r.true(False, 'hits', 'LK and MK both hit', len(hits))
        i = hits[-1]
        end_stop = next((rows[j][0] for j in range(i, len(rows)) if rows[j][2]['stop'] == 0), None)
        free = next((rows[j][0] for j in range(i, len(rows)) if rows[j][2]['act'] <= 1), None)
        n = None if end_stop is None or free is None else free - end_stop
        if s.original:
            _ctl['strider'] = n
            return r.between(n, 5, 12, "MK's hitstun (screen frames; 11 game frames)")
        return r.ge(n, (_ctl.get('strider') or 99) + 4, "MK's hitstun (screen frames), original + 4")
    s.check('hitstun', hitstun)


# The consequence (the patch note: "combos from them connect more reliably"): the
# chain after the MK. Strider chains the s.MK into s.HK while the victim holds
# down-back from the MK's hit on. Pressed late, the HK comes out after a light
# reaction is over and is blocked; the medium reaction lasts long enough that the same
# HK still combos. Each test presses it a few frames later than the last.
STRIDER_DELAYS = (0, 3, 6, 9, 12)
_strider = {}


def strider_chain(k):
    last = k == STRIDER_DELAYS[-1]       # the one the parity video shows: hit counter readable

    def fn(s):
        if last:
            first_attack_away(s)
        s.close_in(80)
        if last:
            s.clip_start()
        s.watch('w', act=s.pt[0].act, oact=s.pt[1].act, ohp=s.pt[1].health, or1=s.pt[1].field(0x005))
        s.p1.press('LK', frames=2)
        s.wait(6)
        s.p1.press('LK', frames=2)             # chains to the standing MK
        s.until(f'{s.pt[1].health}<=137', 40, 'the MK hits (Ryu at 135)')
        s.p2.hold(1)                           # Ryu blocks low the moment he can
        if k:
            s.wait(k)
        s.p1.press('HK', frames=2)             # the chain's next hit
        s.wait(6)
        s.shot('chain')                        # Ryu hit by the HK, or blocking it
        s.wait(90 if last else 50)
        s.p2.release()
        s.unwatch('w')

        def one(r):
            rows = [d for _, _, d in r.watches.get('w', [])]
            hp = [d['ohp'] for d in rows]
            drops = [a - b for a, b in zip(hp, hp[1:]) if b < a]
            guarded = any(d['oact'] in (0x12, 0x13) for d in rows)
            got = (len(drops) >= 3, guarded)
            _strider[(s.original, k)] = got
            r.say(f'HK {k} frames after the MK hits: combos {got[0]}, Ryu guarded {guarded}; damage {drops}')
            if len(drops) < 2:
                return r.true(False, 'hits on Ryu', 'LK and MK both hit', drops)
            if not got[0] and not guarded:
                return r.true(False, "Strider's HK", 'hits or is blocked', got)
            if k != STRIDER_DELAYS[-1]:
                return r.true(True, 'the HK', 'hits or is blocked', got)
            mine = {d: v for (o, d), v in sorted(_strider.items()) if o == s.original}
            r.say('combos at delays ' + str([d for d, v in mine.items() if v[0]]))
            ctl = {d: v for (o, d), v in _strider.items() if o}
            if s.original:
                return r.true(any(v[1] for v in mine.values()), 'delays where Ryu blocks the HK',
                              'some: the light reaction ends too soon', mine)
            # the fix: every delay that combos on the original still combos, and at least one more
            more = [d for d, v in mine.items() if v[0] and not ctl.get(d, (True,))[0]]
            lost = [d for d, v in mine.items() if not v[0] and ctl.get(d, (False,))[0]]
            return r.true(more and not lost, 'delays that combo only with the fix (and lost)',
                          'some (none lost)', (more, lost))
        s.check('chain', one)
    return fn


for _k in STRIDER_DELAYS:
    test('medium_stun', f"Strider's s.MK into s.HK pressed {_k} frames after the MK hits: a combo, not blocked",
         p1='strider+ken+akuma', original=True)(strider_chain(_k))


def first_attack_away(s):
    """A jab on side 2 first, so the round's FIRST ATTACK banner (where the hit counter
    shows) is spent before the combo; side 2's health back to full after it."""
    s.close_in(80)
    s.p1.press('LP', frames=2)
    s.until(f'{s.pt[1].hitstop}>0', 30, 'the throwaway jab hits')
    s.wait(100)
    s.health(1)


# SonSon's crouching MP (sonson_cmp): cr.LP, cr.MP, then s.HK the frame the MP's
# hit lands, Ryu holding down-back from then on. The original's light reaction
# leaves Ryu free 10 screen frames after the MP's hitstop and he blocks the s.HK;
# the fix's medium one holds him 16, and the s.HK combos.
_sonson = {}


@test('medium_stun', "SonSon's cr.MP, then s.HK: blocked on the original, a combo with the fix (medium hitstun)",
      p1='sonson+ken+akuma', original=True)
def _(s):
    first_attack_away(s)
    s.close_in(80)
    s.clip_start()
    s.watch('w', vbl='VBL()', oact=s.pt[1].act, ohp=s.pt[1].health, hs=s.pt[1].hitstop)
    s.p1.seq([(2, ['LP'], 2), (2, [], 1)])                    # cr.LP
    s.until(f'{s.pt[1].hitstop}>0', 30, 'cr.LP hits')
    s.until(f'{s.pt[1].hitstop}==0', 30, 'its stop is over')
    s.p1.seq([(2, ['LP'], 2), (2, [], 1)])                    # cr.MP (LP again)
    s.until(f'{s.pt[1].hitstop}>0', 30, 'cr.MP hits')
    s.mark('mp')
    s.p2.hold(1)                                              # Ryu blocks low the moment he can
    s.p1.seq([(5, ['HK'], 2), (5, [], 1)])                    # s.HK
    s.until(f'{s.pt[1].hitstop}==0', 30, "the MP's stop is over")
    s.until(f'{s.pt[1].hitstop}>0', 40, 's.HK touches Ryu')
    s.shot('hk')
    s.wait(90)                                                # the combo plays out: the hit counter
    s.p2.release()
    s.unwatch('w')

    def rows(r):
        return [d for _, _, d in r.watches.get('w', [])]

    def touches(r):
        rs = rows(r)
        return [i for i in range(1, len(rs)) if rs[i]['hs'] > 0 and rs[i - 1]['hs'] == 0]

    def chain(r):
        rs, t = rows(r), touches(r)
        if len(t) < 3:
            return r.true(False, 'touches', 'cr.LP, cr.MP, s.HK', len(t))
        a, b = rs[t[2] - 1], rs[t[2]]
        hit = b['ohp'] < a['ohp'] or b['oact'] == 0x20
        guard = b['oact'] in (0x12, 0x13)
        if s.original:
            return r.true(guard and not hit, 'the s.HK', 'blocked (Ryu free after the light reaction)',
                          (hex(b['oact']), a['ohp'], b['ohp']))
        return r.true(hit and not guard, 'the s.HK', 'hits: a combo (the medium reaction still holds Ryu)',
                      (hex(b['oact']), a['ohp'], b['ohp']))

    def hitstun(r):
        rs, t = rows(r), touches(r)
        if len(t) < 2:
            return r.true(False, 'the cr.MP', 'hits', None)
        i = t[1]
        end = next((j for j in range(i, len(rs)) if rs[j]['hs'] == 0), None)
        free = next((j for j in range(end or i, len(rs)) if rs[j]['oact'] != 0x20), None) if end else None
        if s.original:
            n = None if free is None else rs[free]['vbl'] - rs[end]['vbl']
            _sonson['orig'] = n
            return r.between(n, 6, 12, "cr.MP's hitstun after its stop (screen frames)")
        # the s.HK lands before Ryu is free: he is in hitstun at least until then
        upto = free if free is not None and free < t[2] else t[2]
        n = None if end is None else rs[upto]['vbl'] - rs[end]['vbl']
        return r.true(n is not None and n > (_sonson.get('orig') or 99) and (free is None or free > t[2]),
                      "Ryu after the cr.MP's stop", f"still in hitstun when the s.HK lands, past the original's "
                      f"{_sonson.get('orig')} frames", n)
    s.check('chain', chain)
    s.check('hitstun', hitstun)


# --- cammy_kba ------------------------------------------------------------------
# The air Killer Bee Assault counts its dive hits (+0x2B0, hits left) and does the
# finishing grab after 5; the fix finishes after 3.
@test('cammy_kba', 'the air Killer Bee Assault finishes after 3 dive hits, not 5',
      p1='cammy+ken+akuma', timeout=900, original=True)
def _(s):
    s.meter(0, bars=3)
    s.close_in(150)
    s.watch('w', left=s.pt[0].field(0x2B0), act=s.pt[0].act, hp=s.pt[1].health)
    s.p1.jump(8)
    s.wait(12)
    s.p1.motion('214', 'LP', 'HP')
    s.until(f'{s.pt[0].act}==0x1D', 60, 'the hyper starts')
    s.until(f'{s.pt[0].act}~=0x1D', 300, 'the hyper is over')
    s.shot('end')                              # the combo counter: dive hits + the finish
    s.wait(60)
    s.unwatch('w')
    start = 5 if s.original else 3
    s.check('the hyper hits', lambda r: r.true(0x1D in r.values('w', 'act') and bool(r.drops('w', 'hp')),
                                               'Killer Bee Assault', 'comes out and hits',
                                               (acts_hex(r)[:8], r.drops('w', 'hp'))))
    s.check('hits counted', lambda r: r.true(max(r.values('w', 'left') or [0]) == start,
                                             'hits-left counter +0x2B0 at its start', start,
                                             sorted(set(r.values('w', 'left')))))


# Cammy, acted out: cr.HP, super jump (up held) 5 frames later, j.LP, j.LK, j.MP,
# j.MK, j.HP (each 9 frames after the previous one touches), air Cannon Drill
# (236+HK) as the HP touches, then the air Killer Bee Assault (214+LP+HP) 13 frames
# after the Drill touches. The string is one combo into the hyper (the counter
# never resets) and leaves Ryu about 225 above Cammy, still in hitstun, when the
# hyper starts. Her first dive reaches him 78 frames into the hyper: with the
# original's dive box it passes him, a later dive still lands while he is in
# hitstun, then the combo drops inside the hyper. The fix's taller box hits him
# there, and the combo holds through the finishing grab. A sweep of the gaps
# (9 frames between hits, 13 before the hyper) found the band: 1 frame less
# before the hyper and both builds hit; 2 more and both miss.

def soft_hit(s, label, n=40):
    """Side 2's hitstop ends, then starts again (a new hit or block), without failing."""
    dz = f'{s.pt[1].dizzy}~=0'
    soft(s, f'{s.pt[1].hitstop}==0 or {dz}', n, f'{label}: hitstop over')
    soft(s, f'{s.pt[1].hitstop}>0 or {dz}', n, label)


def cammy_high_route(s, shots):
    s.meter(0, bars=3)
    s.close_in(60)
    s.watch('w', act=s.pt[0].act, left=s.pt[0].field(0x2B0), oact=s.pt[1].act, cc=s.pt[0].combo_cnt,
            y=s.pt[0].y, oy=s.pt[1].y, hp=s.pt[1].health, x=s.dist(), hs=s.pt[1].hitstop)
    s.p1.seq([(2, ['HP'], 2)])                       # cr.HP, the launcher
    until_hit(s, 'launched')
    s.p1.hold(8)                                     # hold up: super jump
    s.until(f'{s.pt[0].y}>40', 40, 'up')
    s.p1.release()
    s.wait(5)
    for i, b in enumerate(('LP', 'LK', 'LP', 'LK', 'HP')):   # j.LP, j.LK, j.MP, j.MK, j.HP
        s.p1.seq([(5, [b], 2), (5, [], 1)])
        soft_hit(s, f'air {i}', 25)
        s.wait(0 if i == 4 else 9)                   # the next button 9 frames into the hitstop
    s.wait(0)
    s.p1.motion('236', 'HK', step=2)                 # air Cannon Drill, as the HP touches
    soft_hit(s, 'drill', 30)
    s.wait(13)
    s.p1.motion('214', 'LP', 'HP', step=2)           # air Killer Bee Assault
    soft(s, f'{s.pt[0].act}==0x1D', 40, 'the hyper')
    at = 0
    for name, n in shots:                            # screen frames from the hyper's start (the
        s.wait(n - at)                               # super flash comes first)
        s.shot(name)
        at = n
    soft(s, f'{s.pt[0].act}~=0x1D', 400, 'the hyper over')
    s.wait(30)
    s.unwatch('w')


@test('cammy_kba', "Cammy: one combo into the air Killer Bee Assault: the first dive misses and the combo drops in the hyper (not with the fix)",
      p1='cammy+ken+akuma', original=True, timeout=2000)
def _(s):
    cammy_high_route(s, shots=[('first_dive', 78), ('drop', 116), ('grab', 167)])

    def hyper(r):
        rs = r.watches.get('w', [])
        k0 = next((i for i, (_, _, d) in enumerate(rs) if d['act'] == 0x1D), None)
        k1 = max((i for i, (_, _, d) in enumerate(rs) if d['act'] == 0x1D), default=None)
        return rs, k0, k1

    def resets(rs):
        return [i for i in range(1, len(rs)) if rs[i - 1][2]['cc'] > 0 and rs[i][2]['cc'] == 0]

    def setup(r):
        rs, k0, _ = hyper(r)
        if k0 is None:
            return r.true(False, 'the hyper', 'comes out', None)
        first = next((i for i, (_, _, d) in enumerate(rs) if d['cc'] > 0), k0)
        pre = [i for i in resets(rs) if first < i <= k0]
        d = rs[k0][2]
        r.say(f'combo {d["cc"]} when the hyper starts; Ryu {d["oy"] - d["y"]:.0f} above Cammy, in hitstun {d["oact"] == 32}')
        return r.true(not pre and d['cc'] >= 6 and d['oact'] == 32 and d['oy'] - d['y'] > 200,
                      'the string into the hyper', 'one combo (no reset), 6+ hits, Ryu in hitstun 200+ above Cammy',
                      (len(pre), d['cc'], d['oact'], round(d['oy'] - d['y'])))

    def first_dive(r):
        rs, k0, _ = hyper(r)
        if k0 is None:
            return r.true(False, 'the hyper', 'comes out', None)
        v0 = rs[k0][0]
        t = next((rs[i][0] - v0 for i in range(k0 + 1, len(rs)) if rs[i][2]['hp'] < rs[i - 1][2]['hp']), None)
        if s.original:
            return r.true(t is None or t > 82, "the first dive's hit", 'none by frame 82 of the hyper: it passes Ryu', t)
        return r.true(t is not None and t <= 82, "the first dive's hit", 'by frame 82 of the hyper', t)

    def dives(r):
        rs, k0, k1 = hyper(r)
        if k0 is None:
            return r.true(False, 'the hyper', 'comes out', None)
        v0 = rs[k0][0]
        seg = rs[k0:k1 + 1]
        hits = [(seg[i][0] - v0, seg[i][2]['cc']) for i in range(1, len(seg)) if seg[i][2]['hp'] < seg[i - 1][2]['hp']]
        drops = [seg[i][0] - v0 for i in resets(seg)]
        left = min(d['left'] for _, _, d in seg)
        end = seg[-1][2]['cc']
        r.say(f'dive hits (frame of the hyper, combo): {hits[:6]}; combo resets in the hyper at {drops}; '
              f'dives left lowest {left}; combo at the end {end}')
        if s.original:
            return r.true(bool(drops) and left > 0, 'the dives', 'the combo drops inside the hyper, no finishing grab',
                          (drops, left))
        return r.true(not drops and left == 0 and end >= seg[0][2]['cc'] + 3, 'the dives',
                      'the combo holds: no reset in the hyper, 3 dives then the grab', (drops, left, end))
    s.check('set-up', setup)
    s.check('first dive', first_dive)
    s.check('dives', dives)


# --- colossus_superdive_recovery ------------------------------------------------
# s_pl32.c: Super Dive (qcf + both punches, a hyper) rises off screen, then dives at
# a fixed angle (8 dots across for 12 down); dive_end plays the recovery (anim 2)
# to its end. The fix shortens that animation 52 -> 44 ticks. The bug it fixes: a
# character knocked down by the dive stood up and could act before Colossus, and
# punish him (the patch notes: he "recovers in time to block, if only just").
DIVE_GAP = 500          # the dive's path comes down on a standing opponent this far away


def dive_on_side2(s):
    s.place(-DIVE_GAP / 2, DIVE_GAP / 2)
    s.wait(10)
    s.meter(0, bars=3)
    s.watch('w', act=s.pt[0].act, y=s.pt[0].y, oact=s.pt[1].act, ohp=s.pt[1].health)
    s.p1.motion('236', 'LP', 'HP')
    s.until(f'{s.pt[1].act}==0x11', 300, 'side 2 knocked down')
    s.until(f'{s.pt[1].act}~=0x11', 300, 'side 2 up')
    s.shot('ryu_up')                           # Colossus still landing, or ready
    s.wait(120)
    s.unwatch('w')


def dive_frames(r):
    """(Colossus free, side 2 free) in screen frames after the dive lands, or None."""
    rows = [(v, d) for v, _, d in r.watches.get('w', [])]
    up = next((i for i, (v, d) in enumerate(rows) if d['y'] > 100), None)
    if up is None:
        return None
    land = next((v for v, d in rows[up:] if d['y'] <= 0.01), None)
    if land is None:
        return None
    me = next((v for v, d in rows if v > land and d['act'] <= 1), None)
    getup = [i for i, (v, d) in enumerate(rows) if d['oact'] == 17]      # side 2 getting up
    opp = next((v for v, d in rows[getup[-1]:] if d['oact'] <= 1), None) if getup else None
    return (None if me is None else me - land, None if opp is None else opp - land)


def dive_hit(r):
    acts = r.values('w', 'act')
    return (r.true(0x1D in acts, "Colossus's action", 'Super Dive (a hyper, 0x1D)',
                   sorted({hex(a) for a in acts}))
            and r.true(bool(r.drops('w', 'ohp')), 'damage to side 2', 'the dive hits', r.drops('w', 'ohp'))
            and r.true(17 in r.values('w', 'oact'), "side 2's action", 'knocked down, then gets up (17)',
                       sorted(set(r.values('w', 'oact')))))


COL_DELAYS = (0, 2, 4, 6, 8, 10)  # frames after Magneto is free that his cr.LK is pressed
# Colossus is free 10 screen frames after Magneto on the
# original, 4 with the fix (9 and 2 against Ryu); Magneto's cr.LK hits 3 frames
# after it is pressed. Original: hit at delays 0-6; fix: hit at delay 0 only.
_col = {}                  # (original?, delay): (cr.LK out, Colossus hit, guarded, margin)
_col_phase = {}            # (original?, turbo phase 1-3): the same, at delay 0


def col_punish(k, phase=0):
    # The proof is the punish: Magneto, standing (not blocking) when the dive hits,
    # does cr.LK as soon as he is up; Colossus holds back from the moment he is in
    # the air. Original: Colossus is still in his recovery and is hit; fix: he blocks.
    # One test per delay: each starts from the fight's start (a place after a dive is
    # held to where the camera stopped).
    def fn(s):
        s.place(-DIVE_GAP / 2, DIVE_GAP / 2)
        s.wait(20)
        s.meter(0, bars=3)
        s.watch('w', act=s.pt[0].act, y=s.pt[0].y, r1=s.pt[0].field(0x005), hp=s.pt[0].health,
                oact=s.pt[1].act, ohp=s.pt[1].health, x=s.pt[0].x, ox=s.pt[1].x)
        s.sync_speed()                         # the same turbo phase every run: delay 0 is a 1-frame call
        if phase:
            s.wait(phase)                      # or another of the 4 (the game's turbo, see sync_speed)
        s.p1.motion('236', 'LP', 'HP')
        s.until(f'{s.pt[0].y}>100', 200, 'Colossus up in the dive')
        s.p1.hold(1)                           # Colossus blocks low (cr.LK hits low) as soon as he can
        s.until(f'{s.pt[1].act}==23', 300, 'Magneto knocked down (action 23)')
        s.until(f'{s.pt[1].act}==17', 300, 'Magneto getting up (action 0x11)')
        s.until(f'{s.pt[1].act}<=1', 120, 'Magneto free')
        if k:
            s.wait(k)
        s.p2.seq([(2, ['LK'], 3), (5, [], 1)])  # cr.LK
        s.wait(5)
        s.shot('punish')                       # Colossus hit, or blocking
        s.wait(40)
        s.p1.release()
        s.unwatch('w')

        def one(r):
            rows = [(v, d) for v, _, d in r.watches.get('w', [])]
            g = next((i for i, (v, d) in enumerate(rows) if d['oact'] == 17), None)
            if g is None:
                return r.true(False, "Magneto's action", 'knocked down, gets up (0x11)', sorted(set(r.values('w', 'oact'))))
            free = next((v for v, d in rows[g:] if d['oact'] <= 1), None)
            after = [d for v, d in rows[g:]]
            # Colossus's first frame out of the dive (29), unless the cr.LK got there first
            me = next((v for v, d in rows[g:] if d['act'] != 29), None)
            if me is not None and next(d for v, d in rows[g:] if v == me)['act'] == 32:
                me = None
            got = (any(d['oact'] == 0x14 for d in after),
                   any(d['r1'] == 3 for d in after) or bool(r.drops('w', 'hp')),
                   any(d['act'] in (0x12, 0x13) for d in after),
                   None if me is None or free is None else me - free)
            if phase:
                _col_phase[(s.original, phase)] = got
                r.say(f'turbo phase {phase}: Colossus hit {got[1]}, guarded {got[2]}')
                return r.true(got[0], "Magneto's cr.LK", 'comes out', got)
            _col[(s.original, k)] = got
            r.say(f'cr.LK {k} frames after Magneto is free: out {got[0]}, Colossus hit {got[1]}, '
                  f'guarded {got[2]}; Colossus free {got[3]} screen frames after Magneto '
                  '(None: hit before he was free)')
            if not got[0]:
                return r.true(False, "Magneto's cr.LK", 'comes out (action 0x14)', got)
            if k != COL_DELAYS[-1]:
                return r.true(True, 'cr.LK', 'comes out', got)
            # the verdict, over every delay
            mine = {d: v for (o, d), v in _col.items() if o == s.original}
            hits = [d for d, v in mine.items() if v[1]]
            phases = sorted(p for (o, p), v in _col_phase.items() if o == s.original and v[1])
            r.say(f'hit at delays {hits} (turbo phase 0) and at delay 0 in turbo phases {phases}; '
                  f'Colossus free after Magneto by '
                  f'{sorted({v[3] for v in mine.values() if v[3] is not None})} screen frames')
            hits += [f'0 (turbo phase {p})' for p in phases]
            if s.original:
                return r.true(bool(hits), 'delays where Colossus was hit', 'some: the bug', hits or mine)
            return r.true(not hits, 'delays where Colossus was hit', 'none: he guards', hits or mine)
        s.check('punish', one)
    return fn


for _ph in (1, 2, 3):      # delay 0 in the other turbo phases (phase 0 is the delay-0 test)
    test('colossus_superdive_recovery',
         f"after a Super Dive knocks Magneto down, his cr.LK on getting up, turbo phase {_ph}",
         p1='colossus+ken+akuma', p2='magneto+ken+ryu', original=True)(col_punish(0, _ph))
for _k in COL_DELAYS:
    test('colossus_superdive_recovery',
         f"after a Super Dive knocks Magneto down, his cr.LK {_k} frames after getting up can't punish Colossus",
         p1='colossus+ken+akuma', p2='magneto+ken+ryu', original=True)(col_punish(_k))


# --- damage_taken_cap -----------------------------------------------------------
# A byte table of damage taken per character: Akuma's 44 (137.5%) becomes 36
# (112.5%); Servbot keeps his 44.
def hit_point(s, crouch=False):
    s.close_in(60 if crouch else 80)
    s.watch('w', hp=s.pt[1].health)
    if crouch:
        s.p1.press('HK', frames=2, d=2)       # Servbot is too short for the standing HP
    else:
        s.p1.press('HP', frames=2)
    s.wait(40)
    s.shot('after')                            # side 2's health bar after one hit
    s.unwatch('w')


@test('damage_taken_cap', 'Akuma takes 112.5% (137.5% before)', p2='akuma+ken+ryu', original=True)
def _(s):
    hit_point(s)
    lo, hi = (17, 18) if s.original else (14, 15)
    s.check("Ryu's HP on Akuma", lambda r: r.between((r.drops('w', 'hp') or [None])[0], lo, hi,
                                                     'damage (13 at 100%)'))


# A whole combo: Ryu's s.HP into Shinku Hadouken (23 hits) on Akuma.
@test('damage_taken_cap', "Akuma: Ryu's s.HP into Shinku Hadouken does 67 on the original, 54 with the fix",
      p2='akuma+ken+ryu', original=True)
def _(s):
    s.close_in(80)
    s.watch('w', hp=s.pt[1].health, cc=s.pt[0].combo_cnt)
    s.p1.seq([(5, ['HP'], 2), (5, [], 1)])
    s.until(f'{s.pt[1].hitstop}>0', 25, 's.HP hits')
    s.p1.seq([(2, [], 2), (3, [], 2), (6, ['LP', 'HP'], 3), (5, [], 1)])   # Shinku Hadouken
    s.until(f'{s.pt[0].act}~=0', 30, 'the hyper starts')
    s.until(f'{s.pt[0].act}==0', 200, 'Ryu recovers')
    s.shot('after')                            # Akuma's health bar after the combo
    s.wait(10)
    s.unwatch('w')

    def total(r):
        d = r.drops('w', 'hp')
        n = sum(d)
        if s.original:
            _ctl['dmg_combo'] = n
            return r.between(n, 64, 70, 'damage of the combo on Akuma (137.5%)')
        o = _ctl.get('dmg_combo')
        return r.true(51 <= n <= 57 and bool(o) and 0.78 <= n / o <= 0.85, 'damage of the combo on Akuma (112.5%)',
                      "51..57, about 36/44 of the original's", (n, o))
    s.check('one combo', lambda r: r.ge(max(r.values('w', 'cc') or [0]), 20, "the combo's hit count"))
    s.check('damage', total)


@test('damage_taken_cap', 'Servbot still takes 137.5%', p2='servbot+ken+ryu', original=True)
def _(s):
    hit_point(s, crouch=True)

    def same(r):
        d = (r.drops('w', 'hp') or [None])[0]
        if s.original:
            _ctl['servbot'] = d
            return r.ge(d, 1, "Ryu's sweep on Servbot")
        return r.eq(d, _ctl.get('servbot'), "Ryu's sweep on Servbot (as on the original game)")
    s.check('damage', same)


# --- wavedash_crouch ------------------------------------------------------------
# Wave dash: dash, down (crouch-down, action 5), down + both punches dashes again
# while the crouch-down plays. Measured: Iceman's crouch-down lasts 1 screen frame
# on the original, 6 with the fix; a press on its first frame dashes on both, 2
# frames in it is a crouching punch on the original and a dash with the fix.
@test('wavedash_crouch', 'Iceman: dash, down, down+LP+HP 2 frames in dashes again',
      p1='iceman+ken+akuma', original=True)
def _(s):
    s.watch('w', act=s.pt[0].act)
    s.p1.dash()
    s.wait(4)
    s.p1.hold(2)
    s.until(f'{s.pt[0].act}==5', 30, 'crouch-down')
    s.wait(2)
    s.p1.seq([(2, ['LP', 'HP'], 2), (5, [], 1)])
    s.wait(4)
    s.shot('second')                           # a second dash, or a crouching punch
    s.wait(36)
    s.unwatch('w')

    def second(r):
        acts = r.values('w', 'act')
        if 5 not in acts:
            return r.true(False, 'crouch-down (5) after the dash', 'seen', acts_hex(r))
        after = acts[acts.index(5):]
        if s.original:
            return r.true(0x0A not in after and 0x14 in after, 'after the crouch-down',
                          'a crouching punch (0x14), no dash (the bug)', acts_hex(r))
        return r.true(0x0A in after, 'after the crouch-down', 'a second dash (0x0A)', acts_hex(r))
    s.check('second input', second)


# --- amingo_assist, jill_assist -------------------------------------------------
# Their alpha assists healed; the fix makes them attack.
def assist(s):
    s.close_in(120)
    s.watch('w', hp=s.pt[1].health, a=s.c[2].be)
    s.p1.press('A1', frames=3)
    s.until(f'{s.c[2].be}==1', 60, 'the partner comes in')
    s.wait(40)
    s.shot('assist')                           # attacking, or the healing pose
    s.wait(110)
    s.unwatch('w')
    s.check('called', lambda r: r.true(1 in r.values('w', 'a'), 'the partner', 'comes in', None))
    if s.original:
        s.check('heals, no attack', lambda r: r.eq(r.drops('w', 'hp'), [], 'damage to side 2'))
    else:
        s.check('attacks', lambda r: r.true(bool(r.drops('w', 'hp')), 'damage to side 2', 'some',
                                            r.drops('w', 'hp')))


@test('amingo_assist', "Amingo's alpha assist attacks (crouching HP) instead of healing",
      p1='ryu+amingo+ken', original=True)
def _(s):
    assist(s)


@test('jill_assist', "Jill's alpha assist slides in (crouching HK) instead of healing",
      p1='ryu+jill+ken', original=True)
def _(s):
    assist(s)


# --- throw_tech_super_jump ------------------------------------------------------
# A teched throw knocks both apart (action 27) into a normal jump; the fix makes
# it a super jump.
@test('throw_tech_super_jump', "a teched throw's knock-away ends in super jump, not normal jump",
      original=True)
def _(s):
    s.close_in(80)
    s.watch('w', a1=s.pt[0].act, a2=s.pt[1].act)
    s.p1.seq([(6, ['HP'], 3), (5, [], 1)], wait=False)   # side 1 throws
    s.p2.seq([(5, [], 2)] + [(6, ['HP'], 2), (5, [], 1)] * 6)   # side 2 techs it
    s.until(f'{s.pt[0].act}==27 or {s.pt[1].act}==27', 60, 'knocked apart')
    s.wait(25)
    s.shot('apart')                            # how high the two fly apart
    s.wait(95)
    s.unwatch('w')

    def after27(r):
        out = []
        for side in ('a1', 'a2'):
            acts = r.values('w', side)
            if 27 in acts:
                out.append(acts[acts.index(27) + 1:][:3])
        if not out:
            return r.true(False, 'a knock-away (action 27)', 'seen',
                          (r.values('w', 'a1'), r.values('w', 'a2')))
        want = 3 if s.original else 0x0E
        return r.true(all(x and x[0] == want for x in out), 'action after the knock-away',
                      'normal jump (3), the bug' if s.original else 'super jump (0x0E)', out)
    s.check('jump after the tech', after27)


# Sentinel, acted out (corner, Ryu): s.HK, super jump (up held), sj.LP, sj.MP, fly
# (cancelled by a direction), air throw; Ryu techs it (action 27) and guards. He
# comes out of the knock-away in a normal jump on the original, a super jump with
# the fix. Sentinel flies after him, j.LK: Ryu blocks it and push-blocks (two
# punches: +0x1DD = -1, Sentinel pushed back); Sentinel flies back in, unflies and
# j.LKs again once Ryu's air guard ends. The original's normal jump has one air
# guard: the second j.LK hits. The super jump blocks it.
def sentinel_tech(s, lk_wait, reach, chase, push, push_chase):
    s.p1.hold(6)                                     # side 2 into the corner
    s.until(f'{s.pt[1].x}>1240', 700, 'corner')
    s.p1.release()
    s.wait(30)                                       # the camera settles
    s.clip_start()                                   # the clip starts in the corner
    s.wait(10)
    s.watch('w', a1=s.pt[0].act, a2=s.pt[1].act, y1=s.pt[0].y, y2=s.pt[1].y, hp=s.pt[1].health,
            fly=s.pt[0].fly, x=s.dist(), hs=s.pt[1].hitstop, gt=s.pt[1].field(0x1DD, 's8'),
            x1=s.pt[0].x, x2=s.pt[1].x)
    s.p1.seq([(5, ['HK'], 2)])                       # s.HK, the launcher
    until_hit(s, 's.HK hits')
    s.p1.hold(8)                                     # hold up: super jump
    s.until(f'{s.pt[0].y}>40', 40, 'up')
    s.p1.release()
    s.p1.seq([(5, ['LP'], 2)])
    until_hit(s, 'sj.LP hits')
    s.until(f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
    s.wait(2)
    s.p1.seq([(5, ['LP'], 2), (5, [], 1)])           # sj.MP (the chained second LP)
    until_hit(s, 'sj.MP hits')
    s.p1.motion('214', 'LK', 'HK')                   # fly
    s.p1.seq([(6, [], 2), (5, [], 1)])               # a direction cancels the start-up
    s.until(f'{s.pt[1].act}~=32', 90, 'side 2 out of the MP hitstun')
    s.wait(0)
    s.p2.seq([(5, [], 1)] + [(4, ['HP'], 2), (5, [], 1)] * 6, wait=False)   # side 2 techs
    s.p1.seq([(6, ['HP'], 3), (5, [], 1)])           # air throw
    s.until(f'{s.pt[0].act}==27 or {s.pt[1].act}==27', 40, 'knocked apart (a tech)')
    s.shot('tech')
    s.p2.hold(4)                                     # side 2 guards on the way down
    s.until(f'{s.pt[0].act}~=27', 60, 'Sentinel free')
    s.until(f'{s.pt[1].act}==3 or {s.pt[1].act}==0x0E', 40, 'side 2 jumping')
    s.p1.hold(chase)                                 # fly after them
    s.until(f'{s.pt[1].y}<{s.pt[0].y}+{reach}', 90, 'side 2 in reach')
    s.p1.release()
    s.p1.seq([(5, ['LK'], 2), (5, [], 1)])           # j.LK: blocked
    s.until(f'{s.pt[1].hitstop}>0', 30, 'the j.LK touches (blocked)')
    s.shot('push_block')
    s.p2.seq([(4, push, 3), (4, [], 1)], wait=False)   # side 2 push-blocks it
    s.until(f'{s.pt[1].hitstop}==0', 30, 'blockstop over')
    s.wait(4)
    s.p2.hold(4)
    s.p1.hold(push_chase)                            # fly back in after the push
    s.until(f'{s.pt[1].act}~=0x13', 80, 'flown back in')
    s.p1.release()
    s.wait(0)
    s.p1.motion('214', 'LK', 'HK')                   # unfly
    s.until(f'{s.pt[1].act}~=0x13', 60, 'side 2 out of the air guard')
    s.wait(lk_wait)
    s.p1.seq([(5, ['LK'], 2), (5, [], 1)])           # another LK
    s.until(f'{s.pt[1].hitstop}>0', 30, 'the unfly j.LK touches')
    s.shot('unfly_lk')                               # hit (original) or blocked (fix)
    s.until(f'{s.pt[1].y}<=0.01', 200, 'side 2 down')
    s.wait(20)
    s.p2.release()
    s.unwatch('w')


def contacts(r):
    """(frame, side 2 action before, after, hp lost) each time side 2's hitstop starts, after the tech."""
    rows = [(v, d) for v, _, d in r.watches.get('w', [])]
    i0 = next((i for i, (v, d) in enumerate(rows) if d['a2'] == 27 or d['a1'] == 27), 0)
    v0 = rows[i0][0]
    return [(v - v0, rows[j - 1][1]['a2'], d['a2'], rows[j - 1][1]['hp'] - d['hp'])
            for j, (v, d) in enumerate(rows[i0:], i0) if j and d['hs'] > 0 and rows[j - 1][1]['hs'] == 0]

@test('throw_tech_super_jump', "Sentinel: Ryu techs the air throw and push-blocks a j.LK, then the unfly j.LK guard-breaks him (not with the fix)",
      p1='sentinel+ken+akuma', features=['throw_tech_super_jump', 'unfly_refill'], original=True, timeout=1500)
def _(s):
    sentinel_tech(s, lk_wait=4, reach=160, chase=9, push=['LP', 'HP'], push_chase=6)
    s.wait(30)
    s.shot('end')

    def push(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        i1 = next((j for j in range(1, len(rows)) if rows[j]['hs'] > 0 and rows[j - 1]['hs'] == 0
                   and rows[j]['a2'] == 0x13), None)
        if i1 is None:
            return r.true(False, 'the first j.LK', 'blocked', None)
        gb = [d['gt'] for d in rows[i1:i1 + 20]]
        back = rows[i1]['x1'] - min(d['x1'] for d in rows[i1:i1 + 30])
        r.say(f'+0x1DD after the block: {sorted(set(gb))}; Sentinel pushed back {back:.0f} units in 30 frames')
        return r.true(-1 in gb and back > 60, 'Ryu push-blocks the first j.LK',
                      'guard_back_flag +0x1DD = -1 (two punches while blocking), Sentinel pushed back 60+',
                      (sorted(set(gb)), round(back)))

    def tech(r):
        a2 = r.values('w', 'a2')
        after = [a for a in a2[a2.index(27):] if a in (3, 0x0E)] if 27 in a2 else []
        want = 3 if s.original else 0x0E
        return r.true(bool(after) and after[0] == want, "Ryu after the teched throw",
                      'normal jump (3)' if s.original else 'super jump (0x0E)', after[:3])

    def guard(r):
        c = contacts(r)
        r.say(f'contacts (frame, before, after, damage): {c}')
        if len(c) < 2:
            return r.true(False, 'contacts', 'a blocked j.LK, then the unfly j.LK', c)
        first, second = c[0], c[1]
        ok1 = first[2] == 0x13
        if s.original:
            return r.true(ok1 and second[2] == 32 and second[3] > 1, 'the unfly j.LK',
                          'first blocked, second hits Ryu in the air', c[:2])
        return r.true(ok1 and second[2] == 0x13, 'the unfly j.LK', 'both blocked', c[:2])
    s.check('tech', tech)
    s.check('push', push)
    s.check('guard', guard)


# --- sentinel_laser_guard -------------------------------------------------------
# Sentinel's crouching HP laser (s_pl34.c crouch_punch_move, nml 2): sub-state
# (routine_3, +0x007) 1 fires the beam, 2 holds it, 3 plays the end animation.
# That animation's frames had +0x14A = 0x40 (no threat), so a defender blocking
# the beam lost guard as sub-state 3 began and the beam's last hit landed. The fix
# flags its first 4 frames 0x80. The set-up that shows it (found by a sweep): side
# 2 jumps first, holding back, and comes down through the beam's end; on the
# original that is a hit (3 of them, in the air), with the fix the same inputs
# are blocked. A sweep with the game's turbo phase pinned (s.sync_speed) before
# each jump: a back jump with the laser fired 6 or 7 frames after the 3-frame
# jump input is hit on the original (17 frames of hit); 5 and 8-10 are blocked,
# and an up jump (3-8) is always blocked. So the demo plays just those two jumps
# on both builds. Side 2's guard in the air is action 0x13 (0x12 on the ground).
LASER_JUMPS = [(7, 6), (7, 7)]          # (jump direction, frames from the jump to the laser)


@test('sentinel_laser_guard', "a jump that comes down through the laser's end is blocked, not hit",
      p1='sentinel+ken+akuma', original=True, timeout=4000)
def _(s):
    for d, j in LASER_JUMPS:
        s.place(150.0, 350.0)
        s.wait(10)
        s.watch(f'w{d}_{j}', act=s.pt[0].act, r3=s.pt[0].field(0x007), thr=s.pt[0].field(0x14A),
                oact=s.pt[1].act, r1=s.pt[1].field(0x005), oy=s.pt[1].y, gb=s.pt[1].field(0x1DD, 's8'))
        s.sync_speed()                         # the same turbo phase for every jump
        s.p2.seq([(d, [], 3)], wait=False)
        s.wait(3)
        s.p2.hold(4)                           # block, in the air and on landing
        s.wait(j)
        s.p1.press('HP', frames=2, d=2)
        s.until(f'{s.pt[0].act}==0x14', 20, 'the laser starts')
        s.until(f'{s.pt[0].field(0x007)}==3 or {s.pt[0].act}~=0x14', 200, 'the end animation')
        s.wait(3)
        s.shot(f'jump{d}_{j}')                  # hit by the beam, or blocking it
        s.until(f'{s.pt[0].act}~=0x14', 200, 'the laser is over')
        s.wait(20)
        s.p2.release()
        s.unwatch(f'w{d}_{j}')
        s.wait(60)

    def during_end(r, d, j, pred):
        """frames of the laser's end (sub-state 3) where pred(row) holds for side 2"""
        return sum(1 for _, _, x in r.watches.get(f'w{d}_{j}', [])
                   if x['act'] == 0x14 and x['r3'] == 3 and pred(x))
    for d, j in LASER_JUMPS:
        what = f"{'jump up' if d == 8 else 'jump back'}, laser {j} frames after"
        hit = lambda r, d=d, j=j: during_end(r, d, j, lambda x: x['r1'] == 3)
        guard = lambda r, d=d, j=j: during_end(r, d, j, lambda x: x['oact'] in (0x12, 0x13))
        if s.original:
            s.check(f'{what}: hit', lambda r, hit=hit: r.ge(hit(r), 1, "frames side 2 is hit by the laser's end"))
        else:
            # blocked, not missed: side 2 guards through the end (the same jump is hit on the original)
            s.check(f'{what}: blocked', lambda r, hit=hit, guard=guard: r.true(
                hit(r) == 0 and guard(r) >= 1, "side 2 during the laser's end", 'guarding, never hit',
                {'hit': hit(r), 'guarding': guard(r)}))


# --- cyclops_airthrow -----------------------------------------------------------
# After an air throw Cyclops hopped twice as high as Spider-Man and landed long
# after the victim could act; the fix uses Spider-Man's hop. Air throw: toward +
# HP above 64 dots, the opponent in the air too (s_pl06.c jump_catch_ck); from
# 120 apart, Cyclops jumping forward. The proof is the punish: the victim (also
# Cyclops) dashes in and presses down-forward + HK once the thrower is under 80
# units up, while he holds back. On the original he is still in his hop (action
# 30, no guard) and is hit out of the air; with the fix he has landed and blocks.
# The hit needs the attack to land before he does, so each build tries several
# heights to start it at.
CYC_HEIGHTS = (160, 120, 80, 40)
@test('cyclops_airthrow', 'after an air throw the victim can\'t punish Cyclops',
      p1='cyclops+ken+akuma', p2='cyclops+ken+ryu', original=True, timeout=2400)
def _(s):
    for th in CYC_HEIGHTS:
        s.place(150.0, 270.0)                  # 120 apart
        s.wait(20)
        s.watch(f'w{th}', act=s.pt[0].act, y=s.pt[0].y, r1=s.pt[0].field(0x005),
                oact=s.pt[1].act, oy=s.pt[1].y, or1=s.pt[1].field(0x005))
        s.p1.jump(9)                           # forward: straight up from here is out of reach
        s.p2.jump(8)
        s.until(f'{s.pt[0].y}>120', 40, 'high enough to air-throw')   # > 64 dots (jump_catch_ck)
        s.p1.press('HP', frames=3, d=6)        # air throw: toward + HP
        s.until(f'{s.pt[1].field(0x005)}==2', 30, 'side 2 caught')
        s.until(f'{s.pt[1].field(0x005)}~=2', 120, 'the throw lets go')
        s.p1.hold(4)                           # the thrower blocks as soon as he can
        s.until(f'{s.pt[1].act}<=1 and {s.pt[1].y}<=0.01', 200, 'side 2 can act')
        s.p2.dash()                            # the punish: dash in, then down-forward + HK
        s.until(f'{s.pt[0].y}<{th}', 200, 'Cyclops coming down')
        s.p2.seq([(3, ['HK'], 3), (5, [], 1)])
        s.wait(6)
        if th == CYC_HEIGHTS[1]:
            s.shot('punish')                   # Cyclops hit in his hop, or blocking
        s.wait(40)
        s.p1.release()
        s.unwatch(f'w{th}')
        s.wait(60)

    def tries(r):
        """{attack height: (hit, guarded)} after the throw."""
        out = {}
        for th in CYC_HEIGHTS:
            rows = [d for _, _, d in r.watches.get(f'w{th}', [])]
            k = next((i for i, d in enumerate(rows) if d['or1'] == 2), None)
            if k is None:
                out[th] = 'no throw'
                continue
            after = rows[k:]
            out[th] = (any(d['r1'] == 3 for d in after), any(d['act'] in (0x12, 0x13) for d in after))
        return out

    def punished(r):
        got = tries(r)
        if any(v == 'no throw' for v in got.values()):
            return r.true(False, "side 2's routine (+0x005)", 'caught (2) on every try', got)
        if s.original:
            return r.true(any(h for h, _ in got.values()), '(hit, guarded) by attack height',
                          'a hit at some height: the bug', got)
        return r.true(not any(h for h, _ in got.values()), '(hit, guarded) by attack height',
                      'no hit at any height', got)
    s.check('punish', punished)


# --- juggernaut_powerup_flash ---------------------------------------------------
# Cytorrak Power-up (forward, down, down-forward + LP+HP): +0x2A9 power-up on,
# +0x2A8 the flash running, +0x205 the damage boost (0x30: 1.5x). Tagging out
# while it runs clears +0x2A8/+0x2A9 but not +0x205: tagged back in he keeps the
# boost for good, and on the original the glow is gone. The glow is the palette
# cycle (S_PL29x 0x8CE3041A): +0x2AB counts 0-7, one step a frame, and picks the
# palette (0x8C03544C); a frozen +0x2AB is no glow.
JUGG = dict(be=0x000, act=0x1D0, boost=0x205, flash=0x2A8, on=0x2A9, cyc=0x2AB)


@test('juggernaut_powerup_flash', 'power up, tag out, tag back in: the kept power-up still glows',
      p1='juggernaut+ken+akuma', original=True, timeout=3000)
def _(s):
    s.watch('j', **{k: s.c[0].field(o) for k, o in JUGG.items()}, ken=s.c[2].act, pt=s.pt[0].field(0x001))
    s.p1.motion('623', 'LP', 'HP')
    s.until(f'{s.c[0].field(0x2A8)}~=0', 120, 'the power-up flash')
    s.until(f'{s.c[0].act}==0', 120, 'the power-up move over (still glowing)')
    s.wait(20)
    s.shot('powered')
    s.p1.press('LP', 'LK', frames=3)           # tag out mid-flash: Ken comes in
    s.until(f'{s.c[2].act}==0x1C', 60, 'Ken tags in')
    s.until(f'{s.c[2].act}==0', 240, 'Ken in control')
    s.wait(30)
    s.p1.press('LP', 'LK', frames=3)           # and Juggernaut back in
    s.until(f'{s.c[0].act}==0x1C', 60, 'Juggernaut tags in')
    s.until(f'{s.c[0].act}==0', 240, 'Juggernaut in control')
    s.mark('back')
    s.wait(10)
    s.shot('back')
    s.wait(60)
    s.unwatch('j')

    def after_back(r, key):
        at = r.marks.get('back', (None,))[0]
        return [d[key] for v, _, d in r.watches.get('j', []) if at is not None and v >= at]

    def changes(r):
        xs = after_back(r, 'cyc')
        return sum(1 for a, b in zip(xs, xs[1:]) if a != b)
    s.check('tagged out mid-flash', lambda r: r.true(
        any(d['flash'] for _, _, d in r.watches.get('j', [])) and 28 in r.values('j', 'ken'),
        'the flash, then Ken tagging in (action 0x1C)', 'both', sorted(set(r.values('j', 'ken')))))
    s.check('boost kept (the glitch)', lambda r: r.true(
        after_back(r, 'boost') and all(b == 0x30 for b in after_back(r, 'boost')) and
        not any(after_back(r, 'on')), '+0x205 / +0x2A9 once back in', '0x30 (1.5x) / 0',
        (sorted(set(after_back(r, 'boost'))), sorted(set(after_back(r, 'on'))))))
    if s.original:
        s.check('no glow (the bug)', lambda r: r.eq(changes(r), 0, 'palette-cycle steps (+0x2AB) in 70 frames back in'))
    else:
        s.check('glows', lambda r: r.ge(changes(r), 30, 'palette-cycle steps (+0x2AB) in 70 frames back in'))


# --- storm_captured_guard -------------------------------------------------------
# Magneto's Hyper Grav (half circle back + LK) catches Storm (action 0x1F, a held
# pose of animation group 0x10). On the original Storm's held poses carry the
# attack flag (+0x14A 0x80), so Magneto, holding back, goes into proximity guard
# (action 0x12) and can't walk away; with the fix he walks back.
@test('storm_captured_guard', 'Magneto catches Storm with Hyper Grav and walks back',
      p1='magneto+ken+akuma', p2='storm+ken+akuma', original=True, timeout=1500)
def _(s):
    s.close_in(120)
    s.watch('w', act=s.pt[0].act, x=s.pt[0].x, oact=s.pt[1].act, thr=s.pt[1].field(0x14A))
    s.p1.motion('63214', 'LK')                 # Hyper Grav
    s.until(f'{s.pt[1].act}==0x1F', 60, 'Storm caught')
    s.mark('caught')
    s.p1.hold(4)                               # back, while Storm is held
    s.wait(25)
    s.shot('back')
    s.until(f'{s.pt[1].act}~=0x1F', 400, 'Storm free')
    s.mark('free')
    s.p1.release()
    s.wait(20)
    s.unwatch('w')

    def held(r):
        a, b = r.marks.get('caught', (None,))[0], r.marks.get('free', (None,))[0]
        return [d for v, _, d in r.watches.get('w', []) if a is not None and b is not None and a <= v < b]

    def walked(r):
        xs = [d['x'] for d in held(r)]
        return round(xs[0] - min(xs), 1) if xs else None
    s.check('caught', lambda r: r.ge(len(held(r)), 20, 'frames Storm is held (action 0x1F)'))
    if s.original:
        s.check('guards (the bug)', lambda r: r.true(
            any(d['act'] == 0x12 for d in held(r)), "Magneto's actions while Storm is held, back held",
            'guard (0x12)', sorted(set(d['act'] for d in held(r)))))
    else:
        s.check('walks back', lambda r: r.true(
            not any(d['act'] == 0x12 for d in held(r)) and (walked(r) or 0) > 10,
            "Magneto while Storm is held, back held", 'no guard, walks back',
            {'actions': sorted(set(d['act'] for d in held(r))), 'walked': walked(r)}))


# --- felicia_cat_spike -----------------------------------------------------------
# Felicia's Cat Spike assist (gamma) throws a ball: an object with handler
# 0x8C092624 in the object pool (0x8C26AA54, 256 x 0x1D0; handler at +0x10, side
# at +2, x at +0x34). The original flips its side byte, so a P1 Felicia's ball is
# P2's: it clashes with her own team's fireballs and passes through the enemy's.
# Side 1 is Ryu (Hadouken) with Felicia behind him, the two sides 400 apart.
BALL_SIDE = ("(function() for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
             "if u32(o + 16) == 0x8C092624 then return u8(o + 2) end end return -1 end)()")


def cat_spike(s, own):
    s.place(-200.0, 200.0)
    s.wait(10)
    s.watch('w', hp=s.pt[0].health, fhp=s.c[2].health, ohp=s.pt[1].health, ball=BALL_SIDE)
    s.p1.press('A1', frames=3)                 # Felicia's Cat Spike assist
    s.wait(6)
    if own:
        s.p1.motion('236', 'LP')               # side 1's Ryu: a Hadouken through her ball
    else:
        s.p2.motion('236', 'LP')               # side 2's Ryu: a Hadouken at them
    s.until(f'{BALL_SIDE}~=-1', 60, 'the ball')
    s.wait(14)
    s.shot('meet')                             # the ball and the fireball meet
    s.wait(100)
    s.unwatch('w')
    s.check('the ball came out', lambda r: r.true(
        any(b != -1 for b in r.values('w', 'ball')), 'Cat Spike ball (side byte)',
        'spawned', sorted(set(r.values('w', 'ball')))))


@test('felicia_cat_spike', "her own team's fireball: the original's ball cancels it",
      p1='ryu+felicia:g+akuma', original=True, timeout=900)
def _(s):
    cat_spike(s, own=True)
    if s.original:
        s.check('fireball cancelled (the bug)', lambda r: r.true(
            not r.drops('w', 'ohp'), 'side 2', 'never hit: the fireball traded with her ball',
            r.values('w', 'ohp')[-1:]))
    else:
        s.check('fireball goes through', lambda r: r.true(
            bool(r.drops('w', 'ohp')), 'side 2', 'hit by the fireball', r.values('w', 'ohp')[-1:]))


@test('felicia_cat_spike', "the enemy's fireball: with the fix the ball clashes with it",
      p1='ryu+felicia:g+akuma', original=True, timeout=900)
def _(s):
    cat_spike(s, own=False)
    if s.original:
        s.check('passes through (the bug)', lambda r: r.true(
            bool(r.drops('w', 'fhp')) and not r.drops('w', 'ohp'), 'Felicia / side 2',
            'Felicia hit by the fireball, the ball hits nobody',
            {'felicia': bool(r.drops('w', 'fhp')), 'side 2': bool(r.drops('w', 'ohp'))}))
    else:
        s.check('clashes', lambda r: r.true(
            not r.drops('w', 'fhp') and not r.drops('w', 'hp') and bool(r.drops('w', 'ohp')),
            'Felicia / side 1 / side 2', 'not hit / not hit / hit by the ball',
            {'felicia': bool(r.drops('w', 'fhp')), 'side 1': bool(r.drops('w', 'hp')),
             'side 2': bool(r.drops('w', 'ohp'))}))


# --- set-ups not scripted yet ---------------------------------------------------
