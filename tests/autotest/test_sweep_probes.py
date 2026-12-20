"""Probes for the chars sweep's failing families (not part of any suite)."""
from dsl import test


def rle(r, tag, key):
    rows = [d[key] for _, _, d in r.watches.get(tag, [])]
    out, last, n = [], object(), 0
    for v in rows:
        if v == last:
            n += 1
            continue
        if n:
            out.append(f'{last if not isinstance(last, int) else hex(last)}x{n}')
        last, n = v, 1
    if n:
        out.append(f'{last if not isinstance(last, int) else hex(last)}x{n}')
    return ' '.join(out)


def say_all(s, tags, key='act'):
    def chk(r):
        for t in tags:
            r.say(f'{t}: {rle(r, t, key)}')
        return True
    s.check('trace', chk)


# --- Anakaris: when does LP+HP in the air give the dash? -------------------------
def ana(s):
    tags = []
    for w in (10, 16, 22, 30):
        t = f'w{w}'
        tags.append(t)
        s.watch(t, act=s.pt[0].act)
        s.p1.jump(8)
        s.wait(w)
        s.p1.seq([(9, ['LP', 'HP'], 3), (5, [], 1)])
        s.wait(50)
        s.until(f'{s.pt[0].y}<=0.01', 200, 'landed')
        s.unwatch(t)
        s.neutral(60)
    say_all(s, tags)


@test('air_dash', 'probe ana dash', p1='anakaris+ken+akuma', features=['air_dash.anakaris'], original=True)
def _(s):
    ana(s)


# --- Sentinel wall jump ------------------------------------------------------------
@test('wall_jump', 'probe sentinel wall', p1='sentinel+ken+akuma', features=['wall_jump.sentinel'],
      timeout=2400)
def _(s):
    s.p1.hold(4)
    s.wait(60)
    s.until(f'math.abs({s.pt[0].x}-(PREV_X or 0))<0.01 or (function() PREV_X={s.pt[0].x} end)()', 900,
            'stopped at the edge')
    s.p1.release()
    s.watch('w', y=s.pt[0].y, act=s.pt[0].act, wall=s.pt[0].field(0x1FD), used=s.pt[0].field(0x1D5),
            x=s.pt[0].x, floor=s.pt[0].field(0x41C, 'f32'))
    s.p1.super_jump()
    s.until(f'{s.pt[0].y}>270', 60, 'above 240')
    s.p1.seq([(9, [], 4), (5, [], 1)])
    s.until(f'{s.pt[0].y}<=0.01', 300, 'landed')
    s.unwatch('w')

    def chk(r):
        r.say('act ' + rle(r, 'w', 'act'))
        r.say('wall ' + rle(r, 'w', 'wall'))
        r.say('used ' + rle(r, 'w', 'used'))
        rows = [d for _, _, d in r.watches['w']]
        r.say('y/x every 4: ' + ' '.join(f"{d['y']:.0f}/{d['x']:.0f}" for d in rows[::4]))
        r.say(f"floor {rows[0]['floor']}")
        return True
    s.check('trace', chk)


# --- infinite air on the heavies -----------------------------------------------------
def inf(s):
    s.watch('w', act=s.pt[0].act, y=s.pt[0].y)
    s.p1.jump(8)
    s.wait(6)
    for _ in range(3):
        s.p1.press('LP', frames=2)
        s.wait(14)
    s.until(f'{s.pt[0].y}<=0.01', 200, 'landed')
    s.unwatch('w')

    def chk(r):
        r.say('act ' + rle(r, 'w', 'act'))
        rows = [d for _, _, d in r.watches['w']]
        r.say('y every 3: ' + ' '.join(f"{d['y']:.0f}" for d in rows[::3]))
        return True
    s.check('trace', chk)


for who in ('zangief', 'juggernaut', 'ryu'):
    @test('infinite_air', f'probe inf {who}', p1=f'{who}+ken+akuma', features=[f'infinite_air.{who}'])
    def _(s):
        inf(s)


# --- hyper armor: does Ryu's j.HK reach? ---------------------------------------------
def air(s):
    s.place(-30.0, 30.0)
    s.wait(8)
    s.watch('w', act=s.pt[1].act, hp=s.pt[1].health, y=s.pt[1].y, ry=s.pt[0].y, ract=s.pt[0].act)
    s.p1.jump(8)
    s.p2.jump(8)
    s.wait(12)
    s.p1.press('HK', frames=2)
    s.wait(60)
    s.unwatch('w')

    def chk(r):
        r.say('p2 act ' + rle(r, 'w', 'act'))
        r.say('ryu act ' + rle(r, 'w', 'ract'))
        rows = [d for _, _, d in r.watches['w']]
        r.say('p2y/ryuy every 3: ' + ' '.join(f"{d['y']:.0f}/{d['ry']:.0f}" for d in rows[::3]))
        r.say(f'hp drops {r.drops("w", "hp")}')
        return True
    s.check('trace', chk)


for who in ('morrigan', 'cable', 'zangief'):
    @test('armor', f'probe air {who}', p2=f'{who}+ken+akuma', features=[f'armor.{who}', f'armor_type.{who}=hyper'])
    def _(s):
        air(s)


# --- round 2 ---------------------------------------------------------------------------
def inf2(s):
    s.watch('w', act=s.pt[0].act, y=s.pt[0].y)
    s.p1.super_jump()
    s.until(f'{s.pt[0].y}>20', 30, 'up')
    for _ in range(3):
        s.p1.press('LP', frames=2)
        s.mark('lp')
        s.until(f'{s.pt[0].act}==0x14 or VBL()-MARKS.lp>12 or {s.pt[0].y}<=0.01', 20, 'the jab')
        s.until(f'{s.pt[0].act}~=0x14', 40, 'the jab is over')
        s.wait(2)
    s.until(f'{s.pt[0].y}<=0.01', 300, 'landed')
    s.unwatch('w')
    s.check('trace', lambda r: r.say('act ' + rle(r, 'w', 'act')) or True)


for who in ('zangief', 'juggernaut', 'doom', 'silver_samurai', 'ryu'):
    @test('infinite_air', f'probe inf2 {who}', p1=f'{who}+ken+akuma', features=[f'infinite_air.{who}'])
    def _(s):
        inf2(s)


def air2(s, how):
    s.place(-30.0, 30.0)
    s.wait(8)
    s.watch('w', act=s.pt[1].act, hp=s.pt[1].health, y=s.pt[1].y)
    s.p2.jump(8)
    if how == 'jumpafter':
        s.until(f'{s.pt[1].y}>30', 30, 'p2 up')
        s.p1.jump(8)
        s.until(f'{s.pt[0].y}>90', 40, 'ryu up')
        s.p1.press('HK', frames=2)
    else:
        s.until(f'{s.pt[1].y}>60', 30, 'p2 up')
        s.p1.seq([(2 if how == 'crhp' else 5, ['HP'], 2), (5, [], 1)])
    s.wait(60)
    s.unwatch('w')

    def chk(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        hit = next((i for i in range(1, len(rows)) if rows[i]['hp'] < rows[i - 1]['hp']), None)
        r.say(f"{how}: hit at {hit} y {rows[hit]['y'] if hit else None:} acts "
              f"{[hex(d['act']) for d in rows[hit:hit + 6]] if hit else None}")
        return True
    s.check('trace', chk)


for who in ('morrigan', 'cable', 'zangief', 'iron_man', 'spiral', 'ryu', 'sentinel', 'servbot'):
    for how in ('crhp', 'shp', 'jumpafter'):
        @test('armor', f'probe air2 {how} {who}', p2=f'{who}+ken+akuma', features=[f'armor.{who}', f'armor_type.{who}=hyper'])
        def _(s, how=how):
            air2(s, how)


for who in ('sentinel', 'ryu'):
    @test('wall_jump', f'probe walk {who}', p1=f'{who}+ken+akuma', features=[f'wall_jump.{who}'])
    def _(s):
        s.watch('w', x=s.pt[0].x, wall=s.pt[0].field(0x1FD))
        s.p1.hold(4)
        s.wait(400)
        s.p1.release()
        s.unwatch('w')

        def chk(r):
            rows = [d for _, _, d in r.watches['w']]
            r.say('x every 6: ' + ' '.join(f"{d['x']:.0f}" for d in rows[::6]))
            r.say('wall ' + rle(r, 'w', 'wall'))
            return True
        s.check('trace', chk)


for how in ('stand', 'crouch'):
    @test('armor', f'probe jab {how} servbot', p2='servbot+ken+akuma', features=['armor.servbot'])
    def _(s, how=how):
        s.place(-30.0, 30.0)
        s.wait(8)
        s.watch('w', act=s.pt[1].act, hp=s.pt[1].health)
        s.p1.press('LP', frames=2, d=5 if how == 'stand' else 2)
        s.wait(30)
        s.unwatch('w')
        s.check('trace', lambda r: r.say(f"drops {r.drops('w', 'hp')} acts {rle(r, 'w', 'act')}") or True)


for fam, d in (('air_dash', 9), ('air_dash_slow', 9), ('air_dash_forward', 4)):
    @test(fam, f'probe ana24 {fam}', p1='anakaris+ken+akuma', features=[f'{fam}.anakaris'])
    def _(s, d=d):
        s.watch('w', act=s.pt[0].act, x=s.pt[0].x, y=s.pt[0].y)
        s.p1.jump(8)
        s.wait(24)
        s.p1.seq([(d, ['LP', 'HP'], 3), (5, [], 1)])
        s.wait(50)
        s.unwatch('w')

        def chk(r):
            rows = [(v, x) for v, _, x in r.watches['w'] if x['act'] == 0x1A]
            if len(rows) > 1:
                (v1, a), (v2, b) = rows[0], rows[-1]
                r.say(f"n {len(rows)} dx {(b['x'] - a['x']) / (v2 - v1):.1f} dy {(b['y'] - a['y']) / (v2 - v1):.1f}")
            r.say('act ' + rle(r, 'w', 'act'))
            return True
        s.check('trace', chk)


# --- round 3 ---------------------------------------------------------------------------
def still(s, n=20):
    x = s.pt[0].x
    return (f'(function() if math.abs({x}-(PREV_X or 0))<0.01 then SAME=(SAME or 0)+1 else SAME=0 end '
            f'PREV_X={x} return SAME>={n} end)()')


@test('wall_jump', 'probe sentinel wall2', p1='sentinel+ken+akuma', features=['wall_jump.sentinel'],
      timeout=2400)
def _(s):
    s.p1.hold(4)
    s.wait(60)
    s.until(still(s), 900, 'stopped at the edge')
    s.p1.release()
    s.watch('w', y=s.pt[0].y, act=s.pt[0].act, wall=s.pt[0].field(0x1FD), x=s.pt[0].x)
    s.p1.super_jump()
    s.until(f'{s.pt[0].y}>270', 60, 'above 240')
    s.p1.seq([(9, [], 4), (5, [], 1)])
    s.until(f'{s.pt[0].y}<=0.01', 300, 'landed')
    s.unwatch('w')

    def chk(r):
        r.say('act ' + rle(r, 'w', 'act'))
        r.say('wall ' + rle(r, 'w', 'wall'))
        rows = [d for _, _, d in r.watches['w']]
        r.say('x every 6: ' + ' '.join(f"{d['x']:.0f}" for d in rows[::6]))
        return True
    s.check('trace', chk)


def air3(s, how):
    s.place(-30.0, 30.0)
    s.wait(8)
    s.watch('w', act=s.pt[1].act, hp=s.pt[1].health, y=s.pt[1].y, ry=s.pt[0].y,
            dx=f'({s.pt[1].x}-{s.pt[0].x})')
    s.p2.jump(8)
    if how == 'level':          # both up; HK when Ryu is level with them or above
        s.p1.jump(8)
        s.until(f'{s.pt[0].y}>40 and {s.pt[0].y}>={s.pt[1].y}-10', 40, 'level')
    elif how == 'fwd':          # Ryu jumps at them once they are up
        s.until(f'{s.pt[1].y}>30', 30, 'p2 up')
        s.p1.jump(9)
        s.until(f'{s.pt[0].y}>60', 40, 'ryu up')
    elif how == 'late':         # Ryu jumps when they are near the top
        s.until(f'{s.pt[1].y}>120', 40, 'p2 up')
        s.p1.jump(8)
        s.until(f'{s.pt[0].y}>60', 40, 'ryu up')
    s.p1.press('HK', frames=2)
    s.wait(60)
    s.unwatch('w')

    def chk(r):
        rows = [d for _, _, d in r.watches.get('w', [])]
        hit = next((i for i in range(1, len(rows)) if rows[i]['hp'] < rows[i - 1]['hp']), None)
        r.say(f"{how}: dx0 {rows[0]['dx']:.0f} hit at {hit} "
              f"{'' if hit is None else [hex(d['act']) for d in rows[hit:hit + 6]]}")
        if hit is None:
            r.say('p2y/ryuy/dx every 3: ' + ' '.join(f"{d['y']:.0f}/{d['ry']:.0f}/{d['dx']:.0f}" for d in rows[::3]))
        return True
    s.check('trace', chk)


for who in ('morrigan', 'cable', 'zangief', 'iron_man', 'spiral', 'ryu', 'strider', 'servbot'):
    for how in ('level', 'fwd', 'late'):
        @test('armor', f'probe air3 {how} {who}', p2=f'{who}+ken+akuma', features=[f'armor.{who}', f'armor_type.{who}=hyper'])
        def _(s, how=how):
            air3(s, how)


# --- round 4: Gambit ----------------------------------------------------------------------
@test('armor', 'probe air4 gambit', p2='gambit+ken+akuma', features=['armor.gambit', 'armor_type.gambit=hyper'])
def _(s):
    import importlib.util, pathlib
    sp = importlib.util.spec_from_file_location('cs_probe', pathlib.Path(__file__).with_name('test_chars_sweep.py'))
    cs = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(cs)
    s.watch('t', act=s.pt[1].act, hp=s.pt[1].health, y=s.pt[1].y, ry=s.pt[0].y, ract=s.pt[0].act,
            dx=f'({s.pt[1].x}-{s.pt[0].x})')
    cs.check_air_armor(s, 'gambit')
    s.unwatch('t')

    def chk(r):
        rows = [d for _, _, d in r.watches['t']]
        r.say('p2 ' + rle(r, 't', 'act'))
        r.say('ryu ' + rle(r, 't', 'ract'))
        r.say('p2y/ryuy/dx/hp every 3: ' + ' '.join(f"{d['y']:.0f}/{d['ry']:.0f}/{d['dx']:.0f}/{d['hp']}" for d in rows[::3]))
        return True
    s.check('trace', chk)
