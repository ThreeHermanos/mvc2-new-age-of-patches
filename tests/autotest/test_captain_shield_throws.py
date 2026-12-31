"""Captain America's low and upward Shield Slashes (captain_shield_throws): down, down-back,
back + punch on the ground and in the air.

shield_st is at +0x2B2 of him (1 = away) and shield_sub at +0x2B3: the flight (1 straight, 2 up,
3 low, 4 air straight, 5 air up, 6 air down, 7 on its way back). pl_sp_type is +0x1E9, act 21 =
N_SPECIAL.
"""
from dsl import test

CAP, FOE = 'captain_america+ken+akuma', 'ryu+ken+akuma'
F = ['captain_shield_throws']


def begin(s, gap):
    a, b = s.pt[0], s.pt[1]
    s.close_in(gap)
    s.neutral()
    s.p1.seq([(5, [], 20)])
    s.watch('w', sp=a.field(0x1E9), act=a.act, st=a.field(0x2B2), sub=a.field(0x2B3), spr=a.field(0x144, 'u16'),
            riv=a.field(0x150, 'u16'), y=a.y, hp=b.health)


def end(s, frames):
    s.wait(frames)
    s.unwatch('w')
    s.snap('after', st=s.pt[0].field(0x2B2))


def shots(s, name, n, gap):
    for k in range(n):
        s.wait(gap)
        s.shot(f'{name}_{k}')


def flights(r):
    return {d['sub'] for _, _, d in r.watches['w'] if d['st'] == 1}


def drops(r):
    hp = r.values('w', 'hp')
    return [a - b for a, b in zip(hp, hp[1:]) if a > b]


def flew(want, lo=None, hi=None, hits=1):
    def chk(r):
        f, d = flights(r), drops(r)
        spr = {x['spr'] for _, _, x in r.watches['w']}
        r.say(f'flights {sorted(f)}; hits {d}; pictures {sorted(p for p in spr if p > 370)}')
        ok = r.true(want in f, 'flight', want, sorted(f)) and r.ge(len(d), hits, 'hits')
        return ok and (lo is None or r.true(any(lo <= p <= hi for p in spr), 'pictures', f'{lo} to {hi}', sorted(spr)))
    return chk


@test('captain_shield_throws', 'down, down-back, back + LP: the low throw', features=F, p1=CAP, p2=FOE, original=True)
def _(s):
    begin(s, 260.0)
    s.p1.motion('214', 'LP', step=3)
    shots(s, 'low', 9, 4)
    end(s, 120)

    def chk(r):
        if s.original:
            return r.true(3 not in flights(r), 'the low flight', 'never', sorted(flights(r)))
        return flew(3, 450, 460)(r)
    s.check('the shield slides and hits', chk)


@test('captain_shield_throws', 'HP is the same low throw, and it reaches across the screen', features=F, p1=CAP, p2=FOE)
def _(s):
    s.place(-170.0, 170.0)
    begin(s, 330.0)
    s.p1.motion('214', 'HP', step=3)
    s.wait(8)
    shots(s, 'slide', 9, 3)
    end(s, 130)
    s.check('low', flew(3, 450, 460))


def close(title, cmd):
    @test('captain_shield_throws', title, features=F, p1=CAP, p2=FOE)
    def _(s):
        begin(s, 60.0)
        s.p1.motion(cmd, 'LP', step=3)
        end(s, 160)

        def chk(r):
            r.say(f'flights {sorted(flights(r))}; hits {drops(r)}')
            return r.eq(drops(r), [10], 'hits') and r.eq(sorted(flights(r)), [], 'flights')
        s.check('one hit of the arm, and he keeps the shield', chk)


close('up close the arm hits, low', '214')
close('up close the arm hits, his own straight one', '236')


@test('captain_shield_throws', 'blocked, from the other side of the screen', features=F, p1=FOE, p2=CAP)
def _(s):
    a, b = s.pt[0], s.pt[1]
    s.close_in(200.0)
    s.p1.guard('crouch')
    s.wait(10)
    s.watch('w', st=b.field(0x2B2), sub=b.field(0x2B3), hp=a.health, spr=b.field(0x144, 'u16'), act=a.act)
    s.p2.motion('214', 'LP', step=3)
    shots(s, 'blocked', 6, 4)
    s.wait(100)
    s.unwatch('w')

    def chk(r):
        r.say(f'flights {sorted(flights(r))}; chip {drops(r)}; Ryu {sorted(set(r.values("w", "act")))}')
        return r.true(3 in flights(r), 'flight', 3, sorted(flights(r))) and r.le(sum(drops(r)), 5, 'chip')
    s.check('low, blocked', chk)


@test('captain_shield_throws', 'in the air: the upward throw', features=F, p1=CAP, p2=FOE)
def _(s):
    begin(s, 260.0)
    s.p2.super_jump()
    s.wait(4)
    s.p1.jump()
    s.wait(5)
    s.p1.motion('214', 'LP', step=2)
    shots(s, 'up', 9, 4)
    end(s, 160)
    s.check('it goes up', flew(5, 390, 419, hits=0))


@test('captain_shield_throws', 'in the air: it hits a jumping opponent', features=F, p1=CAP, p2=FOE)
def _(s):
    begin(s, 200.0)
    s.p2.super_jump()
    s.wait(28)
    s.p1.jump()
    s.wait(3)
    s.p1.motion('214', 'HP', step=2)
    shots(s, 'uphit', 6, 4)
    end(s, 160)
    s.check('it hits', flew(5, 390, 419))


@test('captain_shield_throws', 'super jump: any number, as his own', features=F, p1=CAP, p2=FOE)
def _(s):
    a = s.pt[0]
    begin(s, 260.0)
    s.p1.super_jump()
    s.wait(12)
    s.p1.motion('214', 'HP', step=2)
    s.wait(8)
    s.snap('count', n=a.field(0x1D4))
    end(s, 200)
    s.check('not counted', lambda r: r.true(5 in flights(r), 'flight', 5, sorted(flights(r))) and r.eq(r['count.n'], 0, 'air specials'))


@test('captain_shield_throws', 'one a normal jump', features=F, p1=CAP, p2=FOE)
def _(s):
    a = s.pt[0]
    begin(s, 260.0)
    s.p1.jump()
    s.wait(5)
    s.p1.motion('214', 'HP', step=2)
    s.wait(8)
    s.snap('count', n=a.field(0x1D4))
    end(s, 160)
    s.check('counted', lambda r: r.true(5 in flights(r), 'flight', 5, sorted(flights(r))) and r.eq(r['count.n'], 1, 'air specials'))


@test('captain_shield_throws', 'a half circle back is still his Cartwheel', features=F, p1=CAP, p2=FOE)
def _(s):
    begin(s, 260.0)
    s.p1.motion('63214', 'LP', step=3)
    end(s, 120)

    def chk(r):
        sp = {d['sp'] for _, _, d in r.watches['w'] if d['act'] == 21}
        r.say(f'specials {sorted(sp)}')
        return r.true(sp and 7 not in sp, 'special', 'the Cartwheel', sorted(sp)) and r.true(not flights(r), 'shield', 'in hand', sorted(flights(r)))
    s.check('Cartwheel, shield in hand', chk)


@test('captain_shield_throws', 'not while the shield is away', features=F, p1=CAP, p2=FOE)
def _(s):
    begin(s, 260.0)
    s.p2.super_jump()                          # out of its way
    s.p1.jump()
    s.wait(5)
    s.p1.motion('236', 'LP', step=2)           # his own air one ends on the floor
    s.wait(35)
    s.poke_f(s.pt_addr(0, 0x34), -300.0)       # and he is not there to catch it
    s.wait(55)
    s.snap('n', st=s.pt[0].field(0x2B2), act=s.pt[0].act)
    s.p1.motion('214', 'LP', step=3)
    end(s, 40)

    def chk(r):
        n = sum(d['act'] == 21 and d['st'] and not d['sub'] for _, _, d in r.watches['w'])
        r.say(f'state and frames {spans(r)}')
        r.say(f'shield away {r["n.st"]}, act {r["n.act"]}; frames in the throw {n}')
        return r.eq(r['n.st'], 1, 'shield away') and r.eq(n, 0, 'throw')
    s.check('no throw', chk)


def spans(r):
    """Frames the shield spent in each state away from him, in order, and where it ended."""
    out = []
    w = r.watches['w']
    for (_, f, d), (_, g, _) in zip(w, w[1:]):
        k = d['sub'] if d['st'] else None
        if out and out[-1][0] == k:
            out[-1][1] += g - f
        else:
            out.append([k, g - f])
    return out


def back(title, x, cmd, air, state):
    @test('captain_shield_throws', title, features=F, p1=CAP, p2=FOE)
    def _(s):
        a = s.pt[0]
        s.place(x, x + 300.0)
        s.watch('w', st=a.field(0x2B2), sub=a.field(0x2B3), act=a.act, y=a.y)
        s.p1.seq([(5, [], 20)])
        s.p2.super_jump()                      # out of its way
        s.wait(6)
        if air:
            s.p1.jump()
            s.wait(5)
        s.p1.motion(cmd, 'LP', step=2)
        s.wait(8)
        shots(s, f'back{state}{"r" if x > -200 else "l"}', 12, 5)
        end(s, 60)

        def chk(r):
            sp = spans(r)
            r.say(f'state and frames {sp}')
            return (r.true(state in [k for k, _ in sp], 'flight', state, sp) and r.true(7 in [k for k, _ in sp], 'on its way back', 7, sp)
                    and r.true(0 not in [k for k, _ in sp], 'on the floor', 'never', sp) and r.eq(r['after.st'], 0, 'shield away'))
        s.check('back in his hand', chk)


back('low, past everyone: it comes back from the edge of the screen', -250.0, '214', False, 3)
back('low, a shorter way', -60.0, '214', False, 3)
back('his own straight one, the same', -250.0, '236', False, 1)
back('upward, past the top of the screen', -250.0, '214', True, 5)
back('upward, a shorter way', -60.0, '214', True, 5)


def high(title, cmd, state):
    @test('captain_shield_throws', title, features=F, p1=CAP, p2=FOE)
    def _(s):
        begin(s, 260.0)
        s.p1.super_jump()
        s.wait(12)
        s.p1.motion(cmd, 'HP', step=2)
        end(s, 170)

        def chk(r):
            r.say(f'state and frames {spans(r)}; away at the end {r["after.st"]}')
            return r.true(state in flights(r), 'flight', state, sorted(flights(r))) and r.eq(r['after.st'], 0, 'shield away')
        s.check('back in his hand', chk)


high('from a super jump, upward', '214', 5)
high('from a super jump, his own straight one', '236', 4)


def own(title, cmd, btn, sub, air):
    @test('captain_shield_throws', title, features=F, p1=CAP, p2=FOE)
    def _(s):
        begin(s, 260.0)
        if air:
            s.p1.jump()
            s.wait(5)
        s.p1.motion(cmd, btn, step=2)
        end(s, 140)
        s.check('his own flight', lambda r: r.true(sub in flights(r) and not flights(r) & {3, 5}, 'flight', sub, sorted(flights(r))))


own('his own: LP, straight', '236', 'LP', 1, False)
own('his own: HP, up', '236', 'HP', 2, False)
own('his own: air LP, down', '236', 'LP', 6, True)
own('his own: air HP, straight', '236', 'HP', 4, True)


def under(foe, name, pre, go, wait, passes):
    """The low shield and his own straight one, thrown into the same projectile."""
    for cmd, kind, state in (('214', 'low', 3), ('236', 'straight', 1)):
        gets = passes and kind == 'low'

        @test('captain_shield_throws', f'{kind} against {name}: {"hits them" if gets else "stopped"}',
              features=F, p1=CAP, p2=f'{foe}+jin+akuma')
        def _(s, cmd=cmd, kind=kind, state=state, gets=gets):
            a, b = s.pt[0], s.pt[1]
            s.place(-270.0, 270.0)
            s.neutral()
            s.p1.seq([(5, [], 20)])
            s.p2.seq(pre + go, wait=False)
            if wait:
                s.wait(wait)
            s.watch('w', st=a.field(0x2B2), sub=a.field(0x2B3), hp=b.health, me=a.health)
            s.p1.motion(cmd, 'LP', step=2)
            s.wait(12)
            shots(s, f'under_{foe}_{kind}', 6, 3)
            s.wait(80)
            s.unwatch('w')

            def chk(r):
                r.say(f'flights {sorted(flights(r))}; hits {drops(r)}')
                return r.true(state in flights(r), 'flight', state, sorted(flights(r))) and r.eq(len(drops(r)), int(gets), 'hits')
            s.check('the shield gets there' if gets else 'the shield is stopped', chk)


under('guile', "Guile's Sonic Boom", [(4, [], 110)], [(6, [], 2), (6, ['LP'], 5), (5, [], 1)], 116, True)
under('cyclops', "Cyclops' standing HP", [], [(5, [], 15), (5, ['HP'], 4), (5, [], 1)], 0, True)
under('iron_man', "Iron Man's standing HP", [], [(5, [], 15), (5, ['HP'], 4), (5, [], 1)], 0, True)
under('ryu', "Ryu's Hadoken", [], [(5, [], 9), (2, [], 2), (3, [], 2), (6, [], 2), (6, ['LP'], 4), (5, [], 1)], 0, False)
