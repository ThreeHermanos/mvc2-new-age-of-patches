"""Colossus's overhead lift (colossus_lift, tools/colossus_lift.py): Colossus on point
against Ryu. Quarter circle back + punch next to Ryu, standing, crouching or knocked down,
picks him up and holds him overhead (out of reach, he whiffs: 15/20's reach); up (up-forward,
up-back) and down-up jump or super jump carrying him, each landing hitting him (6, a super
jump's 12); down + punch or kick pile-drives him (22); forward / back + punch hurl or suplex
him; kick with another direction or none throws him across the screen; in the air down +
punch or kick is a pile driver on landing, punch or kick otherwise the throw across the
screen (the screen follows him only from a super jump); five seconds after the grab, or once
he mashes free (never before two seconds), he breaks free into an air recovery. Back, down, down-back + punch is the
anti-air version, grabbing him only in the air.
"""
from dsl import test, GAME_TIMER, SPEED_RATE

TEAMS = dict(p1='colossus+ken+akuma', p2='ryu+ken+akuma')
CATCH_NO = 0x1F7         # catch_no: 5 the lift (0xC5 with the no-escape bits)
TIMER0 = 0x1C            # the hold's clock
STANCE, DOWN = 0x1F9, 3  # pl_stance; STANCE_DOWN, lying
N_CATCH = 1              # routine_1 of a thrower (PL_CATCH)
N_CAUGHT = 2             # routine_1 of the victim (PL_CAUGHT)
N_AIR_RECOVER = 15       # act_st of an air recovery
N_NML_ATCK = 20          # act_st of a normal attack
HOLD_TIME = 300
FLY_SCREEN = 0x235       # fly_screen_flag: the screen follows him
SP_TYPE = 0x1E9          # pl_sp_type: 7 the lift's whiff
N_SPECIAL = 21           # act_st of a special move
WHIFF_TIME = 41          # the lift's whiff, game frames
AIR_WHIFF = 39           # the anti-air's whiff (15/10 frames 0 to 10), game frames
DMG_LAND, DMG_SLAND, DMG_PILE = 6, 12, 22   # a carry jump's landing, a super jump's; the pile driver
MASH_NEED = 24           # the victim's new presses to break free
MASH_MIN = 120           # and not before this many game frames from the grab
QCB = '214'              # quarter circle back


def watch(s):
    c, r = s.pt[0], s.pt[1]
    s.watch('w', act=c.act, r1=c.r1, r2=c.r2, r3=c.r3, cno=c.field(CATCH_NO), t0=c.field(TIMER0, 's16'),
            x=c.x, y=c.y, st=c.field(STANCE), dir=c.dir, cg=c.field(0x150), spt=c.field(SP_TYPE),
            ract=r.act, rr1=r.r1, rcno=r.field(CATCH_NO), rst=r.field(STANCE), rx=r.x, ry=r.y,
            hp=r.health, fly=r.field(FLY_SCREEN), gt=f'u32(0x{GAME_TIMER:08X})', t1=c.field(0x1E, 's16'),
            mash=c.field(0x2B5))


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
    s.p1.motion(QCB, button, step=1)     # quick: a lying fighter soon gets up
    s.until(f'{s.pt[0].r1}=={N_CATCH}', 30, 'the lift')


def lifted(r):
    rs = rows(r)
    held = [d for d in rs if d['cno'] == 0xC5 and d['r1'] == N_CATCH and d['rr1'] == N_CAUGHT]
    r.say(f'{len(held)} frames holding him; Colossus y {[round(d["y"]) for d in held[:1]]}, '
          f'Ryu height over him {sorted({round(d["ry"] - d["y"]) for d in held[-20:]})}')
    return r.ge(len(held), 1, 'frames with catch_no 0xC5, Colossus throwing, Ryu held')


def thrown(r, cno, dmg=None):
    rs = rows(r)
    d = r.drops('w', 'hp')
    seen = any(x['cno'] == cno for x in rs)
    r.say(f'damage {d}; catch_no seen {sorted({x["cno"] for x in rs})}; Ryu acts {sorted({x["ract"] for x in rs})}')
    return (r.true(seen, 'catch_no', hex(cno), sorted({x['cno'] for x in rs})) and r.ge(sum(d), 1, 'damage')
            and (dmg is None or r.true(dmg in d, 'a hit of', dmg, d)))


@test('colossus_lift', 'quarter circle back + LP on a knocked-down Ryu: the lift, then he '
      'breaks free into an air recovery after 5 seconds', timeout=900, original=True, **TEAMS)
def _(s):
    grab(s) if not s.original else knock_down(s)
    if s.original:
        watch(s)
        s.p1.motion(QCB, 'LP', step=1)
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
    s.check('after 5 seconds held, Ryu breaks free into an air recovery', released)


@test('colossus_lift', 'quarter circle back + LP next to a standing Ryu: the lift, a command throw',
      timeout=900, **TEAMS)
def _(s):
    s.close_in(80)
    s.neutral()
    watch(s)
    s.p1.motion(QCB, 'LP')
    s.until(f'{s.pt[0].r1}=={N_CATCH}', 30, 'the lift')
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    s.shot('standing_grab')
    s.p1.seq([(2, ['LP'], 3), (5, [], 1)])
    s.wait(80)
    s.neutral(400)
    s.unwatch('w')
    s.check('he lifts the standing Ryu', lifted)
    s.check('then the pile driver hits for 22', lambda r: thrown(r, 0xC1, DMG_PILE))


@test('colossus_lift', 'quarter circle back + LP with Ryu out of reach: the whiff, 15/20\'s reach, then standing',
      timeout=900, **TEAMS)
def _(s):
    s.neutral()
    watch(s)
    s.snap('a', x=s.pt[0].x, rx=s.pt[1].x)
    s.p1.motion(QCB, 'LP')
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
        t0 = max((x['t1'] for x in w), default=0)
        r.say(f'{len(w)} rows whiffing (special move 7), his clock from {t0} game frames; Ryu '
              f'{round(abs(r["a.rx"] - r["a.x"]))} units away; acts after {sorted({x["act"] for x in rs[-10:]})}')
        return (r.true(t0 in (WHIFF_TIME - 1, WHIFF_TIME), 'the whiff\'s game frames (its first row may be missed)',
                       WHIFF_TIME, t0) and r.true(not grabbed, 'a grab', 'none', grabbed)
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
        hits = r.drops('w', 'hp')
        r.say(f'x moved: forward {d["fwd"]:.0f}, back {d["back"]:.0f} (facing right); landing hits {hits}')
        return (r.ge(d['fwd'], 40, 'forward jump') and r.true(d['back'] <= -40, 'back jump', '<= -40', round(d['back']))
                and r.true(hits == [DMG_LAND, DMG_LAND], 'each landing hits for', DMG_LAND, hits))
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
    s.check('its landing hits for twice a jump\'s', lambda r: r.true(
        r.drops('w', 'hp') == [DMG_SLAND], 'the landing hits for', DMG_SLAND, r.drops('w', 'hp')))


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
            s.check('the pile driver hits for 22', lambda r: thrown(r, 0xC1, DMG_PILE))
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
    s.check('the pile driver hits for 22', lambda r: thrown(r, 0xC1, DMG_PILE))


for _name, _d, _cno, _b in (('pile driver', 2, 0xC1, 'LP'), ('pile driver', 2, 0xC1, 'LK'),
                            ('hurl', 6, None, 'LP'), ('hurl', 5, None, 'HP'), ('suplex', 4, 0xC2, 'LP')):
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
                s.check(f'the {name} hits', lambda r: thrown(r, cno, DMG_PILE if cno == 0xC1 else 16))
            else:
                def hurl(r):
                    rs = rows(r)
                    dmg = r.drops('w', 'hp')
                    gap = max(abs(x['rx'] - x['x']) for x in rs)
                    fly = any(x['fly'] for x in rs)
                    r.say(f'damage {dmg}; widest gap {round(gap)}; the screen follows him: {fly}; '
                          f'Ryu acts {sorted({x["ract"] for x in rs})}')
                    return (r.true(dmg == [24], 'damage', [24], dmg) and r.ge(gap, 150, 'widest gap')
                            and r.true(not fly, 'the screen', 'stays', 'follows him'))
                s.check('the hurl throws him away, the screen staying', hurl)
    _mk(_name, _d, _cno, _b)


@test('colossus_lift', 'the lift, a super jump, still holding him when the 5 seconds run out: Ryu '
      'breaks free in the air, Colossus falls and lands', timeout=900, **TEAMS)
def _(s):
    grab(s)
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    s.wait(HOLD_TIME - 80)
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



# The anti-air lift: back, down, down-back + punch; 15/10 (15/19 backward). It grabs Ryu only
# in the air, ahead of and above Colossus, then it is the lift.
RDP = '421'              # back, down, down-back
SP_AIR = 8               # its move number


def jump_in(s, gap):
    """Ryu jumps in at Colossus from 300 units; Colossus's motion once he is `gap` ahead."""
    s.place(-120, 180)
    s.neutral(20)
    watch(s)
    s.p2.seq([(9, [], 3), (5, [], 1)], wait=False)
    s.until(f'{s.pt[1].x} - {s.pt[0].x} < {gap}', 60, f'Ryu {gap} ahead')
    s.p1.motion(RDP, 'LP')


def caught_air(r):
    rs = rows(r)
    k = next((i for i, d in enumerate(rs) if d['r1'] == N_CATCH), None)
    if k is None:
        mv = [d for d in rs if d['act'] == N_SPECIAL and d['spt'] == SP_AIR]
        where = [(round(d['rx'] - d['x']), round(d['ry'] - d['y'])) for d in mv]
        return r.true(False, 'Colossus', 'grabs Ryu', f'acts {sorted({d["act"] for d in rs})}; '
                      f'Ryu ahead, up through the move {where}')
    d = rs[k - 1] if k else rs[k]
    start = next((i for i, x in enumerate(rs) if x['act'] == N_SPECIAL and x['spt'] == SP_AIR), k)
    r.say(f'grabbed {k - start} rows into the move; the frame before: Ryu {round(d["rx"] - d["x"])} ahead, '
          f'{round(d["ry"] - d["y"])} up, stance {d["rst"]}')
    return r.true(d['rst'] == 2, 'Ryu', 'in the air', d['rst']) and lifted(r)


@test('colossus_lift', 'back, down, down-back + LP against Ryu\'s jump-in: the anti-air lift grabs him, '
      'then down + LP pile-drives him', timeout=900, original=True, **TEAMS)
def _(s):
    jump_in(s, 230)
    if s.original:
        s.wait(60)
        s.neutral(200)
        s.unwatch('w')
        s.check('no anti-air lift on the original game', lambda r: r.true(
            not any(d['r1'] == N_CATCH for d in rows(r)), 'Colossus throwing', 'never', ''))
        return
    s.until(f'{s.pt[0].r1}=={N_CATCH}', 40, 'the grab')
    s.wait(6)
    s.shot('air_pickup')
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    s.shot('air_hold')
    s.p1.seq([(2, ['LP'], 3), (5, [], 1)])
    s.wait(80)
    s.neutral(400)
    s.unwatch('w')
    s.check('he grabs Ryu out of the air and lifts him', caught_air)
    s.check('then the pile driver hits', lambda r: thrown(r, 0xC1))


@test('colossus_lift', 'back, down, down-back + HP against Ryu jumping straight up just ahead: grabbed, '
      'then kick throws him across the screen', timeout=900, **TEAMS)
def _(s):
    s.place(-60, 90)
    s.neutral(20)
    watch(s)
    s.p2.seq([(8, [], 3), (5, [], 1)], wait=False)
    s.until(f'{s.pt[1].y} > 60', 30, 'Ryu off the floor')
    s.p1.motion(RDP, 'HP')
    s.until(f'{s.pt[0].r1}=={N_CATCH}', 40, 'the grab')
    s.until(f'{s.pt[0].r2}==1', 60, 'holding him')
    s.p1.seq([(5, ['LK'], 3), (5, [], 1)])
    s.wait(90)
    s.neutral(400)
    s.unwatch('w')
    s.check('he grabs Ryu rising in front of him', caught_air)
    s.check('then the throw across the screen', lambda r: thrown(r, 0xC5))


def grabbed_at(r):
    """(ahead, up) of Ryu on the frame before the grab, Colossus facing right; None: no grab."""
    rs = rows(r)
    k = next((i for i, d in enumerate(rs) if d['r1'] == N_CATCH), None)
    if not k:
        return None
    d = rs[k - 1]
    return round(d['rx'] - d['x']), round(d['ry'] - d['y'])


def edge_test(name, ryu_x, jump, at_y, check, falling=False):
    @test('colossus_lift', f'back, down, down-back + LP against Ryu {name}: grabbed near the box\'s edge',
          timeout=900, **TEAMS)
    def _(s):
        s.place(-120, -120 + ryu_x)
        s.neutral(20)
        watch(s)
        s.sync_speed()                  # the box's edge is a frame of his jump away: one turbo step
        s.p2.seq(jump + [(5, [], 1)], wait=False)
        if falling:
            s.wait(35)                  # past his peak
            s.until(f'{s.pt[1].y} < {at_y}', 40, f'Ryu falling past {at_y}')
        else:
            s.until(f'{s.pt[1].y} > {at_y}', 40, f'Ryu {at_y} up')
        s.p1.motion(RDP, 'LP')
        s.wait(50)
        s.neutral(400)
        s.unwatch('w')

        def where(r):
            at = grabbed_at(r)
            rs = rows(r)
            mv = [(round(d['rx'] - d['x']), round(d['ry'] - d['y']), d['rst']) for d in rs
                  if d['act'] == N_SPECIAL and d['spt'] == SP_AIR]
            r.say(f'grabbed with Ryu (ahead, up) {at}; Colossus acts {sorted({d["act"] for d in rs})}, '
                  f'Ryu (ahead, up, stance) through the move {mv}')
            return r.true(at is not None and check(*at), 'grabbed', name, at)
        s.check(f'he grabs Ryu {name}', where)


edge_test('jumping straight up 215 ahead (past the first box, 180)', 203, [(8, [], 3)], 20,
          lambda ahead, up: ahead > 180)
edge_test('falling from a super jump just ahead, at his fists\' height (340 up at most)', 120,
          [(2, [], 3), (8, [], 3)], 560, lambda ahead, up: up <= 340, falling=True)


@test('colossus_lift', 'back, down, down-back + LP against Ryu falling from a super jump, still above his '
      'fists: no grab', timeout=900, **TEAMS)
def _(s):
    s.place(-120, 0)
    s.neutral(20)
    watch(s)
    s.p2.seq([(2, [], 3), (8, [], 3), (5, [], 1)], wait=False)
    s.until(f'{s.pt[1].y} > 600', 40, 'Ryu 600 up, rising')
    s.p1.motion(RDP, 'LP')
    s.wait(50)
    s.neutral(400)
    s.unwatch('w')

    def high(r):
        rs = rows(r)
        mv = [round(d['ry'] - d['y']) for d in rs if d['act'] == N_SPECIAL and d['spt'] == SP_AIR]
        r.say(f'Ryu up through the move {mv}')
        return whiffed(r)
    s.check('Ryu above his fists is out of reach', high)


def whiffed(r):
    rs = rows(r)
    mine = [d for d in rs if d['act'] == N_SPECIAL and d['spt'] == SP_AIR]
    gt = [d['gt'] for d in mine]
    r.say(f'{len(mine)} rows of the move, game frames {gt[-1] - gt[0] + 1 if gt else 0}; '
          f'Colossus acts after {sorted({d["act"] for d in rs[rs.index(mine[-1]) + 1:]}) if mine else []}')
    t1 = max((d['t1'] for d in mine), default=0)
    r.say(f'its clock reached {t1} game frames')
    return (r.ge(len(mine), 1, 'rows of the anti-air move (act 21, move 8)')
            and r.true(not any(d['r1'] == N_CATCH for d in rs), 'Colossus throwing', 'never', '')
            and r.true(rs.index(mine[-1]) < len(rs) - 1, 'the move', 'ends', 'still on'))


@test('colossus_lift', 'back, down, down-back + LP next to a standing Ryu: no grab, the whiff '
      '(15/19 backward), then standing', timeout=900, **TEAMS)
def _(s):
    s.close_in(80)
    s.neutral()
    watch(s)
    s.p1.motion(RDP, 'LP')
    s.until(f'{s.pt[0].act}=={N_SPECIAL}', 30, 'the move')
    for k in range(4):
        s.wait(8)
        s.shot(f'whiff_{k}')
    s.wait(40)
    s.neutral(200)
    s.unwatch('w')
    s.check('a standing Ryu is never grabbed', whiffed)


@test('colossus_lift', 'back, down, down-back + HP against Ryu\'s super jump passing high over him: no grab',
      timeout=900, **TEAMS)
def _(s):
    s.place(-120, 180)
    s.neutral(20)
    watch(s)
    s.p2.seq([(2, [], 3), (9, [], 3), (5, [], 1)], wait=False)
    s.until(f'{s.pt[1].x} - {s.pt[0].x} < 200', 60, 'Ryu 200 ahead')
    s.p1.motion(RDP, 'HP')
    s.wait(60)
    s.neutral(300)
    s.unwatch('w')
    s.check('Ryu 600 units up is out of reach', whiffed)


@test('colossus_lift', 'back, down, down-back + LP against Ryu jumping straight up far away: no grab',
      timeout=900, **TEAMS)
def _(s):
    s.place(-200, 200)
    s.neutral(20)
    watch(s)
    s.p2.seq([(8, [], 3), (5, [], 1)], wait=False)
    s.wait(4)
    s.p1.motion(RDP, 'LP')
    s.wait(60)
    s.neutral(200)
    s.unwatch('w')
    s.check('Ryu out of reach in the air is not grabbed', whiffed)


@test('colossus_lift', 'down, down-back, back + LP+HP: still his Super Armor', timeout=900, **TEAMS)
def _(s):
    s.neutral()
    watch(s)
    s.p1.motion('214', 'LP', 'HP')
    s.wait(30)
    s.neutral(200)
    s.unwatch('w')
    s.check('Super Armor (move 2, a hyper: act 29) comes out', lambda r: r.true(
        any(d['act'] == 29 and d['spt'] == 2 for d in rows(r)), 'move', 2,
        sorted({(d['act'], d['spt']) for d in rows(r)})))


@test('colossus_lift', 'the lift, Ryu mashes every frame: he breaks free into an air recovery at 2 seconds, not before',
      timeout=900, **TEAMS)
def _(s):
    s.close_in(80)
    s.neutral()
    watch(s)
    # he goes on the first press counted from game frame MASH_MIN on, and a game frame with no new
    # press on it counts none: from this turbo step, frame MASH_MIN has one
    s.sync_speed()
    s.p1.motion(QCB, 'LP')
    s.until(f'{s.pt[0].r1}=={N_CATCH}', 30, 'the lift')
    s.p2.seq([(4, ['LP'], 1), (6, [], 1), (4, ['LK'], 1), (6, [], 1)] * 40, wait=False)
    s.until(f'{s.pt[0].r1}~={N_CATCH}', HOLD_TIME, 'Colossus letting go')
    s.wait(20)
    s.neutral(400)
    s.unwatch('w')

    def free(r):                 # still mashing, he may turn the air recovery into an air attack
        rs = rows(r)
        g = next((i for i, d in enumerate(rs) if d['r1'] == N_CATCH), None)
        k = None if g is None else next((i for i in range(g, len(rs)) if rs[i]['r1'] != N_CATCH), None)
        mash = max((d['mash'] for d in rs), default=0)
        took = None if k is None else rs[k]['gt'] - rs[g]['gt']
        # game frames from the grab to the last row he is held, by the hold's clock: rows are screen
        # frames, so in turbo that row can be a game frame or two before the release at MASH_MIN
        held = None if k is None else HOLD_TIME - rs[k - 1]['t0']
        after = [] if k is None else [(rs[i]['ract'], rs[i]['rst']) for i in range(k, min(k + 3, len(rs)))]
        r.say(f'let go {took} screen frames ({held} game frames) after the grab, his mash count {mash}; '
              f'Ryu after (act, stance) {after}')
        return (r.true(held is not None and MASH_MIN - 3 <= held < MASH_MIN, 'game frames held to the last row',
                       f'{MASH_MIN - 3} to {MASH_MIN - 1}', held)
                and r.ge(mash, MASH_NEED - 1, 'the mash count')
                and r.true(bool(after) and after[0][0] in (N_AIR_RECOVER, N_NML_ATCK) and after[0][1] == 2,
                           'Ryu after', 'an air recovery (or an air attack from it)', after[:1]))
    s.check('mashing frees him', free)


for _gap, _grab in ((170, True), (210, False)):
    def _mk(gap, grabbed):
        @test('colossus_lift', f'quarter circle back + LP, Ryu standing {gap} away: '
              f'{"grabbed (past his throw box)" if grabbed else "the whiff"}', timeout=900, **TEAMS)
        def _(s):
            s.neutral()
            s.place(-gap // 2, gap - gap // 2)
            s.wait(6)
            watch(s)
            s.p1.motion(QCB, 'LP')
            s.wait(40)
            s.neutral(HOLD_TIME + 300)
            s.unwatch('w')

            def reach(r):
                rs = rows(r)
                g = any(d['r1'] == N_CATCH for d in rs)
                r.say(f'Ryu {round(rs[0]["rx"] - rs[0]["x"])} away: grabbed {g}')
                return r.true(g == grabbed, 'grabbed', grabbed, g)
            s.check('the lift\'s reach', reach)
    _mk(_gap, _grab)


edge_test('jumping straight up 300 ahead (past the box before, 270)', 300, [(8, [], 3)], 20,
          lambda ahead, up: ahead > 270)


@test('colossus_lift', 'back, down, down-back, then LP 14 frames later: still the anti-air', timeout=900, **TEAMS)
def _(s):
    s.neutral()
    s.place(-150, 150)
    s.wait(6)
    watch(s)
    s.p1.seq([(4, [], 4), (2, [], 4), (1, [], 14), (1, ['LP'], 3), (5, [], 1)])
    s.wait(60)
    s.neutral(400)
    s.unwatch('w')
    s.check('the anti-air comes out', lambda r: r.true(
        any(d['act'] == N_SPECIAL and d['spt'] == SP_AIR for d in rows(r)), 'move', SP_AIR,
        sorted({(d['act'], d['spt']) for d in rows(r)})))
