"""Probes for the parity re-records (not part of the suite): find set-ups that work."""
import dsl
from dsl import test

WOLV_LOOPS = {'HP': [(5, ['HP'])], 'LP HP': [(5, ['LP']), (5, ['HP'])]}


def wolv_loop(s, presses, w, k=1, reps=14):
    """from the hit that ends each chain: LP+HP (dash) w frames later, the chain k after it"""
    s.p1.dash()
    s.wait(4)
    for n, (d, b) in enumerate(presses):
        s.p1.seq([(d, b, 2)] + ([(5, [], 3)] if n < len(presses) - 1 else []))
    for _ in range(reps):
        s.mark('r')
        s.until(f'{s.pt[1].hitstop}>0 or VBL()-MARKS.r>40', 60, 'the hit')
        s.until(f'{s.pt[1].hitstop}==0', 40, 'the hit')
        s.wait(w)
        s.p1.seq([(6, ['LP', 'HP'], 1)], wait=False)
        s.wait(k)
        for n, (d, b) in enumerate(presses):
            s.p1.seq([(d, b, 2)] + ([(5, [], 3)] if n < len(presses) - 1 else []))


for name, presses in WOLV_LOOPS.items():
    for gap in (12, 13, 14, 15, 16, 17, 18, 19, 20, 21):
        @test('ground_normal_weights', f'probe wolverine {name} dash {gap}', p1='wolverine+ken+akuma',
              timeout=2400)
        def _(s, presses=presses, gap=gap):
            s.meter(0, bars=3)
            s.p1.hold(6)                            # walk side 2 into the corner (x 1245)
            s.until(f'{s.pt[1].x}>1240', 700, 'side 2 in the corner')
            s.wait(20)
            s.p1.release()
            s.snap('pos', x1=s.pt[0].x, x2=s.pt[1].x)
            s.watch('b', act=s.pt[0].act, su=s.pt[0].speed_up, sut=s.pt[0].speed_up_timer,
                    lv=s.pt[0].field(0x1D0), hs=s.pt[0].hyper_stop)
            s.p1.motion('236', 'LK', 'HK')         # Berserker Charge
            s.wait(5)
            s.until(f'{s.pt[0].act}==0', 200, 'free')
            s.unwatch('b')
            s.snap('pos2', x1=s.pt[0].x, x2=s.pt[1].x)
            s.watch('w', act=s.pt[0].act, oact=s.pt[1].act, cc=s.pt[0].combo_cnt, occ=s.pt[1].combo_cnt,
                    stun=s.pt[1].stun, hp=s.pt[1].health, dz=s.pt[1].dizzy, x=s.dist(), su=s.pt[0].speed_up, sut=s.pt[0].speed_up_timer)
            wolv_loop(s, presses, gap)
            s.wait(60)
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'max combo', '-',
                    {'pos': (r['pos.x1'], r['pos.x2'], r['pos2.x1'], r['pos2.x2']), 'cc': max(r.values('w', 'cc') or [0]), 'occ': max(r.values('w', 'occ') or [0]),
                     'stun_min': min(r.values('w', 'stun') or [0]), 'dz': max(r.values('w', 'dz') or [0]),
                     'hp': min(r.values('w', 'hp') or [0])}))


def rom_watch(s):
    s.watch('w', act=s.pt[0].act, oact=s.pt[1].act, cc=s.pt[0].combo_cnt, stun=s.pt[1].stun,
            hp=s.pt[1].health, y=s.pt[0].y, oy=s.pt[1].y, x=s.dist(), dz=s.pt[1].dizzy, hs=s.pt[1].hitstop)


for sj_at in (2, 4, 6):
    for ad_at in (6, 10, 14):
        @test('infinite_rework', f'probe rom start sj {sj_at} ad {ad_at}', p1='magneto+ken+akuma', timeout=1200)
        def _(s, sj_at=sj_at, ad_at=ad_at):
            s.close_in(60)
            rom_watch(s)
            s.p1.seq([(2, ['HP'], 2)])                 # c.HP, the launcher
            s.until(f'{s.pt[1].hitstop}>0', 30, 'launched')
            s.wait(sj_at)
            s.p1.seq([(8, [], 3), (5, [], 1)])          # super jump cancel
            s.until(f'{s.pt[0].y}>40', 30, 'up')
            s.p1.seq([(5, ['HK'], 2)])                  # sj.HK
            s.until(f'{s.pt[1].hitstop}>0', 30, 'sj.HK hits')
            s.wait(ad_at)
            s.p1.seq([(3, ['LP', 'HP'], 2)])            # air dash down-forward
            s.wait(3)
            s.p1.seq([(5, ['LK'], 2), (5, [], 5), (5, ['LK'], 2)])
            s.until(f'{s.pt[0].y}<=0.01', 120, 'landed')
            s.wait(30)
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'max combo', '-',
                    {'cc': max(r.values('w', 'cc') or [0]), 'stun_min': min(r.values('w', 'stun') or [0]),
                     'acts': sorted(set(r.values('w', 'act')))}))


def rom_open(s):
    s.close_in(60)
    s.p1.seq([(2, ['HP'], 2)])                 # c.HP, the launcher
    s.until(f'{s.pt[1].hitstop}>0', 30, 'launched')
    s.wait(6)
    s.p1.seq([(8, [], 3), (5, [], 1)])          # super jump cancel
    s.until(f'{s.pt[0].y}>40', 30, 'up')
    s.p1.seq([(5, ['HK'], 2)])                  # sj.HK


def after_hit(s, n=0):
    s.mark('h')
    s.until(f'{s.pt[1].hitstop}>0 or VBL()-MARKS.h>40', 60, 'a hit')
    s.until(f'{s.pt[1].hitstop}==0', 40, 'hitstop over')
    if n:
        s.wait(n)


def rom_air(s, ad, low):
    """from the hit before the air dash: dash df `ad` frames after it, LK, LK low"""
    after_hit(s, ad)
    s.p1.seq([(3, ['LP', 'HP'], 2)])            # air dash down-forward
    s.wait(2)
    s.p1.seq([(5, ['LK'], 2)])                  # ad.LK
    after_hit(s, low)
    s.p1.seq([(5, ['LK'], 2)])                  # ad.LK, chained `low` frames after the hitstop
    s.mark('d')
    s.until(f'{s.pt[0].y}<30 or VBL()-MARKS.d>60', 80, 'nearly down')
    s.p1.seq([(2, [], 1)], wait=False)          # down, then up as he lands: super jump
    s.mark('g')
    s.until(f'{s.pt[0].y}<=0.01 or VBL()-MARKS.g>60', 80, 'landed')
    s.p1.seq([(2, [], 1), (8, [], 3), (5, [], 1)])


def rom_rep(s, rise, ad, low, g2=1):
    s.mark('u')
    s.until(f'{s.pt[0].y}>{s.pt[1].y}-{rise} or VBL()-MARKS.u>60', 80, 'up to them')
    s.p1.seq([(5, ['LK'], 2)])                  # sj.LK
    after_hit(s, g2)
    s.p1.seq([(5, ['LK'], 2)])                  # sj.LK
    rom_air(s, ad, low)


for rise in (160, 200):
    for ad in (4, 8):
        for low in (3, 4):
            for g2 in (1, 3, 5):
                @test('infinite_rework', f'probe rom loop rise {rise} ad {ad} low {low} g2 {g2}',
                      p1='magneto+ken+akuma', timeout=3000)
                def _(s, rise=rise, ad=ad, low=low, g2=g2):
                    rom_watch(s)
                    rom_open(s)
                    rom_air(s, 0, low)
                    for _ in range(6):
                        rom_rep(s, rise, ad, low, g2)
                    s.wait(40)
                    s.unwatch('w')
                    s.check('probe', lambda r: r.true(True, 'max combo', '-',
                            {'cc': max(r.values('w', 'cc') or [0]), 'stun_min': min(r.values('w', 'stun') or [0]),
                             'dz': max(r.values('w', 'dz') or [0])}))


NOBJ = "(function() local n = 0 for i = 0, 255 do if u8(0x8C26AA54 + i * 0x1D0) ~= 0 then n = n + 1 end end return n end)()"
def nside(side):
    return ("(function() local n = 0 for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
            f"if u32(o + 16) ~= 0 and u32(o + 16) ~= 0x8C092624 and u8(o + 2) == {side} then n = n + 1 end end "
            "return n end)()")


def minx(side):
    return ("(function() local m = 9999 for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
            f"if u32(o + 16) ~= 0 and u32(o + 16) ~= 0x8C092624 and u8(o + 2) == {side} then "
            "local x = f32(o + 0x34) if x > 0 and x < m then m = x end end end return math.floor(m) end)()")


NBALL = "(function() local n = 0 for i = 0, 255 do if u32(0x8C26AA54 + i * 0x1D0 + 16) == 0x8C092624 then n = n + 1 end end return n end)()"
BALL = ("(function() for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
        "if u32(o + 16) == 0x8C092624 then return u8(o + 2) * 1000 + math.floor(f32(o + 0x34)) end end "
        "return -1 end)()")

for dl in (0, 6, 12, 18, 24, 30):
    @test('felicia_cat_spike', f'probe enemy fireball vs assist ball {dl}', p1='ryu+felicia:g+akuma',
          original=True, timeout=600)
    def _(s, dl=dl):
        s.place(-200.0, 200.0)
        s.wait(10)
        s.watch('w', hp=s.pt[0].health, fhp=s.c[2].health, fact=s.c[2].act, ohp=s.pt[1].health, ball=BALL, n0=nside(0), n1=nside(1), fx=minx(1), x1=s.pt[0].x, x2=s.pt[1].x, a2=s.pt[1].act)
        s.p1.press('A1', frames=3)                   # Felicia's Cat Spike assist
        s.wait(dl)
        s.p2.motion('236', 'LP')                     # 2P Ryu: Hadouken at them
        s.wait(120)
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'hits', '-', {'p1 hit': bool(r.drops('w', 'hp')), 'side 2 hit': bool(r.drops('w', 'ohp')),
                'felicia hit': bool(r.drops('w', 'fhp')), 'facts': sorted(set(r.values('w', 'fact'))),
                'ball': [b for b in r.values('w', 'ball') if b != -1][:3],
}))

    @test('felicia_cat_spike', f'probe own fireball vs assist ball {dl}', p1='ryu+felicia:g+akuma',
          original=True, timeout=600)
    def _(s, dl=dl):
        s.place(-200.0, 200.0)
        s.wait(10)
        s.watch('w', hp=s.pt[0].health, fhp=s.c[2].health, fact=s.c[2].act, ohp=s.pt[1].health, ball=BALL, n0=nside(0), n1=nside(1), fx=minx(1), x1=s.pt[0].x, x2=s.pt[1].x, a2=s.pt[1].act)
        s.p1.press('A1', frames=3)                   # Felicia's Cat Spike assist
        s.wait(dl)
        s.p1.motion('236', 'LP')                     # P1 Ryu: Hadouken through her ball
        s.wait(120)
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'hits', '-', {'side 2 hit': bool(r.drops('w', 'ohp')),
                'facts': sorted(set(r.values('w', 'fact'))),
                'ball': [b for b in r.values('w', 'ball') if b != -1][:3],
}))


for trig in (420, 380, 340, 300):
    for first, second in (('HP', 'HP'), ('LP', 'HP'), ('HP', 'LP')):
        @test('incoming_super_jump', f'probe ironman guard break ground {trig} {first} {second}',
              p1='iron_man+ken+akuma', original=True, timeout=900)
        def _(s, trig=trig, first=first, second=second):
            s.close_in(80)
            s.watch('w', act=s.c[3].act, y=s.c[3].y, hp=s.c[3].health, be=s.c[3].be, me=s.pt[0].act,
                    my=s.pt[0].y, x=s.dist())
            s.p1.motion('236', 'A1')                    # snapback: side 2's Ken is forced in
            s.until(f'{s.pt[1].act}~=0', 60, 'snapped')
            s.p2.hold(4)                                # side 2 holds back (guard) from here on
            s.until(f'{s.c[3].be}==1 and {s.c[3].y}>0 and {s.c[3].y}<{trig}', 200, 'Ken coming down')
            s.p1.seq([(5, [first], 2)])                 # an anti-air, blocked in the air
            s.mark('b')
            s.until(f'{s.c[3].act}==0x13 or VBL()-MARKS.b>20', 40, 'air guard')
            s.until(f'{s.c[3].act}~=0x13', 60, 'out of the guard')
            s.p1.seq([(2, [second], 2)])                # crouching, at once
            s.until(f'{s.c[3].y}<=0.01', 200, 'Ken lands')
            s.wait(20)
            s.p2.release()
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'Ken', '-', {'acts': sorted(set(r.values('w', 'act'))),
                    'hit': bool(r.drops('w', 'hp')), 'x': min(r.values('w', 'x'))}))


for btn in ('HP',):
    for d in (5, 2):
      for b2 in ('HP', 'LP', 'LK'):
        @test('throw_tech_super_jump', f'probe sentinel tech guard break {btn} {d} {b2}',
              p1='sentinel+ken+akuma', original=True, timeout=1500)
        def _(s, btn=btn, d=d, b2=b2):
            s.p1.hold(6)                                # side 2 into the corner
            s.until(f'{s.pt[1].x}>1240', 700, 'corner')
            s.p1.release()
            s.wait(10)
            s.watch('w', a1=s.pt[0].act, a2=s.pt[1].act, y2=s.pt[1].y, hp=s.pt[1].health, x=s.dist())
            s.p1.seq([(6, ['HP'], 3), (5, [], 1)], wait=False)   # Sentinel throws
            s.p2.seq([(5, [], 2)] + [(6, ['HP'], 2), (5, [], 1)] * 6)   # side 2 techs it
            s.until(f'{s.pt[0].act}==27 or {s.pt[1].act}==27', 60, 'knocked apart')
            s.p2.hold(4)                                # side 2 guards on the way down
            s.until(f'{s.pt[0].act}~=27', 60, 'Sentinel free')
            s.p1.seq([(d, [btn], 2)])                   # blocked in the air
            s.until(f'{s.pt[0].act}==0x14', 20, 'attacking')
            s.until(f'{s.pt[0].act}~=0x14', 60, 'free again')
            s.p1.seq([(5, [b2], 2)])                    # again, while side 2 is still in the air
            s.until(f'{s.pt[1].y}<=0.01', 200, 'down')
            s.wait(20)
            s.p2.release()
            s.unwatch('w')
            s.check('probe', lambda r: r.true(True, 'side 2', '-', {'a2': sorted(set(r.values('w', 'a2'))),
                    'hit': bool(r.drops('w', 'hp')), 'hit_y': [round(d['y2']) for _, _, d in r.watches.get('w', []) if d['a2'] == 32][:1]}))


for sj in (4, 6, 8):
    for n_lk in (1, 2, 3):
        @test('cammy_kba', f'probe cammy air kba sj {sj} lk {n_lk}', p1='cammy+ken+akuma', original=True,
              timeout=1500)
        def _(s, sj=sj, n_lk=n_lk):
            s.meter(0, bars=3)
            s.close_in(60)
            s.watch('w', act=s.pt[0].act, left=s.pt[0].field(0x2B0), oact=s.pt[1].act, cc=s.pt[0].combo_cnt,
                    y=s.pt[0].y, oy=s.pt[1].y, hp=s.pt[1].health)
            s.p1.seq([(2, ['HP'], 2)])                  # cr.HP, the launcher
            s.until(f'{s.pt[1].hitstop}>0', 30, 'launched')
            s.wait(sj)
            s.p1.seq([(8, [], 3), (5, [], 1)])          # super jump cancel
            s.until(f'{s.pt[0].y}>40', 30, 'up')
            for _ in range(n_lk):
                s.p1.seq([(5, ['LK'], 2)])
                s.mark('k')
                s.until(f'{s.pt[1].hitstop}>0 or VBL()-MARKS.k>20', 30, 'hit')
                s.until(f'{s.pt[1].hitstop}==0', 30, 'hitstop over')
                s.wait(1)
            s.p1.motion('214', 'LP', 'HP')              # air Killer Bee Assault
            s.until(f'{s.pt[0].act}==0x1D', 60, 'the hyper')
            s.until(f'{s.pt[0].act}~=0x1D', 400, 'the hyper over')
            s.wait(40)
            s.unwatch('w')

            def kba(r):
                rows = [d for _, _, d in r.watches.get('w', [])]
                ina = [d for d in rows if d['act'] == 0x1D]
                return {'cc': max(r.values('w', 'cc') or [0]), 'left': sorted(set(d['left'] for d in ina)),
                        'opp in kba': sorted(set(d['oact'] for d in ina)),
                        'oy0': round(ina[0]['oy']) if ina else None}
            s.check('probe', lambda r: r.true(True, 'kba', '-', kba(r)))


for opt in ('', 'instant'):
    @test('flight_takeoff', f'probe takeoff {opt or "default"}',
          features=['flight.ryu'] + ([f'flight_takeoff.ryu={opt}'] if opt else []), timeout=600)
    def _(s):
        s.watch('w', act=s.pt[0].act, fly=s.pt[0].fly, y=s.pt[0].y, st=s.pt[0].field(0x006))
        s.p1.motion('214', 'LK', 'HK')
        s.mark('cmd')
        s.wait(50)
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 't', '-', 0))


def owned(s):
    return ("(function() local n = 0 for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
            f"if u32(o + 24) == {s.pt[0].base()} and u32(o + 16) ~= 0 then n = n + 1 end end return n end)()")


for who in ('ryu', 'iron_man', 'sentinel', 'cable'):
    @test('custom_combo', f'probe proj {who}', features=[f'custom_combo.{who}'], p1=f'{who}+ken+akuma',
          original=True, timeout=900)
    def _(s, who=who):
        from dsl import slot_base
        cc_time = lambda s: f'u16(0x{s.sym("custom_combo.state") + ((slot_base(0) >> 10) & 7) * 8:08X})'
        if not s.original:
            s.meter(0, bars=3, infinite=True)
            s.p1.motion('63214', 'LP', 'HP')
            s.until(f'{cc_time(s)}>0', 120, 'Custom Combo on')
            s.neutral(240)
        s.health(1, 144)
        s.watch('w', hp=s.pt[1].health, n=owned(s), act=s.pt[0].act, oact=s.pt[1].act, ostop=s.pt[1].hitstop)
        s.p2.hold(4)
        s.p1.motion('236', 'LP')
        for k in range(6):
            s.wait(6)
            s.shot(f'p{k}')
        s.wait(114)
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, who, '-', {'max objs': max(r.values('w', 'n')),
                'objs seq': [k for k, _ in __import__('itertools').groupby(r.values('w', 'n'))][:20],
                'drops': r.drops('w', 'hp'), 'oacts': sorted({hex(a) for a in r.values('w', 'oact')}),
                'guard stops': sum(1 for (_, _, a), (_, _, b) in zip(r.watches['w'], r.watches['w'][1:]) if b['ostop'] > a['ostop'])}))


for wt in (18, 28, 38):
    @test('extra_jump', f'probe sentinel jump2 {wt}', features=['extra_jump.sentinel'], p1='sentinel+ken+akuma',
          timeout=900)
    def _(s, wt=wt):
        s.watch('w', y=s.pt[0].y, act=s.pt[0].act)
        s.p1.jump(8)
        s.wait(wt)
        s.p1.jump(8)
        s.until(f'{s.pt[0].y}<=0.01', 300, 'landed')
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'j', '-', {'peaks': [round(p) for p in r.peaks('w', 'y', 5)],
                'acts': [k for k, _ in __import__('itertools').groupby(r.values('w', 'act'))]}))


@test('flight_time', 'probe sentinel flight', features=['flight.sentinel', 'flight_time.sentinel=120'],
      p1='sentinel+ken+akuma', original=True, timeout=2400)
def _(s):
    s.watch('w', fly=s.pt[0].fly, act=s.pt[0].act, y=s.pt[0].y)
    s.p1.motion('214', 'LK', 'HK')
    s.wait(700)
    s.unwatch('w')
    s.check('probe', lambda r: r.true(True, 'f', '-', {
        'seq': [(k, len(list(g))) for k, g in __import__('itertools').groupby((d['act'], d['fly']) for _, _, d in r.watches['w'])][:20]}))


@test('speed_up', 'probe jugg speed', features=['speed_up.juggernaut'], p1='juggernaut+ken+akuma', timeout=1500)
def _(s):
    s.meter(0, bars=3)

    def sample(tag):
        s.watch(tag, x=s.pt[0].x, y=s.pt[0].y, act=s.pt[0].act)
        s.p1.hold(4)
        s.wait(20)
        s.p1.release()
        s.wait(5)
        s.p1.jump(8)
        s.until(f'{s.pt[0].y}>1', 30, 'up')
        s.until(f'{s.pt[0].y}<=0.01', 200, 'down')
        s.wait(5)
        s.p1.press('LP', frames=2)
        s.wait(40)
        s.unwatch(tag)
    sample('before')
    s.p1.motion('421', 'LK', 'HK')
    s.wait(80)
    s.snap('t', timer=s.pt[0].speed_up_timer, sp=s.pt[0].speed_up)
    sample('after')

    def st(r, tag):
        rows = r.watches.get(tag, [])
        air = sum(1 for _, _, d in rows if d['y'] > 0.01)
        lp = sum(1 for _, _, d in rows if d['act'] == 0x14)
        xs = [d['x'] for _, _, d in rows[:20]]
        return {'walk': round(abs(xs[-1] - xs[0]) / 19, 2) if len(xs) > 1 else None, 'air frames': air, 'lp frames': lp}
    s.check('probe', lambda r: r.true(True, 'j', '-', {'before': st(r, 'before'), 'after': st(r, 'after'),
                                                       'timer': r['t.timer'], 'flag': r['t.sp']}))


for btn in ('LP', 'HP', 'HK'):
    @test('super_armor', f'probe jugg flinch {btn}', features=[], p2='juggernaut+ken+akuma', timeout=600)
    def _(s, btn=btn):
        s.close_in(125)
        s.watch('w', act=s.pt[1].act, re=s.pt[1].field(0x005), hp=s.pt[1].health, x=s.dist())
        s.p1.press(btn, frames=2)
        s.wait(40)
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'j', '-', {'acts': sorted({hex(a) for a in r.values('w', 'act')}),
                'reaction': sorted(set(r.values('w', 're'))), 'drops': r.drops('w', 'hp'), 'x': min(r.values('w', 'x'))}))


for who, w in (('juggernaut', 4), ('juggernaut', 16), ('juggernaut', 22), ('juggernaut', 28)):
    @test('wall_jump', f'probe wall {who} {w}', features=[f'wall_jump.{who}'], p1=f'{who}+ken+akuma', timeout=2000)
    def _(s, who=who, w=w):
        s.p1.hold(4)
        s.wait(400)
        s.p1.release()
        s.watch('w', y=s.pt[0].y, x=s.pt[0].x, act=s.pt[0].act, wall=s.pt[0].wall_flag)
        s.p1.jump(7)
        s.wait(w)
        s.p1.seq([(9, [], 4), (5, [], 1)])
        s.until(f'{s.pt[0].y}<=0.01', 240, 'landed')
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, who, '-', {'x0': round(r.values('w', 'x')[0]), 'peaks': [round(p) for p in r.peaks('w', 'y', 5)],
                'wall': sorted(set(r.values('w', 'wall'))), 'acts': [k for k, _ in __import__('itertools').groupby(r.values('w', 'act'))]}))


def q_expr(s, field, i=0):
    q = s.sym('shadow_projectiles.queue')
    return f'u32(0x{q + i * 40 + field:08X})'


def marked(s, what):
    """Over the pool: count of objects marked by a shadow (+0x117) whose handler is set,
    or ('x', k): x of the first one marked k, or ('h', k): its handler."""
    if what == 'n':
        body = "if u8(o + 0x117) ~= 0 and u32(o + 16) ~= 0 then n = n + 1 end"
        return ("(function() local n = 0 for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
                + body + " end return n end)()")
    kind, k = what
    val = {'x': 'f32(o + 0x34)', 'h': 'u32(o + 16)', 'o': 'u32(o + 24)'}[kind]
    return ("(function() for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
            f"if u8(o + 0x117) == {k} then return {val} end end return -1 end)()")


for who in ('ryu', 'iron_man', 'sentinel', 'cable'):
    @test('custom_combo', f'probe trace {who}', features=[f'custom_combo.{who}'], p1=f'{who}+ken+akuma',
          timeout=900)
    def _(s, who=who):
        from dsl import slot_base
        cc_time = f'u16(0x{s.sym("custom_combo.state") + ((slot_base(0) >> 10) & 7) * 8:08X})'
        s.meter(0, bars=3, infinite=True)
        s.p1.motion('63214', 'LP', 'HP')
        s.until(f'{cc_time}>0', 120, 'Custom Combo on')
        s.neutral(240)
        s.watch('w', r0=q_expr(s, 0), nx=q_expr(s, 36), r1=q_expr(s, 0, 1), nm=marked(s, 'n'),
                h1=marked(s, ('h', 1)), x1=marked(s, ('x', 1)), h2=marked(s, ('h', 2)),
                stop=s.pt[1].hitstop, act=s.pt[0].act)
        s.p2.hold(4)
        s.p1.motion('236', 'LP')
        s.wait(120)
        s.p2.release()
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, who, '-', 0))


def owned_k(s, k, field='h'):
    val = {'h': 'u32(o + 16)', 'i': 'i'}[field]
    return ("(function() local n = 0 for i = 255, 0, -1 do local o = 0x8C26AA54 + i * 0x1D0 "
            f"if u32(o + 24) == {s.pt[0].base()} and u32(o + 16) ~= 0 then n = n + 1 "
            f"if n == {k} then return {val} end end end return -1 end)()")


@test('custom_combo', 'probe sentinel handlers', features=[], p1='sentinel+ken+akuma', timeout=600)
def _(s):
    s.snap('a', **{f'h{k}': owned_k(s, k) for k in range(1, 9)})
    s.p1.motion('236', 'LP')
    s.wait(14)
    s.snap('b', **{f'h{k}': owned_k(s, k) for k in range(1, 9)})
    s.check('probe', lambda r: r.true(True, 's', '-', {'before': sorted({hex(int(r[f'a.h{k}']) & 0xFFFFFFFF) for k in range(1, 9)}),
                                                       'after': sorted({hex(int(r[f'b.h{k}']) & 0xFFFFFFFF) for k in range(1, 9)})}))


@test('custom_combo', 'probe sentinel overlay', features=['custom_combo.sentinel'], p1='sentinel+ken+akuma', timeout=600)
def _(s):
    offs = (0x2A1C, 0x2B68, 0x1CC0, 0xDCC, 0x1B70)
    s.snap('m', **{f'o{o:x}': f'u32(0x{0x8CE30000 + o:08X})' for o in offs},
           stub=f'0x{s.sym("shadow_projectiles.sentinel_8C0A9AF8"):08X}')
    s.check('probe', lambda r: r.true(True, 's', '-', {k: hex(int(v) & 0xFFFFFFFF) for k, v in r.values_of('m').items()}
                                      if hasattr(r, 'values_of') else {k: hex(int(r[f'm.{k}']) & 0xFFFFFFFF) for k in
                                      [f'o{o:x}' for o in offs] + ['stub']}))


for dl in (0, 32):
    @test('custom_combo', f'probe iron delay {dl}',
          features=['custom_combo.iron_man'] + ([f'custom_combo_shadows.iron_man_delay={dl}'] if dl else []),
          p1='iron_man+ken+akuma', timeout=900)
    def _(s, dl=dl):
        from dsl import slot_base
        cc_time = f'u16(0x{s.sym("custom_combo.state") + ((slot_base(0) >> 10) & 7) * 8:08X})'
        s.meter(0, bars=3, infinite=True)
        s.p1.motion('63214', 'LP', 'HP')
        s.until(f'{cc_time}>0', 120, 'Custom Combo on')
        s.neutral(240)
        s.watch('w', nx=q_expr(s, 36), nm=marked(s, 'n'), h1=marked(s, ('h', 1)), h2=marked(s, ('h', 2)),
                stop=s.pt[1].hitstop, hp=s.pt[1].health, act=s.pt[1].act)
        s.p2.hold(4)
        s.p1.motion('236', 'LP')
        s.wait(200)
        s.p2.release()
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'x', '-', 0))


def beam_word(s, k, off, handler=0x8C0A7D72):
    return ("(function() for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
            f"if u32(o + 16) == 0x{handler:08X} and u32(o + 24) == {s.pt[0].base()} and u8(o + 0x117) == {k} "
            f"then return u32(o + {off}) end end return -1 end)()")


@test('custom_combo', 'probe iron dump', features=['custom_combo.iron_man', 'custom_combo_shadows.iron_man_delay=32'],
      p1='iron_man+ken+akuma', timeout=900)
def _(s):
    from dsl import slot_base
    cc_time = f'u16(0x{s.sym("custom_combo.state") + ((slot_base(0) >> 10) & 7) * 8:08X})'
    s.meter(0, bars=3, infinite=True)
    s.p1.motion('63214', 'LP', 'HP')
    s.until(f'{cc_time}>0', 120, 'Custom Combo on')
    s.neutral(240)
    s.p2.hold(4)
    s.p1.motion('236', 'LP')
    s.until(f'{beam_word(s, 0, 16)}~=-1', 60, 'real beam')
    s.wait(6)
    s.snap('r', **{f'w{o:03x}': beam_word(s, 0, o) for o in range(0, 0x1D0, 4)})
    s.until(f'{beam_word(s, 1, 16)}~=-1', 90, 'shadow beam')
    s.wait(6)
    s.snap('h', **{f'w{o:03x}': beam_word(s, 1, o) for o in range(0, 0x1D0, 4)})
    s.p2.release()
    def show(r):
        out = []
        for o in range(0, 0x1D0, 4):
            a, b = int(r[f'r.w{o:03x}']) & 0xFFFFFFFF, int(r[f'h.w{o:03x}']) & 0xFFFFFFFF
            if a != b:
                out.append(f'{o:03x}:{a:08x}/{b:08x}')
        return ' '.join(out)
    s.check('probe', lambda r: r.true(True, 'x', '-', show(r)))


for fixed in (False, True):
    @test('custom_combo', f'probe sentinel punch fixed={fixed}', features=['custom_combo.sentinel'],
          p1='sentinel+ken+akuma', timeout=900)
    def _(s, fixed=fixed):
        from dsl import slot_base
        if fixed:
            # RAM only: Sentinel's 9AF8 stub calls 9AB4 instead, and the overlay literal at
            # 0x18B4 (the Rocket Punch's creator) goes through that stub: what the generator
            # would emit if find_creators() kept 9AB4.
            stub = s.sym('shadow_projectiles.sentinel_8C0A9AF8')
            s.poke(stub + 8, 32, 0x8C0A9AB4)
            s.poke(0x8CE30000 + 0x18B4, 32, stub)
        cc_time = f'u16(0x{s.sym("custom_combo.state") + ((slot_base(0) >> 10) & 7) * 8:08X})'
        s.meter(0, bars=3, infinite=True)
        s.p1.motion('63214', 'LP', 'HP')
        s.until(f'{cc_time}>0', 120, 'Custom Combo on')
        s.neutral(240)
        s.watch('w', nx=q_expr(s, 36), nm=marked(s, 'n'), x1=marked(s, ('x', 1)), x2=marked(s, ('x', 2)),
                stop=s.pt[1].hitstop, hp=s.pt[1].health)
        s.p2.hold(4)
        s.p1.motion('236', 'LP')
        s.wait(150)
        s.p2.release()
        s.unwatch('w')
        s.check('probe', lambda r: r.true(True, 'x', '-', 0))


# Which input makes a character's object with a given handler (the shadow_projectiles fix).
HANDLERS = {'guile': 0x8C06179A, 'ruby_heart': 0x8C07A4D4, 'marrow': 0x8C08306C, 'silver_samurai': 0x8C0A28D6,
            'omega_red': 0x8C0A34AA, 'strider': 0x8C066102, 'hayato': 0x8C0796D4, 'bb_hood': 0x8C091F90,
            'sakura': 0x8C095322, 'm_bison': 0x8C097B9E, 'sentinel': 0x8C0A9BEE}
MOTIONS = [('236', 'LP'), ('236', 'HP'), ('236', 'LK'), ('236', 'HK'), ('214', 'LP'), ('214', 'HP'),
           ('214', 'LK'), ('214', 'HK'), ('623', 'LP'), ('623', 'LK'), ('421', 'LP'), ('421', 'LK'),
           ('41236', 'LP'), ('63214', 'LP'), ('236', 'LP', 'HP'), ('214', 'LP', 'HP'), ('236', 'LK', 'HK'),
           ('charge46', 'LP'), ('charge28', 'LK'), ('air236', 'LP'), ('air214', 'LP'), ('214', 'LK', 'HK')]


def has_handler(s, h, side=0):
    return ("(function() for i = 0, 255 do local o = 0x8C26AA54 + i * 0x1D0 "
            f"if u32(o + 16) == 0x{h:08X} and u32(o + 24) == {s.pt[side].base()} then return 1 end end return 0 end)()")


for who, h in HANDLERS.items():
    @test('custom_combo', f'probe which input {who}', features=[], p1=f'{who}+ken+akuma', timeout=3000)
    def _(s, who=who, h=h):
        for k, m in enumerate(MOTIONS):
            s.neutral(300)
            s.place(-213.0, 213.0)
            s.wait(10)
            s.watch(f'm{k}', on=has_handler(s, h))
            if m[0].startswith('charge'):
                a, b = m[0][6], m[0][7]
                s.p1.hold(int(a))
                s.wait(60)
                s.p1.seq([(int(b), list(m[1:]), 3), (5, [], 1)])
                s.p1.release()
            elif m[0].startswith('air'):
                s.p1.jump(8)
                s.wait(10)
                s.p1.motion(m[0][3:], *m[1:])
            else:
                s.p1.motion(*m)
            s.wait(70)
            s.unwatch(f'm{k}')

        def found(r):
            hit = [' '.join(MOTIONS[k]) for k in range(len(MOTIONS)) if any(r.values(f'm{k}', 'on'))]
            return r.true(True, who, '-', hit)
        s.check('probe', found)


# RAM check of find_creators()' dropped routines: route the routine through one of the
# character's existing stubs (RAM only) and see whether a motion makes the shadows
# record it, then whether the shadows' objects add blocked hits.
DROPPED = {'guile': (0x8C061774, [0x19E8, 0x1C0C, 0x1EB0, 0x2020, 0x2DE0]),
           'ruby_heart': (0x8C07A428, [0x19E4, 0x1C48, 0x1F0C, 0x2080, 0x21C4, 0x22D0, 0x2448, 0x25B8, 0x272C,
                                       0x27F4, 0x2A84, 0x2E5C, 0x2FD0, 0x328C, 0x33D4, 0x3940, 0x3AA4]),
           'marrow': (0x8C083038, [0x16A8]), 'silver_samurai': (0x8C0A2888, [0x19A8]),
           'omega_red': (0x8C0A3374, [0x177C, 0x1CA8, 0x232C]),
           'strider': (0x8C066050, [0x1A68, 0x3864, 0x4A88]),
           'hayato': (0x8C079520, [0x2628, 0x37AC, 0x3E80, 0x4B1C]),
           'hayato2': (0x8C07954E, [0x2360, 0x24D4, 0x3E54]),
           'bb_hood': (0x8C091EE0, [0x3198]), 'sakura': (0x8C095254, [0x1818, 0x2D70, 0x301C]),
           'm_bison': (0x8C097B30, [0x1DEC, 0x46DC]), 'sentinel': (0x8C0A9AB4, [0x18B4]),
           'jin': (0x8C0B2314, [0x2B28])}


def route(s, who, cand, offs):
    """Ryu's stub (custom_combo.ryu is built too; Ryu isn't in the match) calls the
    candidate instead, and the candidate's overlay literals go through it: what the
    generator would emit, without touching a stub the character uses."""
    stub = s.sym('shadow_projectiles.ryu_8C0600A4')
    s.poke(stub + 8, 32, cand)
    for o in offs:
        s.poke(0x8CE30000 + o, 32, stub)


def cc_on(s, who):
    from dsl import slot_base
    addr = s.sym("custom_combo.state") + ((slot_base(0) >> 10) & 7) * 8
    s.meter(0, bars=3, infinite=True)
    s.p1.motion('421' if who == 'm_bison' else '63214', 'LP', 'HP')
    s.until(f'u16(0x{addr:08X})>0', 120, 'Custom Combo on')
    s.pin(addr, 16, 500)
    s.neutral(300)


def queued(s, cand):
    q = s.sym('shadow_projectiles.queue')
    return ' or '.join(f'u32(0x{q + k * 40:08X})==0x{cand:08X}' for k in range(32)).join(('((', ') and 1 or 0)'))


for who, (cand, offs) in DROPPED.items():
    ch = who.rstrip('2')

    @test('custom_combo', f'probe dropped which {who}', features=[f'custom_combo.{ch}', 'custom_combo.ryu'],
          p1=f'{ch}+ken+akuma',
          timeout=4000)
    def _(s, who=who, ch=ch, cand=cand, offs=offs):
        route(s, ch, cand, offs)
        cc_on(s, ch)
        for k, m in enumerate(MOTIONS):
            s.mark(f'n{k}')
            s.neutral(900)
            s.place(-213.0, 213.0)
            s.wait(10)
            s.watch(f'm{k}', q=queued(s, cand))
            if m[0].startswith('charge'):
                s.p1.hold(int(m[0][6]))
                s.wait(60)
                s.p1.seq([(int(m[0][7]), list(m[1:]), 3), (5, [], 1)])
                s.p1.release()
            elif m[0].startswith('air'):
                s.p1.jump(8)
                s.wait(10)
                s.p1.motion(m[0][3:], *m[1:])
            else:
                s.p1.motion(*m)
            s.wait(70)
            s.unwatch(f'm{k}')
        s.check('probe', lambda r: r.true(True, who, '-', [' '.join(MOTIONS[k]) for k in range(len(MOTIONS))
                                                         if any(r.values(f'm{k}', 'q'))]))


HITMOVE = {'guile': ('charge28', 'LK'), 'marrow': ('236', 'LP'), 'silver_samurai': ('236', 'LP'),
           'strider': ('236', 'LK'), 'hayato': ('623', 'LP'), 'sakura': ('214', 'LP'),
           'm_bison': ('41236', 'LP'), 'sentinel': ('236', 'LP')}


def do_move(s, m):
    if m[0].startswith('charge'):
        s.p1.hold(int(m[0][6]))
        s.wait(60)
        s.p1.seq([(int(m[0][7]), list(m[1:]), 3), (5, [], 1)])
        s.p1.release()
    else:
        s.p1.motion(*m)


for who, m in HITMOVE.items():
    for fixed in (False, True):
        @test('custom_combo', f'probe dropped hits {who} fixed={fixed}', features=[f'custom_combo.{who}', 'custom_combo.ryu'],
              p1=f'{who}+ken+akuma', timeout=2000)
        def _(s, who=who, m=m, fixed=fixed):
            cand, offs = DROPPED[who]
            if fixed:
                route(s, who, cand, offs)
            cc_on(s, who)
            s.place(-65.0, 65.0)
            s.wait(10)
            s.watch('w', stop=s.pt[1].hitstop, hp=s.pt[1].health, q=queued(s, cand),
                    nm=marked(s, 'n'))
            s.p2.hold(4)
            do_move(s, m)
            s.wait(180)
            s.p2.release()
            s.unwatch('w')

            def res(r):
                rows = r.watches.get('w', [])
                stops = sum(1 for (_, _, a), (_, _, b) in zip(rows, rows[1:]) if b['stop'] > a['stop'])
                hp = [d['hp'] for _, _, d in rows]
                return r.true(True, who, '-', dict(stops=stops, chip=hp[0] - min(hp) if hp else None,
                                                   queued=any(r.values('w', 'q')),
                                                   marked=max(r.values('w', 'nm') or [0])))
            s.check('probe', res)


CLOSE = {'marrow': ('623', 'LP'), 'guile': ('charge28', 'LK'), 'hayato': ('623', 'LP'), 'm_bison': ('41236', 'LP'),
         'ruby_heart': ('236', 'LP'), 'strider': ('236', 'LK'), 'sakura': ('214', 'LP')}
for who, m in CLOSE.items():
    for fixed in (False, True):
        @test('custom_combo', f'probe close hits {who} fixed={fixed}', features=[f'custom_combo.{who}', 'custom_combo.ryu'],
              p1=f'{who}+ken+akuma', timeout=2000)
        def _(s, who=who, m=m, fixed=fixed):
            cand, offs = DROPPED[who]
            if fixed:
                route(s, who, cand, offs)
            cc_on(s, who)
            s.place(-30.0, 30.0)
            s.wait(10)
            s.watch('w', stop=s.pt[1].hitstop, hp=s.pt[1].health, q=queued(s, cand), nm=marked(s, 'n'))
            s.p2.hold(4)
            do_move(s, m)
            s.wait(180)
            s.p2.release()
            s.unwatch('w')

            def res(r):
                rows = r.watches.get('w', [])
                stops = sum(1 for (_, _, a), (_, _, b) in zip(rows, rows[1:]) if b['stop'] > a['stop'])
                hp = [d['hp'] for _, _, d in rows]
                return r.true(True, who, '-', dict(stops=stops, chip=hp[0] - min(hp) if hp else None,
                                                   queued=any(r.values('w', 'q')), marked=max(r.values('w', 'nm') or [0])))
            s.check('probe', res)


IRON = (0x8C0A8348, 0x8C0A8FA4, 0x8C0A960C, 0x8C0A7CC8)


@test('custom_combo', 'probe iron which', features=['custom_combo.iron_man'], p1='iron_man+ken+akuma', timeout=4000)
def _(s):
    cc_on(s, 'iron_man')
    for k, m in enumerate(MOTIONS[:-1]):
        s.neutral(900)
        s.place(-213.0, 213.0)
        s.wait(10)
        s.watch(f'm{k}', **{f'r{j}': queued(s, c) for j, c in enumerate(IRON)})
        if m[0].startswith('charge'):
            continue
        if m[0].startswith('air'):
            s.p1.jump(8)
            s.wait(10)
            s.p1.motion(m[0][3:], *m[1:])
        else:
            s.p1.motion(*m)
        s.wait(70)
        s.unwatch(f'm{k}')
    s.check('probe', lambda r: r.true(True, 'x', '-', {' '.join(MOTIONS[k]): [hex(IRON[j]) for j in range(4)
                                                       if any(r.values(f'm{k}', f'r{j}'))]
                                                       for k in range(len(MOTIONS) - 1) if f'm{k}' in r.watches}))


for mv in (('63214', 'LP'), ('236', 'HK'), ('214', 'HP'), ('214', 'HK')):
    for apart in (65.0, 150.0, 213.0):
        for cc in (False, True):
            @test('custom_combo', f'probe iron move {"".join(mv)} apart={apart} cc={cc}', features=['custom_combo.iron_man'],
                  p1='iron_man+ken+akuma', timeout=1500)
            def _(s, mv=mv, apart=apart, cc=cc):
                if cc:
                    cc_on(s, 'iron_man')
                s.place(-apart, apart)
                s.wait(10)
                s.watch('w', stop=s.pt[1].hitstop)
                s.p2.hold(4)
                s.p1.motion(*mv)
                s.wait(180)
                s.p2.release()
                s.unwatch('w')
                s.check('probe', lambda r: r.true(True, 'x', '-', sum(
                    1 for (_, _, a), (_, _, b) in zip(r.watches['w'], r.watches['w'][1:]) if b['stop'] > a['stop'])))
