"""Colossus's overhead lift (colossus_lift, tools/colossus_lift.py): Colossus on point
against Ryu. Half circle back + punch next to Ryu, standing, crouching or knocked down, picks
him up and holds him overhead (out of reach, he whiffs: 15/20's reach); up (up-forward, up-back) and down-up jump or super jump carrying him;
down + punch or kick pile-drives him; forward / back + punch hurl or suplex him; kick with
another direction or none throws him across the screen; in the air down + punch or kick is a
pile driver on landing, punch or kick otherwise the throw across the screen (the screen
follows him only from a super jump); three seconds after the grab he breaks free into an air
recovery.
"""
from dsl import test, GAME_TIMER, SPEED_RATE

TEAMS = dict(p1='colossus+ken+akuma', p2='ryu+ken+akuma')
CATCH_NO = 0x1F7         # catch_no: 5 the lift (0xC5 with the no-escape bits)
TIMER0 = 0x1C            # the hold's clock
STANCE, DOWN = 0x1F9, 3  # pl_stance; STANCE_DOWN, lying
N_CATCH = 1              # routine_1 of a thrower (PL_CATCH)
N_CAUGHT = 2             # routine_1 of the victim (PL_CAUGHT)
N_AIR_RECOVER = 15       # act_st of an air recovery
HOLD_TIME = 180
FLY_SCREEN = 0x235       # fly_screen_flag: the screen follows him
SP_TYPE = 0x1E9          # pl_sp_type: 7 the lift's whiff
N_SPECIAL = 21           # act_st of a special move
HCB = '63214'            # half circle back


def watch(s):
    c, r = s.pt[0], s.pt[1]
    s.watch('w', act=c.act, r1=c.r1, r2=c.r2, r3=c.r3, cno=c.field(CATCH_NO), t0=c.field(TIMER0, 's16'),
            x=c.x, y=c.y, st=c.field(STANCE), dir=c.dir, cg=c.field(0x150), spt=c.field(SP_TYPE),
            ract=r.act, rr1=r.r1, rcno=r.field(CATCH_NO), rst=r.field(STANCE), rx=r.x, ry=r.y,
            hp=r.health, fly=r.field(FLY_SCREEN), gt=f'u32(0x{GAME_TIMER:08X})')


def rows(r):
    return [d for _, _, d in r.watches.get('w', [])]


def knock_down(s):
    """Close in, then his crouching HK: Ryu lies on the floor."""
    s.health(1)
    s.close_in(80)
    s.neutral()
    s.p1.seq([(2, ['HK'], 3), (5, [], 1)])
    s.until(f'{s.pt[1].field(STANCE)}=={DOWN}', 90, 'Ryu lying')


def grab(s, button='LP'):
    knock_down(s)
    watch(s)
    s.p1.motion(HCB, button, step=1)     # quick: a lying fighter soon gets up
    s.until(f'{s.pt[0].r1}=={N_CATCH}', 30, 'the lift')


def lifted(r):
    rs = rows(r)
    held = [d for d in rs if d['cno'] == 0xC5 and d['r1'] == N_CATCH and d['rr1'] == N_CAUGHT]
    r.say(f'{len(held)} frames holding him; Colossus y {[round(d["y"]) for d in held[:1]]}, '
          f'Ryu height over him {sorted({round(d["ry"] - d["y"]) for d in held[-20:]})}')
    return r.ge(len(held), 1, 'frames with catch_no 0xC5, Colossus throwing, Ryu held')


def thrown(r, cno):
    rs = rows(r)
    d = r.drops('w', 'hp')
    seen = any(x['cno'] == cno for x in rs)
    r.say(f'damage {d}; catch_no seen {sorted({x["cno"] for x in rs})}; Ryu acts {sorted({x["ract"] for x in rs})}')
    return r.true(seen, 'catch_no', hex(cno), sorted({x['cno'] for x in rs})) and r.ge(sum(d), 1, 'damage')


@test('colossus_lift', 'half circle back + LP on a knocked-down Ryu: the lift, then he '
      'breaks free into an air recovery after 3 seconds', timeout=900, original=True, **TEAMS)
def _(s):
    grab(s) if not s.original else knock_down(s)
    if s.original:
        watch(s)
        s.p1.motion(HCB, 'LP', step=1)
    s.wait(12)
    s.shot('pickup')
    s.wait(30)
    s.shot('overhead')
    s.snap('speed', rate=f'u8(0x{SPEED_RATE:08X})')
    if not s.original:
        s.until(f'{s.pt[1].act}=={N_AIR_RECOVER}', HOLD_TIME + 30, 'the air recovery')
        s.wait(4)
        s.shot('released')
    s.neutral(400)
    s.unwatch('w')

    if s.original:
        s.check('no lift on the original game', lambda r: r.true(
            not any(d['r1'] == N_CATCH for d in rows(r)), 'Colossus throwing', 'never', ''))
        return
    s.check('he lifts Ryu', lifted)

    def released(r):
        rs = rows(r)
        k = next((i for i, d in enumerate(rs) if d['ract'] == N_AIR_RECOVER), None)
        start = next((i for i, d in enumerate(rs) if d['cno'] == 0xC5), None)
        if k is None or start is None:
            return r.true(False, 'Ryu', 'air recovery (act 15)', sorted({d['ract'] for d in rs}))
        frames = rs[k]['gt'] - rs[start]['gt']
        rate = r['speed.rate']
        want = HOLD_TIME * rate / (rate + 1) if rate else HOLD_TIME   # turbo: rate+1 logic frames per rate
        r.say(f'air recovery {frames} screen frames after the grab; speed rate {rate}: {HOLD_TIME} game '
              f'frames are {want:.0f} screen frames')
        return r.true(abs(frames - want) <= 2, 'screen frames from the grab', round(want), frames)
    s.check('after 3 seconds held, Ryu breaks free into an air recovery', released)


@test('colossus_lift', 'half circle back + LP next to a standing Ryu: the lift, a command throw',
      timeout=900, **TEAMS)
def _(s):
    s.close_in(80)
    s.neutral()
    watch(s)
    s.p1.motion(HCB, 'LP')
    s.until(f'{s.pt[0].r1}=={N_CATCH}', 30, 'the lift')
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    s.shot('standing_grab')
    s.p1.seq([(2, ['LP'], 3), (5, [], 1)])
    s.wait(80)
    s.neutral(400)
    s.unwatch('w')
    s.check('he lifts the standing Ryu', lifted)
    s.check('then the pile driver hits', lambda r: thrown(r, 0xC1))


@test('colossus_lift', 'half circle back + LP with Ryu out of reach: the whiff, 15/20\'s reach, then standing',
      timeout=900, **TEAMS)
def _(s):
    s.neutral()
    watch(s)
    s.snap('a', x=s.pt[0].x, rx=s.pt[1].x)
    s.p1.motion(HCB, 'LP')
    s.until(f'{s.pt[0].act}=={N_SPECIAL}', 30, 'the whiff')
    s.wait(8)
    s.shot('whiff')
    s.wait(40)
    s.neutral(400)
    s.unwatch('w')

    def whiff(r):
        rs = rows(r)
        w = [x for x in rs if x['act'] == N_SPECIAL and x['spt'] == 7]
        grabbed = any(x['r1'] == N_CATCH for x in rs)
        r.say(f'{len(w)} frames whiffing (special move 7); Ryu {round(abs(r["a.rx"] - r["a.x"]))} units away; '
              f'acts after {sorted({x["act"] for x in rs[-10:]})}')
        return (r.ge(len(w), 15, 'frames whiffing') and r.true(not grabbed, 'a grab', 'none', grabbed)
                and r.true(rs[-1]['act'] == 0, 'Colossus after', 'standing (act 0)', rs[-1]['act']))
    s.check('a whiff, then he stands', whiff)


def hop(s, entries, name):
    """A carry jump from the overhead hold: his x before and after, once he holds him on the ground again."""
    s.snap(f'{name}0', x=s.pt[0].x)
    s.p1.seq(entries + [(5, [], 1)])
    s.until(f'{s.pt[0].r2}==2', 20, f'{name}: in the air')
    s.until(f'{s.pt[0].r2}==1', 120, f'{name}: landed holding him')
    s.snap(f'{name}1', x=s.pt[0].x)
    s.wait(4)


@test('colossus_lift', 'the lift, then forward and back alone: no jump, no walk', timeout=900, **TEAMS)
def _(s):
    grab(s)
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    s.snap('a', x=s.pt[0].x)
    s.p1.seq([(6, [], 12), (4, [], 12), (5, [], 1)])
    s.wait(6)
    s.snap('b', x=s.pt[0].x, r2=s.pt[0].r2)
    s.neutral(400)
    s.unwatch('w')
    s.check('he stays where he is, holding him', lambda r: r.true(
        abs(r['b.x'] - r['a.x']) < 1 and r['b.r2'] == 1, 'x moved, routine_2', '0, 1',
        (round(r['b.x'] - r['a.x']), r['b.r2'])))


@test('colossus_lift', 'the lift, then the carry jumps: up-forward and up-back go that way', timeout=900, **TEAMS)
def _(s):
    grab(s)
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    hop(s, [(9, [], 3)], 'fwd')
    hop(s, [(7, [], 3)], 'back')
    s.shot('landed')
    s.neutral(400)
    s.unwatch('w')
    s.check('he lifts Ryu', lifted)

    def ways(r):
        d = {k: r[f'{k}1.x'] - r[f'{k}0.x'] for k in ('fwd', 'back')}
        r.say(f'x moved: forward {d["fwd"]:.0f}, back {d["back"]:.0f} (facing right)')
        return r.ge(d['fwd'], 40, 'forward jump') and r.true(d['back'] <= -40, 'back jump', '<= -40', round(d['back']))
    s.check('each jump goes the way pressed', ways)


@test('colossus_lift', 'the lift, then up: a jump straight up', timeout=900, **TEAMS)
def _(s):
    grab(s)
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    hop(s, [(8, [], 3)], 'up')
    s.neutral(400)
    s.unwatch('w')
    s.check('straight up', lambda r: r.true(abs(r['up1.x'] - r['up0.x']) < 10, 'x moved', 'about 0',
                                            round(r['up1.x'] - r['up0.x'])))


@test('colossus_lift', 'the lift, then down, up-forward: a super jump forward', timeout=900, **TEAMS)
def _(s):
    grab(s)
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    hop(s, [(2, [], 3), (9, [], 3)], 'sj')
    s.neutral(400)
    s.unwatch('w')
    s.check('a super jump, forward', lambda r: r.ge(max(d['y'] for d in rows(r)), 400, 'top y')
            and r.ge(r['sj1.x'] - r['sj0.x'], 40, 'x moved forward'))


for _name, _d in (('forward', 6), ('back', 4), ('no direction', 5)):
    def _mk(name, d):
        @test('colossus_lift', f'the lift, then {name} + LK: thrown {"forward" if d == 5 else name} across the screen', timeout=900, **TEAMS)
        def _(s):
            grab(s)
            s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
            s.snap('grab', x=s.pt[0].x)
            s.p1.seq([(d, ['LK'], 3), (5, [], 1)])
            s.wait(50)
            s.shot(f'fling_{name.replace(" ", "_")}')
            s.wait(80)
            s.neutral(400)
            s.unwatch('w')

            def flung(r):
                rs = rows(r)
                dmg = r.drops('w', 'hp')
                far = max(rs, key=lambda x: abs(x['rx'] - r['grab.x']))
                side = far['rx'] - r['grab.x']
                r.say(f'damage {dmg}; up to y {round(max(x["ry"] for x in rs))}; '
                      f'Ryu at most {round(side)} units from where Colossus grabbed him (facing right); '
                      f'x range {round(min(x["rx"] for x in rs))}..{round(max(x["rx"] for x in rs))}')
                ok = r.ge(sum(dmg), 1, 'damage') and r.true(any(x['fly'] for x in rs), 'the screen',
                                                            'follows him', 'no')
                return ok and (r.ge(side, 400, 'units forward') if d != 4 else r.true(side <= -400, 'Ryu', 'thrown back', round(side)))
            s.check('Ryu flies across the screen, the way pressed', flung)
    _mk(_name, _d)


# in the air: down + punch or kick the pile driver on landing; punch or kick otherwise the
# throw across the screen, the way held (back turns round)
for _d, _b in ((2, 'LP'), (2, 'LK'), (3, 'LK')):
    def _mk(d, b):
        @test('colossus_lift', f'the lift, a jump straight up, {d} + {b} in the air: the pile driver on landing',
              timeout=900, **TEAMS)
        def _(s):
            grab(s)
            s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
            s.p1.seq([(8, [], 3), (5, [], 10), (d, [b], 3), (5, [], 1)])
            s.wait(60)
            s.shot('air_pile')
            s.wait(60)
            s.neutral(400)
            s.unwatch('w')
            s.check('the pile driver hits', lambda r: thrown(r, 0xC1))
    _mk(_d, _b)

for _d, _b, _sj in ((5, 'LP', False), (6, 'LK', False), (4, 'LP', False), (5, 'LK', True), (4, 'LP', True)):
    def _mk(d, b, sj):
        @test('colossus_lift', f'the lift, a {"super jump" if sj else "jump straight up"}, {d} + {b} in the air: '
              f'thrown {"back" if d == 4 else "forward"}, the screen {"following" if sj else "not following"}',
              timeout=900, **TEAMS)
        def _(s):
            grab(s)
            s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
            s.snap('grab', x=s.pt[0].x, dir=s.pt[0].dir)
            s.p1.seq(([(2, [], 3)] if sj else []) + [(8, [], 3), (5, [], 10), (d, [b], 3), (5, [], 1)])
            s.wait(40)
            s.shot('air_fling')
            s.wait(90)
            s.neutral(400)
            s.unwatch('w')

            def flung(r):
                rs = rows(r)
                dmg = r.drops('w', 'hp')
                far = max(rs, key=lambda x: abs(x['rx'] - r['grab.x']))
                side = (far['rx'] - r['grab.x']) * (1 if r['grab.dir'] == 1 else -1)
                fly = any(x['fly'] for x in rs)
                r.say(f'damage {dmg}; up to y {round(max(x["ry"] for x in rs))}; Ryu at most {round(side)} '
                      f'units in front of the grab; the screen follows him: {fly}')
                ok = r.ge(sum(dmg), 1, 'damage') and r.true(fly == sj, 'the screen follows him', sj, fly)
                return ok and (r.ge(side, 300, 'units forward') if d != 4 else
                               r.true(side <= -300, 'Ryu', 'thrown back', round(side)))
            s.check('Ryu is thrown the way held; the screen follows him only from a super jump', flung)
    _mk(_d, _b, _sj)


@test('colossus_lift', 'the lift, then down, up: a super jump carrying him, down + LK in the air: the '
      'pile driver on landing', timeout=900, **TEAMS)
def _(s):
    grab(s)
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    s.p1.seq([(2, [], 3), (8, [], 3), (5, [], 1)])
    s.wait(25)
    s.shot('super_jump')
    s.p1.seq([(2, ['LK'], 3), (5, [], 1)])
    s.wait(60)
    s.shot('pile')
    s.wait(60)
    s.neutral(400)
    s.unwatch('w')
    s.check('he lifts Ryu', lifted)
    s.check('super jump', lambda r: r.ge(max(d['y'] for d in rows(r)), 150, 'top y'))
    s.check('the pile driver hits', lambda r: thrown(r, 0xC1))


for _name, _d, _cno, _b in (('pile driver', 2, 0xC1, 'LP'), ('pile driver', 2, 0xC1, 'LK'),
                            ('hurl', 6, None, 'LP'), ('suplex', 4, 0xC2, 'LP')):
    def _mk(name, d, cno, b):
        @test('colossus_lift', f'the lift, then {d} + {b}: the {name}', timeout=900, **TEAMS)
        def _(s):
            grab(s)
            s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
            s.p1.seq([(d, [], 2), (d, [b], 3), (5, [], 1)])
            s.wait(25)
            s.shot(name.replace(' ', '_'))
            s.wait(80)
            s.neutral(400)
            s.unwatch('w')
            s.check('he lifts Ryu', lifted)
            if cno:
                s.check(f'the {name} hits', lambda r: thrown(r, cno))
            else:
                def hurl(r):
                    rs = rows(r)
                    dmg = r.drops('w', 'hp')
                    gap = max(abs(x['rx'] - x['x']) for x in rs)
                    r.say(f'damage {dmg}; widest gap {round(gap)}; Ryu acts {sorted({x["ract"] for x in rs})}')
                    return r.ge(sum(dmg), 1, 'damage') and r.ge(gap, 150, 'widest gap')
                s.check('the hurl throws him away', hurl)
    _mk(_name, _d, _cno, _b)


@test('colossus_lift', 'the lift, a super jump, still holding him when the 3 seconds run out: Ryu '
      'breaks free in the air, Colossus falls and lands', timeout=900, **TEAMS)
def _(s):
    grab(s)
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    s.wait(100)
    s.p1.seq([(2, [], 3), (8, [], 3), (5, [], 1)])
    s.until(f'{s.pt[1].act}=={N_AIR_RECOVER}', 120, 'the air recovery')
    s.shot('air_release')
    s.neutral(400)
    s.unwatch('w')
    s.snap('after', act=s.pt[0].act, y=s.pt[0].y)

    def free(r):
        rs = rows(r)
        k = next((i for i, d in enumerate(rs) if d['ract'] == N_AIR_RECOVER), None)
        r.say(f'Colossus y at the release {k is not None and round(rs[k]["y"])}')
        return (r.true(k is not None and rs[k]['y'] > 30, 'the release', 'in the air', k is not None and rs[k]['y'])
                and r.true(r['after.y'] < 1 and r['after.act'] <= 1, 'Colossus after', 'on the floor, free',
                           (r['after.act'], r['after.y'])))
    s.check('Ryu air-recovers; Colossus lands free', free)


@test('colossus_lift', 'demo: the lift, a jump forward carrying Ryu, then the suplex',
      timeout=900, **TEAMS)
def _(s):
    """For the user to see the move: filmed from the sweep to Ryu getting up."""
    s.clip_start()
    grab(s)
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    s.wait(20)
    s.p1.seq([(9, [], 3), (5, [], 1)])
    s.until(f'{s.pt[0].r2}==2', 20, 'in the air')
    s.until(f'{s.pt[0].r2}==1', 90, 'landed holding him')
    s.p1.seq([(4, ['LP'], 3), (5, [], 1)])
    s.wait(90)
    s.neutral(400)
    s.wait(30)
    s.clip_stop()
    s.unwatch('w')
    s.check('the suplex hits', lambda r: thrown(r, 0xC2))


@test('colossus_lift', 'demo: the lift, a super jump and the pile driver', timeout=900, **TEAMS)
def _(s):
    """For the user to see the move: filmed from the sweep to Ryu getting up."""
    s.clip_start()
    grab(s)
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    s.wait(20)
    s.p1.seq([(2, [], 3), (8, [], 3), (5, [], 30), (2, ['LK'], 3), (5, [], 1)])
    s.wait(120)
    s.neutral(400)
    s.wait(30)
    s.clip_stop()
    s.unwatch('w')
    s.check('the pile driver hits', lambda r: thrown(r, 0xC1))

