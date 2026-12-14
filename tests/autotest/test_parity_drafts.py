"""Parity demos still being worked out (the user's routes). Not in any
suite: each moves into test_base.py once it passes on both builds.

    python tools/autotest/run.py --file parity_drafts -k <name> --jobs 1
"""
from dsl import test
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from parity import until_hit, dizzy_at  # noqa: E402

_ctl = {}


# the Wolverine demo (test_base.py) presses the dash this long after the MK hits
WOLV_DASH_AT = 11       # screen frames from the MK's hit to the dash's first tap


# --- Magneto's ROM (infinite_rework) ---------------------------------------------
# The user's route: cr.HP, hold up (super jump), HK, air dash down-forward, d+LK,
# MK, land; then over and over: super jump up-forward, LK, MK on the way up, wait
# until high enough, air dash down-forward or down by the spacing, d+LK at once,
# MK, land. (MK is the chained second LK.)
_soft_n = [0]


def soft(s, cond, n, label):
    """Wait for cond, at most n frames, without failing (the probe still reports)."""
    _soft_n[0] += 1
    m = f'sw{_soft_n[0]}'
    s.mark(m)
    s.until(f'({cond}) or VBL()-MARKS.{m}>{n}', n + 5, label)


def soft_hit(s, label, n=40):
    dz = f'{s.pt[1].dizzy}~=0'
    soft(s, f'{s.pt[1].hitstop}==0 or {dz}', n, f'{label}: hitstop over')
    soft(s, f'{s.pt[1].hitstop}>0 or {dz}', n, label)


def chain_lk(s, label, gap, d=2):
    """d+LK, then the chained LK (MK) `gap` frames after the first one's hitstop."""
    s.p1.seq([(d, ['LK'], 2)])
    soft_hit(s, f'{label}: LK hits', 40)
    soft(s, f'{s.pt[1].hitstop}==0 or {s.pt[1].dizzy}~=0', 40, f'{label}: hitstop over')
    s.wait(gap)
    s.p1.seq([(d, ['LK'], 2), (5, [], 1)])
    soft_hit(s, f'{label}: MK hits', 40)


def mag_land(s, label):
    soft(s, f'{s.pt[0].y}<=0.01 or {s.pt[1].dizzy}~=0', 150, f'{label}: landed')
    soft(s, f'{s.pt[0].act}<=1 or {s.pt[1].dizzy}~=0', 40, f'{label}: free')


def mag_rom(s, reps, height, far, gap):
    dz = f'{s.pt[1].dizzy}~=0'
    s.close_in(60)
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, dz=s.pt[1].dizzy, cc=s.pt[0].combo_cnt,
            y=s.pt[0].y, oy=s.pt[1].y, x=s.dist(), act=s.pt[0].act, oact=s.pt[1].act)
    s.p1.seq([(2, ['HP'], 2)])                       # cr.HP, the launcher
    soft_hit(s, 'cr.HP hits')
    s.wait(6)
    s.p1.seq([(8, [], 3), (5, [], 1)])               # hold up: super jump
    soft(s, f'{s.pt[0].y}>40', 30, 'up')
    s.p1.seq([(5, ['HK'], 2)])                       # sj.HK
    soft_hit(s, 'sj.HK hits')
    soft(s, f'{s.pt[1].hitstop}==0 or {dz}', 40, 'sj.HK hitstop over')
    s.p1.seq([(3, ['LP', 'HP'], 2)])                 # air dash down-forward
    chain_lk(s, 'opener', gap)
    mag_land(s, 'opener')
    for k in range(reps):
        s.p1.seq([(2, [], 2), (9, [], 3), (5, [], 1)])   # super jump up-forward
        soft(s, f'{s.pt[0].y}>20 or {dz}', 30, f'rep {k}: up')
        chain_lk(s, f'rep {k} rising', gap, d=5)
        soft(s, f'{s.pt[0].y}>{height} or {dz}', 60, f'rep {k}: high enough')
        s.p1.pick(f'{s.dist()}>{far}', [(3, ['LP', 'HP'], 2)], [(2, ['LP', 'HP'], 2)],
                  label=f'rep{k}-df')                # air dash df when far, d when close
        chain_lk(s, f'rep {k} dash', gap)
        mag_land(s, f'rep {k}')
        if k == 2:
            s.shot('loop')
    s.wait(60)
    s.shot('end')
    s.unwatch('w')


def rom_summary(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    n, kept = dizzy_at(r)
    ccs = [d['cc'] for d in rows]
    return {'dizzy at hit': n, 'counter kept': kept, 'max combo': max(ccs or [0]),
            'counter lowest': min((d['stun'] for d in rows), default=None),
            'dashes': [x.split()[-1] for x in r.notes if x.startswith('pick')][:12],
            'combo resets at hit': [i for i, (a, b) in enumerate(zip(ccs, ccs[1:])) if b < a][:5],
            'side 2 free spans': free_spans(r)}


for _h in (150, 220):
    for _far in (70, 110):
        for _g in (3, 4, 5):
            @test('infinite_rework', f'probe magneto rom height {_h} far {_far} gap {_g}',
                  p1='magneto+ken+akuma', features=[], timeout=6000)
            def _(s, h=_h, far=_far, g=_g):
                mag_rom(s, 14, h, far, g)
                s.check('probe', lambda r: r.true(True, 'rom', '-', rom_summary(r)))


# --- Sentinel: a teched air throw, then a guard break (throw_tech_super_jump) ----
# The user's route: s.HK, hold up (super jump), LP, MP, fly, a direction to cancel
# the flight's start-up, air throw as side 2 leaves the MP's hitstun. Side 2 techs
# it (knock-away, action 27) and guards on the way down; Sentinel's j.LK is blocked;
# with Permanent Unfly (unfly_refill, on both builds) he unflies and hits the
# push-blocking side 2 with another LK. Side 2 comes out of the knock-away in a
# normal jump on the original (one air block) and a super jump with the fix.
def sentinel_tech(s, cancel_dir, throw_wait, unfly_wait, lk_wait=0, lk_btn='LK', in_jump=False, reach=None,
                  chase=None, near=None, push=None, after_guard=False, push_at='stop', push_chase=None,
                  chase_until=None):
    s.p1.hold(6)                                     # side 2 into the corner
    s.until(f'{s.pt[1].x}>1240', 700, 'corner')
    s.p1.release()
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
    s.p1.seq([(cancel_dir, [], 2), (5, [], 1)])      # a direction cancels the start-up
    s.until(f'{s.pt[1].act}~=32', 90, 'side 2 out of the MP hitstun')
    s.wait(throw_wait)
    s.p2.seq([(5, [], 1)] + [(4, ['HP'], 2), (5, [], 1)] * 6, wait=False)   # side 2 techs
    s.p1.seq([(6, ['HP'], 3), (5, [], 1)])           # air throw
    s.until(f'{s.pt[0].act}==27 or {s.pt[1].act}==27', 40, 'knocked apart (a tech)')
    s.p2.hold(4)                                     # side 2 guards on the way down
    s.until(f'{s.pt[0].act}~=27', 60, 'Sentinel free')
    if in_jump:                                      # side 2 out of the knock-away, in a jump
        s.until(f'{s.pt[1].act}==3 or {s.pt[1].act}==0x0E', 40, 'side 2 jumping')
    if chase is not None:                            # fly after them
        s.p1.hold(chase)
    if reach is not None:                            # side 2 falls into the j.LK's reach
        s.until(f'{s.pt[1].y}<{s.pt[0].y}+{reach}' + (f' and {s.dist()}<{near}' if near else ''),
                90, 'side 2 in reach')
    if chase is not None:
        s.p1.release()
    s.p1.seq([(5, ['LK'], 2), (5, [], 1)])           # j.LK: blocked
    if reach is not None:
        s.until(f'{s.pt[1].hitstop}>0', 30, 'the j.LK touches (blocked)')
        if push and push_at == 'stop':               # side 2 push-blocks it
            s.p2.seq([(4, push, 3), (4, [], 1)], wait=False)
        s.until(f'{s.pt[1].hitstop}==0', 30, 'blockstop over')
        if push and push_at == 'after':              # both punches in the blockstun, a few times
            s.p2.seq([(4, push, 2), (4, [], 1)] * 3, wait=False)
    else:
        s.until(f'{s.pt[1].act}==0x13', 30, 'side 2 blocks in the air')
    if push:
        s.wait(10 if push_at == 'after' else 4)
        s.p2.hold(4)
    if push_chase is not None:                       # fly back in after the push
        s.p1.hold(push_chase)
        s.until(chase_until or f'{s.pt[1].act}~=0x13', 80, 'flown back in')
        s.p1.release()
    s.wait(unfly_wait)
    s.p1.motion('214', 'LK', 'HK')                   # unfly
    if after_guard:                                  # side 2 out of the air guard, still up
        s.until(f'{s.pt[1].act}~=0x13', 60, 'side 2 out of the air guard')
    s.wait(lk_wait)
    s.p1.seq([(5, [lk_btn], 2), (5, [], 1)])         # another LK
    s.until(f'{s.pt[1].y}<=0.01', 200, 'side 2 down')
    s.wait(20)
    s.p2.release()
    s.unwatch('w')


for _cd in (6, 4):
    for _tw in (0, 3):
        for _uw in (0, 6):
            @test('throw_tech_super_jump', f'probe sentinel air tech cancel {_cd} throw {_tw} unfly {_uw}',
                  p1='sentinel+ken+akuma', features=['throw_tech_super_jump', 'unfly_refill'],
                  original=True, timeout=1500)
            def _(s, cd=_cd, tw=_tw, uw=_uw):
                sentinel_tech(s, cd, tw, uw)
                s.check('probe', lambda r: r.true(True, 'side 2', '-', {
                    'a2': sorted(set(r.values('w', 'a2'))), 'hit after block': any(
                        b['hp'] < a['hp'] for a, b in zip([d for _, _, d in r.watches['w']],
                                                          [d for _, _, d in r.watches['w']][1:])),
                    'fly': sorted(set(r.values('w', 'fly')))}))


# --- probe: Wolverine's dash cancelled out of a hitting s.MK ----------------------
DASHES = {'66': [(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)], 'pp': [(5, ['LP', 'HP'], 2), (5, [], 1)]}


def free_spans_rows(rows):
    """free_spans() on rows of watch dicts (vblank not needed: counts rows' frames)."""
    hit = [i for i in range(1, len(rows)) if rows[i]['hp'] < rows[i - 1]['hp']]
    if len(hit) < 2:
        return []
    return [1 for a, b in zip(rows[hit[0]:hit[-1]], rows[hit[0] + 1:hit[-1] + 1])
            if b['oact'] == 0 and a['oact'] != 0]


def free_spans(r, tag='w'):
    """Screen frames side 2 spends in action 0 between the first hit and the last."""
    rows = [(v, d) for v, _, d in r.watches.get(tag, [])]
    hit = [i for i in range(1, len(rows)) if rows[i][1]['hp'] < rows[i - 1][1]['hp']]
    if len(hit) < 2:
        return None
    spans, start = [], None
    for v, d in rows[hit[0]:hit[-1] + 1]:
        if d['oact'] == 0 and start is None:
            start = v
        elif d['oact'] != 0 and start is not None:
            spans.append(v - start)
            start = None
    return spans


for _how in DASHES:
    for _at in ('stop', 0, 3):
        for _lk in (0, 3, 6):
            @test('ground_normal_weights', f'probe wolverine cancel {_how} at {_at} lk {_lk}',
                  p1='wolverine+ken+akuma', features=[], timeout=900)
            def _(s, how=_how, at=_at, lk=_lk):
                s.close_in(60)
                s.watch('w', hp=s.pt[1].health, oact=s.pt[1].act, act=s.pt[0].act, cc=s.pt[0].combo_cnt,
                        x=s.dist())
                for k in range(4):
                    s.p1.press('LK', frames=2)
                    until_hit(s, f'rep {k}: LK')
                    s.wait(2)
                    s.p1.press('LK', frames=2)                   # s.MK
                    until_hit(s, f'rep {k}: MK')
                    if at != 'stop':                             # in the hitstop, or after it
                        s.until(f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
                        s.wait(at)
                    s.p1.seq(DASHES[how])
                    s.wait(lk)
                s.wait(40)
                s.unwatch('w')
                s.check('probe', lambda r: r.true(True, 'combo', '-', {
                    'max combo': max(r.values('w', 'cc') or [0]), 'hits': len(r.drops('w', 'hp')),
                    'free spans': free_spans(r), 'acts': sorted(set(r.values('w', 'act')))}))


def advantage(r, tag='w'):
    """(Wolverine's first free frame, side 2's) after the last hit, in screen frames."""
    rows = [(v, d) for v, _, d in r.watches.get(tag, [])]
    hit = [i for i in range(1, len(rows)) if rows[i][1]['hp'] < rows[i - 1][1]['hp']]
    if not hit:
        return None
    last = rows[hit[-1]:]
    me = next((v for v, d in last if d['act'] <= 1), None)
    op = next((v for v, d in last if d['oact'] == 0), None)
    return {'me free': me and me - last[0][0], 'side 2 free': op and op - last[0][0],
            'advantage': (op - me) if me and op else None}


for _name, _seq in (('LK', ['LK']), ('LK MK', ['LK', 'LK']), ('LP', ['LP']), ('LP MP', ['LP', 'LP']),
                    ('cr.LK', ['2LK']), ('LK LP', ['LK', 'LP'])):
    @test('ground_normal_weights', f'probe wolverine advantage {_name}', p1='wolverine+ken+akuma',
          features=[], timeout=600)
    def _(s, sq=_seq):
        s.close_in(60)
        s.watch('w', hp=s.pt[1].health, oact=s.pt[1].act, act=s.pt[0].act, hs=s.pt[1].hitstop)
        for i, b in enumerate(sq):
            d = 2 if b.startswith('2') else 5
            s.p1.press(b.lstrip('2'), frames=2, d=d)
            until_hit(s, f'hit {i}')
            s.until(f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
            s.wait(1)
        s.wait(60)
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'frames', '-', advantage(r)))


# --- probe: the same under Berserker Charge (41236 + LK+HK, a bar: +0x200 = 1) ---
def berserker(s):
    s.meter(0, bars=3)
    s.close_in(60)
    s.p1.seq([(4, [], 3), (1, [], 3), (2, [], 3), (3, [], 3), (6, [], 3), (6, ['LK', 'HK'], 4),
              (5, [], 1)])                           # Berserker Charge (41236 + LK+HK)
    s.until(f'{s.pt[0].speed_up}==1', 120, 'sped up (+0x200)')
    s.until(f'{s.pt[0].act}<=1', 200, 'free, sped up')
    s.close_in(60)


for _name, _seq in (('LK', ['LK']), ('LK MK', ['LK', 'LK']), ('LP', ['LP'])):
    @test('ground_normal_weights', f'probe wolverine berserker advantage {_name}', p1='wolverine+ken+akuma',
          features=[], timeout=900)
    def _(s, sq=_seq):
        berserker(s)
        s.watch('w', hp=s.pt[1].health, oact=s.pt[1].act, act=s.pt[0].act, hs=s.pt[1].hitstop,
                su=s.pt[0].speed_up)
        for i, b in enumerate(sq):
            s.p1.press(b, frames=2)
            until_hit(s, f'hit {i}')
            s.until(f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
            s.wait(1)
        s.wait(60)
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'frames', '-', (advantage(r), sorted(set(r.values('w', 'su'))))))


for _lk in (0, 2, 4):
  for _bc in (True, False):
    @test('ground_normal_weights', f'probe wolverine {"berserker" if _bc else "plain"} loop lk {_lk}',
          p1='wolverine+ken+akuma', features=[], timeout=1500)
    def _(s, lk=_lk, bc=_bc):
        if bc:
            berserker(s)
        else:
            s.close_in(60)
        s.watch('w', hp=s.pt[1].health, oact=s.pt[1].act, act=s.pt[0].act, cc=s.pt[0].combo_cnt,
                su=s.pt[0].speed_up)
        s.mark('go')
        for k in range(5):
            s.p1.press('LK', frames=2)
            s.until(f'{s.pt[1].hitstop}>0 or VBL()-MARKS.go>99999', 30, f'rep {k}: LK')
            s.until(f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
            s.wait(1)
            s.p1.press('LK', frames=2)
            s.until(f'{s.pt[1].hitstop}>0', 30, f'rep {k}: MK')
            s.until(f'{s.pt[0].act}<=1', 60, f'rep {k}: free')
            s.p1.seq([(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)])
            s.wait(lk)
        s.wait(40)
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'combo', '-', {
            'max combo': max(r.values('w', 'cc') or [0]), 'free spans': free_spans(r),
            'speed': sorted(set(r.values('w', 'su')))}))


for _m in ('214', '236', '623', '421'):
    for _b in (('LK', 'HK'), ('LP', 'HP')):
        @test('ground_normal_weights', f'probe wolverine speedup input {_m} {"+".join(_b)}',
              p1='wolverine+ken+akuma', features=[], timeout=600)
        def _(s, m=_m, b=_b):
            s.meter(0, bars=3)
            s.close_in(150)
            s.watch('w', su=s.pt[0].speed_up, t=s.pt[0].field(0x3EA, 'u16'), act=s.pt[0].act)
            s.p1.motion(m, *b)
            s.wait(300)
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'speed', '-', {
                'su': sorted(set(r.values('w', 'su'))), 'timer max': max(r.values('w', 't') or [0]),
                'acts': sorted(set(r.values('w', 'act')))[:10]}))


for _step in (1, 3, 4):
    for _split in (False, True):
        @test('ground_normal_weights', f'probe wolverine 214kk step {_step} split {_split}',
              p1='wolverine+ken+akuma', features=[], timeout=600)
        def _(s, step=_step, split=_split):
            s.meter(0, bars=3)
            s.close_in(150)
            s.watch('w', su=s.pt[0].speed_up, t=s.pt[0].field(0x3EA, 'u16'), act=s.pt[0].act)
            e = [(2, [], step), (1, [], step), (4, [], step)]
            e += [(4, ['LK'], 1), (4, ['LK', 'HK'], 3)] if split else [(4, ['LK', 'HK'], 3)]
            s.p1.seq(e + [(5, [], 1)])
            s.wait(300)
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'speed', '-', {
                'su': sorted(set(r.values('w', 'su'))), 'timer max': max(r.values('w', 't') or [0]),
                'acts': sorted(set(r.values('w', 'act')))[:10]}))


@test('ground_normal_weights', 'probe wolverine berserker bytes', p1='wolverine+ken+akuma', features=[],
      timeout=900)
def _(s):
    s.meter(0, bars=3)
    s.close_in(150)
    offs = list(range(0x1F0, 0x210)) + list(range(0x3E0, 0x3F0))
    def snap(tag):
        s.snap(tag, **{f'o{o:03X}': s.pt[0].field(o) for o in offs}, act=s.pt[0].act, bars=s.bars(0))
    snap('a')
    s.p1.motion('236', 'LK', 'HK')
    s.wait(20)
    s.shot('flash')
    s.wait(40)
    snap('b')
    s.shot('after')
    s.wait(90)
    snap('c')
    s.wait(150)
    snap('d')
    def diff(r):
        out = {}
        for k in [f'o{o:03X}' for o in offs] + ['act', 'bars']:
            v = [r.get(f'{t}.{k}') for t in 'abcd']
            if len(set(v)) > 1:
                out[k] = v
        return out
    s.check('probe', lambda r: r.true(True, 'bytes', '-', diff(r)))


for _m in ('214', '412', '41236', '63214', '22'):
    @test('ground_normal_weights', f'probe wolverine hyper input {_m}', p1='wolverine+ken+akuma', features=[],
          timeout=600)
    def _(s, m=_m):
        s.meter(0, bars=3)
        s.place(-300.0, 300.0)
        s.wait(10)
        s.snap('a', bars=s.bars(0))
        s.p1.seq([(int(c), [], 3) for c in m] + [(int(m[-1]), ['LK', 'HK'], 4), (5, [], 1)])
        s.wait(30)
        s.shot('h')
        s.wait(90)
        s.snap('b', bars=s.bars(0), f=s.pt[0].field(0x1FE), su=s.pt[0].speed_up)
        s.check('probe', lambda r: r.true(True, 'bars', '-', (r['a.bars'], r['b.bars'], r['b.f'], r['b.su'])))


for _at in (9, 10, 11, 12, 13):
    for _lk in (0, 1):
        @test('ground_normal_weights', f'probe wolverine berserker early dash {_at} lk {_lk}',
              p1='wolverine+ken+akuma', features=[], timeout=3000)
        def _(s, at=_at, lk=_lk):
            berserker(s)
            s.watch('w', hp=s.pt[1].health, oact=s.pt[1].act, act=s.pt[0].act, cc=s.pt[0].combo_cnt,
                    su=s.pt[0].speed_up, stun=s.pt[1].stun, dz=s.pt[1].dizzy)
            for k in range(16):
                s.p1.press('LK', frames=2)
                soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: LK')
                soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
                s.wait(1)
                s.p1.press('LK', frames=2)
                soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: MK')
                s.wait(at)                               # from the MK's hit: the dash's first tap
                s.p1.seq([(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)])
                s.wait(lk)
            s.wait(40)
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'combo', '-', {
                'max combo': max(r.values('w', 'cc') or [0]), 'free spans': free_spans(r),
                'hits': len(r.drops('w', 'hp')), 'drops at': [a['cc'] for a, b in zip(
                    [d for _, _, d in r.watches['w']], [d for _, _, d in r.watches['w']][1:]) if b['cc'] < a['cc']],
                'dizzy': dizzy_at(r)[0], 'sped': sorted(set(r.values('w', 'su')))}))


for _ld in (5, 2):
    for _dd in (0, 3):
        for _lw in (1, 3):
            @test('infinite_rework', f'probe magneto opener lkdir {_ld} dash {_dd} lkwait {_lw}',
                  p1='magneto+ken+akuma', features=[], timeout=900)
            def _(s, ld=_ld, dd=_dd, lw=_lw):
                s.close_in(60)
                s.watch('w', hp=s.pt[1].health, cc=s.pt[0].combo_cnt, y=s.pt[0].y, oy=s.pt[1].y,
                        act=s.pt[0].act, oact=s.pt[1].act, x=s.dist())
                s.p1.seq([(2, ['HP'], 2)])                       # cr.HP
                soft(s, f'{s.pt[1].hitstop}>0', 30, 'cr.HP hits')
                s.wait(6)
                s.p1.seq([(8, [], 3), (5, [], 1)])               # super jump
                soft(s, f'{s.pt[0].y}>40', 30, 'up')
                s.p1.seq([(5, ['HK'], 2)])
                soft(s, f'{s.pt[1].hitstop}>0', 30, 'sj.HK hits')
                soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
                s.wait(dd)
                s.p1.seq([(3, ['LP', 'HP'], 2), (5, [], 1)])     # air dash down-forward
                s.wait(lw)
                s.p1.seq([(ld, ['LK'], 2), (5, [], 1)])
                soft(s, f'{s.pt[1].hitstop}>0', 30, 'LK hits')
                soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
                s.wait(2)
                s.p1.seq([(ld, ['LK'], 2), (5, [], 1)])
                soft(s, f'{s.pt[0].y}<=0.01', 120, 'landed')
                s.wait(30)
                s.unwatch('w')
                s.check('probe', lambda r: r.true(True, 'opener', '-', {
                    'max combo': max(r.values('w', 'cc') or [0]), 'hits': len(r.drops('w', 'hp')),
                    'acts': sorted(set(r.values('w', 'act')))}))


def mag_opener(s, lw=1):
    s.close_in(60)
    s.p1.seq([(2, ['HP'], 2)])                       # cr.HP
    soft(s, f'{s.pt[1].hitstop}>0', 30, 'cr.HP hits')
    s.wait(6)
    s.p1.seq([(8, [], 3), (5, [], 1)])               # super jump
    soft(s, f'{s.pt[0].y}>40', 30, 'up')
    s.p1.seq([(5, ['HK'], 2)])
    soft(s, f'{s.pt[1].hitstop}>0', 30, 'sj.HK hits')
    soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
    s.p1.seq([(3, ['LP', 'HP'], 2), (5, [], 1)])     # air dash down-forward at once
    s.wait(lw)
    s.p1.seq([(2, ['LK'], 2), (5, [], 1)])           # d+LK
    soft(s, f'{s.pt[1].hitstop}>0', 30, 'LK hits')
    soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
    s.wait(2)
    s.p1.seq([(2, ['LK'], 2), (5, [], 1)])           # MK


for _pre in (True, False):
    for _r in (30, 70, 110):
        @test('infinite_rework', f'probe magneto rep1 pre {_pre} rise {_r}', p1='magneto+ken+akuma',
              features=[], timeout=900)
        def _(s, pre=_pre, rr=_r):
            s.watch('w', hp=s.pt[1].health, cc=s.pt[0].combo_cnt, y=s.pt[0].y, oy=s.pt[1].y,
                    act=s.pt[0].act, oact=s.pt[1].act, x=s.dist())
            mag_opener(s)
            if pre:
                soft(s, f'{s.pt[0].y}<25', 120, 'nearly down')
                s.p1.seq([(2, [], 1)], wait=False)
                soft(s, f'{s.pt[0].y}<=0.01', 60, 'landed')
                s.p1.seq([(2, [], 1), (9, [], 3), (5, [], 1)])
            else:
                soft(s, f'{s.pt[0].y}<=0.01', 120, 'landed')
                soft(s, f'{s.pt[0].act}<=1', 30, 'free')
                s.p1.seq([(2, [], 2), (9, [], 3), (5, [], 1)])
            soft(s, f'{s.pt[0].y}>{s.pt[1].y}-{rr}', 60, 'up to side 2')
            s.p1.seq([(5, ['LK'], 2), (5, [], 1)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, 'rising LK hits')
            soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
            s.wait(2)
            s.p1.seq([(5, ['LK'], 2), (5, [], 1)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, 'rising MK hits')
            s.wait(60)
            s.unwatch('w')
            def info(r):
                rows = [d for _, _, d in r.watches.get('w', [])]
                land = next((d for d in rows if d['y'] <= 0.01 and d['act'] != 0), None)
                return {'max combo': max(r.values('w', 'cc') or [0]), 'hits': len(r.drops('w', 'hp')),
                        'side 2 y at landing': land and round(land['oy']), 'free spans': free_spans(r)}
            s.check('probe', lambda r: r.true(True, 'rep 1', '-', info(r)))


@test('infinite_rework', 'probe magneto after opener', p1='magneto+ken+akuma', features=[], timeout=900)
def _(s):
    s.watch('w', hp=s.pt[1].health, y=s.pt[0].y, oy=s.pt[1].y, act=s.pt[0].act, oact=s.pt[1].act,
            x=s.dist())
    mag_opener(s)
    s.wait(90)
    s.unwatch('w')
    def tl(r):
        rows = [(v, d) for v, _, d in r.watches.get('w', [])]
        hit = [i for i in range(1, len(rows)) if rows[i][1]['hp'] < rows[i - 1][1]['hp']]
        v0 = rows[hit[-1]][0]
        out = []
        for v, d in rows[hit[-1]:]:
            if v - v0 > 80:
                break
            out.append((v - v0, round(d['y']), round(d['oy']), d['act'], d['oact'], round(d['x'])))
        return out[::3]
    s.check('probe', lambda r: r.true(True, 'timeline (frame, y, side 2 y, act, side 2 act, apart)', '-', tl(r)))


def land_adv(r):
    """After the last hit: Magneto's height then, frames to his first free frame on the
    ground, frames to side 2's first free action, and their difference."""
    rows = [(v, d) for v, _, d in r.watches.get('w', [])]
    hit = [i for i in range(1, len(rows)) if rows[i][1]['hp'] < rows[i - 1][1]['hp']]
    if not hit:
        return None
    v0, d0 = rows[hit[-1]]
    me = next((v - v0 for v, d in rows[hit[-1]:] if d['y'] <= 0.01 and d['act'] <= 1), None)
    op = next((v - v0 for v, d in rows[hit[-1]:] if d['oact'] not in (32,)), None)
    return {'hits': len(hit), 'y at last hit': round(d0['y']), 'me free': me, 'side 2 out of hitstun': op,
            'margin': (op - me) if me is not None and op is not None else None}


for _hk in (0, 4, 8):
    for _lw in (1, 5, 9):
        @test('infinite_rework', f'probe magneto low hk {_hk} lkwait {_lw}', p1='magneto+ken+akuma',
              features=[], timeout=900)
        def _(s, hk=_hk, lw=_lw):
            s.watch('w', hp=s.pt[1].health, y=s.pt[0].y, oy=s.pt[1].y, act=s.pt[0].act, oact=s.pt[1].act)
            s.close_in(60)
            s.p1.seq([(2, ['HP'], 2)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, 'cr.HP hits')
            s.wait(6)
            s.p1.seq([(8, [], 3), (5, [], 1)])
            soft(s, f'{s.pt[0].y}>40', 30, 'up')
            s.p1.seq([(5, ['HK'], 2)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, 'sj.HK hits')
            soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
            s.wait(hk)
            s.p1.seq([(3, ['LP', 'HP'], 2), (5, [], 1)])
            s.wait(lw)
            s.p1.seq([(2, ['LK'], 2), (5, [], 1)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, 'LK hits')
            soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
            s.wait(2)
            s.p1.seq([(2, ['LK'], 2), (5, [], 1)])
            s.wait(90)
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'landing', '-', land_adv(r)))


for _sj in (0, 2, 4, 6):
    for _how in ('29', '8'):
        @test('infinite_rework', f'probe magneto landing sj {_sj} {_how}', p1='magneto+ken+akuma',
              features=[], timeout=900)
        def _(s, sj=_sj, how=_how):
            s.watch('w', hp=s.pt[1].health, y=s.pt[0].y, oy=s.pt[1].y, act=s.pt[0].act, oact=s.pt[1].act,
                    cc=s.pt[0].combo_cnt)
            s.close_in(60)
            s.p1.seq([(2, ['HP'], 2)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, 'cr.HP hits')
            s.wait(6)
            s.p1.seq([(8, [], 3), (5, [], 1)])
            soft(s, f'{s.pt[0].y}>40', 30, 'up')
            s.p1.seq([(5, ['HK'], 2)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, 'sj.HK hits')
            soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
            s.p1.seq([(3, ['LP', 'HP'], 2), (5, [], 1)])
            s.wait(9)
            s.p1.seq([(2, ['LK'], 2), (5, [], 1)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, 'LK hits')
            soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
            s.wait(2)
            s.p1.seq([(2, ['LK'], 2), (2, [], 1)])        # MK, then hold down
            soft(s, f'{s.pt[0].y}<=0.01', 60, 'landed')
            s.wait(sj)
            s.p1.seq(([(2, [], 1)] if how == '29' else []) + [(9, [], 3), (5, [], 1)])
            s.mark('up')
            soft(s, f'{s.pt[0].y}>{s.pt[1].y}-60', 40, 'up to side 2')
            s.p1.seq([(5, ['LK'], 2), (5, [], 1)])
            s.wait(60)
            s.unwatch('w')
            def info(r):
                rows = [(v, d) for v, _, d in r.watches.get('w', [])]
                up = r.marks.get('up')
                land = next((v for v, d in rows if d['y'] <= 0.01 and d['act'] == 4), None)
                take = next((v for v, d in rows if up and v >= up[0] and d['y'] > 0.5), None)
                return {'hits': len(r.drops('w', 'hp')), 'max combo': max(r.values('w', 'cc') or [0]),
                        'landed at': land, 'took off': take and land and take - land,
                        'acts': sorted(set(r.values('w', 'act')))}
            s.check('probe', lambda r: r.true(True, 'landing jump', '-', info(r)))


def mag_corner_rom(s, reps, rise, high, far, lw=1, pre=False, dd=None, ddir=None, dl=1, near=None, low=None):
    s.p1.hold(6)                                     # side 2 into the corner
    s.until(f'{s.pt[1].x}>1240', 700, 'corner')
    s.p1.release()
    s.wait(10)
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, dz=s.pt[1].dizzy, cc=s.pt[0].combo_cnt,
            y=s.pt[0].y, oy=s.pt[1].y, x=s.dist(), act=s.pt[0].act, oact=s.pt[1].act)
    mag_opener(s, lw)
    for k in range(reps):
        if pre:                                      # down before landing, up-forward on it
            soft(s, f'{s.pt[0].y}<30', 90, f'rep {k}: nearly down')
            s.p1.seq([(2, [], 1)], wait=False)
            soft(s, f'{s.pt[0].y}<=0.01', 30, f'rep {k}: landed')
            s.p1.seq([(9, [], 3), (5, [], 1)])
        else:
            soft(s, f'{s.pt[0].y}<=0.01', 90, f'rep {k}: landed')
            s.p1.seq([(2, [], 1), (9, [], 3), (5, [], 1)])   # super jump out of the landing
        soft(s, f'{s.pt[0].y}>{s.pt[1].y}-{rise}', 50, f'rep {k}: up to side 2')
        s.p1.seq([(5, ['LK'], 2), (5, [], 1)])           # rising LK
        soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: LK')
        soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
        s.wait(2)
        s.p1.seq([(5, ['LK'], 2), (5, [], 1)])           # rising MK
        soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: MK')
        soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
        if dd is None:
            soft(s, f'{s.pt[0].y}>{s.pt[1].y}+{high}', 40, f'rep {k}: high enough')
        else:
            s.wait(dd)
        if ddir is None:
            s.p1.pick(f'{s.dist()}>{far}', [(3, ['LP', 'HP'], 2), (5, [], 1)],
                      [(2, ['LP', 'HP'], 2), (5, [], 1)], label=f'df{k}')
        else:
            s.p1.seq([(ddir, ['LP', 'HP'], 2), (5, [], 1)])
        if low is not None:                          # the d+LK once he is below this height
            soft(s, f'{s.pt[0].y}<{low}', 30, f'rep {k}: low')
        elif near is None:
            s.wait(dl)
        else:                                        # the d+LK as he comes down onto them
            soft(s, f'{s.pt[0].y}<{s.pt[1].y}+{near}', 30, f'rep {k}: near')
        s.p1.seq([(2, ['LK'], 2), (5, [], 1)])           # d+LK at once
        soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: dash LK')
        soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
        s.wait(2)
        s.p1.seq([(2, ['LK'], 2), (2, [], 1)])           # MK, holding down to land
    s.wait(90)
    s.unwatch('w')


for _r in (30, 80):
    for _h in (-40, 0, 40):
        for _far in (60, 90):
            @test('infinite_rework', f'probe magneto corner rise {_r} high {_h} far {_far}',
                  p1='magneto+ken+akuma', features=[], timeout=3000)
            def _(s, rr=_r, h=_h, far=_far):
                mag_corner_rom(s, 6, rr, h, far)
                s.check('probe', lambda r: r.true(True, 'rom', '-', rom_summary(r)))


@test('infinite_rework', 'probe magneto corner trace', p1='magneto+ken+akuma', features=[], timeout=3000)
def _(s):
    mag_corner_rom(s, 1, 30, 0, 60)
    def tl(r):
        rows = [(v, d) for v, _, d in r.watches.get('w', [])]
        hit = [i for i in range(1, len(rows)) if rows[i][1]['hp'] < rows[i - 1][1]['hp']]
        i0 = hit[3] if len(hit) > 3 else hit[-1]
        v0 = rows[i0][0]
        out = []
        for v, d in rows[i0:]:
            if v - v0 > 70:
                break
            out.append((v - v0, round(d['y']), round(d['oy']), d['act'], d['oact'], round(d['x'])))
        return out[::2]
    s.check('probe', lambda r: r.true(True, 'from the 4th hit (frame, y, side 2 y, act, side 2 act, apart)', '-', tl(r)))


for _lw in (1, 3, 5, 7):
    for _r in (60, 120, 180):
        for _pre in (False, True):
            @test('infinite_rework', f'probe magneto sweep lw {_lw} rise {_r} pre {_pre}',
                  p1='magneto+ken+akuma', features=[], timeout=3000)
            def _(s, lw=_lw, rr=_r, pre=_pre):
                mag_corner_rom(s, 3, rr, 0, 60, lw, pre)
                s.check('probe', lambda r: r.true(True, 'rom', '-', {
                    k: v for k, v in rom_summary(r).items() if k in ('max combo', 'counter lowest')}))


for _dd in (0, 3, 6, 9):
    for _dir in (2, 3):
        for _dl in (1, 4):
            @test('infinite_rework', f'probe magneto dash after {_dd} dir {_dir} lk {_dl}',
                  p1='magneto+ken+akuma', features=[], timeout=3000)
            def _(s, dd=_dd, ddir=_dir, dl=_dl):
                mag_corner_rom(s, 3, 150, 0, 60, lw=4, dd=dd, ddir=ddir, dl=dl)
                s.check('probe', lambda r: r.true(True, 'rom', '-', {
                    k: v for k, v in rom_summary(r).items() if k in ('max combo', 'counter lowest')}))


for _dd in (5, 6, 7):
    for _dl in (3, 4, 5):
        for _dir in ('2', 'p40', 'p70'):
            @test('infinite_rework', f'probe magneto fine dash {_dd} lk {_dl} dir {_dir}',
                  p1='magneto+ken+akuma', features=[], timeout=4000)
            def _(s, dd=_dd, dl=_dl, d=_dir):
                far = int(d[1:]) if d.startswith('p') else 60
                mag_corner_rom(s, 4, 150, 0, far, lw=4, dd=dd, ddir=None if d.startswith('p') else int(d), dl=dl)
                s.check('probe', lambda r: r.true(True, 'rom', '-', {
                    k: v for k, v in rom_summary(r).items() if k in ('max combo', 'counter lowest', 'dashes')}))


for _h in (20, 50, 80):
    for _n in (40, 70, 100):
        for _far in (40, 70):
            @test('infinite_rework', f'probe magneto state high {_h} near {_n} far {_far}',
                  p1='magneto+ken+akuma', features=[], timeout=5000)
            def _(s, h=_h, n=_n, far=_far):
                mag_corner_rom(s, 6, 150, h, far, lw=4, near=n)
                s.check('probe', lambda r: r.true(True, 'rom', '-', {
                    k: v for k, v in rom_summary(r).items() if k in ('max combo', 'counter lowest', 'dashes')}))


def trace_from(r, n, span=80):
    rows = [(v, d) for v, _, d in r.watches.get('w', [])]
    hit = [i for i in range(1, len(rows)) if rows[i][1]['hp'] < rows[i - 1][1]['hp']]
    i0 = hit[min(n, len(hit) - 1)]
    v0 = rows[i0][0]
    return [(v - v0, round(d['y']), round(d['oy']), d['act'], d['oact'], round(d['x']), d['cc'])
            for v, d in rows[i0:] if v - v0 <= span][::2], [rows[i][0] - v0 for i in hit[n:]]


@test('infinite_rework', 'probe magneto trace rep 3', p1='magneto+ken+akuma', features=[], timeout=5000)
def _(s):
    mag_corner_rom(s, 4, 150, 80, 70, lw=4, near=70)
    s.check('probe', lambda r: r.true(True, '(frame, y, side 2 y, act, side 2 act, apart, combo)', '-',
                                      trace_from(r, 11)))


for _r in (100, 150, 200):
    for _h in (60, 80, 110):
        for _z in (None, 150, 100):
            @test('infinite_rework', f'probe magneto abs rise {_r} high {_h} low {_z}',
                  p1='magneto+ken+akuma', features=[], timeout=5000)
            def _(s, rr=_r, h=_h, z=_z):
                mag_corner_rom(s, 6, rr, h, 70, lw=4, low=z)
                s.check('probe', lambda r: r.true(True, 'rom', '-', {
                    k: v for k, v in rom_summary(r).items() if k in ('max combo', 'counter lowest')}))


# --- Iron Man meets the incoming character (incoming_super_jump) --------------------
# The user's route: corner, snapback (the point leaves, the next comes in from the
# top), an early jump and j.u+HP late in it; if it is blocked, his jumping loop:
# jump forward, j.LP, j.LK, j.MP, j.u+HP, land, repeat. The incoming character
# comes in with a normal jump on the original (one block in the air) and a super
# jump with the fix.
IRON_NEAR = [None]
IRON_CHAIN = [False]


def iron_loop_rep(s, k, gap):
    if IRON_NEAR[0] is None:
        s.p1.seq([(9, [], 3), (5, [], 1)])               # jump forward
    else:                                                # forward, or straight up when close
        s.p1.pick(f'math.abs({s.pt[0].x}-{s.c[3].x})>{IRON_NEAR[0]}', [(9, [], 3), (5, [], 1)],
                  [(8, [], 3), (5, [], 1)], label=f'jump{k}')
    soft(s, f'{s.pt[0].y}>20', 20, f'rep {k}: up')
    for i, (d, b) in enumerate(((5, 'LP'), (5, 'LK'), (5, 'LP'), (8, 'HP'))):
        s.p1.seq([(d, [b], 2), (5, [], 1)])
        if IRON_CHAIN[0]:                                # the next attack once this one touches
            soft(s, f'{s.c[3].hitstop}>0', 16, f'rep {k}: touch {i}')
            soft(s, f'{s.c[3].hitstop}==0', 20, 'stop over')
        s.wait(gap)
    soft(s, f'{s.pt[0].y}<=0.01', 90, f'rep {k}: landed')


def iron_incoming(s, trig, uhp, gap, reps=3, after_snap=None):
    s.p1.hold(6)                                         # side 2 into the corner
    s.until(f'{s.pt[1].x}>1240', 700, 'corner')
    s.p1.release()
    s.wait(10)
    s.watch('w', act=s.c[3].act, y=s.c[3].y, hp=s.c[3].health, be=s.c[3].be, me=s.pt[0].act,
            my=s.pt[0].y, sj=s.c[3].sjump, x=f'math.abs({s.pt[0].x}-{s.c[3].x})', hs=s.c[3].hitstop,
            cc=s.pt[0].combo_cnt)
    s.p1.motion('236', 'A1')                             # snapback: Ken is forced in
    s.until(f'{s.pt[1].act}~=0', 60, 'snapped')
    s.p2.hold(4)                                         # side 2 guards from here on
    if after_snap is None:
        soft(s, f'{s.c[3].be}==1 and {s.c[3].y}>0 and {s.c[3].y}<{trig}', 200, 'Ken coming down')
    else:
        s.wait(after_snap)
    s.p1.seq([(8, [], 3), (5, [], 1)])                   # an early jump
    soft(s, f'{s.pt[0].y}>20', 20, 'up')
    s.wait(uhp)                                          # late in the jump
    s.p1.seq([(8, ['HP'], 2), (5, [], 1)])               # j.u+HP
    soft(s, f'{s.pt[0].y}<=0.01', 90, 'landed')
    for k in range(reps):
        iron_loop_rep(s, k, gap)
    s.wait(40)
    s.p2.release()
    s.unwatch('w')


def ken_summary(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    blocks = sum(1 for a, b in zip(rows, rows[1:]) if b['act'] == 0x13 and a['act'] != 0x13)
    hit = next((i for i, (a, b) in enumerate(zip(rows, rows[1:])) if b['hp'] < a['hp']), None)
    return {'air blocks': blocks, 'hit': hit is not None,
            'hit in the air': hit is not None and rows[hit + 1]['y'] > 0.5,
            'came in with': sorted(set(d['act'] for d in rows if d['act'] in (3, 0x0E))),
            'acts': sorted(set(d['act'] for d in rows))[:14]}


for _t in (420, 300):
    for _u in (10, 20):
        for _g in (3, 5):
            @test('incoming_super_jump', f'probe iron incoming trig {_t} uhp {_u} gap {_g}',
                  p1='iron_man+ken+akuma', original=True, timeout=2400)
            def _(s, t=_t, u=_u, g=_g):
                iron_incoming(s, t, u, g)
                s.check('probe', lambda r: r.true(True, 'Ken', '-', ken_summary(r)))


@test('incoming_super_jump', 'probe iron incoming trace', p1='iron_man+ken+akuma', original=True, timeout=2400)
def _(s):
    iron_incoming(s, 420, 10, 3, reps=1)
    def tl(r):
        rows = [(v, d) for v, _, d in r.watches.get('w', [])]
        i0 = next(i for i, (v, d) in enumerate(rows) if d['be'] == 1 and d['y'] > 0)
        v0 = rows[i0][0]
        return [(v - v0, round(d['y']), d['act'], round(d['my']), d['me'], round(d['x'])) for v, d in rows[i0:]
                if v - v0 <= 120][::3]
    s.check('probe', lambda r: r.true(True, '(frame, Ken y, Ken act, Iron y, Iron act, apart)', '-', tl(r)))


for _a in (0, 10, 20, 30, 40, 50):
    for _u in (6, 14):
        @test('incoming_super_jump', f'probe iron snap jump {_a} uhp {_u}', p1='iron_man+ken+akuma',
              original=True, timeout=2400)
        def _(s, a=_a, u=_u):
            iron_incoming(s, 0, u, 3, reps=2, after_snap=a)
            s.check('probe', lambda r: r.true(True, 'Ken', '-', ken_summary(r)))


for _a in (36, 38, 40, 42, 44):
    for _u in (12, 14, 16):
        @test('incoming_super_jump', f'probe iron near {_a} uhp {_u}', p1='iron_man+ken+akuma',
              original=True, timeout=2400)
        def _(s, a=_a, u=_u):
            iron_incoming(s, 0, u, 3, reps=2, after_snap=a)
            s.check('probe', lambda r: r.true(True, 'Ken', '-', {k: v for k, v in ken_summary(r).items()
                                                                if k in ('air blocks', 'hit in the air')}))


# Measured: Ken comes in falling from y 411 and lands 18 frames later (both builds).
# Iron Man's jump 38-44 screen frames after the snapback, j.u+HP 14-16 frames into
# it, meets him in the air: on the original Ken blocks once in the air and the
# next attack hits him there; with the fix he blocks again and is never hit.
IRON_SNAP_JUMP, IRON_UHP = 42, 14


for _f in ([], ['throw_tech_super_jump'], ['unfly_refill'], ['throw_tech_super_jump', 'unfly_refill']):
    @test('throw_tech_super_jump', f'probe sentinel launcher sj {"+".join(_f) or "original"}',
          p1='sentinel+ken+akuma', features=_f, timeout=1500)
    def _(s):
        s.p1.hold(6)
        s.until(f'{s.pt[1].x}>1240', 700, 'corner')
        s.p1.release()
        s.wait(10)
        s.watch('w', a1=s.pt[0].act, y1=s.pt[0].y, hp=s.pt[1].health, a2=s.pt[1].act, sj=s.pt[0].sjump)
        s.p1.seq([(5, ['HK'], 2)])
        soft(s, f'{s.pt[1].hitstop}>0', 30, 's.HK hits')
        s.wait(6)
        s.p1.seq([(8, [], 3), (5, [], 1)])
        s.wait(60)
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'sentinel', '-', {
            'hit': bool(r.drops('w', 'hp')), 'acts': sorted(set(r.values('w', 'a1'))),
            'max y': round(max(r.values('w', 'y1') or [0])), 'sj': sorted(set(r.values('w', 'sj')))}))


for _f in ([], ['throw_tech_super_jump']):
    for _who, _launch in (('ryu', (3, 'HP')), ('magneto', (2, 'HP')), ('ryu_neutral', None)):
        @test('throw_tech_super_jump', f'probe sj cancel {_who} {"+".join(_f) or "original"}',
              p1=f'{_who.split("_")[0]}+ken+akuma', features=_f, timeout=900)
        def _(s, launch=_launch):
            s.close_in(70)
            s.watch('w', a1=s.pt[0].act, y1=s.pt[0].y, hp=s.pt[1].health)
            if launch:
                s.p1.seq([(launch[0], [launch[1]], 2)])
                soft(s, f'{s.pt[1].hitstop}>0', 30, 'launcher hits')
                s.wait(6)
                s.p1.seq([(8, [], 3), (5, [], 1)])
            else:
                s.p1.seq([(2, [], 3), (8, [], 3), (5, [], 1)])
            s.wait(60)
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'jump', '-', {
                'hit': bool(r.drops('w', 'hp')), 'acts': sorted(set(r.values('w', 'a1'))),
                'max y': round(max(r.values('w', 'y1') or [0]))}))


for _f in ([], ['throw_tech_super_jump']):
    for _case in ('neutral', 'hk mid', 'hk corner', 'hk whiff'):
        @test('throw_tech_super_jump', f'probe sentinel sj {_case} {"+".join(_f) or "original"}',
              p1='sentinel+ken+akuma', features=_f, timeout=1500)
        def _(s, case=_case):
            if case == 'hk corner':
                s.p1.hold(6)
                s.until(f'{s.pt[1].x}>1240', 700, 'corner')
                s.p1.release()
                s.wait(10)
            elif case == 'hk whiff':
                s.place(-300.0, 300.0)
                s.wait(10)
            else:
                s.close_in(70)
            s.watch('w', a1=s.pt[0].act, y1=s.pt[0].y, hp=s.pt[1].health, a2=s.pt[1].act)
            if case == 'neutral':
                s.p1.seq([(2, [], 3), (8, [], 3), (5, [], 1)])
            else:
                s.p1.seq([(5, ['HK'], 2)])
                if case == 'hk whiff':
                    s.wait(8)
                else:
                    soft(s, f'{s.pt[1].hitstop}>0', 30, 's.HK hits')
                    s.wait(6)
                s.p1.seq([(8, [], 3), (5, [], 1)])
            s.wait(60)
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'sentinel', '-', {
                'hit': bool(r.drops('w', 'hp')), 'acts': sorted(set(r.values('w', 'a1'))),
                'side 2': sorted(set(r.values('w', 'a2'))), 'max y': round(max(r.values('w', 'y1') or [0]))}))


for _f in ([], ['throw_tech_super_jump']):
    for _gap in (60, 100):
        @test('throw_tech_super_jump', f'probe sentinel launch mid {_gap} {"+".join(_f) or "original"}',
              p1='sentinel+ken+akuma', features=_f, timeout=900)
        def _(s, gap=_gap):
            s.place(-gap / 2, gap / 2)
            s.wait(10)
            s.watch('w', a1=s.pt[0].act, y1=s.pt[0].y, hp=s.pt[1].health, a2=s.pt[1].act,
                    sj2=s.pt[1].field(0x1FC), sj1=s.pt[0].field(0x1FC))
            s.p1.seq([(5, ['HK'], 2)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, 's.HK hits')
            s.wait(6)
            s.p1.seq([(8, [], 3), (5, [], 1)])
            s.wait(60)
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'sentinel', '-', {
                'hit': bool(r.drops('w', 'hp')), 'acts': sorted(set(r.values('w', 'a1'))),
                'max y': round(max(r.values('w', 'y1') or [0])),
                'side 2 +0x1FC': sorted(set(r.values('w', 'sj2'))), 'own +0x1FC': sorted(set(r.values('w', 'sj1')))}))


def tech_trace(r, every=3):
    rows = [(v, d) for v, _, d in r.watches.get('w', [])]
    i0 = next((i for i, (v, d) in enumerate(rows) if d['a2'] == 27 or d['a1'] == 27), 0)
    v0 = rows[i0][0]
    out = []
    for j, (v, d) in enumerate(rows[i0:], i0):
        hit = j > 0 and d['hp'] < rows[j - 1][1]['hp']
        if hit or (v - v0) % every == 0:
            out.append((v - v0, d['a1'], d['a2'], round(d['y1']), round(d['y2']), d['fly'], 'HIT' if hit else ''))
    return out


@test('throw_tech_super_jump', 'probe sentinel tech trace', p1='sentinel+ken+akuma',
      features=['throw_tech_super_jump', 'unfly_refill'], original=True, timeout=1500)
def _(s):
    sentinel_tech(s, 6, 0, 0)
    s.check('probe', lambda r: r.true(True, '(frame, a1, a2, y1, y2, fly, hit)', '-', tech_trace(r)))


for _lw in (2, 5, 8, 12):
    for _uw in (0, 8):
        @test('throw_tech_super_jump', f'probe sentinel second lk {_lw} unfly {_uw}', p1='sentinel+ken+akuma',
              features=['throw_tech_super_jump', 'unfly_refill'], original=True, timeout=1500)
        def _(s, lw=_lw, uw=_uw):
            sentinel_tech(s, 6, 0, uw, lk_wait=lw)
            s.check('probe', lambda r: r.true(True, '(frame, a1, a2, y1, y2, fly, hit)', '-',
                                              [x for x in tech_trace(r, 6) if x[0] <= 40]))


for _lw in (2, 6):
    for _uw in (0, 6):
        @test('throw_tech_super_jump', f'probe sentinel in jump lk {_lw} unfly {_uw}', p1='sentinel+ken+akuma',
              features=['throw_tech_super_jump', 'unfly_refill'], original=True, timeout=1500)
        def _(s, lw=_lw, uw=_uw):
            sentinel_tech(s, 6, 0, uw, lk_wait=lw, in_jump=True)
            s.check('probe', lambda r: r.true(True, '(frame, a1, a2, y1, y2, fly, hit)', '-',
                                              [x for x in tech_trace(r, 3) if 12 <= x[0] <= 54]))


@test('throw_tech_super_jump', 'probe sentinel frame trace', p1='sentinel+ken+akuma',
      features=['throw_tech_super_jump', 'unfly_refill'], original=True, timeout=1500)
def _(s):
    sentinel_tech(s, 6, 0, 6, lk_wait=2, in_jump=True)

    def tl(r):
        rows = [(v, d) for v, _, d in r.watches.get('w', [])]
        i0 = next((i for i, (v, d) in enumerate(rows) if d['a2'] == 27 or d['a1'] == 27), 0)
        v0 = rows[i0][0]
        return [(v - v0, d['a1'], d['a2'], round(d['y1']), round(d['y2']), d['fly'], d['hp'], d['hs'])
                for v, d in rows[i0:] if v - v0 <= 45]
    s.check('probe', lambda r: r.true(True, '(f, a1, a2, y1, y2, fly, hp, hitstop)', '-', tl(r)))
    s.check('marks', lambda r: r.true(True, 'notes', '-', [n for n in r.notes][-12:]))


def contacts(r):
    """(frame, side 2 action, hp lost) for each frame side 2's hitstop starts, after the tech."""
    rows = [(v, d) for v, _, d in r.watches.get('w', [])]
    i0 = next((i for i, (v, d) in enumerate(rows) if d['a2'] == 27 or d['a1'] == 27), 0)
    v0 = rows[i0][0]
    return [(v - v0, rows[j - 1][1]['a2'], d['a2'], rows[j - 1][1]['hp'] - d['hp'])
            for j, (v, d) in enumerate(rows[i0:], i0) if j and d['hs'] > 0 and rows[j - 1][1]['hs'] == 0]


for _re in (60, 110, 160):
    for _uw in (0, 4):
        for _lw in (0, 4):
            @test('throw_tech_super_jump', f'probe sentinel reach {_re} unfly {_uw} lk {_lw}',
                  p1='sentinel+ken+akuma', features=['throw_tech_super_jump', 'unfly_refill'],
                  original=True, timeout=1500)
            def _(s, re=_re, uw=_uw, lw=_lw):
                sentinel_tech(s, 6, 0, uw, lk_wait=lw, in_jump=True, reach=re)
                s.check('probe', lambda r: r.true(True, '(frame, a2 before, a2, hp lost)', '-', contacts(r)))


@test('throw_tech_super_jump', 'probe sentinel reach trace', p1='sentinel+ken+akuma',
      features=['throw_tech_super_jump', 'unfly_refill'], original=True, timeout=1500)
def _(s):
    sentinel_tech(s, 6, 0, 0, lk_wait=0, in_jump=True, reach=160)

    def tl(r):
        rows = [(v, d) for v, _, d in r.watches.get('w', [])]
        i0 = next((i for i, (v, d) in enumerate(rows) if d['a2'] == 27 or d['a1'] == 27), 0)
        v0 = rows[i0][0]
        return [(v - v0, d['a1'], d['a2'], round(d['y1']), round(d['y2']), round(d['x']), d['fly'], d['hs'])
                for v, d in rows[i0:] if 26 <= v - v0 <= 80 and (v - v0) % 2 == 0]
    s.check('probe', lambda r: r.true(True, '(f, a1, a2, y1, y2, apart, fly, hitstop)', '-', tl(r)))


for _ch in (6, 9, 3):
    for _ne in (None, 120):
        for _lw in (0, 4):
            @test('throw_tech_super_jump', f'probe sentinel chase {_ch} near {_ne} lk {_lw}',
                  p1='sentinel+ken+akuma', features=['throw_tech_super_jump', 'unfly_refill'],
                  original=True, timeout=1500)
            def _(s, ch=_ch, ne=_ne, lw=_lw):
                sentinel_tech(s, 6, 0, 0, lk_wait=lw, in_jump=True, reach=160, chase=ch, near=ne)
                s.check('probe', lambda r: r.true(True, '(frame, a2 before, a2, hp lost)', '-', contacts(r)))


for _pu in ('LP+HP', 'LK+HK', 'LP+LK'):
    for _lw in (0, 4, 8, 12):
        @test('throw_tech_super_jump', f'probe sentinel push {_pu} lk {_lw}',
              p1='sentinel+ken+akuma', features=['throw_tech_super_jump', 'unfly_refill'],
              original=True, timeout=1500)
        def _(s, pu=_pu, lw=_lw):
            sentinel_tech(s, 6, 0, 0, lk_wait=lw, in_jump=True, reach=160, chase=9, push=pu.split('+'))
            s.check('probe', lambda r: r.true(True, '(frame, a2 before, a2, hp lost)', '-', contacts(r)))


for _ch in (9, 6):
    for _lw in (0, 2, 4):
        @test('throw_tech_super_jump', f'probe sentinel after guard chase {_ch} lk {_lw}',
              p1='sentinel+ken+akuma', features=['throw_tech_super_jump', 'unfly_refill'],
              original=True, timeout=1500)
        def _(s, ch=_ch, lw=_lw):
            sentinel_tech(s, 6, 0, 0, lk_wait=lw, in_jump=True, reach=160, chase=ch, after_guard=True)
            s.check('probe', lambda r: r.true(True, '(frame, a2 before, a2, hp lost)', '-', contacts(r)))


# Measured (side 2 in the corner, both builds with unfly_refill): after a teched air
# throw Ryu is knocked up and away in action 27. Sentinel flying toward him (up-forward)
# reaches him with j.LK as he falls; Ryu air-blocks it (0x13, 1 damage). Sentinel
# unflies, and his next j.LK, once Ryu's air guard ends, hits Ryu in the air on the
# original (normal jump: one air-guard string per jump) and is blocked with the fix
# (super jump).


# --- Cammy: cr.HP, super jump, LP, LK, MP, MK, HK Cannon Strike, air Killer Bee ----
def cammy_route(s, start, sj, gap, strike_wait, kba_wait, hit_n=14, mk=('LP', 'LK', 'LP', 'LK'), buf=None,
                last_buf=None, kba_buf=None, step=2, drill='214', corner=False, shots=None):
    s.meter(0, bars=3)
    if corner:
        s.p1.hold(6)
        s.until(f'{s.pt[1].x}>1240', 700, 'corner')
        s.p1.release()
        s.wait(10)
    s.close_in(start)
    s.watch('w', act=s.pt[0].act, left=s.pt[0].field(0x2B0), oact=s.pt[1].act, cc=s.pt[0].combo_cnt,
            y=s.pt[0].y, oy=s.pt[1].y, hp=s.pt[1].health, x=s.dist(), hs=s.pt[1].hitstop)
    s.p1.seq([(2, ['HP'], 2)])                       # cr.HP, the launcher
    until_hit(s, 'launched')
    s.p1.hold(8)                                     # hold up: super jump
    s.until(f'{s.pt[0].y}>40', 40, 'up')
    s.p1.release()
    s.wait(sj)
    for i, b in enumerate(mk):                       # LP, LK, MP, MK (chained lights)
        s.p1.seq([(5, [b], 2), (5, [], 1)])
        soft_hit(s, f'air {i}', hit_n)
        if buf is not None:                          # the next button during the hitstop
            s.wait(last_buf if (last_buf is not None and i == len(mk) - 1) else buf)
            continue
        soft(s, f'{s.pt[1].hitstop}==0', 20, f'air {i} hitstop')
        s.wait(gap)
    s.wait(strike_wait)
    s.p1.motion(drill, 'HK', step=step)              # the dive kick (214: Cannon Strike, 236: Cannon Drill)
    soft_hit(s, 'strike', 30)
    if kba_buf is None:
        soft(s, f'{s.pt[1].hitstop}==0', 20, 'strike hitstop')
        s.wait(kba_wait)
    else:                                            # the hyper during the strike's hitstop
        s.wait(kba_buf)
    s.p1.motion('214', 'LP', 'HP', step=step)        # air Killer Bee Assault
    soft(s, f'{s.pt[0].act}==0x1D', 40, 'the hyper')
    at = 0
    for name, n in (shots or []):                    # screenshots, frames from the hyper's start
        s.wait(n - at)
        s.shot(name)
        at = n
    soft(s, f'{s.pt[0].act}~=0x1D', 400, 'the hyper over')
    s.wait(30)
    s.unwatch('w')


def cammy_summary(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    kba = [i for i, d in enumerate(rows) if d['act'] == 0x1D]
    hits = sum(1 for a, b in zip(rows, rows[1:]) if b['hp'] < a['hp'])
    pre = sum(1 for a, b in zip(rows[:kba[0]] if kba else rows, rows[1:kba[0]] if kba else rows[1:])
              if b['hp'] < a['hp'])
    left = [d['left'] for d in rows[kba[0]:]] if kba else []
    return {'hits before the hyper': pre, 'hits': hits, 'max combo': max(d['cc'] for d in rows),
            'hyper': bool(kba), 'finisher': bool(left) and min(left) == 0,
            'combo at the end': rows[kba[-1]]['cc'] if kba else None}


# --- Wolverine: a second Berserker Charge cancelled out of the loop ---------------
CHARGE = [(4, [], 3), (1, [], 3), (2, [], 3), (3, [], 3), (6, [], 3), (6, ['LK', 'HK'], 4), (5, [], 1)]


def wolv_rep(s, k, dz):
    s.p1.pick(dz, [(5, [], 2)], [(5, ['LK'], 2)], label=f'lk{k}')
    soft(s, f'{s.pt[1].hitstop}>0 or {dz}', 30, f'rep {k}: LK hits')
    soft(s, f'{s.pt[1].hitstop}==0 or {dz}', 30, 'hitstop over')
    s.wait(1)
    s.p1.pick(dz, [(5, [], 2)], [(5, ['LK'], 2)], label=f'mk{k}')
    soft(s, f'{s.pt[1].hitstop}>0 or {dz}', 30, f'rep {k}: MK hits')


def wolv_recharge(s, how, at):
    dz = f'{s.pt[1].dizzy}~=0'
    if how == 'after mk':                            # the whole motion after the MK hits
        s.p1.seq(CHARGE)
    elif how == 'after mk fast':
        s.p1.seq([(4, [], 2), (1, [], 2), (2, [], 2), (3, [], 2), (6, [], 2), (6, ['LK', 'HK'], 3), (5, [], 1)])
    elif how == 'buffered':                          # motion in the MK's hitstop, LK+HK at once
        s.p1.seq([(4, [], 1), (1, [], 1), (2, [], 1), (3, [], 1), (6, [], 1), (6, ['LK', 'HK'], 3), (5, [], 1)])
    s.mark('rc')
    s.until(f'{s.pt[0].speed_up_timer}>470 or VBL()-MARKS.rc>60', 70, 'recharged?')


def wolv_extension_probe(s, how, at, after=4):
    s.meter(0, bars=3)
    s.place(-300.0, 300.0)
    s.wait(10)
    s.p1.seq(CHARGE)
    s.until(f'{s.pt[0].speed_up}==1', 120, 'sped up (+0x200)')
    s.until(f'{s.pt[0].act}<=1', 200, 'free')
    s.close_in(60)
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, dz=s.pt[1].dizzy, act=s.pt[0].act,
            oact=s.pt[1].act, cc=s.pt[0].combo_cnt, su=s.pt[0].speed_up, tm=s.pt[0].speed_up_timer)
    dz = f'{s.pt[1].dizzy}~=0'
    for k in range(at):
        wolv_rep(s, k, dz)
        s.wait(WOLV_DASH_AT)
        s.p1.pick(dz, [(5, [], 5)], [(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)], label=f'dash{k}')
    wolv_rep(s, at, dz)
    wolv_recharge(s, how, at)
    for k in range(at + 1, at + 1 + after):
        s.p1.pick(dz, [(5, [], 2)], [(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)], label=f'dash{k}')
        wolv_rep(s, k, dz)
        s.wait(WOLV_DASH_AT)
    s.wait(60)
    s.unwatch('w')


def wolv_ext_summary(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    tm = [d['tm'] for d in rows]
    re_i = next((i for i in range(1, len(tm)) if tm[i] > tm[i - 1] + 50), None)
    drops = [(i, a['cc']) for i, (a, b) in enumerate(zip(rows, rows[1:])) if b['cc'] < a['cc']]
    free = [i for i, d in enumerate(rows) if d['oact'] <= 1]
    return {'recharged at row': re_i, 'timer then': tm[re_i] if re_i else None,
            'combo highest': max(d['cc'] for d in rows), 'counter drops (row, from)': drops[:4],
            'side 2 free rows': (free[:1], len(free)), 'side 2 acts near': sorted(set(
                d['oact'] for d in rows[(re_i or 0) - 5:(re_i or 0) + 40])) if re_i else None,
            'dizzy': any(d['dz'] for d in rows)}


for _how in ('after mk', 'after mk fast', 'buffered'):
    for _f in ([], ['ground_normal_weights']):
        @test('ground_normal_weights', f'probe wolverine recharge {_how} {"+".join(_f) or "original"}',
              p1='wolverine+ken+akuma', features=_f, timeout=2500)
        def _(s, how=_how):
            wolv_extension_probe(s, how, 3)
            s.check('probe', lambda r: r.true(True, 'Wolverine', '-', wolv_ext_summary(r)))


# --- Magneto's ROM mid screen (the user's answers) ----------------------------------
# Mid screen; side 2 kept between half and all of a normal jump's peak; the rising LK
# just under side 2; the air dash as soon as Magneto is high enough above them; d+LK
# on the first frame after the dash, then MK.
@test('infinite_rework', 'probe ryu normal jump peak', p1='magneto+ken+akuma', features=[], timeout=600)
def _(s):
    s.wait(20)
    s.watch('w', oy=s.pt[1].y, oact=s.pt[1].act)
    s.p2.seq([(8, [], 3), (5, [], 1)])
    s.wait(70)
    s.unwatch('w')
    s.check('probe', lambda r: r.true(True, 'Ryu jump peak', '-', round(max(r.values('w', 'oy')))))


def mag_mid_rom(s, reps, under, high, far, dl=0, mk_dir=5, lw=1, mk_gap=2, shift=None, sj_shift=None, pre_y=None, sj_in=None):
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, dz=s.pt[1].dizzy, cc=s.pt[0].combo_cnt,
            y=s.pt[0].y, oy=s.pt[1].y, x=s.dist(), act=s.pt[0].act, oact=s.pt[1].act, hs=s.pt[1].hitstop,
            spd='u8(0x8C289621)')
    mag_opener(s, lw)
    for k in range(reps):
        if pre_y is not None and k > 0:                         # the super jump entered before the landing
            soft(s, f'{s.pt[0].y}<={pre_y} and {s.pt[0].act}~=0', 90, f'rep {k}: nearly down')
            s.p1.seq(sj_in or [(2, [], 1), (9, [], 3), (5, [], 1)])
            soft(s, f'{s.pt[0].y}>40', 40, f'rep {k}: up')
            soft(s, f'{s.pt[0].y}>{s.pt[1].y}-{under}', 50, f'rep {k}: just under side 2')
            s.p1.seq([(5, ['LK'], 2), (5, [], 1)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: LK')
            soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
            s.wait(2)
            s.p1.seq([(5, ['LK'], 2), (5, [], 1)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: MK')
            soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
            soft(s, f'{s.pt[0].y}>{s.pt[1].y}+{high}', 40, f'rep {k}: high enough')
            s.p1.pick(f'{s.dist()}>{far}', [(3, ['LP', 'HP'], 2), (5, [], 1)],
                      [(2, ['LP', 'HP'], 2), (5, [], 1)], label=f'df{k}')
            s.wait(dl)
            s.p1.seq([(2, ['LK'], 2), (5, [], 1)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: dash LK')
            soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
            s.wait(mk_gap)
            s.p1.seq([(mk_dir, ['LK'], 2), (5, [], 1)])
            soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: dash MK')
            continue
        soft(s, f'{s.pt[0].y}<=0.01', 90, f'rep {k}: landed')
        if sj_shift is not None:                                # the super jump n frames after a turbo frame
            s.sync_speed()
            s.wait(sj_shift)
        s.p1.seq([(2, [], 1), (9, [], 3), (5, [], 1)])           # super jump out of the landing
        soft(s, f'{s.pt[0].y}>{s.pt[1].y}-{under}', 50, f'rep {k}: just under side 2')
        s.p1.seq([(5, ['LK'], 2), (5, [], 1)])                   # rising LK
        soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: LK')
        soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
        s.wait(2)
        s.p1.seq([(5, ['LK'], 2), (5, [], 1)])                   # rising MK
        soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: MK')
        soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
        soft(s, f'{s.pt[0].y}>{s.pt[1].y}+{high}', 40, f'rep {k}: high enough')
        if shift is not None:                                   # the dash n frames after a turbo frame
            s.sync_speed()
            s.wait(shift)
        s.p1.pick(f'{s.dist()}>{far}', [(3, ['LP', 'HP'], 2), (5, [], 1)],
                  [(2, ['LP', 'HP'], 2), (5, [], 1)], label=f'df{k}')
        s.wait(dl)
        s.p1.seq([(2, ['LK'], 2), (5, [], 1)])                   # d+LK at once
        soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: dash LK')
        soft(s, f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
        s.wait(mk_gap)
        s.p1.seq([(mk_dir, ['LK'], 2), (5, [], 1)])              # MK
        soft(s, f'{s.pt[1].hitstop}>0', 30, f'rep {k}: dash MK')
    s.wait(90)
    s.unwatch('w')


def mid_summary(r, every=False):
    rows = [d for _, _, d in r.watches.get('w', [])]
    touch = [(round(rows[i]['oy']), round(rows[i]['y']), rows[i]['oact'])
             for i in range(1, len(rows)) if rows[i]['hs'] > 0 and rows[i - 1]['hs'] == 0]
    n, kept = dizzy_at(r)
    ccs = [d['cc'] for d in rows]
    out = {'dizzy at hit': n, 'max combo': max(ccs or [0]),
           'counter lowest': min((d['stun'] for d in rows), default=None),
           'combo resets at row': [i for i, (a, b) in enumerate(zip(ccs, ccs[1:])) if b < a][:3]}
    out['side 2 y at each touch'] = [t[0] for t in touch][:30]
    if every:
        out['(side 2 y, Magneto y, side 2 act)'] = touch[:30]
    return out


@test('incoming_super_jump', 'probe iron loop trace', p1='iron_man+ken+akuma', original=True, timeout=2400)
def _(s):
    iron_incoming(s, 0, IRON_UHP, 3, reps=2, after_snap=IRON_SNAP_JUMP)

    def tl(r):
        rows = [(v, d) for v, _, d in r.watches.get('w', [])]
        i0 = next(i for i, (v, d) in enumerate(rows) if d['act'] == 0x13)
        v0 = rows[i0][0]
        out = []
        for j in range(i0, len(rows)):
            v, d = rows[j]
            t = d['hs'] > 0 and rows[j - 1][1]['hs'] == 0
            if t or (v - v0) % 4 == 0:
                out.append((v - v0, d['me'], round(d['my']), d['act'], round(d['y']), round(d['x']), 'T' if t else ''))
        return out[:60]
    s.check('probe', lambda r: r.true(True, '(f, iron act, iron y, ken act, ken y, apart, touch)', '-', tl(r)))


for _w in (0, 60, 120):
    @test('ground_normal_weights', f'probe wolverine charge again after {_w}', p1='wolverine+ken+akuma',
          features=[], timeout=1200)
    def _(s, w=_w):
        s.meter(0, bars=3)
        s.place(-300.0, 300.0)
        s.wait(10)
        s.watch('w', act=s.pt[0].act, su=s.pt[0].speed_up, tm=s.pt[0].speed_up_timer, bars=s.bars(0))
        s.p1.seq(CHARGE)
        s.until(f'{s.pt[0].speed_up}==1', 120, 'sped up')
        s.until(f'{s.pt[0].act}<=1', 200, 'free')
        s.wait(w)
        s.p1.seq(CHARGE)
        s.wait(90)
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'second Charge', '-', {
            'acts': sorted(set(r.values('w', 'act'))), 'bars': sorted(set(r.values('w', 'bars'))),
            'timer max': max(r.values('w', 'tm')), 'timer last': r.values('w', 'tm')[-1]}))


for _n in (100, 160):
    @test('incoming_super_jump', f'probe iron loop near {_n}', p1='iron_man+ken+akuma', original=True, timeout=2400)
    def _(s, n=_n):
        IRON_NEAR[0] = n
        iron_incoming(s, 0, IRON_UHP, 3, reps=3, after_snap=IRON_SNAP_JUMP)
        IRON_NEAR[0] = None

        def tl(r):
            rows = [d for _, _, d in r.watches.get('w', [])]
            i0 = next(i for i, d in enumerate(rows) if d['act'] == 0x13)
            return [(i - i0, rows[i - 1]['act'], d['act'], rows[i - 1]['hp'] - d['hp'], d['cc'])
                    for i, d in enumerate(rows) if i > i0 and d['hs'] > 0 and rows[i - 1]['hs'] == 0]
        s.check('probe', lambda r: r.true(True, '(row, ken before, after, dmg, combo)', '-', tl(r)))


for _w in (380, 420, 470):
    @test('ground_normal_weights', f'probe wolverine charge again after {_w}', p1='wolverine+ken+akuma',
          features=[], timeout=1500)
    def _(s, w=_w):
        s.meter(0, bars=3)
        s.place(-300.0, 300.0)
        s.wait(10)
        s.watch('w', act=s.pt[0].act, su=s.pt[0].speed_up, tm=s.pt[0].speed_up_timer, bars=s.bars(0))
        s.p1.seq(CHARGE)
        s.until(f'{s.pt[0].speed_up}==1', 120, 'sped up')
        s.until(f'{s.pt[0].act}<=1', 200, 'free')
        s.wait(w)
        s.p1.seq(CHARGE)
        s.wait(90)
        s.unwatch('w')

        def summ(r):
            rows = [d for _, _, d in r.watches.get('w', [])]
            end = next((i for i, d in enumerate(rows) if i and not d['su'] and rows[i - 1]['su']), None)
            re = next((i for i in range(1, len(rows)) if rows[i]['tm'] > rows[i - 1]['tm'] + 50), None)
            return {'charge ended row': end, 'recharged row': re, 'bars': sorted(set(r.values('w', 'bars'))),
                    'gap rows (not sped up)': sum(1 for d in rows[end or 0:re or 0] if not d['su']) if end else None}
        s.check('probe', lambda r: r.true(True, 'second Charge', '-', summ(r)))


DASH = [(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)]
CHARGE_FAST = {1: [(4, [], 1), (1, [], 1), (2, [], 1), (3, [], 1), (6, [], 1), (6, ['LK', 'HK'], 3), (5, [], 1)],
               2: [(4, [], 2), (1, [], 2), (2, [], 2), (3, [], 2), (6, [], 2), (6, ['LK', 'HK'], 3), (5, [], 1)]}


def wolv_extended(s, reps, step, pad, close=True):
    s.meter(0, bars=3)
    s.place(-300.0, 300.0)
    s.wait(10)
    s.p1.seq(CHARGE)
    s.until(f'{s.pt[0].speed_up}==1', 120, 'sped up (+0x200)')
    s.until(f'{s.pt[0].act}<=1', 200, 'free')
    s.close_in(60)
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, dz=s.pt[1].dizzy, act=s.pt[0].act,
            oact=s.pt[1].act, cc=s.pt[0].combo_cnt, su=s.pt[0].speed_up, tm=s.pt[0].speed_up_timer,
            bars=s.bars(0))
    dz = f'{s.pt[1].dizzy}~=0'
    for k in range(reps):
        wolv_rep(s, k, dz)
        # the Charge has run out: cancel this MK into a second one, then dash back in
        s.p1.pick(f'{s.pt[0].speed_up}==0 and {s.pt[1].dizzy}==0', CHARGE_FAST[step] + [(5, [], pad)] + DASH,
                  [(5, [], WOLV_DASH_AT)] + DASH, label=f'recharge{k}')
    s.wait(150)
    s.unwatch('w')


def wolv_ext2(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    hits = [i for i in range(1, len(rows)) if rows[i]['hp'] < rows[i - 1]['hp']]
    end = next((i for i, d in enumerate(rows) if i and not d['su'] and rows[i - 1]['su']), None)
    re = next((i for i in range(1, len(rows)) if rows[i]['su'] and not rows[i - 1]['su']), None)
    dzi = next((i for i, d in enumerate(rows) if d['dz']), None)
    upto = rows[:dzi] if dzi else rows
    drops = [(i, a['cc']) for i, (a, b) in enumerate(zip(upto, upto[1:])) if b['cc'] < a['cc']]
    free = [i for i, d in enumerate(upto) if d['oact'] <= 1 and i > (hits[0] if hits else 0)]
    return {'hits': len(hits), 'charge ended row': end, 'recharged row': re,
            'hits before the end': sum(1 for h in hits if end and h < end),
            'bars': sorted(set(d['bars'] for d in rows)),
            'dizzy at hit': sum(1 for h in hits if dzi and h <= dzi) if dzi else None,
            'combo highest': max(d['cc'] for d in rows), 'counter drops': drops[:3],
            'side 2 free rows': (free[:3], len(free)), 'counter lowest': min(d['stun'] for d in upto),
            'recharges': [n for n in r.notes if n.startswith('pick recharge') and n.endswith('yes')]}


for _st in (1, 2):
    for _pad in (0, 10):
        @test('ground_normal_weights', f'probe wolverine extended step {_st} pad {_pad}',
              p1='wolverine+ken+akuma', original=True, timeout=4000)
        def _(s, st=_st, pad=_pad):
            wolv_extended(s, 24, st, pad)
            s.check('probe', lambda r: r.true(True, 'Wolverine', '-', wolv_ext2(r)))


@test('ground_normal_weights', 'probe wolverine extended trace', p1='wolverine+ken+akuma', features=['ground_normal_weights'],
      timeout=4000)
def _(s):
    wolv_extended(s, 24, 1, 0)

    def tl(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        end = next((i for i, d in enumerate(rows) if i and not d['su'] and rows[i - 1]['su']), 0)
        out = []
        for i in range(max(end - 20, 1), len(rows)):
            d, a = rows[i], rows[i - 1]
            if d['hp'] < a['hp'] or d['stun'] != a['stun'] or d['dz'] != a['dz'] or d['su'] != a['su'] or d['oact'] != a['oact']:
                out.append((i, d['act'], d['oact'], d['stun'], d['dz'], d['cc'], d['su'], 'H' if d['hp'] < a['hp'] else ''))
        return out[:45]
    s.check('probe', lambda r: r.true(True, '(row, act, side 2 act, counter, dizzy, combo, sped, hit)', '-', tl(r)))


@test('ground_normal_weights', 'probe wolverine charge activation hit', p1='wolverine+ken+akuma', original=True,
      timeout=900)
def _(s):
    s.meter(0, bars=3)
    s.place(-45.0, 45.0)
    s.wait(5)
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, dz=s.pt[1].dizzy, act=s.pt[0].act, oact=s.pt[1].act)
    s.p1.seq(CHARGE)
    s.wait(90)
    s.unwatch('w')
    s.check('probe', lambda r: r.true(True, 'activation', '-', {
        'hit': bool(r.drops('w', 'hp')), 'dizzy flag': sorted(set(r.values('w', 'dz'))),
        'side 2 acts': sorted(set(r.values('w', 'oact'))), 'counter': sorted(set(r.values('w', 'stun')))}))


for _g in (0, 1, 2, 5):
    @test('incoming_super_jump', f'probe iron loop gap {_g}', p1='iron_man+ken+akuma', original=True, timeout=2400)
    def _(s, g=_g):
        iron_incoming(s, 0, IRON_UHP, g, reps=3, after_snap=IRON_SNAP_JUMP)

        def tl(r):
            rows = [d for _, _, d in r.watches.get('w', [])]
            i0 = next(i for i, d in enumerate(rows) if d['act'] == 0x13)
            return [(i - i0, rows[i - 1]['act'], d['act'], rows[i - 1]['hp'] - d['hp'], d['cc'])
                    for i, d in enumerate(rows) if i > i0 and d['hs'] > 0 and rows[i - 1]['hs'] == 0]
        s.check('probe', lambda r: r.true(True, '(row, ken before, after, dmg, combo)', '-', tl(r)))


for _g in (0, 1, 2, 3):
    @test('incoming_super_jump', f'probe iron chain gap {_g}', p1='iron_man+ken+akuma', original=True, timeout=2400)
    def _(s, g=_g):
        IRON_CHAIN[0] = True
        iron_incoming(s, 0, IRON_UHP, g, reps=3, after_snap=IRON_SNAP_JUMP)
        IRON_CHAIN[0] = False

        def tl(r):
            rows = [d for _, _, d in r.watches.get('w', [])]
            i0 = next(i for i, d in enumerate(rows) if d['act'] == 0x13)
            return [(i - i0, rows[i - 1]['act'], d['act'], rows[i - 1]['hp'] - d['hp'], d['cc'])
                    for i, d in enumerate(rows) if i > i0 and d['hs'] > 0 and rows[i - 1]['hs'] == 0]
        s.check('probe', lambda r: r.true(True, '(row, ken before, after, dmg, combo)', '-', tl(r)))


RYU_JUMP_PEAK = 239          # Ryu's normal-jump peak (probe ryu normal jump peak)

for _u in (10, 30, 60):
    for _h in (40, 90):
        for _mk in (5, 2):
            @test('infinite_rework', f'probe magneto mid under {_u} high {_h} mk {_mk}',
                  p1='magneto+ken+akuma', features=[], timeout=4000)
            def _(s, u=_u, h=_h, mk=_mk):
                mag_mid_rom(s, 5, u, h, 70, mk_dir=mk)
                s.check('probe', lambda r: r.true(True, 'rom', '-', mid_summary(r)))


def push_summary(r):
    rows = [(v, d) for v, _, d in r.watches.get('w', [])]
    i1 = next((j for j in range(1, len(rows)) if rows[j][1]['hs'] > 0 and rows[j - 1][1]['hs'] == 0
               and rows[j][1]['a2'] == 0x13), None)
    if i1 is None:
        return {'contacts': contacts(r)}
    x0 = rows[i1][1]['x']
    return {'apart at the block': round(x0), 'apart 25 frames on': round(rows[min(i1 + 25, len(rows) - 1)][1]['x']),
            'contacts': contacts(r)}


for _pu in (None, 'stop', 'after'):
    @test('throw_tech_super_jump', f'probe sentinel pushblock {_pu}', p1='sentinel+ken+akuma',
          features=['throw_tech_super_jump', 'unfly_refill'], original=True, timeout=1500)
    def _(s, pu=_pu):
        sentinel_tech(s, 6, 0, 0, lk_wait=2, in_jump=True, reach=160, chase=9, after_guard=True,
                      push=['LP', 'HP'] if pu else None, push_at=pu or 'stop')
        s.check('probe', lambda r: r.true(True, 'push block', '-', push_summary(r)))


# --- Wolverine: a string ending in a standing medium, dash, s.LP, ... (the user) -----
# MvC2 has no medium buttons: a light pressed again in a chain gives its medium, so
# "LP LK MP MK" is LP, LK, LP, LK.
def wolv_string(s, btns, dash_at, reps, dash=None):
    s.meter(0, bars=3)
    s.place(-300.0, 300.0)
    s.wait(10)
    s.p1.seq(CHARGE)
    s.until(f'{s.pt[0].speed_up}==1', 120, 'sped up (+0x200)')
    s.until(f'{s.pt[0].act}<=1', 200, 'free')
    s.close_in(60)
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, dz=s.pt[1].dizzy, act=s.pt[0].act,
            oact=s.pt[1].act, cc=s.pt[0].combo_cnt, su=s.pt[0].speed_up)
    stop = f'{s.pt[1].dizzy}~=0 or {s.pt[0].speed_up}==0'
    for k in range(reps):
        for i, b in enumerate(btns):
            s.p1.pick(stop, [(5, [], 2)], [(5, [b], 2)], label=f'{b}{k}.{i}')
            soft(s, f'{s.pt[1].hitstop}>0 or {stop}', 30, f'rep {k}: {b} hits')
            if i < len(btns) - 1:
                soft(s, f'{s.pt[1].hitstop}==0 or {stop}', 30, 'hitstop over')
                s.wait(1)
        s.wait(dash_at)
        s.p1.pick(stop, [(5, [], 5)], dash or [(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)], label=f'dash{k}')
    s.wait(150)
    s.unwatch('w')


def wolv_string_summary(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    sped = rows[:next((i for i, d in enumerate(rows) if not d['su']), len(rows))]
    dzi = next((i for i, d in enumerate(sped) if d['dz']), None)
    upto = sped[:dzi + 1] if dzi is not None else sped
    hits = [i for i in range(1, len(upto)) if upto[i]['hp'] < upto[i - 1]['hp']]
    last = hits[-1] if hits else 0
    body = upto[:last + 1]
    drops = [a['cc'] for a, b in zip(body, body[1:]) if b['cc'] < a['cc']]
    first = hits[0] if hits else 0
    free = sum(1 for d in body[first:] if d['oact'] <= 1)
    return {'hits': len(hits), 'dizzy at hit': len(hits) if dzi is not None else None,
            'combo highest': max((d['cc'] for d in body), default=0), 'counter drops': drops[:3],
            'side 2 free rows': free, 'counter end': body[-1]['stun'] if body else None}


WOLV_STRINGS = {'LP LK MP MK': ['LP', 'LK', 'LP', 'LK'], 'LP MP': ['LP', 'LP'], 'LK MK': ['LK', 'LK'],
                'LP LK MK': ['LP', 'LK', 'LK'], 'LK MP': ['LK', 'LP']}

for _name, _b in WOLV_STRINGS.items():
    for _d in (7, 9, 11, 13):
        @test('ground_normal_weights', f'probe wolverine string {_name} dash {_d}', p1='wolverine+ken+akuma',
              features=['ground_normal_weights'], timeout=3500)
        def _(s, b=_b, d=_d):
            wolv_string(s, b, d, 16)
            s.check('probe', lambda r: r.true(True, 'loop', '-', wolv_string_summary(r)))


for _pu in (None, 'after', 'early'):
    @test('throw_tech_super_jump', f'probe sentinel push trace {_pu}', p1='sentinel+ken+akuma',
          features=['throw_tech_super_jump', 'unfly_refill'], timeout=1500)
    def _(s, pu=_pu):
        sentinel_tech(s, 6, 0, 0, lk_wait=2, in_jump=True, reach=160, chase=9, after_guard=True,
                      push=['LP', 'HP'] if pu else None, push_at='stop' if pu == 'early' else 'after')

        def tl(r):
            rows = [(v, d) for v, _, d in r.watches.get('w', [])]
            i1 = next(j for j in range(1, len(rows)) if rows[j][1]['hs'] > 0 and rows[j - 1][1]['hs'] == 0
                      and rows[j][1]['a2'] == 0x13)
            return [(j - i1, rows[j][1]['a1'], rows[j][1]['a2'], rows[j][1]['gt'], round(rows[j][1]['x1']),
                     round(rows[j][1]['x2']), round(rows[j][1]['y1']), round(rows[j][1]['y2']), rows[j][1]['hs'])
                    for j in range(i1 - 2, min(i1 + 50, len(rows))) if (j - i1) % 2 == 0]
        s.check('probe', lambda r: r.true(True, '(f, a1, a2, +0x1DD, x1, x2, y1, y2, hitstop)', '-', tl(r)))


for _pc in (9, 6):
    for _cu in ('guard', 'level 40', 'level 80'):
        for _lw in (0, 3):
            @test('throw_tech_super_jump', f'probe sentinel push chase {_pc} until {_cu} lk {_lw}',
                  p1='sentinel+ken+akuma', features=['throw_tech_super_jump', 'unfly_refill'],
                  original=True, timeout=1500)
            def _(s, pc=_pc, cu=_cu, lw=_lw):
                cond = None if cu == 'guard' else (
                    f'({s.pt[1].act}~=0x13) or ({s.pt[0].y}>{s.pt[1].y}-{cu.split()[1]})')
                sentinel_tech(s, 6, 0, 0, lk_wait=lw, in_jump=True, reach=160, chase=9, after_guard=True,
                              push=['LP', 'HP'], push_at='stop', push_chase=pc, chase_until=cond)
                s.check('probe', lambda r: r.true(True, 'contacts', '-', {
                    'contacts': contacts(r), 'pushed': -1 in r.values('w', 'gt')}))


for _lw in (2, 4, 5, 7):
    @test('throw_tech_super_jump', f'probe sentinel push margin lk {_lw}', p1='sentinel+ken+akuma',
          features=['throw_tech_super_jump', 'unfly_refill'], original=True, timeout=1500)
    def _(s, lw=_lw):
        sentinel_tech(s, 6, 0, 0, lk_wait=lw, in_jump=True, reach=160, chase=9, after_guard=True,
                      push=['LP', 'HP'], push_at='stop', push_chase=6)
        s.check('probe', lambda r: r.true(True, 'contacts', '-', contacts(r)))


for _d in (10, 11, 12):
    @test('ground_normal_weights', f'probe wolverine lp lk mk dash {_d} both', p1='wolverine+ken+akuma',
          original=True, timeout=3500)
    def _(s, d=_d):
        wolv_string(s, ['LP', 'LK', 'LK'], d, 16)
        s.check('probe', lambda r: r.true(True, 'loop', '-', wolv_string_summary(r)))


@test('infinite_rework', 'probe magneto mid trace', p1='magneto+ken+akuma', features=[], timeout=3000)
def _(s):
    mag_mid_rom(s, 1, 30, 60, 70)

    def tl(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        touch = [i for i in range(1, len(rows)) if rows[i]['hs'] > 0 and rows[i - 1]['hs'] == 0]
        i0 = touch[min(3, len(touch) - 1)]
        return [(i - i0, round(d['y']), round(d['oy']), round(d['x']), d['act'], d['oact'], d['hs'])
                for i, d in enumerate(rows[i0:i0 + 70], i0) if (i - i0) % 2 == 0]
    s.check('probe', lambda r: r.true(True, '(f, y, side 2 y, apart, act, side 2 act, hitstop)', '-', tl(r)))
    s.check('notes', lambda r: r.true(True, 'notes', '-', [n for n in r.notes if 'pick' in n]))


# --- Wolverine: two Charges, the counter carried across (the parent's idea) ---------
def wolv_loop(s, btns, dash_at, reps, tag):
    stop = f'{s.pt[1].dizzy}~=0 or {s.pt[0].speed_up}==0'
    for k in range(reps):
        for i, b in enumerate(btns):
            s.p1.pick(stop, [(5, [], 2)], [(5, [b], 2)], label=f'{tag}{b}{k}.{i}')
            soft(s, f'{s.pt[1].hitstop}>0 or {stop}', 30, f'{tag} rep {k}: {b} hits')
            if i < len(btns) - 1:
                soft(s, f'{s.pt[1].hitstop}==0 or {stop}', 30, 'hitstop over')
                s.wait(1)
        s.wait(dash_at)
        s.p1.pick(stop, [(5, [], 5)], [(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)], label=f'{tag}dash{k}')


def wolv_two_charges(s, back_to=280):
    s.meter(0, bars=3)
    s.place(-300.0, 300.0)
    s.wait(10)
    s.p1.seq(CHARGE)
    s.until(f'{s.pt[0].speed_up}==1', 120, 'sped up (+0x200)')
    s.until(f'{s.pt[0].act}<=1', 200, 'free')
    s.close_in(60)
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, dz=s.pt[1].dizzy, act=s.pt[0].act,
            oact=s.pt[1].act, cc=s.pt[0].combo_cnt, su=s.pt[0].speed_up, x=s.dist())
    wolv_loop(s, ['LP', 'LK', 'LK'], WOLV_DASH_AT, 16, 'a')
    s.until(f'{s.pt[0].speed_up}==0 or {s.pt[1].dizzy}~=0', 300, 'the first Charge runs out')
    s.mark('gap')
    s.until(f'{s.pt[0].act}<=1', 120, 'Wolverine free')
    s.p1.hold(4)                                     # back off, out of the Charge's reach
    s.until(f'{s.dist()}>{back_to}', 300, 'out of range')
    s.p1.release()
    s.wait(2)
    s.p1.seq(CHARGE)                                 # the second Charge, from a distance
    s.until(f'{s.pt[0].speed_up}==1', 120, 'sped up again')
    s.until(f'{s.pt[0].act}<=1', 200, 'free')
    s.close_in(60)
    wolv_loop(s, ['LP', 'LK', 'LK'], WOLV_DASH_AT, 16, 'b')
    s.wait(150)
    s.unwatch('w')


def two_charge_summary(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    hits = [i for i in range(1, len(rows)) if rows[i]['hp'] < rows[i - 1]['hp']]
    end1 = next((i for i, d in enumerate(rows) if i and not d['su'] and rows[i - 1]['su']), None)
    re = next((i for i in range(end1 or 0, len(rows)) if i and rows[i]['su'] and not rows[i - 1]['su']), None)
    h1 = [h for h in hits if end1 is None or h <= end1]
    h2 = [h for h in hits if end1 is not None and h > end1]
    last1, first2 = (h1[-1] if h1 else 0), (h2[0] if h2 else len(rows) - 1)
    gap = [d['stun'] for d in rows[last1:first2 + 1]]
    act_hit = [h for h in h2 if re is not None and re - 5 <= h <= re + 60 and rows[h]['act'] == 0x1D]
    dzi = next((i for i, d in enumerate(rows) if d['dz']), None)
    return {'combo 1 hits': len(h1), 'counter after combo 1': rows[last1]['stun'] if h1 else None,
            'counter values in the gap': sorted(set(gap)), 'gap frames': first2 - last1,
            'activation hit': bool(act_hit), 'combo 2 hits': len(h2),
            'dizzy at combo 2 hit': sum(1 for h in h2 if dzi and h <= dzi) if dzi else None,
            'counter at the dizzy': rows[dzi - 1]['stun'] if dzi else None,
            'combo 2 counter drops': [a['cc'] for a, b in zip(rows[first2:dzi or len(rows)], rows[first2 + 1:dzi or len(rows)]) if b['cc'] < a['cc']][:3]}


@test('ground_normal_weights', 'probe wolverine two charges', p1='wolverine+ken+akuma',
      features=['ground_normal_weights'], timeout=6000)
def _(s):
    wolv_two_charges(s)
    s.check('probe', lambda r: r.true(True, 'two charges', '-', two_charge_summary(r)))


@test('ground_normal_weights', 'probe wolverine counter refill', p1='wolverine+ken+akuma',
      features=['ground_normal_weights'], timeout=6000)
def _(s):
    wolv_two_charges(s)

    def refill(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        hits = [i for i in range(1, len(rows)) if rows[i]['hp'] < rows[i - 1]['hp']]
        end1 = next((i for i, d in enumerate(rows) if i and not d['su'] and rows[i - 1]['su']), None)
        last1 = max(h for h in hits if h <= end1)
        jump = next((i for i in range(last1 + 1, len(rows)) if rows[i]['stun'] > rows[i - 1]['stun']), None)
        free = next((i for i in range(last1, len(rows)) if rows[i]['oact'] <= 1), None)
        return {'counter after combo 1': rows[last1]['stun'], 'refill frames after the last hit': jump - last1,
                'side 2 free frames after the last hit': free - last1 if free else None,
                'counter before / after': (rows[jump - 1]['stun'], rows[jump]['stun']),
                'side 2 act at the refill': rows[jump]['oact'],
                'side 2 acts between': sorted(set(d['oact'] for d in rows[last1:jump + 1]))}
    s.check('probe', lambda r: r.true(True, 'refill', '-', refill(r)))


for _u in (120, 160, 200, 240):
    for _h in (40, 90):
        @test('infinite_rework', f'probe magneto mid early lk {_u} high {_h}', p1='magneto+ken+akuma',
              features=[], timeout=4000)
        def _(s, u=_u, h=_h):
            mag_mid_rom(s, 5, u, h, 70)
            s.check('probe', lambda r: r.true(True, 'rom', '-', mid_summary(r)))


@test('infinite_rework', 'probe magneto mid rep trace', p1='magneto+ken+akuma', features=[], timeout=4000)
def _(s):
    mag_mid_rom(s, 3, 200, 90, 70)

    def tl(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        touch = [i for i in range(1, len(rows)) if rows[i]['hs'] > 0 and rows[i - 1]['hs'] == 0]
        i0 = touch[7] if len(touch) > 7 else touch[-1]
        return [(i - i0, round(d['y']), round(d['oy']), round(d['x']), d['act'], d['oact'], d['hs'], d['cc'],
                 'T' if i in touch else '') for i, d in enumerate(rows[i0:i0 + 60], i0) if (i - i0) % 2 == 0 or i in touch]
    s.check('probe', lambda r: r.true(True, '(f, y, side 2 y, apart, act, side 2 act, hitstop, combo, touch)', '-', tl(r)))


for _far in (0, 70, 9999):
    for _h in (70, 90, 110):
        for _g in (0, 2):
            @test('infinite_rework', f'probe magneto mid land far {_far} high {_h} gap {_g}',
                  p1='magneto+ken+akuma', features=[], timeout=4000)
            def _(s, far=_far, h=_h, g=_g):
                mag_mid_rom(s, 6, 200, h, far, mk_gap=g)
                s.check('probe', lambda r: r.true(True, 'rom', '-', mid_summary(r)))


for _sj in (0, 6):
    for _sw in (0, 4):
        for _kw in (0, 6):
            @test('cammy_kba', f'probe cammy route sj {_sj} strike {_sw} kba {_kw}', p1='cammy+ken+akuma',
                  original=True, timeout=2000)
            def _(s, sj=_sj, sw=_sw, kw=_kw):
                cammy_route(s, 60, sj, 1, sw, kw)
                s.check('probe', lambda r: r.true(True, 'cammy', '-', cammy_summary(r)))


@test('cammy_kba', 'probe cammy trace', p1='cammy+ken+akuma', features=[], timeout=2000)
def _(s):
    cammy_route(s, 60, 6, 1, 0, 6)

    def tl(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        out = []
        for i in range(1, len(rows)):
            d, a = rows[i], rows[i - 1]
            if (d['hs'] > 0 and a['hs'] == 0) or d['act'] != a['act'] or d['oact'] != a['oact']:
                out.append((i, d['act'], d['oact'], round(d['y']), round(d['oy']), round(d['x']), d['cc'],
                            'T' if d['hs'] > 0 and a['hs'] == 0 else ''))
        return out[:50]
    s.check('probe', lambda r: r.true(True, '(row, act, side 2 act, y, side 2 y, apart, combo, touch)', '-', tl(r)))
    s.check('notes', lambda r: r.true(True, 'notes', '-', r.notes[-20:]))


for _g in (1, 3):
    for _sw in (0, 4, 8):
        for _kw in (2, 6):
            @test('cammy_kba', f'probe cammy sweep gap {_g} strike {_sw} kba {_kw}', p1='cammy+ken+akuma',
                  original=True, timeout=2000)
            def _(s, g=_g, sw=_sw, kw=_kw):
                cammy_route(s, 60, 6, g, sw, kw, hit_n=25)
                s.check('probe', lambda r: r.true(True, 'cammy', '-', cammy_summary(r)))


for _bf in (2, 5, 8, 11):
    for _sj in (0, 6):
        @test('cammy_kba', f'probe cammy buffered {_bf} sj {_sj}', p1='cammy+ken+akuma', features=[], timeout=2000)
        def _(s, bf=_bf, sj=_sj):
            cammy_route(s, 60, sj, 0, 0, 4, hit_n=25, buf=bf)
            s.check('probe', lambda r: r.true(True, 'cammy', '-', cammy_summary(r)))


for _sw in (0, 6):
    @test('cammy_kba', f'probe cammy trace buffered strike {_sw}', p1='cammy+ken+akuma', features=[], timeout=2000)
    def _(s, sw=_sw):
        cammy_route(s, 60, 0, 0, sw, 4, hit_n=25, buf=8)

        def tl(r):
            rows = [d for _, _, d in r.watches.get('w', [])]
            out = []
            for i in range(1, len(rows)):
                d, a = rows[i], rows[i - 1]
                if (d['hs'] > 0 and a['hs'] == 0) or d['act'] != a['act'] or d['oact'] != a['oact']:
                    out.append((i, d['act'], d['oact'], round(d['y']), round(d['oy']), round(d['x']), d['cc'],
                                'T' if d['hs'] > 0 and a['hs'] == 0 else ''))
            return out[:30]
        s.check('probe', lambda r: r.true(True, '(row, act, side 2 act, y, side 2 y, apart, combo, touch)', '-', tl(r)))


for _lb in (0, 2, 4):
    for _kb in (0, 3, 6):
        for _st in (1, 2):
            @test('cammy_kba', f'probe cammy cancel strike {_lb} kba {_kb} step {_st}', p1='cammy+ken+akuma',
                  features=[], timeout=2000)
            def _(s, lb=_lb, kb=_kb, st=_st):
                cammy_route(s, 60, 0, 0, 0, 0, hit_n=25, buf=8, last_buf=lb, kba_buf=kb, step=st)
                s.check('probe', lambda r: r.true(True, 'cammy', '-', cammy_summary(r)))


@test('cammy_kba', 'probe cammy trace strike 2', p1='cammy+ken+akuma', features=[], timeout=2000)
def _(s):
    cammy_route(s, 60, 0, 0, 0, 0, hit_n=25, buf=8, last_buf=2, kba_buf=0, step=2)

    def tl(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        out = []
        for i in range(1, len(rows)):
            d, a = rows[i], rows[i - 1]
            if (d['hs'] > 0 and a['hs'] == 0) or d['act'] != a['act'] or d['oact'] != a['oact']:
                out.append((i, d['act'], d['oact'], round(d['y']), round(d['oy']), round(d['x']), d['cc'],
                            'T' if d['hs'] > 0 and a['hs'] == 0 else ''))
        return out[:30]
    s.check('probe', lambda r: r.true(True, '(row, act, side 2 act, y, side 2 y, apart, combo, touch)', '-', tl(r)))


for _lb in (0, 2, 4):
    for _kb in (0, 4):
        @test('cammy_kba', f'probe cammy drill 236 strike {_lb} kba {_kb}', p1='cammy+ken+akuma',
              original=True, timeout=2000)
        def _(s, lb=_lb, kb=_kb):
            cammy_route(s, 60, 0, 0, 0, 0, hit_n=25, buf=8, last_buf=lb, kba_buf=kb, drill='236')
            s.check('probe', lambda r: r.true(True, 'cammy', '-', cammy_summary(r)))


def cammy_outcome(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    kba = [i for i, d in enumerate(rows) if d['act'] == 0x1D]
    if not kba:
        return {'outcome': 'no hyper'}
    k0 = kba[0]
    cc0 = max(d['cc'] for d in rows[max(0, k0 - 30):k0 + 1])
    in_combo = rows[k0]['cc'] > 0 or rows[k0]['oact'] == 32
    seg = rows[k0:kba[-1] + 1]
    dives = sum(1 for a, b in zip(seg, seg[1:]) if b['hp'] < a['hp'])
    fin = min(d['left'] for d in seg) == 0
    resets = sum(1 for a, b in zip(seg, seg[1:]) if b['cc'] < a['cc'])
    if not in_combo:
        out = 'drill missed (hyper after the combo)'
    elif fin and not resets:
        out = 'finished'
    else:
        out = 'hyper dropped'
    return {'outcome': out, 'combo before the hyper': cc0, 'hyper hits': dives, 'finisher': fin,
            'combo at the end': rows[kba[-1]]['cc'], 'hits left lowest': min(d['left'] for d in seg)}


for _st in (50, 65, 80):
    for _sj in (0, 3):
        for _bf in (6, 8, 10):
            for _kb in (0, 6):
                @test('cammy_kba', f'probe cammy rate start {_st} sj {_sj} buf {_bf} kba {_kb}',
                      p1='cammy+ken+akuma', original=True, timeout=2000)
                def _(s, st=_st, sj=_sj, bf=_bf, kb=_kb):
                    cammy_route(s, st, sj, 0, 0, 0, hit_n=25, buf=bf, last_buf=0, kba_buf=kb, drill='236')
                    s.check('probe', lambda r: r.true(True, 'cammy', '-', cammy_outcome(r)))


for _sj in (0, 3, 6):
    for _bf in (6, 8):
        for _kb in (4, 6, 8):
            @test('cammy_kba', f'probe cammy corner sj {_sj} buf {_bf} kba {_kb}', p1='cammy+ken+akuma',
                  original=True, timeout=2000)
            def _(s, sj=_sj, bf=_bf, kb=_kb):
                cammy_route(s, 60, sj, 0, 0, 0, hit_n=25, buf=bf, last_buf=0, kba_buf=kb, drill='236', corner=True)
                s.check('probe', lambda r: r.true(True, 'cammy', '-', cammy_outcome(r)))


def cammy_heights(r):
    """Ryu's height and his height above Cammy when the hyper starts and at each dive's hit."""
    rows = [d for _, _, d in r.watches.get('w', [])]
    kba = [i for i, d in enumerate(rows) if d['act'] == 0x1D]
    pre = sum(1 for a, b in zip(rows, rows[1:]) if b['hp'] < a['hp'])
    if not kba:
        return {'outcome': 'no hyper', 'hits': pre, 'ryu highest': round(max(d['oy'] for d in rows))}
    k0, k1 = kba[0], kba[-1]
    before = sum(1 for a, b in zip(rows[:k0], rows[1:k0 + 1]) if b['hp'] < a['hp'])
    in_combo = rows[k0]['cc'] > 0 or rows[k0]['oact'] == 32
    dives = [(round(rows[i]['oy']), round(rows[i]['oy'] - rows[i]['y']))
             for i in range(k0 + 1, k1 + 1) if rows[i]['hp'] < rows[i - 1]['hp']]
    fin = min(d['left'] for d in rows[k0:k1 + 1]) == 0
    out = ('drill missed' if not in_combo else 'finished' if fin else
           'first dive missed' if not dives else 'later dive missed')
    return {'outcome': out, 'hits before': before, 'ryu y, gap at the hyper': (round(rows[k0]['oy']),
            round(rows[k0]['oy'] - rows[k0]['y'])), 'dives (ryu y, gap)': dives,
            'left lowest': min(d['left'] for d in rows[k0:k1 + 1])}


CAMMY_CHAINS = {'4': ('LP', 'LK', 'LP', 'LK'), '4+HP': ('LP', 'LK', 'LP', 'LK', 'HP'),
                '4+HK': ('LP', 'LK', 'LP', 'LK', 'HK')}
for _ch in CAMMY_CHAINS:
    for _sj in (0, 5, 10, 15):
        for _co in (False, True):
            @test('cammy_kba', f'probe cammy high {_ch} sj {_sj} corner {_co}', p1='cammy+ken+akuma',
                  original=True, timeout=2000)
            def _(s, ch=_ch, sj=_sj, co=_co):
                cammy_route(s, 60, sj, 0, 0, 0, hit_n=25, mk=CAMMY_CHAINS[ch], buf=8, last_buf=0, kba_buf=6,
                            drill='236', corner=co)
                s.check('probe', lambda r: r.true(True, 'cammy', '-', cammy_heights(r)))


for _bf in (8, 11):
    for _sj in (5, 10):
        for _kb in (10, 14, 18, 24):
            @test('cammy_kba', f'probe cammy later {_bf} sj {_sj} kba {_kb}', p1='cammy+ken+akuma',
                  original=True, timeout=2000)
            def _(s, bf=_bf, sj=_sj, kb=_kb):
                cammy_route(s, 60, sj, 0, 0, 0, hit_n=25, mk=CAMMY_CHAINS['4+HP'], buf=bf, last_buf=0, kba_buf=kb,
                            drill='236')
                s.check('probe', lambda r: r.true(True, 'cammy', '-', cammy_heights(r)))


for _bf in (10, 11, 12):
    for _kb in (12, 13, 14, 15, 16):
        @test('cammy_kba', f'probe cammy window {_bf} kba {_kb}', p1='cammy+ken+akuma', original=True, timeout=2000)
        def _(s, bf=_bf, kb=_kb):
            cammy_route(s, 60, 5, 0, 0, 0, hit_n=25, mk=CAMMY_CHAINS['4+HP'], buf=bf, last_buf=0, kba_buf=kb,
                        drill='236')
            s.check('probe', lambda r: r.true(True, 'cammy', '-', cammy_heights(r)))


@test('cammy_kba', 'probe cammy hyper trace', p1='cammy+ken+akuma', original=True, timeout=2000)
def _(s):
    cammy_route(s, 60, 5, 0, 0, 0, hit_n=25, mk=CAMMY_CHAINS['4+HP'], buf=11, last_buf=0, kba_buf=14, drill='236')

    def tl(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        k0 = next((i for i, d in enumerate(rows) if d['act'] == 0x1D), None)
        if k0 is None:
            return 'no hyper'
        out = []
        for i in range(max(1, k0 - 4), len(rows)):
            d, a = rows[i], rows[i - 1]
            if (d['hs'] > 0 and a['hs'] == 0) or d['act'] != a['act'] or d['oact'] != a['oact'] \
                    or d['left'] != a['left'] or d['hp'] != a['hp'] or (i - k0) % 6 == 0:
                out.append((i - k0, d['act'], d['oact'], round(d['y']), round(d['oy']), round(d['x']),
                            d['left'], a['hp'] - d['hp'], d['cc']))
            if d['act'] != 0x1D and i > k0 + 5:
                break
        return out[:60]
    s.check('probe', lambda r: r.true(True, '(frame from the hyper, act, ryu act, y, ryu y, apart, dives left, '
                                            'damage, combo)', '-', tl(r)))





def mag_phase(r):
    """Per rep: speed_cnt and side 2's state at the dash MK's touch, Magneto's landing,
    side 2 leaving hitstun and the rising LK's touch; the gap (LK touch minus hitstun end)."""
    rows = [d for _, _, d in r.watches.get('w', [])]
    touch = [i for i in range(1, len(rows)) if rows[i]['hs'] > 0 and rows[i - 1]['hs'] == 0]
    out = []
    k = 0
    # the opener has 4 touches; each rep: rising LK, MK, dash LK, dash MK
    for j in range(3, len(touch), 4):
        mk = touch[j]
        nxt = touch[j + 1] if j + 1 < len(touch) else None
        land = next((i for i in range(mk + 1, len(rows)) if rows[i]['y'] <= 0.01 and rows[i - 1]['y'] > 0.01), None)
        free = next((i for i in range(mk + 1, len(rows)) if rows[i]['oact'] != 32 and rows[i - 1]['oact'] == 32), None)
        out.append({'rep': k - 1 if k else 'opener', 'mk spd': rows[mk]['spd'],
                    'land': (land - mk, rows[land]['spd']) if land else None,
                    'side 2 free': (free - mk, rows[free]['spd'], rows[free]['oact']) if free else None,
                    'next LK': (nxt - mk, rows[nxt]['spd'], rows[nxt - 1]['oact']) if nxt else None,
                    'gap': (nxt - free) if (nxt and free) else None})
        k += 1
    cc = max((d['cc'] for d in rows), default=0)
    return {'max combo': cc, 'reps': out[:6]}


for _sh in (None, 0, 1, 2, 3):
    @test('infinite_rework', f'probe magneto phase dash {_sh}', p1='magneto+ken+akuma', features=[], timeout=4000)
    def _(s, sh=_sh):
        mag_mid_rom(s, 4, 200, 90, 70, shift=sh)
        s.check('probe', lambda r: r.true(True, 'phase', '-', mag_phase(r)))

for _sh in (0, 1, 2, 3):
    @test('infinite_rework', f'probe magneto phase sj {_sh}', p1='magneto+ken+akuma', features=[], timeout=4000)
    def _(s, sh=_sh):
        mag_mid_rom(s, 4, 200, 90, 70, sj_shift=sh)
        s.check('probe', lambda r: r.true(True, 'phase', '-', mag_phase(r)))



for _py in (10, 25, 45, 70):
    for _how in ('2 9', '9 only'):
        @test('infinite_rework', f'probe magneto early sj y {_py} {_how}', p1='magneto+ken+akuma', features=[],
              timeout=4000)
        def _(s, py=_py, how=_how):
            mag_mid_rom(s, 4, 200, 90, 70, pre_y=py,
                        sj_in=None if how == '2 9' else [(9, [], 3), (5, [], 1)])
            s.check('probe', lambda r: r.true(True, 'phase', '-', mag_phase(r)))


# --- Magneto's ROM from the user's own play (build/autotest/magneto_rom_rec.csv) ---
# Their 31-hit combo, mid screen, in screen frames: cr.HP (df+HP); super jump (6, 9);
# sj.HK at y ~160; air dash df (LP+HP) 4 frames after it hits; df+LK 10 later; MK
# (LK again) 14 after that hits. Then each rep: on landing 2, 3, 9 (off the ground
# 8-9 frames later); LK at once; on some reps MK 7 frames after the LK hits; air dash
# down (2 + LP+HP) 17-19 frames after the last rising hit; d+LK 2 frames after the
# dash; MK 14-16 frames after the d+LK hits.
def mag_user_rom(s, reps, dash_after=17, mk_after=14, rising_mk=(True,), start=90, op_lk=7, op_mk=None, op_dash=3):
    s.watch('w', hp=s.pt[1].health, stun=s.pt[1].stun, dz=s.pt[1].dizzy, cc=s.pt[0].combo_cnt,
            y=s.pt[0].y, oy=s.pt[1].y, x=s.dist(), act=s.pt[0].act, oact=s.pt[1].act, hs=s.pt[1].hitstop,
            spd='u8(0x8C289621)')
    s.close_in(start)
    s.p1.seq([(3, ['HP'], 2), (5, [], 1)])                       # cr.HP (df+HP)
    soft(s, f'{s.pt[1].hitstop}>0', 30, 'cr.HP hits')
    s.wait(2)
    s.p1.seq([(6, [], 3), (9, [], 3), (5, [], 1)])               # super jump
    soft(s, f'{s.pt[0].y}>150', 40, 'up')
    s.p1.seq([(6, ['HK'], 2), (5, [], 1)])                       # sj.HK
    soft(s, f'{s.pt[1].hitstop}>0', 30, 'sj.HK hits')
    s.wait(op_dash)
    s.p1.seq([(3, ['LP', 'HP'], 2), (5, [], 1)])                 # air dash down-forward
    s.wait(op_lk)
    s.p1.seq([(3, ['LK'], 2), (5, [], 1)])                       # df+LK
    soft(s, f'{s.pt[1].hitstop}>0', 30, 'df+LK hits')
    s.wait((op_mk or mk_after) - 1)
    s.p1.seq([(3, ['LK'], 2), (5, [], 1)])                       # MK
    soft(s, f'{s.pt[1].hitstop}>0', 30, 'MK hits')
    stop = f'{s.pt[1].stun}==0'      # +0x233 is set by the cr.HP launch already: not a dizzy sign here
    for k in range(reps):
        mk = rising_mk[k % len(rising_mk)]
        soft(s, f'{s.pt[0].y}<=0.01 or {stop}', 90, f'rep {k}: landed')
        s.p1.seq([(2, [], 2), (3, [], 2), (9, [], 2), (5, [], 1)])   # super jump out of the landing
        soft(s, f'{s.pt[0].y}>20 or {stop}', 30, f'rep {k}: up')
        s.p1.seq([(5, ['LK'], 2), (5, [], 1)])                   # rising LK at once
        soft(s, f'{s.pt[1].hitstop}>0 or {stop}', 20, f'rep {k}: LK')
        if mk:
            s.wait(6)
            s.p1.seq([(5, ['LK'], 2), (5, [], 1)])               # rising MK
            soft(s, f'{s.pt[1].hitstop}>0 or {stop}', 20, f'rep {k}: MK')
        s.wait(dash_after - 1)
        s.p1.seq([(2, [], 1), (2, ['LP', 'HP'], 2), (2, ['LK'], 2), (5, [], 1)])   # dash down, d+LK
        soft(s, f'{s.pt[1].hitstop}>0 or {stop}', 20, f'rep {k}: d+LK')
        s.wait(mk_after - 1)
        s.p1.seq([(5, ['LK'], 2), (5, [], 1)])                   # MK
        soft(s, f'{s.pt[1].hitstop}>0 or {stop}', 30, f'rep {k}: MK')
    s.wait(120)
    s.unwatch('w')


def user_rom_summary(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    ccs = [d['cc'] for d in rows]
    hits = sum(1 for a, b in zip(rows, rows[1:]) if b['hp'] < a['hp'])
    first_drop = next((a['cc'] for a, b in zip(rows, rows[1:]) if b['cc'] < a['cc'] and a['cc'] > 0), None)
    return {'hits': hits, 'max combo': max(ccs or [0]), 'first combo ended at': first_drop,
            'counter lowest': min((d['stun'] for d in rows), default=None),
            'side 2 acts': sorted(set(d['oact'] for d in rows))}


for _da in (16, 17, 18, 19):
    for _ma in (13, 14, 15, 16):
        for _mk in ('all', 'none'):
            @test('infinite_rework', f'probe user rom dash {_da} mk {_ma} rising {_mk}', p1='magneto+ken+akuma',
                  features=[], timeout=5000)
            def _(s, da=_da, ma=_ma, mk=_mk):
                mag_user_rom(s, 10, dash_after=da, mk_after=ma, rising_mk=(mk == 'all',))
                s.check('probe', lambda r: r.true(True, 'rom', '-', user_rom_summary(r)))


def user_rom_trace(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    out = []
    for i in range(1, len(rows)):
        d, a = rows[i], rows[i - 1]
        if d['hs'] > 0 and a['hs'] == 0:
            out.append(f"{i}:T{d['cc']} M{d['y']:.0f} R{d['oy']:.0f} s{d['stun']}")
        if d['cc'] < a['cc']:
            out.append(f"{i}:DROP@{a['cc']} R{a['oact']}->{d['oact']}")
        if d['y'] <= 0.01 < a['y']:
            out.append(f"{i}:land")
        if a['oact'] == 32 and d['oact'] != 32:
            out.append(f"{i}:Rfree({d['oact']})")
    return ' '.join(out)


@test('infinite_rework', 'probe user rom trace', p1='magneto+ken+akuma', features=[], timeout=6000)
def _(s):
    mag_user_rom(s, 14, dash_after=16, mk_after=14, rising_mk=(True,))
    s.check('probe', lambda r: r.true(True, 'rom', '-', user_rom_trace(r)))



def rom_combos(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    out, top = [], 0
    for a, b in zip(rows, rows[1:]):
        top = max(top, a['cc'])
        if b['cc'] < a['cc'] and a['cc'] > 0:
            out.append((a['cc'], a['stun'], b['stun'], a['oact'], b['oact']))
    return {'combos (hits, counter before, after, R act)': out[:6], 'max': max([c[0] for c in out] + [top])}


for _om in (14, 15, 16, 17):
    for _ol in (6, 7, 8):
        @test('infinite_rework', f'probe user rom opener mk {_om} lk {_ol}', p1='magneto+ken+akuma',
              features=['infinite_rework'], original=True, timeout=6000)
        def _(s, om=_om, ol=_ol):
            mag_user_rom(s, 16, dash_after=16, mk_after=14, rising_mk=(True,), op_lk=ol, op_mk=om)
            s.check('probe', lambda r: r.true(True, 'rom', '-', rom_combos(r)))


def iron_trace(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    out, last = [], None
    for i, d in enumerate(rows):
        k = (d['act'], d['y'] > 0.5, d['hs'] > 0, d['me'], d['my'] > 0.5)
        if k != last:
            out.append(f"{i}:K{d['act']:x}{'^' if d['y'] > 0.5 else ''}{'*' if d['hs'] > 0 else ''}"
                       f" hp{d['hp']} I{d['me']:x}{'^' if d['my'] > 0.5 else ''} dx{d['x']:.0f} Ky{d['y']:.0f} Iy{d['my']:.0f}")
            last = k
    return ' '.join(out)


def iron_chain(s, after_snap, lk_at, hard=False, second=(8, 'HP'), delay=0):
    """Snapback, an early jump, j.LK as Ken arrives, j.u+HP once it has touched."""
    wait = s.until if hard else (lambda c, t, l: soft(s, c, t, l))
    s.p1.hold(6)
    s.until(f'{s.pt[1].x}>1240', 700, 'corner')
    s.p1.release()
    s.wait(10)
    s.watch('w', act=s.c[3].act, y=s.c[3].y, hp=s.c[3].health, be=s.c[3].be, me=s.pt[0].act,
            my=s.pt[0].y, sj=s.c[3].sjump, x=f'math.abs({s.pt[0].x}-{s.c[3].x})', hs=s.c[3].hitstop,
            cc=s.pt[0].combo_cnt)
    s.p1.motion('236', 'A1')
    s.until(f'{s.pt[1].act}~=0', 60, 'snapped')
    s.p2.hold(4)
    s.wait(after_snap)
    s.p1.seq([(8, [], 3), (5, [], 1)])
    wait(f'{s.pt[0].y}>20', 20, 'up')
    s.wait(lk_at)
    s.p1.seq([(5, ['LK'], 2), (5, [], 1)])                    # j.LK
    wait(f'{s.c[3].hitstop}>0', 20, 'j.LK touches Ken')
    wait(f'{s.c[3].hitstop}==0', 20, 'its stop is over')
    if delay:
        s.wait(delay)
    s.p1.seq([(second[0], [second[1]], 2), (5, [], 1)])       # the second attack
    wait(f'{s.c[3].hitstop}>0', 25, 'the second attack touches Ken')
    s.wait(20)
    s.unwatch('w')


for _a in (38, 42, 46):
    for _l in (8, 11, 14, 17):
        @test('incoming_super_jump', f'probe iron chain snap {_a} lk {_l}', p1='iron_man+ken+akuma', original=True, timeout=2400)
        def _(s, a=_a, l=_l):
            iron_chain(s, a, l)
            s.check('probe', lambda r: r.true(True, 'trace', '-', iron_trace(r)))


for _a in (50, 54, 58, 62, 66):
    for _l in (0, 3, 6, 9):
        @test('incoming_super_jump', f'probe iron late snap {_a} lk {_l}', p1='iron_man+ken+akuma', original=True, timeout=2400)
        def _(s, a=_a, l=_l):
            iron_chain(s, a, l)
            s.check('probe', lambda r: r.true(True, 'trace', '-', iron_trace(r)))


for _a, _l in ((58, 9), (62, 3), (62, 6), (66, 3)):
    for _sec in ((5, 'LK'), (5, 'HK'), (5, 'HP'), (2, 'HK')):
        @test('incoming_super_jump', f'probe iron second {_sec[0]}{_sec[1]} snap {_a} lk {_l}', p1='iron_man+ken+akuma',
              original=True, timeout=2400)
        def _(s, a=_a, l=_l, sec=_sec):
            iron_chain(s, a, l, second=sec)
            s.check('probe', lambda r: r.true(True, 'trace', '-', iron_trace(r)))


for _a, _l in ((58, 9), (62, 3), (66, 3)):
    for _d in (2, 4, 6, 8, 10):
        @test('incoming_super_jump', f'probe iron delay {_d} snap {_a} lk {_l}', p1='iron_man+ken+akuma',
              original=True, timeout=2400)
        def _(s, a=_a, l=_l, d=_d):
            iron_chain(s, a, l, second=(2, 'HK'), delay=d)
            s.check('probe', lambda r: r.true(True, 'trace', '-', iron_trace(r)))


def iron_break(s, after_snap, uhp, second, hard=False):
    """Snapback, a jump, j.u+HP as Ken drops in (blocked), then `second` the frame Ken leaves
    his guard, both still in the air."""
    wait = s.until if hard else (lambda c, t, l: soft(s, c, t, l))
    s.p1.hold(6)
    s.until(f'{s.pt[1].x}>1240', 700, 'corner')
    s.p1.release()
    s.wait(10)
    s.watch('w', act=s.c[3].act, y=s.c[3].y, hp=s.c[3].health, be=s.c[3].be, me=s.pt[0].act,
            my=s.pt[0].y, sj=s.c[3].sjump, x=f'math.abs({s.pt[0].x}-{s.c[3].x})', hs=s.c[3].hitstop,
            cc=s.pt[0].combo_cnt)
    s.p1.motion('236', 'A1')
    s.until(f'{s.pt[1].act}~=0', 60, 'snapped')
    s.p2.hold(4)
    s.wait(after_snap)
    s.p1.seq([(8, [], 3), (5, [], 1)])
    wait(f'{s.pt[0].y}>20', 20, 'up')
    s.wait(uhp)
    s.p1.seq([(8, ['HP'], 2), (5, [], 1)])                    # j.u+HP
    wait(f'{s.c[3].hitstop}>0', 25, 'j.u+HP touches Ken')
    wait(f'{s.c[3].hitstop}==0', 20, 'its stop is over')
    wait(f'{s.c[3].act}~=0x13', 40, 'Ken leaves his guard')
    wait(f'{s.pt[0].act}==3', 40, 'Iron Man can attack again')
    s.p1.seq([(second[0], [second[1]], 2), (5, [], 1)])
    wait(f'{s.c[3].hitstop}>0', 25, 'the second attack touches Ken')
    s.wait(20)
    s.unwatch('w')


for _a in (44, 46, 48, 50, 52):
    for _sec in ((5, 'LK'), (2, 'HK'), (5, 'HK')):
        @test('incoming_super_jump', f'probe iron break {_sec[0]}{_sec[1]} snap {_a}', p1='iron_man+ken+akuma',
              original=True, timeout=2400)
        def _(s, a=_a, sec=_sec):
            iron_break(s, a, max(0, 14 - (a - 42)), sec)
            s.check('probe', lambda r: r.true(True, 'trace', '-', iron_trace(r)))


for _a in (50, 53, 56, 59, 62):
    for _sec in ((5, 'LK'), (8, 'HP'), (5, 'LP'), (2, 'HK')):
        @test('incoming_super_jump', f'probe iron free {_sec[0]}{_sec[1]} snap {_a}', p1='iron_man+ken+akuma',
              original=True, timeout=2400)
        def _(s, a=_a, sec=_sec):
            iron_break(s, a, max(0, 14 - (a - 42)), sec)
            s.check('probe', lambda r: r.true(True, 'trace', '-', iron_trace(r)))


def iron_rejump(s, after_snap, uhp, jdir=8, lk_after=0, hard=False):
    """Snapback, a jump, j.u+HP as Ken drops in (blocked); on landing a second jump and j.LK
    while Ken, out of his guard, is still falling."""
    wait = s.until if hard else (lambda c, t, l: soft(s, c, t, l))
    s.p1.hold(6)
    s.until(f'{s.pt[1].x}>1240', 700, 'corner')
    s.p1.release()
    s.wait(10)
    s.watch('w', act=s.c[3].act, y=s.c[3].y, hp=s.c[3].health, be=s.c[3].be, me=s.pt[0].act,
            my=s.pt[0].y, sj=s.c[3].sjump, x=f'math.abs({s.pt[0].x}-{s.c[3].x})', hs=s.c[3].hitstop,
            cc=s.pt[0].combo_cnt)
    s.p1.motion('236', 'A1')
    s.until(f'{s.pt[1].act}~=0', 60, 'snapped')
    s.p2.hold(4)
    s.wait(after_snap)
    s.p1.seq([(8, [], 3), (5, [], 1)])
    wait(f'{s.pt[0].y}>20', 20, 'up')
    s.wait(uhp)
    s.p1.seq([(8, ['HP'], 2), (5, [], 1)])                    # j.u+HP
    wait(f'{s.c[3].hitstop}>0', 25, 'j.u+HP touches Ken')
    wait(f'{s.pt[0].y}<=0.01', 60, 'Iron Man lands')
    s.p1.seq([(jdir, [], 3), (5, [], 1)])                     # jump again
    wait(f'{s.pt[0].y}>0.5', 20, 'up again')
    if lk_after:
        s.wait(lk_after)
    s.p1.seq([(5, ['LK'], 2), (5, [], 1)])                    # j.LK
    wait(f'{s.c[3].hitstop}>0', 25, 'j.LK touches Ken')
    s.wait(20)
    s.unwatch('w')


for _a in (34, 37, 40, 42):
    for _j in (8, 9):
        for _w in (0, 2):
            @test('incoming_super_jump', f'probe iron rejump {_j} lk {_w} snap {_a}', p1='iron_man+ken+akuma',
                  original=True, timeout=2400)
            def _(s, a=_a, j=_j, w=_w):
                iron_rejump(s, a, 14 + (42 - a), j, w)
                s.check('probe', lambda r: r.true(True, 'trace', '-', iron_trace(r)))


def zg_trace(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    out, last = [], None
    for i, d in enumerate(rows):
        k = (d['ra'], d['za'], d['zy'] > 0.5, d['rhs'] > 0, d['zhs'] > 0)
        if k != last:
            out.append(f"{i}:R{d['ra']:x}{'*' if d['rhs'] > 0 else ''} Z{d['za']:x}{'*' if d['zhs'] > 0 else ''}"
                       f" dx{d['dx']:.0f} zy{d['zy']:.0f} rhp{d['rhp']} zhp{d['zhp']}")
            last = k
    return ' '.join(out)


def zg_watch(s):
    s.watch('w', ra=s.pt[0].act, za=s.pt[1].act, dx=f'{s.pt[1].x}-{s.pt[0].x}', zy=s.pt[1].y,
            rhs=s.pt[0].hitstop, zhs=s.pt[1].hitstop, rhp=s.pt[0].health, zhp=s.pt[1].health,
            rdir=s.pt[0].field(0x1D2), gt=s.pt[0].field(0x1DD, 's8'))


for _d in (250, 350):
    for _at in (10, 16):
        @test('proximity_guard_backdash', f'probe zangief splash dist {_d} at {_at}', p2='zangief+ken+akuma', original=True)
        def _(s, d=_d, at=_at):
            s.close_in(d)
            zg_watch(s)
            s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])                    # super jump forward
            soft(s, f'{s.pt[1].y}>20', 20, 'up')
            s.wait(at)
            s.p2.seq([(5, ['LP'], 2), (5, [], 1)])                            # j.LP
            s.wait(8)
            s.p2.seq([(2, ['HP'], 2), (5, [], 1)])                            # body splash (j.d+HP)
            soft(s, f'{s.pt[1].y}<=0.01', 120, 'lands')
            s.wait(30)
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'trace', '-', zg_trace(r)))


for _d in (300, 450):
    for _at in (20, 30, 40):
        @test('proximity_guard_backdash', f'probe zangief bodysplash dist {_d} at {_at}', p2='zangief+ken+akuma')
        def _(s, d=_d, at=_at):
            s.close_in(d)
            zg_watch(s)
            s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])                    # super jump forward
            soft(s, f'{s.pt[1].y}>20', 20, 'up')
            s.wait(at)
            s.p2.seq([(2, ['HP'], 2), (5, [], 1)])                            # body splash (j.d+HP)
            soft(s, f'{s.pt[1].y}<=0.01', 120, 'lands')
            s.wait(30)
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'trace', '-', zg_trace(r)))


def zg_trace2(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    out, last = [], None
    for i, d in enumerate(rows):
        k = (d['ra'], d['za'], d['zy'] > 0.5, d['rhs'] > 0, d['zhs'] > 0, d['rdir'], d['dx'] > 0)
        if k != last:
            out.append(f"{i}:R{d['ra']:x}{'*' if d['rhs'] > 0 else ''}/{d['rdir']} Z{d['za']:x}{'*' if d['zhs'] > 0 else ''}"
                       f" dx{d['dx']:.0f} zy{d['zy']:.0f} hp{d['rhp']}/{d['zhp']}")
            last = k
    return ' '.join(out)


def zg_double(s, dash_at, how='pp', srk=True, hard=False):
    wait = s.until if hard else (lambda c, t, l: soft(s, c, t, l))
    s.close_in(300)
    zg_watch(s)
    s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])                    # Zangief: super jump forward
    wait(f'{s.pt[1].y}>20', 20, 'Zangief up')
    s.wait(dash_at)
    s.p1.seq([(6, [], 2), (5, [], 2), (6, [], 2), (5, [], 1)])         # Ryu: forward dash, under him
    s.wait(20 - dash_at - 9 if dash_at < 11 else 0)
    s.p2.seq([(2, ['HP'], 2), (5, [], 1)], wait=False)                # body splash
    wait(f'({s.pt[1].x}-{s.pt[0].x})<0', 60, 'Ryu passes under')
    s.p1.hold(4)                                                       # guard (back as he faces)
    wait(f'{s.pt[0].act}==0x12', 60, 'Ryu in proximity guard')
    if how == 'pp':
        s.p1.seq([(4, ['LP', 'HP'], 3)])
    else:
        s.p1.release()
        s.p1.seq([(5, [], 2), (4, [], 3), (5, [], 2), (4, [], 3)])
    s.p1.release()
    wait(f'{s.pt[1].y}<=0.01', 90, 'Zangief lands')
    if srk:
        s.p1.seq([(6, [], 2), (2, [], 2), (3, ['HP'], 3), (5, [], 1)])  # Shoryuken
    s.wait(40)
    s.unwatch('w')


for _t in (4, 10, 16, 22):
    for _h in ('pp', 'tap'):
        @test('proximity_guard_backdash', f'probe zangief double {_h} dash {_t}', p2='zangief+ken+akuma', original=True)
        def _(s, t=_t, h=_h):
            zg_double(s, t, h)
            s.check('probe', lambda r: r.true(True, 'trace', '-', zg_trace2(r)))


def wolv_summary(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    hits = sum(1 for a, b in zip(rows, rows[1:]) if b['hp'] < a['hp'])
    dz = next((sum(1 for a, b in zip(rows[:i], rows[1:i + 1]) if b['hp'] < a['hp'])
               for i, d in enumerate(rows) if d['dz']), None)
    drops = [a['cc'] for a, b in zip(rows, rows[1:]) if b['cc'] < a['cc']]
    sped = next((i for i, d in enumerate(rows) if not d['su']), None)
    hits_sped = sum(1 for a, b in zip(rows[:sped], rows[1:sped]) if b['hp'] < a['hp']) if sped else hits
    return {'hits': hits, 'hits while sped': hits_sped, 'dizzy at hit': dz, 'combo drops': drops[:5],
            'max cc': max((d['cc'] for d in rows), default=0), 'counter lowest': min((d['stun'] for d in rows), default=None)}


from test_base import wolv_string as _wolv_string  # noqa: E402

for _d in (7, 9, 11, 13):
    @test('ground_normal_weights', f'probe wolv magic dash {_d}', p1='wolverine+ken+akuma', original=True, timeout=3500)
    def _(s, d=_d):
        _wolv_string(s, ['LP', 'LK', 'LP', 'LK'], d, 16)
        s.check('probe', lambda r: r.true(True, 'wolv', '-', wolv_summary(r)))


def wolv_hits(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    out = []
    for i in range(1, len(rows)):
        a, b = rows[i - 1], rows[i]
        if b['hp'] < a['hp']:
            out.append(f"{i}:c{b['cc']}")
        if b['cc'] < a['cc']:
            out.append(f"{i}:DROP")
        if a['oact'] == 32 and b['oact'] != 32:
            out.append(f"{i}:free{b['oact']}")
    return ' '.join(out[:60])


@test('ground_normal_weights', 'probe wolv magic trace', p1='wolverine+ken+akuma', timeout=3500)
def _(s):
    _wolv_string(s, ['LP', 'LK', 'LP', 'LK'], 13, 8)
    s.check('probe', lambda r: r.true(True, 'wolv', '-', wolv_hits(r)))


for _d in (9, 11, 13):
    @test('ground_normal_weights', f'probe wolv corner dash {_d}', p1='wolverine+ken+akuma', original=True, timeout=3500)
    def _(s, d=_d):
        s.p1.hold(6)
        s.until(f'{s.pt[1].x}>1240', 700, 'corner')
        s.p1.hold(4)                               # back off: the Charge's activation hits close in
        s.wait(40)
        s.p1.release()
        s.wait(5)
        _wolv_string(s, ['LP', 'LK', 'LP', 'LK'], d, 16, place=None)
        s.check('probe', lambda r: r.true(True, 'wolv', '-', (wolv_summary(r), wolv_hits(r)[:300])))


for _n in (120, 160, 200):
    @test('ground_normal_weights', f'probe wolv lead {_n}', p1='wolverine+ken+akuma', original=True, timeout=3500)
    def _(s, n=_n):
        s.p1.hold(6)
        s.until(f'{s.pt[1].x}>1240', 700, 'corner')
        s.p1.hold(4)
        s.wait(40)
        s.p1.release()
        s.wait(5)
        _wolv_string(s, ['LP', 'LK', 'LP', 'LK'], 11, 16, place=None, near=n, lead_dash=True)
        s.check('probe', lambda r: r.true(True, 'wolv', '-', (wolv_summary(r), wolv_hits(r)[:120])))


@test('ground_normal_weights', 'probe wolv rep1 trace', p1='wolverine+ken+akuma', features=[], timeout=3500)
def _(s):
    s.p1.hold(6)
    s.until(f'{s.pt[1].x}>1240', 700, 'corner')
    s.p1.hold(4)
    s.wait(40)
    s.p1.release()
    s.wait(5)
    s.watch('t', vbl='VBL()', a=s.pt[0].act, o=s.pt[1].act, cc=s.pt[0].combo_cnt, hs=s.pt[1].hitstop,
            dx=f'{s.pt[1].x}-{s.pt[0].x}', hp=s.pt[1].health)
    _wolv_string(s, ['LP', 'LK', 'LP', 'LK'], 11, 3, place=None, near=160, lead_dash=True)

    def tr(r):
        rows = [d for _, _, d in r.watches.get('t', [])]
        out, last = [], None
        for d in rows:
            k = (d['a'], d['o'], d['cc'], d['hs'] > 0)
            if k != last:
                out.append(f"{d['vbl']}:W{d['a']:x} R{d['o']:x} c{d['cc']}{'*' if d['hs'] else ''} dx{d['dx']:.0f}")
                last = k
        return ' '.join(out[-70:])
    s.check('probe', lambda r: r.true(True, 'tr', '-', tr(r)))


for _bo in (20, 30):
    for _d in (10, 11):
        for _g in (0, 1):
            @test('ground_normal_weights', f'probe wolv tight back {_bo} dash {_d} gap {_g}', p1='wolverine+ken+akuma',
                  features=['ground_normal_weights'], timeout=3500)
            def _(s, bo=_bo, d=_d, g=_g):
                s.p1.hold(6)
                s.until(f'{s.pt[1].x}>1240', 700, 'corner')
                s.p1.hold(4)
                s.wait(bo)
                s.p1.release()
                s.wait(5)
                _wolv_string(s, ['LP', 'LK', 'LP', 'LK'], d, 16, place=None, near=200, lead_dash=True, gap=g)
                s.check('probe', lambda r: r.true(True, 'wolv', '-', wolv_summary(r)))


def sonson_chain(s, k, follow='HK', stance=5):
    s.close_in(80)
    s.watch('w', act=s.pt[0].act, oact=s.pt[1].act, ohp=s.pt[1].health, hs=s.pt[1].hitstop)
    s.p1.seq([(2, ['LP'], 2), (2, [], 1)])                    # cr.LP
    s.until(f'{s.pt[1].hitstop}>0', 30, 'cr.LP hits')
    s.until(f'{s.pt[1].hitstop}==0', 30, 'stop over')
    s.p1.seq([(2, ['LP'], 2), (2, [], 1)])                    # cr.MP (LP again)
    s.until(f'{s.pt[1].hitstop}>0', 30, 'cr.MP hits')
    s.p2.hold(1)                                              # Ryu blocks low the moment he can
    if k:
        s.wait(k)
    s.p1.seq([(stance, [follow], 2), (5, [], 1)])             # the chain's next hit
    s.wait(50)
    s.p2.release()
    s.unwatch('w')


def sonson_sum(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    hp = [d['ohp'] for d in rows]
    drops = [a - b for a, b in zip(hp, hp[1:]) if b < a]
    guarded = any(d['oact'] in (0x12, 0x13) for d in rows)
    return {'damage': drops, 'guarded': guarded}


for _k in range(0, 21, 2):
    @test('medium_stun', f'probe sonson chain {_k:02d}', p1='sonson+ken+akuma', original=True)
    def _(s, k=_k):
        sonson_chain(s, k)
        s.check('probe', lambda r: r.true(True, 'sonson', '-', sonson_sum(r)))


@test('medium_stun', 'probe sonson hitstun', p1='sonson+ken+akuma', original=True)
def _(s):
    s.close_in(80)
    s.watch('t', vbl='VBL()', o=s.pt[1].act, hs=s.pt[1].hitstop, hp=s.pt[1].health, a=s.pt[0].act)
    s.p1.seq([(2, ['LP'], 2), (2, [], 1)])
    s.until(f'{s.pt[1].hitstop}>0', 30, 'cr.LP hits')
    s.until(f'{s.pt[1].hitstop}==0', 30, 'stop over')
    s.p1.seq([(2, ['LP'], 2), (2, [], 1)])
    s.wait(70)
    s.unwatch('t')

    def tr(r):
        rows = [d for _, _, d in r.watches.get('t', [])]
        out, last = [], None
        for d in rows:
            k = (d['o'], d['hs'] > 0, d['a'], d['hp'])
            if k != last:
                out.append(f"{d['vbl']}:R{d['o']:x}{'*' if d['hs'] else ''} S{d['a']:x} hp{d['hp']}")
                last = k
        return ' '.join(out)
    s.check('probe', lambda r: r.true(True, 'tr', '-', tr(r)))


for _f in ('HP', 'LK', 'HK'):
    for _st in (2, 5):
        @test('medium_stun', f'probe sonson follow {_st}{_f}', p1='sonson+ken+akuma', original=True)
        def _(s, f=_f, st=_st):
            s.close_in(80)
            s.watch('w', act=s.pt[0].act, oact=s.pt[1].act, ohp=s.pt[1].health, hs=s.pt[1].hitstop)
            s.p1.seq([(2, ['LP'], 2), (2, [], 1)])
            s.until(f'{s.pt[1].hitstop}>0', 30, 'cr.LP hits')
            s.until(f'{s.pt[1].hitstop}==0', 30, 'stop over')
            s.p1.seq([(2, ['LP'], 2), (2, [], 1)])
            s.until(f'{s.pt[1].hitstop}>0', 30, 'cr.MP hits')
            s.p2.hold(1)
            s.p1.seq([(st, [f], 2), (5, [], 1)])
            s.wait(50)
            s.p2.release()
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'sonson', '-', sonson_sum(r)))


for _k in (0, 1, 2, 3, 4, 6):
    @test('medium_stun', f'probe sonson shk {_k}', p1='sonson+ken+akuma', original=True)
    def _(s, k=_k):
        sonson_chain(s, k, follow='HK')
        s.check('probe', lambda r: r.true(True, 'sonson', '-', sonson_sum(r)))


def zg_frames(r, name='t'):
    rows = [d for _, _, d in r.watches.get(name, [])]
    out, last = [], None
    for d in rows:
        k = (d['ra'], d['rdir'], d['za'], d['zy'] > 0.5, d['rhs'] > 0)
        if k != last or True:
            out.append(f"{d['vbl']}:R{d['ra']:x}/{d['rdir']} Z{d['za']:x} dx{d['dx']:.0f} zy{d['zy']:.0f}")
        last = k
    return ' '.join(out)


def zg_under(s, mode, start=300, splash_at=20, t0=10):
    s.close_in(start)
    s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])                    # Zangief: super jump forward
    s.until(f'{s.pt[1].y}>20', 20, 'Zangief up')
    if mode == 'dash':
        s.wait(t0)
        s.p1.seq([(6, [], 2), (5, [], 2), (6, [], 2), (5, [], 1)], wait=False)
    else:
        s.p1.hold(6)                                                   # walk under
    s.wait(max(0, splash_at - (t0 if mode == 'dash' else 0)))
    s.p2.seq([(2, ['HP'], 2), (5, [], 1)], wait=False)                # body splash
    s.until(f'({s.pt[1].x}-{s.pt[0].x})<0', 80, 'Ryu passes under')
    s.p1.hold(4)                                                       # screen-left: back in his old facing
    s.watch('t', vbl='VBL()', ra=s.pt[0].act, rdir=s.pt[0].field(0x1D2), za=s.pt[1].act,
            dx=f'{s.pt[1].x}-{s.pt[0].x}', zy=s.pt[1].y, rhs=s.pt[0].hitstop)
    s.wait(45)
    s.unwatch('t')
    s.p1.release()


for _m, _st in (('dash', 300), ('walk', 200), ('walk', 300)):
    @test('proximity_guard_backdash', f'probe zangief under {_m} {_st}', p2='zangief+ken+akuma', original=True)
    def _(s, m=_m, st=_st):
        zg_under(s, m, st)
        s.check('probe', lambda r: r.true(True, 'tr', '-', zg_frames(r)))


def zg_walk_bd(s, delay, how='tap', start=300, srk=True, hard=False):
    wait = s.until if hard else (lambda c, t, l: soft(s, c, t, l))
    s.close_in(start)
    s.watch('t', vbl='VBL()', ra=s.pt[0].act, rdir=s.pt[0].field(0x1D2), za=s.pt[1].act,
            dx=f'{s.pt[1].x}-{s.pt[0].x}', zy=s.pt[1].y, rhs=s.pt[0].hitstop, zhp=s.pt[1].health,
            rhp=s.pt[0].health, zhs=s.pt[1].hitstop)
    s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])                    # Zangief: super jump forward
    wait(f'{s.pt[1].y}>20', 20, 'Zangief up')
    s.p1.hold(6)                                                       # Ryu walks under him
    s.wait(20)
    s.p2.seq([(2, ['HP'], 2), (5, [], 1)], wait=False)                # body splash
    wait(f'({s.pt[1].x}-{s.pt[0].x})<0', 80, 'Ryu passes under')
    s.p1.hold(4)                                                       # screen-left (he still faces right)
    wait(f'{s.pt[0].act}==0x12', 40, 'Ryu in proximity guard')
    wait(f'({s.pt[1].x}-{s.pt[0].x})<0 and {s.pt[0].field(0x1D2)}==1', 30, 'Zangief behind him, Ryu unturned')
    if delay:
        s.wait(delay)
    s.mark('bd')
    if how == 'tap':
        s.p1.release()
        s.p1.seq([(5, [], 2), (4, [], 3), (5, [], 2), (4, [], 3)])     # <- <- (his back)
        s.p1.hold(4)
    elif how == 'tap1':
        s.p1.seq([(5, [], 1), (4, [], 2), (5, [], 1), (4, [], 2)])     # <- <- with 1-frame gaps, from the held <-
    elif how == 'tap0':
        s.p1.seq([(4, [], 1), (5, [], 1), (4, [], 3)])                  # the held <- counts as the first tap
    else:
        s.p1.seq([(4, ['LP', 'HP'], 3)])
    wait(f'{s.pt[1].y}<=0.01', 90, 'Zangief lands')
    s.p1.release()
    if srk:
        s.p1.seq([(6, [], 2), (2, [], 2), (3, ['HP'], 3), (5, [], 1)])  # Shoryuken
    s.wait(40)
    s.unwatch('t')


def zg_bd_sum(r):
    rows = [d for _, _, d in r.watches.get('t', [])]
    bd = r.marks.get('bd')
    after = [d for d in rows if bd and d['vbl'] >= bd[0]]
    acts = []
    for d in after[:30]:
        a = f"{d['ra']:x}/{d['rdir']}"
        if not acts or acts[-1] != a:
            acts.append(a)
    zl = next((d for d in rows if d['za'] in (4, 8) and d['zy'] <= 0.5), None)
    zhit = [d['vbl'] for a, d in zip(rows, rows[1:]) if d['zhp'] < a['zhp']]
    rhit = [d['vbl'] for a, d in zip(rows, rows[1:]) if d['rhp'] < a['rhp']]
    return {'ryu acts after the input': acts[:8], 'dx at Zangief landing': round(zl['dx']) if zl else None,
            'Zangief hit at': zhit[:3], 'Ryu hit at': rhit[:3]}


for _d in (0, 3, 6):
    for _h in ('tap', 'pp'):
        @test('proximity_guard_backdash', f'probe zangief bd {_h} {_d}', p2='zangief+ken+akuma', original=True)
        def _(s, d=_d, h=_h):
            zg_walk_bd(s, d, h)
            s.check('probe', lambda r: r.true(True, 'bd', '-', zg_bd_sum(r)))


for _d in (0, 2, 4):
    for _h in ('tap1', 'tap0'):
        @test('proximity_guard_backdash', f'probe zangief bd2 {_h} {_d}', p2='zangief+ken+akuma', original=True)
        def _(s, d=_d, h=_h):
            zg_walk_bd(s, d, h)
            s.check('probe', lambda r: r.true(True, 'bd', '-', zg_bd_sum(r)))


for _st in (260, 300, 340):
    for _d in (0, 2, 4, 5):
        @test('proximity_guard_backdash', f'probe zangief bdsrk start {_st} d {_d}', p2='zangief+ken+akuma',
              features=['proximity_guard_backdash'])
        def _(s, st=_st, d=_d):
            zg_walk_bd(s, d, 'pp', start=st)
            s.check('probe', lambda r: r.true(True, 'bd', '-', zg_bd_sum(r)))


def zg_bd_full(r):
    rows = [d for _, _, d in r.watches.get('t', [])]
    bd = r.marks.get('bd')
    out, last = [], None
    for a, d in zip(rows, rows[1:]):
        if not bd or d['vbl'] < bd[0]:
            continue
        k = (d['ra'], d['rdir'], d['za'])
        hit = d['zhp'] < a['zhp']
        if k != last or hit:
            out.append(f"{d['vbl'] - bd[0]}:R{d['ra']:x}/{d['rdir']} Z{d['za']:x} dx{d['dx']:.0f} zy{d['zy']:.0f}{' ZHIT' if hit else ''}")
            last = k
    return ' '.join(out)


@test('proximity_guard_backdash', 'probe zangief bd260', p2='zangief+ken+akuma', original=True)
def _(s):
    zg_walk_bd(s, 0, 'pp', start=260)
    s.check('probe', lambda r: r.true(True, 'bd', '-', zg_bd_full(r)))


DMG_ROUTES = {
    'lk-lp-hp-shinku': [('LK', 2), ('LP', 2), ('HP', 5)],
    'lp-lk-hp-shinku': [('LP', 5), ('LK', 5), ('HP', 5)],
    'hp-shinku': [('HP', 5)],
}

for _n, _r in DMG_ROUTES.items():
    @test('damage_taken_cap', f'probe dmg {_n}', p2='akuma+ken+ryu', original=True)
    def _(s, route=_r):
        s.close_in(80)
        s.watch('w', hp=s.pt[1].health, cc=s.pt[0].combo_cnt)
        for b, d in route:
            s.until(f'{s.pt[1].hitstop}==0', 30, 'free')
            s.p1.seq([(d, [b], 2), (5, [], 1)])
            soft(s, f'{s.pt[1].hitstop}>0', 25, b + ' hits')
        s.p1.seq([(2, [], 2), (3, [], 2), (6, ['LP', 'HP'], 3), (5, [], 1)])   # Shinku Hadouken
        s.wait(150)
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'dmg', '-', {'drops': r.drops('w', 'hp'), 'total': sum(r.drops('w', 'hp')),
                                                              'last': r.values('w', 'hp')[-1:], 'combo': max(r.values('w', 'cc') or [0])}))


from test_base import soft_hit


KRND = 0x8C1F9D7C        # Krnd0, Krnd1: Rnd() (o_sub1.c) at 8C03319E


def krnd_states(n, step):
    k0, k1, out = 1, 0xC3, []
    for i in range(n * step):
        tmp = ((k0 << 8) + k1) * 3 // 256 & 0xFFFF
        k1 = (k1 + tmp) & 0xFF
        k0 = tmp & 0xFF
        if i % step == 0:
            out.append((k0, k1))
    return out


def cammy_probe(s, air, gap, drill=True, delay=5, between=11, pos=None, pre=0, seed=None):
    if pre:
        s.wait(pre)                      # idle frames first: the game's Rnd() is elsewhere when the dives start
    s.meter(0, bars=3)
    if pos:
        s.place(*pos)
        s.wait(10)
    else:
        s.close_in(60)
    s.watch('w', vbl='VBL()', act=s.pt[0].act, left=s.pt[0].field(0x2B0), oact=s.pt[1].act, cc=s.pt[0].combo_cnt,
            y=s.pt[0].y, oy=s.pt[1].y, hp=s.pt[1].health, hs=s.pt[1].hitstop, krnd=f'u16({KRND})')
    s.p1.seq([(2, ['HP'], 2)])
    s.until(f'{s.pt[1].hitstop}>0', 30, 'launched')
    s.p1.hold(8)
    s.until(f'{s.pt[0].y}>40', 40, 'up')
    s.p1.release()
    s.wait(delay)
    for i, b in enumerate(air):
        s.p1.seq([(5, [b], 2), (5, [], 1)])
        soft_hit(s, f'air {i}', 25)
        s.wait(0 if i == len(air) - 1 else between)
    if drill:
        s.wait(0)
        s.p1.motion('236', 'HK', step=2)
        soft_hit(s, 'drill', 30)
    s.wait(gap)
    if seed:                             # the game's Rnd() state (Krnd0, Krnd1)
        s.poke(KRND, 8, seed[0])
        s.poke(KRND + 1, 8, seed[1])
    s.p1.motion('214', 'LP', 'HP', step=2)
    soft(s, f'{s.pt[0].act}==0x1D', 40, 'the hyper')
    s.mark('h')
    soft(s, f'{s.pt[0].act}~=0x1D', 400, 'the hyper over')
    s.wait(10)
    s.unwatch('w')


def cammy_sum(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    h = r.marks.get('h')
    if not h:
        return 'no hyper'
    h0 = h[0]
    pre = [d for d in rows if d['vbl'] < h0]
    cc_pre = max([d['cc'] for d in pre] or [0])
    free = next((d['vbl'] - h0 for d in rows if d['vbl'] >= h0 and d['oact'] != 32), None)
    hits = [(d['vbl'] - h0, round(d['oy']), d['cc']) for a, d in zip(rows, rows[1:]) if d['vbl'] >= h0 and d['hp'] < a['hp']]
    st = next((d for d in rows if d['vbl'] >= h0), None)
    return {'cc before': cc_pre, 'ryu y at hyper': round(st['oy']) if st else None,
            'ryu free at': free, 'hits in hyper (f, y, cc)': hits[:5], 'left min': min([d['left'] for d in rows if d['vbl'] >= h0] or [9])}


CAMMY_V = {
    'full g14': (('LP', 'LK', 'LP', 'LK', 'HP'), 14, True),
    'full g4': (('LP', 'LK', 'LP', 'LK', 'HP'), 4, True),
    'full g0': (('LP', 'LK', 'LP', 'LK', 'HP'), 0, True),
    'short3 g4': (('LP', 'LK', 'HP'), 4, True),
    'nodrill g0': (('LP', 'LK', 'LP', 'LK', 'HP'), 0, False),
}
for _n, (_a, _g, _d) in CAMMY_V.items():
    @test('cammy_kba', f'probe cammy {_n}', p1='cammy+ken+akuma', original=True, timeout=2000)
    def _(s, a=_a, g=_g, d=_d):
        cammy_probe(s, a, g, d)
        s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum(r)))


def cammy_sum2(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    h = r.marks.get('h')
    if not h:
        return 'no hyper'
    h0 = h[0]
    last_pre = max([d['vbl'] - h0 for a, d in zip(rows, rows[1:]) if d['vbl'] < h0 and d['hp'] < a['hp']] or [None])
    drop = next((d['vbl'] - h0 for a, d in zip(rows, rows[1:]) if a['cc'] > 0 and d['cc'] == 0), None)
    hits = [(d['vbl'] - h0, round(d['oy']), d['cc']) for a, d in zip(rows, rows[1:]) if d['vbl'] >= h0 and d['hp'] < a['hp']]
    ccs = []
    for d in rows:
        if not ccs or ccs[-1][1] != d['cc']:
            ccs.append((d['vbl'] - h0, d['cc']))
    return {'last string hit': last_pre, 'cc->0 at': drop, 'dives (f,y,cc)': hits[:4], 'cc changes': ccs[:14]}


for _g in (14, 8, 4):
    @test('cammy_kba', f'probe cammyB g{_g}', p1='cammy+ken+akuma', original=True, timeout=2000)
    def _(s, g=_g):
        cammy_probe(s, ('LP', 'LK', 'LP', 'LK', 'HP'), g, True)
        s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum2(r)))


def cammy_sum3(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    h = r.marks.get('h')
    if not h:
        return 'no hyper'
    h0 = h[0]
    pre = [d['cc'] for d in rows if d['vbl'] < h0]
    resets = [d['vbl'] - h0 for a, d in zip(rows, rows[1:]) if a['cc'] > 0 and d['cc'] == 0]
    at_h = next((d['cc'] for d in rows if d['vbl'] >= h0), None)
    hits = [(d['vbl'] - h0, round(d['oy']), d['cc']) for a, d in zip(rows, rows[1:]) if d['vbl'] >= h0 and d['hp'] < a['hp']]
    return {'max pre': max(pre or [0]), 'cc at hyper': at_h, 'resets': resets[:4], 'dives': hits[:3],
            'ryu y': round(next((d['oy'] for d in rows if d['vbl'] >= h0), 0))}


for _a in ('LP LK LP LK HP', 'LP LK LP LK'):
    for _b in (3, 6, 9):
        for _g in (4, 10):
            @test('cammy_kba', f'probe cammyC {_a} b{_b} g{_g}', p1='cammy+ken+akuma', original=True, timeout=2000)
            def _(s, a=_a, b=_b, g=_g):
                cammy_probe(s, tuple(a.split()), g, True, between=b)
                s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum3(r)))


def cammy_sum4(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    h = r.marks.get('h')
    if not h:
        return 'NOHYPER'
    h0 = h[0]
    pre_resets = [d['vbl'] - h0 for a, d in zip(rows, rows[1:]) if d['vbl'] < h0 and a['cc'] > 0 and d['cc'] == 0]
    st = next((d for d in rows if d['vbl'] >= h0), None)
    hits = [(d['vbl'] - h0, d['cc']) for a, d in zip(rows, rows[1:]) if d['vbl'] >= h0 and d['hp'] < a['hp']]
    reset = next((d['vbl'] - h0 for a, d in zip(rows, rows[1:]) if d['vbl'] >= h0 and a['cc'] > 0 and d['cc'] == 0), None)
    return f"RES pre={len(pre_resets)} cc0={st['cc']} dy={round(st['oy'] - st['y'])} oy={round(st['oy'])} hits={hits[:3]} reset={reset} ;"


for _dl in (5, 12):
    for _b in (6, 9):
        for _g in (0, 6, 12, 18):
            @test('cammy_kba', f'probe cammyD d{_dl} b{_b} g{_g}', p1='cammy+ken+akuma', original=True, timeout=2000)
            def _(s, dl=_dl, b=_b, g=_g):
                cammy_probe(s, ('LP', 'LK', 'LP', 'LK', 'HP'), g, True, delay=dl, between=b)
                s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum4(r)))


for _b in (6, 7, 8, 9):
    for _g in (13, 14, 15, 16, 17):
        @test('cammy_kba', f'probe cammyE b{_b} g{_g}', p1='cammy+ken+akuma', original=True, timeout=2000)
        def _(s, b=_b, g=_g):
            cammy_probe(s, ('LP', 'LK', 'LP', 'LK', 'HP'), g, True, delay=5, between=b)
            s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum4(r)))


# --- Zangief: the Shoryuken while he is still falling (same input on both builds) ---------
def zg_air_srk(s, delay, motion=((6, [], 2), (2, [], 2), (3, ['HP'], 3), (5, [], 1)), start=260, walk=20):
    s.close_in(start)
    s.watch('t', vbl='VBL()', ra=s.pt[0].act, rdir=s.pt[0].field(0x1D2), za=s.pt[1].act,
            dx=f'{s.pt[1].x}-{s.pt[0].x}', zy=s.pt[1].y, zhp=s.pt[1].health, rhp=s.pt[0].health,
            zhs=s.pt[1].hitstop)
    s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])
    s.until(f'{s.pt[1].y}>20', 20, 'Zangief up')
    s.p1.hold(6)
    s.wait(walk)
    s.p2.seq([(2, ['HP'], 2), (5, [], 1)], wait=False)
    s.until(f'({s.pt[1].x}-{s.pt[0].x})<0', 80, 'Ryu passes under')
    s.p1.hold(4)
    s.until(f'{s.pt[0].act}==0x12', 40, 'Ryu in proximity guard')
    s.until(f'({s.pt[1].x}-{s.pt[0].x})<0 and {s.pt[0].field(0x1D2)}==1', 30, 'Zangief behind him, Ryu unturned')
    s.mark('bd')
    s.p1.seq([(4, ['LP', 'HP'], 3)])
    s.p1.release()
    s.wait(delay)
    s.mark('srk')
    s.p1.seq(list(motion))
    s.wait(90)
    s.unwatch('t')

    def chk(r):
        rows = [d for _, _, d in r.watches.get('t', [])]
        bd = r.marks['bd'][0]
        hit = next((d for a, d in zip(rows, rows[1:]) if d['zhp'] < a['zhp']), None)
        land = next((d for d in rows if d['vbl'] > bd and d['zy'] <= 0.01), None)
        acts = []
        for d in rows:
            if d['vbl'] >= bd and (not acts or acts[-1] != hex(d['ra'])):
                acts.append(hex(d['ra']))
        r.say(f"delay {delay}: land +{land['vbl'] - bd if land else None}; "
              f"hit {'+' + str(hit['vbl'] - bd) + ' zy ' + format(hit['zy'], '.0f') + ' dx ' + format(hit['dx'], '.0f') if hit else None}; "
              f"ryu {' '.join(acts[:10])}; rhp drop {rows[0]['rhp'] - rows[-1]['rhp']}")
        return True
    s.check('trace', chk)


for _d in range(0, 31, 3):
    @test('proximity_guard_backdash', f'probe zgair {_d}', p2='zangief+ken+akuma', original=True)
    def _(s, _d=_d):
        zg_air_srk(s, _d)


for _d in (12,):
    @test('proximity_guard_backdash', f'probe zgdump {_d}', p2='zangief+ken+akuma', original=True)
    def _(s, _d=_d):
        zg_air_srk(s, _d)

        def dump(r):
            rows = [d for _, _, d in r.watches.get('t', [])]
            bd = r.marks['bd'][0]
            for d in rows:
                if bd <= d['vbl'] <= bd + 130 and (d['vbl'] - bd) % 2 == 0:
                    r.say(f"+{d['vbl'] - bd} ra {d['ra']:#x} dir {d['rdir']} za {d['za']:#x} dx {d['dx']:.0f} "
                          f"zy {d['zy']:.0f} zhp {d['zhp']} zhs {d['zhs']}")
            return True
        s.check('dump', dump)


ZG_MOTIONS = {
    '421': ((4, [], 2), (2, [], 2), (1, ['HP'], 3), (5, [], 1)),
    '23': ((2, [], 2), (3, ['HP'], 3), (5, [], 1)),
    '21': ((2, [], 2), (1, ['HP'], 3), (5, [], 1)),
    '623x': ((6, [], 3), (2, [], 3), (3, ['HP'], 3), (5, [], 1)),
}
for _m, _mo in ZG_MOTIONS.items():
    for _d in (6, 12, 18):
        @test('proximity_guard_backdash', f'probe zgmo {_m} {_d}', p2='zangief+ken+akuma', original=True)
        def _(s, _d=_d, _mo=_mo):
            zg_air_srk(s, _d, _mo)


for _st in (200, 300, 340, 400):
    for _d in (12, 18, 22):
        @test('proximity_guard_backdash', f'probe zgst {_st} {_d}', p2='zangief+ken+akuma', original=True)
        def _(s, _d=_d, _st=_st):
            zg_air_srk(s, _d, start=_st)


# --- Cammy: first dive hits on both; does the original drop later? -----------------------
def cammy_sum5(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    h = r.marks.get('h')
    if not h:
        return 'NOHYPER'
    h0 = h[0]
    pre_resets = [d['vbl'] - h0 for a, d in zip(rows, rows[1:]) if d['vbl'] < h0 and a['cc'] > 0 and d['cc'] == 0]
    st = next((d for d in rows if d['vbl'] >= h0), None)
    hits = [(d['vbl'] - h0, d['cc'], round(d['oy'] - d['y'])) for a, d in zip(rows, rows[1:])
            if d['vbl'] >= h0 and d['hp'] < a['hp']]
    resets = [d['vbl'] - h0 for a, d in zip(rows, rows[1:]) if d['vbl'] >= h0 and a['cc'] > 0 and d['cc'] == 0]
    free = next((d['vbl'] - h0 for d in rows if d['vbl'] >= h0 and d['oact'] != 32), None)
    left = min([d['left'] for d in rows if d['vbl'] >= h0] or [9])
    return (f"RES pre={len(pre_resets)} cc0={st['cc']} dy={round(st['oy'] - st['y'])} oy={round(st['oy'])} "
            f"hits={hits[:7]} resets={resets} free={free} left={left} ;")


for _dl in (5, 8, 12):
    for _b in (7, 9):
        for _g in (6, 9, 12):
            @test('cammy_kba', f'probe cammyF d{_dl} b{_b} g{_g}', p1='cammy+ken+akuma', original=True, timeout=2000)
            def _(s, dl=_dl, b=_b, g=_g):
                cammy_probe(s, ('LP', 'LK', 'LP', 'LK', 'HP'), g, True, delay=dl, between=b)
                s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum5(r)))


def cammy_sum6(r):
    rows = [d for _, _, d in r.watches.get('w', [])]
    h = r.marks.get('h')
    if not h:
        return 'NOHYPER'
    h0 = h[0]
    pre_resets = [d['vbl'] - h0 for a, d in zip(rows, rows[1:]) if d['vbl'] < h0 and a['cc'] > 0 and d['cc'] == 0]
    st = next((d for d in rows if d['vbl'] >= h0), None)
    hits = [(d['vbl'] - h0, d['cc'], round(d['oy'])) for a, d in zip(rows, rows[1:])
            if d['vbl'] >= h0 and d['hp'] < a['hp']]
    resets = [d['vbl'] - h0 for a, d in zip(rows, rows[1:]) if d['vbl'] >= h0 and a['cc'] > 0 and d['cc'] == 0]
    hy = [d for d in rows if d['vbl'] >= h0 and d['act'] == 0x1D]
    top = max((round(d['oy']) for d in hy), default=None)
    ctop = max((round(d['y']) for d in hy), default=None)
    return (f"RES pre={len(pre_resets)} cc0={st['cc']} cy={round(st['y'])} oy={round(st['oy'])} "
            f"hits={hits[:7]} resets={resets} ryutop={top} cammytop={ctop} ;")


for _dl in (9, 10, 11):
    for _b in (7, 8):
        for _g in (9, 12):
            @test('cammy_kba', f'probe cammyG d{_dl} b{_b} g{_g}', p1='cammy+ken+akuma', original=True, timeout=2000)
            def _(s, dl=_dl, b=_b, g=_g):
                cammy_probe(s, ('LP', 'LK', 'LP', 'LK', 'HP'), g, True, delay=dl, between=b)
                s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum6(r)))
for _dl in (5, 8):
    for _g in (6, 12):
        @test('cammy_kba', f'probe cammyG d{_dl} b7 g{_g}', p1='cammy+ken+akuma', original=True, timeout=2000)
        def _(s, dl=_dl, g=_g):
            cammy_probe(s, ('LP', 'LK', 'LP', 'LK', 'HP'), g, True, delay=dl, between=7)
            s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum6(r)))


CAMMY_POS = {'mid': None, 'ryucorner': (250.0, 310.0), 'cammycorner': (-310.0, -250.0), 'left': (-150.0, -90.0)}
for _pn, _pos in CAMMY_POS.items():
    for _g in (6, 9):
        @test('cammy_kba', f'probe cammyH {_pn} g{_g}', p1='cammy+ken+akuma', original=True, timeout=2000)
        def _(s, g=_g, pos=_pos):
            cammy_probe(s, ('LP', 'LK', 'LP', 'LK', 'HP'), g, True, delay=8, between=7, pos=pos)
            s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum6(r)))
for _opp in ('roll', 'storm', 'servbot', 'magneto', 'sentinel', 'hulk'):
    @test('cammy_kba', f'probe cammyI {_opp}', p1='cammy+ken+akuma', p2=f'{_opp}+ken+akuma', original=True, timeout=2000)
    def _(s):
        cammy_probe(s, ('LP', 'LK', 'LP', 'LK', 'HP'), 9, True, delay=8, between=7)
        s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum6(r)))


@test('proximity_guard_backdash', 'probe zganim', p2='zangief+ken+akuma', original=True)
def _(s):
    s.close_in(260)
    s.watch('t', vbl='VBL()', ra=s.pt[0].act, grp=s.pt[0].field(0x159), idx=s.pt[0].field(0x158),
            gt=s.pt[0].field(0x1DE), zy=s.pt[1].y, rhp=s.pt[0].health)
    s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])
    s.until(f'{s.pt[1].y}>20', 20, 'Zangief up')
    s.p1.hold(6)
    s.wait(20)
    s.p2.seq([(2, ['HP'], 2), (5, [], 1)], wait=False)
    s.until(f'({s.pt[1].x}-{s.pt[0].x})<0', 80, 'Ryu passes under')
    s.p1.hold(4)
    s.until(f'{s.pt[0].act}==0x12', 40, 'Ryu in proximity guard')
    s.until(f'({s.pt[1].x}-{s.pt[0].x})<0 and {s.pt[0].field(0x1D2)}==1', 30, 'Zangief behind him, Ryu unturned')
    s.mark('bd')
    s.shot('guard')
    s.p1.seq([(4, ['LP', 'HP'], 3)])
    s.wait(3)
    s.shot('after6')
    s.wait(6)
    s.shot('after12')
    s.p1.release()
    s.wait(40)
    s.unwatch('t')

    def chk(r):
        rows = [d for _, _, d in r.watches.get('t', [])]
        bd = r.marks['bd'][0]
        out, last = [], None
        for d in rows:
            if d['vbl'] >= bd - 4:
                k = (d['ra'], d['grp'], d['idx'], d['gt'])
                if k != last:
                    out.append(f"+{d['vbl'] - bd} act {d['ra']:#x} grp {d['grp']} idx {d['idx']} gt {d['gt']}")
                    last = k
        r.say(' | '.join(out[:14]))
        return True
    s.check('anim', chk)


for _cd in (170, 210):
  @test('proximity_guard_backdash', f'probe pgground {_cd}', p2='zangief+ken+akuma', original=True)
  def _(s, _cd=_cd):
    s.close_in(_cd)
    s.watch('t', vbl='VBL()', ra=s.pt[0].act, grp=s.pt[0].field(0x159), idx=s.pt[0].field(0x158))
    s.p1.hold(4)
    s.p2.seq([(5, ['HP'], 2), (5, [], 1)], wait=False)
    s.until(f'{s.pt[0].act}==0x12', 30, 'Ryu in proximity guard')
    s.mark('bd')
    s.shot('guard')
    s.p1.seq([(4, ['LP', 'HP'], 3)])
    s.wait(3)
    s.shot('after6')
    s.wait(6)
    s.shot('after12')
    s.p1.release()
    s.wait(30)
    s.unwatch('t')

    def chk(r):
        rows = [d for _, _, d in r.watches.get('t', [])]
        bd = r.marks['bd'][0]
        out, last = [], None
        for d in rows:
            if d['vbl'] >= bd:
                k = (d['ra'], d['grp'], d['idx'])
                if k != last:
                    out.append(f"+{d['vbl'] - bd} act {d['ra']:#x} grp {d['grp']} idx {d['idx']}")
                    last = k
        r.say(' | '.join(out[:10]))
        return True
    s.check('anim', chk)


# --- Zangief (c): the splash comes down on Ryu from the front ------------------------------
def zg_front(s, start, sw, k, sd, sj=True):
    s.close_in(start)
    s.watch('t', vbl='VBL()', ra=s.pt[0].act, za=s.pt[1].act, dx=f'{s.pt[1].x}-{s.pt[0].x}',
            zy=s.pt[1].y, zhp=s.pt[1].health, rhp=s.pt[0].health, gt=s.pt[0].field(0x1DE))
    if sj:
        s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])                # Zangief: super jump forward
    else:
        s.p2.seq([(9, [], 3), (5, [], 1)])
    s.until(f'{s.pt[1].y}>20', 20, 'Zangief up')
    s.p1.hold(4)
    s.wait(sw)
    s.p2.seq([(2, ['HP'], 2), (5, [], 1)], wait=False)                # body splash
    soft(s, f'{s.pt[0].act}==0x12', 120, 'Ryu in proximity guard')
    s.wait(k)
    s.mark('bd')
    s.p1.seq([(4, ['LP', 'HP'], 3)])
    s.p1.release()
    s.wait(sd)
    s.p1.seq([(6, [], 2), (2, [], 2), (3, ['HP'], 3), (5, [], 1)])
    s.wait(80)
    s.unwatch('t')

    def chk(r):
        rows = [d for _, _, d in r.watches.get('t', [])]
        bd = r.marks.get('bd', [None])[0]
        if bd is None:
            return r.true(True, 'x', '-', 'NO BD')
        b = next((d for d in rows if d['vbl'] >= bd), rows[-1])
        rh = [d['vbl'] - bd for a, d in zip(rows, rows[1:]) if d['rhp'] < a['rhp']]
        zh = [(d['vbl'] - bd, round(d['zy'])) for a, d in zip(rows, rows[1:]) if d['zhp'] < a['zhp']]
        land = next((d['vbl'] - bd for d in rows if d['vbl'] > bd and d['zy'] <= 0.01), None)
        acts = []
        for d in rows:
            if d['vbl'] >= bd and (not acts or acts[-1] != hex(d['ra'])):
                acts.append(hex(d['ra']))
        return r.true(True, 'x', '-', f"RES at bd: ra {b['ra']:#x} gt {b['gt']} zy {b['zy']:.0f} dx {b['dx']:.0f}; "
                      f"ryu hit {rh[:3]}; zangief hit {zh[:3]}; land {land}; ryu {' '.join(acts[:8])} ;")
    s.check('trace', chk)


for _st in (240, 320):
    for _sw in (8, 18):
        for _k in (0, 8):
            @test('proximity_guard_backdash', f'probe zgfront {_st} {_sw} {_k}', p2='zangief+ken+akuma', original=True)
            def _(s, _st=_st, _sw=_sw, _k=_k):
                zg_front(s, _st, _sw, _k, 16)


ZG_IN = {'pp': [(4, ['LP', 'HP'], 3)], 'tap': [(4, [], 1), (5, [], 1), (4, [], 3)]}


def zg_front2(s, start, trig, how, sd, sw=14, ytrig=None):
    s.close_in(start)
    s.watch('t', vbl='VBL()', ra=s.pt[0].act, za=s.pt[1].act, dx=f'{s.pt[1].x}-{s.pt[0].x}',
            zy=s.pt[1].y, zhp=s.pt[1].health, rhp=s.pt[0].health, gt=s.pt[0].field(0x1DE))
    s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])                    # Zangief: super jump forward
    s.until(f'{s.pt[1].y}>20', 20, 'Zangief up')
    s.wait(sw)
    s.p2.seq([(2, ['HP'], 2), (5, [], 1)], wait=False)                # body splash
    if ytrig:
        soft(s, f'{s.pt[1].y}<{ytrig} and {s.pt[1].y}<(PZ or -1) or (function() PZ={s.pt[1].y} end)()',
             120, 'Zangief coming down past the height')
    else:
        soft(s, f'math.abs({s.pt[1].x}-{s.pt[0].x})<{trig} and {s.pt[1].y}<(PZ or 9999) or (function() PZ={s.pt[1].y} end)()',
             120, 'Zangief close and coming down')
    s.p1.hold(4)
    soft(s, f'{s.pt[0].act}==0x12', 10, 'Ryu in proximity guard')
    s.mark('bd')
    s.p1.seq(ZG_IN[how])
    s.p1.release()
    s.wait(sd)
    s.p1.seq([(6, [], 2), (2, [], 2), (3, ['HP'], 3), (5, [], 1)])
    s.wait(80)
    s.unwatch('t')

    def chk(r):
        rows = [d for _, _, d in r.watches.get('t', [])]
        bd = r.marks.get('bd', [None])[0]
        b = next((d for d in rows if d['vbl'] >= bd), rows[-1])
        rh = [d['vbl'] - bd for a, d in zip(rows, rows[1:]) if d['rhp'] < a['rhp']]
        zh = [(d['vbl'] - bd, round(d['zy'])) for a, d in zip(rows, rows[1:]) if d['zhp'] < a['zhp']]
        land = next((d['vbl'] - bd for d in rows if d['vbl'] > bd and d['zy'] <= 0.01), None)
        gts = max((d['gt'] for d in rows if d['vbl'] >= bd), default=0)
        srk = next((d['vbl'] - bd for d in rows if d['vbl'] >= bd and d['ra'] == 0x15), None)
        acts = []
        for d in rows:
            if d['vbl'] >= bd and (not acts or acts[-1] != hex(d['ra'])):
                acts.append(hex(d['ra']))
        return r.true(True, 'x', '-', f"RES at bd: ra {b['ra']:#x} zy {b['zy']:.0f} dx {b['dx']:.0f}; "
                      f"ryu hit {rh[:3]}; zangief hit {zh[:3]}; land {land}; srk {srk}; ryu {' '.join(acts[:8])} ;")
    s.check('trace', chk)


for _st in (260, 340):
    for _tr in (90, 150):
        for _how in ('pp', 'tap'):
            @test('proximity_guard_backdash', f'probe zgf2 {_st} {_tr} {_how}', p2='zangief+ken+akuma', original=True)
            def _(s, _st=_st, _tr=_tr, _how=_how):
                zg_front2(s, _st, _tr, _how, 12)


for _st in (260, 300):
    for _y in (600, 560, 520):
        for _sd in (4, 9):
            @test('proximity_guard_backdash', f'probe zgf3 {_st} {_y} {_sd}', p2='zangief+ken+akuma', original=True)
            def _(s, _st=_st, _y=_y, _sd=_sd):
                zg_front2(s, _st, 0, 'pp', _sd, ytrig=_y)


for _st in (260, 340):
    for _tr in (80, 110, 140):
        for _sd in (0, 4):
            @test('proximity_guard_backdash', f'probe zgf4 {_st} {_tr} {_sd}', p2='zangief+ken+akuma', original=True)
            def _(s, _st=_st, _tr=_tr, _sd=_sd):
                zg_front2(s, _st, _tr, 'pp', _sd)


def zg_fixed(s, start, B, sd, A=6, sw=14):
    s.close_in(start)
    s.watch('t', vbl='VBL()', ra=s.pt[0].act, za=s.pt[1].act, dx=f'{s.pt[1].x}-{s.pt[0].x}',
            zy=s.pt[1].y, zhp=s.pt[1].health, rhp=s.pt[0].health)
    s.p2.seq([(2, [], 2), (9, [], 3), (5, [], 1)])
    s.until(f'{s.pt[1].y}>20', 20, 'Zangief up')
    s.mark('up')
    s.wait(sw)
    s.p2.seq([(2, ['HP'], 2), (5, [], 1)], wait=False)
    s.wait(B - A - sw)
    s.p1.hold(4)
    s.wait(A)
    s.mark('bd')
    s.p1.seq([(4, ['LP', 'HP'], 3)])
    s.p1.release()
    s.wait(sd)
    s.p1.seq([(6, [], 2), (2, [], 2), (3, ['HP'], 3), (5, [], 1)])
    s.wait(80)
    s.unwatch('t')

    def chk(r):
        rows = [d for _, _, d in r.watches.get('t', [])]
        bd = r.marks['bd'][0]
        up = r.marks['up'][0]
        b = next((d for d in rows if d['vbl'] >= bd), rows[-1])
        rh = [d['vbl'] - bd for a, d in zip(rows, rows[1:]) if d['rhp'] < a['rhp']]
        zh = [(d['vbl'] - bd, round(d['zy'])) for a, d in zip(rows, rows[1:]) if d['zhp'] < a['zhp']]
        land = next((d['vbl'] - bd for d in rows if d['vbl'] > bd and d['zy'] <= 0.01), None)
        srk = next((d['vbl'] - bd for d in rows if d['vbl'] >= bd and d['ra'] == 0x15), None)
        acts = []
        for d in rows:
            if d['vbl'] >= bd and (not acts or acts[-1] != hex(d['ra'])):
                acts.append(hex(d['ra']))
        return r.true(True, 'x', '-', f"RES bd-up {bd - up} ra {b['ra']:#x} zy {b['zy']:.0f} dx {b['dx']:.0f}; "
                      f"ryu hit {rh[:2]}; zg hit {zh[:2]}; land {land}; srk {srk}; ryu {' '.join(acts[:6])} ;")
    s.check('trace', chk)


for _B in range(40, 65, 3):
    for _sd in (4, 7, 10):
        @test('proximity_guard_backdash', f'probe zgfx {_B} {_sd}', p2='zangief+ken+akuma', original=True)
        def _(s, _B=_B, _sd=_sd):
            zg_fixed(s, 260, _B, _sd)


for _pre in (0, 30):
    @test('cammy_kba', f'probe cammyR pre{_pre}', p1='cammy+ken+akuma', original=True, timeout=2000)
    def _(s, pre=_pre):
        cammy_probe(s, ('LP', 'LK', 'LP', 'LK', 'HP'), 9, True, delay=8, between=7, pre=pre)
        s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum6(r) + ' krnd ' + str(sorted(set(
            d['krnd'] for _, _, d in r.watches.get('w', [])))[:12])))

for _i, _sd in enumerate(krnd_states(24, 7)):
    @test('cammy_kba', f'probe cammyS seed{_i}', p1='cammy+ken+akuma', original=True, timeout=2000)
    def _(s, sd=_sd):
        cammy_probe(s, ('LP', 'LK', 'LP', 'LK', 'HP'), 9, True, delay=8, between=7, seed=sd)
        s.check('probe', lambda r: r.true(True, 'c', '-', cammy_sum6(r)))
