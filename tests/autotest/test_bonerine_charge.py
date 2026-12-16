"""Speed-Up for Bone Wolverine (speed_up.bone_wolverine, tools/speed_up.py step 5).

On the ground his quarter circle back + LK+HK starts his own Berserker Charge, a hyper
combo the game has but never lets him do: special type 7 (+0x1E9), action 29,
animation 22/14, then the speed-up (+0x3EA = 480). In the air he gets the speed-up
everyone gets. Wolverine's own Berserker Charge and another character's Speed-Up are
unchanged.

Teams: Bone Wolverine, Wolverine, Guile (or Wolverine first, or Guile first) against
Ryu, Ken, Akuma.
"""
from dsl import test, METER_LEVEL

SP_TYPE = 0x1E9          # pl_sp_type: 7 = sp_charge for both Wolverines
N_SUPER = 29             # act_st of a hyper combo
CHARGE = 7
BARRAGE_X = 5            # Bone Wolverine's Berserker Barrage X
GRP, NO = 0x159, 0x158   # char_no: the animation playing (number byte first, then group)
PLS07_00_MAIN = 0x8C0C0504  # Wolverine's effect routine (pls07_00, types 1-7)
# Any live pls07_00 object: its type + 1 (0 if none). Walks the 14 object chains from
# Work_chain_top (0x8C287A5C): work_next +0x0C, jmp_addr +0x10, type +0x20.
FX = ('(function() for c = 0, 13 do local w = u32(0x8C287A5C + c * 4) local n = 0 '
      'while w ~= 0 and n < 400 do if u32(w + 0x10) == 0x%08X then return u8(w + 0x20) + 1 end '
      'w = u32(w + 0x0C) n = n + 1 end end return 0 end)()' % PLS07_00_MAIN)
BONE = 'bone_wolverine+wolverine+guile'


def watch(s):
    s.watch('w', act=s.pt[0].act, sp=s.pt[0].field(SP_TYPE), r2=s.pt[0].r2,
            grp=s.pt[0].field(GRP), no=s.pt[0].field(NO), cg=s.pt[0].field(0x141),
            timer=s.pt[0].speed_up_timer, sped=s.pt[0].speed_up, y=s.pt[0].y,
            stance=s.pt[0].stance, bars=f'u8(0x{METER_LEVEL:08X})',
            dflag=s.pt[0].field(0x3F9), fx=FX)


def rows(r):
    return [d for _, _, d in r.watches.get('w', [])]


def in_charge(r):
    return any(d['act'] == N_SUPER and d['sp'] == CHARGE for d in rows(r))


def anims(r):
    return sorted({(d['grp'], d['no']) for d in rows(r)})


def snap_after(s):
    s.snap('after', bars=f'u8(0x{METER_LEVEL:08X})', timer=s.pt[0].speed_up_timer,
           act=s.pt[0].act, sped=s.pt[0].speed_up)


def timing(r):
    """Watch frames (vblank of each row) from the move's start to the speed-up's start."""
    ws = r.watches.get('w', [])
    start = next((v for v, _, d in ws if d['act'] == N_SUPER and d['sp'] == CHARGE), None)
    sped = next((v for v, _, d in ws if d['timer'] > 0), None)
    r.say(f'charge from vblank {start}, timer set at {sped}; animations {anims(r)}')
    return start, sped


@test('speed_up', 'Bone Wolverine on the ground: his own Berserker Charge (22/14), then the '
      'speed-up, for 1 bar', features=['speed_up.bone_wolverine'], p1=BONE, original=True)
def _(s):
    s.meter(0, bars=3)
    watch(s)
    s.p1.motion('214', 'LK', 'HK')
    if s.original:
        s.wait(120)
        s.unwatch('w')
        snap_after(s)
        s.check('nothing on the original game', lambda r: (
            r.true(not in_charge(r), 'Berserker Charge', 'never', anims(r))
            and r.eq(r['after.bars'], 3, 'bars')))
        return
    s.until(f'{s.pt[0].act}=={N_SUPER}', 30, 'started')
    s.shot('pose')
    s.until(f'{s.pt[0].speed_up_timer}>0', 200, 'speed-up')
    s.shot('speed_up_start')
    s.wait(4)
    s.shot('sparks_4')
    s.wait(10)
    s.shot('sparks_14')
    s.neutral(300)
    s.wait(10)
    s.unwatch('w')
    snap_after(s)
    s.check('Berserker Charge starts (act 29, type 7)', lambda r: r.true(
        in_charge(r), 'act 29 with type 7', 'seen', sorted({(d['act'], d['sp']) for d in rows(r)})))
    s.check('it plays 22/14', lambda r: r.true((22, 14) in anims(r), 'animation', '22/14', anims(r)))
    s.check('1 bar', lambda r: r.eq(r['after.bars'], 2, 'bars after (3 before)'))
    s.check('sped up afterwards', lambda r: r.ge(r['after.timer'], 1, 'speed-up timer'))

    def stands(r):
        timing(r)
        r.say(f"pls07_00 objects seen (type + 1): {sorted({d['fx'] for d in rows(r)})}")
        return r.true(r['after.act'] <= 1, 'action after the move', 'standing (0/1)', r['after.act'])
    s.check('he stands free after it', stands)


@test('speed_up', 'Bone Wolverine in the air: the plain speed-up, no Berserker Charge',
      features=['speed_up.bone_wolverine'], p1=BONE)
def _(s):
    s.meter(0, bars=3)
    watch(s)
    s.p1.jump(8)
    s.wait(6)
    s.p1.motion('214', 'LK', 'HK')
    s.until(f'{s.pt[0].speed_up_timer}>0', 120, 'speed-up')
    s.shot('air')
    s.neutral(300)
    s.unwatch('w')
    snap_after(s)
    s.check('no Berserker Charge', lambda r: r.true(not in_charge(r), 'act 29 type 7', 'never',
                                                    sorted({(d['act'], d['sp']) for d in rows(r)})))
    s.check('started in the air', lambda r: r.true(
        any(d['timer'] > 0 and d['stance'] == 2 for d in rows(r)), 'timer set while airborne', 'yes', None))
    s.check('sped up for 1 bar', lambda r: r.ge(r['after.timer'], 1, 'speed-up timer')
            and r.eq(r['after.bars'], 2, 'bars after (3 before)'))


def dhc(s):
    """During the charge, after the flash: down, down-forward, forward + LP+HP, the point's
    partner's delayed hyper combo command (Wolverine's and Bone Wolverine's Berserker
    Barrage X)."""
    s.meter(0, bars=3)
    watch(s)
    s.p1.motion('214', 'LK', 'HK') if s.p1_bone else s.p1.motion('236', 'LK', 'HK')
    s.until(f'{s.pt[0].speed_up_timer}>0', 200, 'speed-up')
    s.p1.motion('236', 'LP', 'HP')
    s.wait(150)
    s.unwatch('w')
    s.snap('after', bars=f'u8(0x{METER_LEVEL:08X})')


N_CHANGE = 28            # act_st: the point leaves as the partner comes in


def dhc_seen(r):
    """The point tags out (act 28) during his hyper: the partner's delayed hyper combo."""
    return any(d['act'] == N_CHANGE for d in rows(r))


@test('speed_up', "Bone Wolverine's Berserker Charge opens a delayed hyper combo: Wolverine comes "
      'in with Berserker Barrage X', features=['speed_up.bone_wolverine'], p1=BONE, isolate=True)
def _(s):
    s.p1_bone = True
    dhc(s)
    def called(r):
        return r.true(dhc_seen(r), 'act 28', 'seen', sorted({d['act'] for d in rows(r)}))
    s.check('partner called in (the point tags out, act 28)', called)
    s.check('2 bars in all', lambda r: r.eq(r['after.bars'], 1, 'bars after (3 before)'))


@test('speed_up', "Wolverine's own Berserker Charge opens no delayed hyper combo",
      features=['speed_up'], p1='wolverine+bone_wolverine+guile', isolate=True, original=True)
def _(s):
    s.p1_bone = False
    dhc(s)
    s.check('no partner (the point never tags out)', lambda r: r.true(not dhc_seen(r), 'act 28', 'never',
                                                                sorted({d['act'] for d in rows(r)})))
    s.check('1 bar in all', lambda r: r.eq(r['after.bars'], 2, 'bars after (3 before)'))


@test('speed_up', "Wolverine's own Berserker Charge is unchanged",
      features=['speed_up'], p1='wolverine+bone_wolverine+guile', original=True)
def _(s):
    s.meter(0, bars=3)
    watch(s)
    s.p1.motion('236', 'LK', 'HK')
    s.until(f'{s.pt[0].speed_up_timer}>0', 200, 'speed-up')
    s.shot('wolverine')
    s.neutral(300)
    s.unwatch('w')
    snap_after(s)
    s.check('Berserker Charge (act 29, type 7, 22/14)', lambda r: r.true(
        in_charge(r) and (22, 14) in anims(r), 'his charge', 'act 29 type 7, 22/14', anims(r)))
    s.check('1 bar, sped up', lambda r: r.eq(r['after.bars'], 2, 'bars after')
            and r.ge(r['after.timer'], 1, 'speed-up timer'))
    s.check('timing', lambda r: r.true(True, 'timing', '', (timing(r), sorted({d['fx'] for d in rows(r)}))))


@test('speed_up', "Guile's Speed-Up is the plain one: no animation of its own",
      features=['speed_up'], p1='guile+bone_wolverine+wolverine')
def _(s):
    s.meter(0, bars=3)
    watch(s)
    s.p1.motion('421', 'LK', 'HK')
    s.until(f'{s.pt[0].speed_up_timer}>0', 120, 'speed-up')
    s.shot('guile')
    s.neutral(300)
    s.unwatch('w')
    snap_after(s)
    s.check('no hyper action', lambda r: r.true(all(d['act'] != N_SUPER for d in rows(r)), 'act 29',
                                               'never', sorted({d['act'] for d in rows(r)})))
    s.check('sped up for 1 bar', lambda r: r.ge(r['after.timer'], 1, 'speed-up timer')
            and r.eq(r['after.bars'], 2, 'bars after (3 before)'))


@test('speed_up', 'control: the effect watch sees Weapon X\'s pls07_00 (type 5)',
      features=['speed_up.bone_wolverine'], p1=BONE)
def _(s):
    s.meter(0, bars=3)
    watch(s)
    s.p1.motion('623', 'LP', 'HP')
    s.until(f'{s.pt[0].act}=={N_SUPER}', 30, 'weapon x')
    s.wait(40)
    s.wait(110)
    s.unwatch('w')
    def seen(r):
        r.say(f"act/sp {sorted({(d['act'], d['sp']) for d in rows(r)})}")
        return r.true(6 in {d['fx'] for d in rows(r)}, 'pls07_00 objects (type + 1)', 'includes 6',
                      sorted({d['fx'] for d in rows(r)}))
    s.check('pls07_00 type 5 seen', seen)


@test('speed_up', 'control: Weapon X opens a delayed hyper combo (Wolverine, Berserker Barrage X)',
      features=['speed_up.bone_wolverine'], p1=BONE, isolate=True)
def _(s):
    s.meter(0, bars=3)
    watch(s)
    s.p1.motion('623', 'LP', 'HP')
    s.until(f'{s.pt[0].field(0x3F9)}~=0', 60, 'window')
    s.wait(50)
    s.p1.motion('236', 'LP', 'HP')
    s.wait(150)
    s.unwatch('w')
    s.snap('after', bars=f'u8(0x{METER_LEVEL:08X})')
    s.check('partner called in', lambda r: r.true(dhc_seen(r), 'act 28', 'seen',
                                                  (sorted({d['act'] for d in rows(r)}), r['after.bars'])))


# --- demo: the Charge, then Wolverine's ground loop (s.LP, s.LK, s.MP, s.MK, a dash
# 11 frames after the MK hits, repeated), as test_base's ground_normal_weights test.
DEMO_SERIES = ['LP', 'LK', 'LP', 'LK']   # a button pressed again is its medium
DEMO_DASH_AT = 11                         # screen frames from the MK's hit to the dash's first tap
DASH = [(6, [], 1), (5, [], 1), (6, [], 2), (5, [], 1)]
_demo_n = [0]


def demo_soft(s, cond, n, label):
    """Wait for cond, at most n frames, without failing."""
    _demo_n[0] += 1
    m = f'dw{_demo_n[0]}'
    s.mark(m)
    s.until(f'({cond}) or VBL()-MARKS.{m}>{n}', n + 5, label)


@test('speed_up', 'demo: charge into the ground infinite',
      features=['speed_up.bone_wolverine', 'ground_combos.bone_wolverine'], p1=BONE,
      timeout=3500)
def _(s):
    s.clip_start()
    from record_sound import dsl_mark
    m = dsl_mark('demo-charge-into-the-ground-infinite')
    if m: s.touch(m)
    s.meter(0, bars=3)
    s.wait(20)
    s.close_in(170)                                  # walk in (the Charge's start is itself a hit: not too close)
    s.p1.release()
    s.wait(6)
    s.p1.motion('214', 'LK', 'HK')
    s.until(f'{s.pt[0].act}=={N_SUPER}', 30, 'charge')
    s.until(f'{s.pt[0].speed_up_timer}>0', 200, 'sped up')
    s.until(f'{s.pt[0].act}<=1', 200, 'free')
    s.watch('c', hp=s.pt[1].health, dz=s.pt[1].dizzy, cc=s.pt[0].combo_cnt, su=s.pt[0].speed_up,
            act=s.pt[0].act, oact=s.pt[1].act)
    stop = f'{s.pt[1].dizzy}~=0 or {s.pt[0].speed_up}==0'
    s.until(f'{s.pt[0].act}==0', 30, 'standing')
    s.wait(2)
    s.p1.seq(DASH)                                   # in from a dash, as every later rep
    s.until(f'{s.pt[0].act}==0x0A', 10, 'dashing')
    for k in range(20):
        for i, b in enumerate(DEMO_SERIES):
            s.p1.pick(stop, [(5, [], 1)], [(5, [b], 2)], label=f'{b}{k}.{i}')
            demo_soft(s, f'{s.pt[1].hitstop}>0 or {stop}', 30, f'rep {k}: {b} hits')
            if i < len(DEMO_SERIES) - 1:
                demo_soft(s, f'{s.pt[1].hitstop}==0 or {stop}', 30, 'hitstop over')
        demo_soft(s, stop, DEMO_DASH_AT - 1, 'the dash is due')
        s.p1.pick(stop, [(5, [], 1)], DASH, label=f'dash{k}')
    demo_soft(s, stop, 300, 'the dizzy, or the Charge runs out')
    s.wait(40)
    s.clip_stop()
    s.unwatch('c')
    s.p1.release()
    s.wait(90)

    def combo(r):
        ws = r.watches.get('c', [])
        rs = [d for _, _, d in ws]
        hits = sum(1 for a, b in zip(rs, rs[1:]) if b['hp'] < a['hp'])
        cc = max((d['cc'] for d in rs), default=0)
        drops = [a['cc'] for a, b in zip(rs, rs[1:]) if b['cc'] < a['cc']]
        dz = next((i for i, d in enumerate(rs) if d['dz']), None)
        hv = [ws[i][0] for i in range(1, len(rs)) if rs[i]['hp'] < rs[i - 1]['hp']]
        span = (hv[-1] - hv[0]) / 60 if hv else 0
        r.say(f'hits {hits}, combo counter up to {cc}, counter drops {drops}, dizzy at row {dz}, '
              f'first hit vblank {hv[0] if hv else None}, last {hv[-1] if hv else None} ({span:.1f} s)')
        return r.true(cc >= 20, 'the combo counter', 'reaches 20+', cc)
    s.check('the loop keeps hitting', combo)


@test('speed_up', 'demo: charge then faster', features=['speed_up.bone_wolverine'], p1=BONE, timeout=2500)
def _(s):
    """The Charge, then him visibly faster: a walk in and out, a dash, two quick strings."""
    s.clip_start()
    from record_sound import dsl_mark
    m = dsl_mark('demo-charge-then-faster')
    if m: s.touch(m)
    s.meter(0, bars=3)
    s.wait(30)
    s.p1.motion('214', 'LK', 'HK')
    s.until(f'{s.pt[0].act}=={N_SUPER}', 30, 'charge')
    s.until(f'{s.pt[0].speed_up_timer}>0', 200, 'sped up')
    s.until(f'{s.pt[0].act}<=1', 200, 'free')
    s.p1.hold(6)                                     # walk in, fast
    s.wait(36)
    s.p1.hold(4)                                     # and back out
    s.wait(40)
    s.p1.release()
    s.wait(4)
    s.p1.seq([(4, [], 1), (5, [], 1), (4, [], 2), (5, [], 1)])   # a back dash
    s.wait(30)
    s.watch('c', hp=s.pt[1].health, cc=s.pt[0].combo_cnt, su=s.pt[0].speed_up)
    stop = f'{s.pt[1].dizzy}~=0 or {s.pt[0].speed_up}==0'
    s.p1.seq(DASH)
    s.until(f'{s.pt[0].act}==0x0A', 10, 'dashing')
    s.close_in(70)
    for k in range(2):
        for i, b in enumerate(DEMO_SERIES):
            s.p1.pick(stop, [(5, [], 1)], [(5, [b], 2)], label=f'{b}{k}.{i}')
            demo_soft(s, f'{s.pt[1].hitstop}>0 or {stop}', 30, f'rep {k}: {b} hits')
            if i < len(DEMO_SERIES) - 1:
                demo_soft(s, f'{s.pt[1].hitstop}==0 or {stop}', 30, 'hitstop over')
        if k == 0:
            demo_soft(s, stop, DEMO_DASH_AT - 1, 'the dash is due')
            s.p1.pick(stop, [(5, [], 1)], DASH, label=f'dash{k}')
    s.wait(90)
    s.clip_stop()
    s.unwatch('c')
    s.wait(60)

    def hits(r):
        rs = [d for _, _, d in r.watches.get('c', [])]
        n = sum(1 for a, b in zip(rs, rs[1:]) if b['hp'] < a['hp'])
        r.say(f"hits {n}, combo counter up to {max((d['cc'] for d in rs), default=0)}, "
              f"sped up throughout {all(d['su'] for d in rs)}")
        return r.true(n >= 6, 'the strings', 'hit 6+ times', n)
    s.check('sped up and hitting', hits)


@test('speed_up', 'demo: charge into an 8-hit combo', features=['speed_up.bone_wolverine'], p1=BONE,
      timeout=2500)
def _(s):
    """The Charge, then while sped up: dash, s.LP, s.LK, s.MP, s.MK, dash, s.LP, s.LK, s.MP, s.MK."""
    s.clip_start()
    from record_sound import dsl_mark
    m = dsl_mark('demo-charge-into-an-8-hit-combo')
    if m: s.touch(m)
    s.watch('c', hp=s.pt[1].health, cc=s.pt[0].combo_cnt, su=s.pt[0].speed_up, act=s.pt[0].act)
    s.meter(0, bars=3)
    s.close_in(170)                                  # a short walk in (the Charge's start is itself a hit)
    s.p1.release()
    s.wait(4)
    s.p1.motion('214', 'LK', 'HK')
    s.until(f'{s.pt[0].act}=={N_SUPER}', 30, 'charge')
    s.until(f'{s.pt[0].speed_up_timer}>0', 200, 'sped up')
    s.until(f'{s.pt[0].act}<=1', 200, 'free')
    s.until(f'{s.pt[0].act}==0', 30, 'standing')
    s.wait(2)
    stop = f'{s.pt[1].dizzy}~=0 or {s.pt[0].speed_up}==0'
    s.p1.seq(DASH)
    s.until(f'{s.pt[0].act}==0x0A', 10, 'dashing')
    for k in range(2):
        for i, b in enumerate(DEMO_SERIES):
            s.p1.pick(stop, [(5, [], 1)], [(5, [b], 2)], label=f'{b}{k}.{i}')
            demo_soft(s, f'{s.pt[1].hitstop}>0 or {stop}', 30, f'rep {k}: {b} hits')
            if i < len(DEMO_SERIES) - 1:
                demo_soft(s, f'{s.pt[1].hitstop}==0 or {stop}', 30, 'hitstop over')
        if k == 0:
            demo_soft(s, stop, DEMO_DASH_AT - 1, 'the dash is due')
            s.p1.pick(stop, [(5, [], 1)], DASH, label=f'dash{k}')
    s.wait(75)
    s.clip_stop()
    s.unwatch('c')
    s.wait(60)

    def combo(r):
        ws = r.watches.get('c', [])
        rs = [d for _, _, d in ws]
        hv = [ws[i][0] for i in range(1, len(rs)) if rs[i]['hp'] < rs[i - 1]['hp']]
        charge = next((v for v, _, d in ws if d['act'] == N_SUPER), None)
        cc = max((d['cc'] for d in rs), default=0)
        sped = [d['su'] for v, _, d in ws if hv and hv[0] <= v <= hv[-1]]
        r.say(f'charge at vblank {charge}; hits {len(hv)} at vblanks {hv}; combo counter up to {cc}; '
              f'sped up through the hits {bool(sped) and all(sped)}')
        return r.true(cc >= 8 and len(hv) >= 8 and bool(sped) and all(sped), 'the combo',
                      '8+ hits on the counter, all while sped up', (cc, len(hv)))
    s.check('an 8-hit combo while sped up', combo)
