"""Sakura's Haru Ichiban as in SFA3 (sakura_haru_ichiban, tools/haru_sfa3.py).

Down, down-forward, forward + LK+HK in her normal form (down, down-back, back twice
+ a kick in her dark form) plays the unused animation 22/11 for 1 bar, its sweeps twice: seven
rushing sweeps (hit record 0x52, guarded low) and a roundhouse (0x53, knocks away). The move
is special type 15 (+0x1E9), which no other move of hers uses, so the type tells it
apart from her own hypers (action 0x1D for all of them).

Teams: Sakura, Ryu, Ken against Ryu, Cable, Storm.
"""
from dsl import test, VS_STOP

FEAT = 'sakura_haru_ichiban'
TEAM = 'sakura+ryu+ken'
FOE = 'ryu+cable+storm'
HYPER = 0x1D
GUARD = 0x12
OURS = 15                     # pl_sp_type of the new move


def sp_type(s, side=0):
    return s.pt[side].field(0x1E9, 'u8')


def setup(s, bars=3):
    # The walk in leaves forward in the command buffer: forward, then down, down-
    # forward, forward reads as forward, down, down-forward (Ryu's Shin Shoryuken,
    # her dark Ashura Senkuu), so the stick rests first.
    s.meter(0, bars=bars)
    s.close_in(80)
    s.neutral()
    s.p1.seq([(5, [], 20)])


def dark_form(s):
    """Back, down, down-back + LK at 3 bars: her own change to the dark form."""
    s.meter(0, bars=3)
    s.p1.motion('421', 'LK')
    s.wait(20)
    s.neutral()


def play(s, cmd, buttons, tag='w', frames=200, **extra):
    s.snap('pre', bars=s.bars(0), hp=s.pt[1].health)
    s.watch(tag, act=s.pt[0].act, sp=sp_type(s), dark=s.pt[0].field(0xCC, 's32'), x=s.pt[0].x,
            hp=s.pt[1].health, myhp=s.pt[0].health,
            oact=s.pt[1].act, oy=s.pt[1].y, c0=s.pt[0].combo_cnt, c1=s.pt[1].combo_cnt, **extra)
    s.p1.motion(cmd, *buttons)
    s.wait(frames)
    s.unwatch(tag)
    s.snap('post', bars=s.bars(0), hp=s.pt[1].health)


def ours(r, tag='w'):
    return OURS in r.values(tag, 'sp') and HYPER in r.values(tag, 'act')


def combo(r, tag='w'):
    return max(r.values(tag, 'c0') + r.values(tag, 'c1') + [0])


def hits(r, tag='w'):
    return len(r.drops(tag, 'hp'))


def full_move(s):
    """The checks for a whole Haru Ichiban that hits."""
    if s.original:
        s.check('no new move', lambda r: r.true(OURS not in r.values('w', 'sp'), 'special type 15',
                                                'never (no SFA3 Haru)', r.values('w', 'sp')))
        return
    s.check('the move', lambda r: r.true(ours(r), 'action / special type', 'hyper (0x1D) with type 15',
                                         (sorted(set(r.values('w', 'act'))), sorted(set(r.values('w', 'sp'))))))
    s.check('1 bar', lambda r: r.eq(r['pre.bars'] - r['post.bars'], 1, 'bars spent (level 1 only)'))
    s.check('8 hits', lambda r: r.eq(hits(r), 8, "drops in side 2's health (7 sweeps, 1 roundhouse)"))
    s.check('combo', lambda r: r.ge(combo(r), 8, 'combo count'))
    def travel(r):
        xs = [d['x'] for _, _, d in r.watches.get('w', []) if d['act'] == HYPER]
        return r.true(bool(xs), "Sakura's travel during the move (x, units)", 'measured',
                      round(abs(xs[-1] - xs[0]), 1) if xs else None)
    s.check('travel', travel)
    def damage(r):
        hp = r.values('w', 'hp')
        hits = [a - b for a, b in zip(hp, hp[1:]) if b < a]
        # his lowest health: training mode refills it once the combo ends
        return r.true(bool(hp), 'damage to Ryu (total, each hit)', 'measured',
                      (r['pre.hp'] - min(hp), hits) if hp else None)
    s.check('damage', damage)
    s.check('knocked away', lambda r: r.true(max(r.values('w', 'oy') + [0]) > 20, "side 2's height",
                                             '> 20 (the roundhouse knocks him away)',
                                             max(r.values('w', 'oy') + [0])))


@test(FEAT, 'normal form: down, down-forward, forward + LK+HK; 8 hits, 1 bar', p1=TEAM, p2=FOE,
      original=True)
def _(s):
    setup(s)
    s.clip_start()
    play(s, '236', ['LK', 'HK'])
    s.clip_stop()
    s.shot('after')
    full_move(s)


@test(FEAT, 'dark form: down, down-back, back twice + LK; 8 hits, 1 bar', p1=TEAM, p2=FOE,
      original=True)
def _(s):
    dark_form(s)
    setup(s)
    play(s, '214214', ['LK'])
    full_move(s)
    # The command also holds her change out of the dark form (back, down, down-back
    # + LK): that is what the original game does with it.
    if not s.original:
        s.check('still dark', lambda r: r.eq(r.values('w', 'dark'), [1], 'dark form flag (+0xCC) throughout'))


@test(FEAT, 'the sweeps hit a standing guard', p1=TEAM, p2=FOE)
def _(s):
    setup(s)
    s.p2.guard('stand')
    s.wait(4)
    play(s, '236', ['LK', 'HK'])
    s.p2.release()
    s.check('the move', lambda r: r.true(ours(r), 'action / special type', 'hyper with type 15', None))
    s.check('guarding first', lambda r: r.true(GUARD in r.values('w', 'oact'), "side 2's action",
                                               'guard (0x12) at some point', sorted(set(r.values('w', 'oact')))))
    s.check('hit through it', lambda r: r.ge(combo(r), 8, 'combo count against a standing guard'))


@test(FEAT, 'a crouching guard blocks it', p1=TEAM, p2=FOE)
def _(s):
    setup(s)
    s.p2.guard('crouch')
    s.wait(4)
    play(s, '236', ['LK', 'HK'])
    s.p2.release()
    s.check('the move', lambda r: r.true(ours(r), 'action / special type', 'hyper with type 15', None))
    s.check('blocked', lambda r: r.le(combo(r), 0, 'combo count against a crouching guard'))
    s.check('guarded', lambda r: r.true(GUARD in r.values('w', 'oact'), "side 2's action", 'guard (0x12)',
                                        sorted(set(r.values('w', 'oact')))))


@test(FEAT, 'the first sweep beats a s.HP pressed as the flash ends', p1=TEAM, p2=FOE)
def _(s):
    # Ryu presses s.HP on the first frame after the flash. It starts 8 screen frames
    # later; the first sweep hits him 5 frames after that (13 after the flash),
    # before the s.HP is out, and she takes nothing. (The move keeps catch_ng_timer
    # up until the first sweep, so she can't be thrown before it.)
    setup(s)
    s.watch('w', act=s.pt[0].act, hp=s.pt[1].health, myhp=s.pt[0].health, oact=s.pt[1].act,
            stop=f'u8(0x{VS_STOP:08X})')
    s.p1.motion('236', 'LK', 'HK')
    s.until(f'u8(0x{VS_STOP:08X})~=0', 30, 'flash')
    s.until(f'u8(0x{VS_STOP:08X})==0', 120, 'flash over')
    s.mark('flash_over')
    s.p2.seq([(5, ['HP'], 1), (5, [], 1)] * 6, wait=False)
    s.wait(8)
    s.shot('ryu_hp')
    s.wait(110)
    s.unwatch('w')

    def first_drop(r, key):
        rows = r.col('w', key)
        return next((v for (_, a), (v, b) in zip(rows, rows[1:]) if b < a), None)   # the frame it fell

    def attacked(r):
        rows = r.col('w', 'oact')
        on = next((v for v, a in rows if a == 0x14), None)
        his = first_drop(r, 'hp')
        return r.true(on is not None and (his is None or on < his), "Ryu's s.HP (action 0x14)",
                      'starts before her first sweep hits', (on, his))
    s.check('Ryu attacks after the flash', attacked)

    def ok(r):
        mine, his = first_drop(r, 'myhp'), first_drop(r, 'hp')
        return r.true(mine is None or (his is not None and his < mine),
                      "Sakura's first damage", 'none, or after her first sweep hits', (mine, his))
    s.check('not hit first', ok)


@test(FEAT, 'DHC out: Ryu\'s Shinkuu Hadouken during it', p1=TEAM, p2=FOE)
def _(s):
    setup(s)
    s.watch('d', ryu=s.c[2].act)
    play(s, '236', ['LK', 'HK'], frames=40)
    s.p1.motion('236', 'LP', 'HP')
    s.wait(120)
    s.unwatch('d')
    s.check('Ryu came in with a hyper', lambda r: r.true(HYPER in r.values('d', 'ryu'), "Ryu's action",
                                                         'hyper (0x1D)', sorted(set(r.values('d', 'ryu')))))


@test(FEAT, 'DHC in: from Ryu\'s Shinkuu Hadouken into it', p1='ryu+sakura+ken', p2=FOE)
def _(s):
    setup(s)
    s.watch('d', act=s.c[2].act, sp=s.c[2].field(0x1E9, 'u8'))
    s.p1.motion('236', 'LP', 'HP')
    for _ in range(3):              # during the Shinkuu Hadouken, after its flash
        s.wait(25)
        s.p1.motion('236', 'LK', 'HK')
    s.wait(200)
    s.unwatch('d')
    def came_in(r):
        acts, sps = r.values('d', 'act'), r.values('d', 'sp')
        return r.true(OURS in sps and HYPER in acts, "Sakura's action / special type", 'hyper with type 15',
                      (sorted(set(acts)), sorted(set(sps))))
    s.check('Sakura came in with it', came_in)


# Her own hypers are unchanged: each comes out as its own special type (pl22_def.h).
OWN = [
    ('normal', 'Midare Zakura', '236', ['LP', 'HP'], 6),
    ('normal', 'Shinkuu Hadouken', '214', ['LP', 'HP'], 8),
    ('normal', 'Haru Ichiban (rising)', '214', ['LK', 'HK'], 14),
    ('dark', 'Midare Zakura', '236', ['LK', 'HK'], 6),
    ('dark', 'Shinkuu Hadouken', '236', ['LP', 'HP'], 11),
    ('dark', 'Haru Ichiban (rising)', '214', ['LK', 'HK'], 14),
]
for form, name, cmd, btns, typ in OWN:
    @test(FEAT, f'{form} form: her own {name} still comes out', p1=TEAM, p2=FOE)
    def _(s, form=form, cmd=cmd, btns=btns, typ=typ):
        if form == 'dark':
            dark_form(s)
        setup(s)
        play(s, cmd, btns, frames=150)
        s.check('a hyper', lambda r: r.true(HYPER in r.values('w', 'act'), 'action', 'hyper (0x1D)',
                                            sorted(set(r.values('w', 'act')))))
        s.check('her own', lambda r: r.true(typ in r.values('w', 'sp') and OURS not in r.values('w', 'sp'),
                                            'special type', f'{typ}, never 15', r.values('w', 'sp')))


@test(FEAT, 'demo: Haru Ichiban, with time to land', p1=TEAM, p2=FOE)
def _(s):
    """For the highlight video: from its first step (marked for record_sound.py), the whole move and
    the roundhouse's knock-away, then Sakura standing and Ryu landing and getting up."""
    from record_sound import dsl_mark
    s.clip_start()
    m = dsl_mark('demo-haru-ichiban-with-time-to-land')
    if m:
        s.touch(m)
    setup(s)
    s.wait(30)
    play(s, '236', ['LK', 'HK'], frames=330)
    s.clip_stop()
    s.neutral(60)
    full_move(s)


@test(FEAT, 'demo: cr.LK, s.HK, cancelled into Haru Ichiban', p1=TEAM, p2=FOE)
def _(s):
    """For the highlight video: crouching LK, standing HK, and the hyper input while the s.HK
    hits (a cancel), then the whole move and Ryu landing and getting up."""
    from record_sound import dsl_mark
    s.clip_start()
    m = dsl_mark('demo-cr-lk-s-hk-cancelled-into-haru-ichiban')
    if m:
        s.touch(m)
    a = s.pt[0]
    setup(s)
    s.wait(30)
    s.snap('pre', bars=s.bars(0), hp=s.pt[1].health)
    s.watch('w', act=a.act, sp=sp_type(s), hp=s.pt[1].health, oact=s.pt[1].act, oy=s.pt[1].y,
            c0=a.combo_cnt, c1=s.pt[1].combo_cnt)
    s.p1.seq([(2, ['LK'], 3), (2, [], 2)])                   # cr.LK
    s.until(f'{a.combo_cnt}>=1', 30, 'the cr.LK hits')
    s.p1.seq([(5, ['HK'], 3)])                               # s.HK
    s.until(f'{a.combo_cnt}>=2', 30, 'the s.HK hits')
    s.p1.motion('236', 'LK', 'HK')                           # cancelled into the hyper
    s.wait(330)
    s.unwatch('w')
    s.snap('post', bars=s.bars(0), hp=s.pt[1].health)
    s.clip_stop()
    s.check('the move', lambda r: r.true(ours(r), 'action / special type', 'hyper (0x1D) with type 15',
                                         (sorted(set(r.values('w', 'act'))), sorted(set(r.values('w', 'sp'))))))
    s.check('one combo', lambda r: r.true(combo(r) >= 10, 'combo count', '>= 10 (cr.LK, s.HK, 8 hits)', combo(r)))

    def damage(r):
        hp = r.values('w', 'hp')
        return r.true(bool(hp), 'damage to Ryu (total, each hit)', 'measured',
                      (r['pre.hp'] - min(hp), [x - y for x, y in zip(hp, hp[1:]) if y < x]) if hp else None)
    s.check('damage', damage)
