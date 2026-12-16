"""Chun-Li's Shichisei Senkuu Kyaku (chun_li_shichisei, tools/chun_li_shichisei.py):
in the air, down, down-forward, forward + LK+HK, 1 bar. Each test runs twice
(original=True): without the feature the air input never starts the hyper.
The dash is level, so against a standing Ryu it is input tiger-knee: the motion,
up-forward, the kicks on an early air frame.

pl_sp_type is +0x1E9 (11 = the hyper), routine_2 +6 (sp_shichisei: 1 start,
2 dash, 3 catch, 4 freeze, 5 fall, 6 landing), the animation +0x158 (no) and
+0x159 (group).
"""
from dsl import test, VS

FEAT = ['chun_li_shichisei']
P1, P2 = 'chun_li+ken+akuma', 'ryu+ken+akuma'
CLOCK = VS + 0x40                       # round_time (s8), +0x41 time_frame
STOP = VS + 6                           # game_stop


def watch(s):
    a, b = s.pt[0], s.pt[1]
    s.watch('w', sp=a.field(0x1E9), r1=a.r1, r2=a.r2, act=a.act, grp=a.field(0x159), no=a.field(0x158),
            x=a.x, y=a.y, bars=s.bars(0), hp2=b.health, r1b=b.r1, x2=b.x, y2=b.y,
            clock=f'u8(0x{CLOCK:08X})', tf=f'u8(0x{CLOCK + 1:08X})', stop=f'u8(0x{STOP:08X})')


def air_hyper(s, guard=False, bars=3, gap=170.0, rise=5):
    s.meter(0, bars=bars)
    s.close_in(gap)
    if guard:
        s.p2.guard('stand')
    s.snap('before', bars=s.bars(0), hp2=s.pt[1].health)
    watch(s)
    # tiger knee: the motion, up-forward to jump, the kicks on an early air frame
    # (the dash is level, so from higher up the kick passes over a standing opponent)
    s.p1.seq([(2, [], 2), (3, [], 2), (6, [], 2), (9, [], rise), (9, ['LK', 'HK'], 3)])


def ran(r):
    return 11 in r.values('w', 'sp') and 2 in [d['r2'] for _, _, d in r.watches.get('w', []) if d['sp'] == 11]


def phases(r):
    return sorted({d['r2'] for _, _, d in r.watches.get('w', []) if d['sp'] == 11 and d['act'] == 29})


@test('chun_li_shichisei', 'air QCF+LK+HK: dash, catch, freeze, knock-away, 1 bar', features=FEAT,
      p1=P1, p2=P2, original=True)
def _(s):
    air_hyper(s)
    s.wait(40)
    s.shot('freeze_early')
    s.wait(60)
    s.shot('stars')
    s.wait(50)
    s.shot('stars_more')
    s.wait(50)
    s.shot('stars_all')
    s.wait(100)
    s.snap('after', bars=s.bars(0), hp2=s.pt[1].health, x1=s.pt[0].x, x2=s.pt[1].x)
    s.unwatch('w')

    def chk(r):
        ph = phases(r)
        dmg = r['before.hp2'] - r['after.hp2']
        held = [d for _, _, d in r.watches.get('w', []) if d['sp'] == 11 and d['r2'] == 4]
        frames = len({g for _, g, d in r.watches.get('w', []) if d['sp'] == 11 and d['r2'] == 4})
        clock = sorted({(d['clock'], d['tf']) for d in held})
        r.say(f'phases {ph}; damage {dmg}; bars {r["before.bars"]} -> {r["after.bars"]}; '
              f'freeze game frames seen {frames}; clock during freeze {clock[:3]}..{clock[-3:]}; '
              f'stop during freeze {sorted({d["stop"] for d in held})}')
        if s.original:
            return r.true(not ran(r), 'the hyper (pl_sp_type 11)', 'never started', ph)
        return (r.true(4 in ph and 5 in ph, 'phases', 'catch, freeze (4) and fall (5)', ph)
                and r.eq(r['after.bars'], r['before.bars'] - 1, 'bars after')
                and r.ge(dmg, 20, 'damage to Ryu')
                and r.true(r['after.x2'] < r['after.x1'], 'Ryu after the knock-away',
                           'behind her, flung on backward as in MvC1 (she faces right)',
                           (r['after.x1'], r['after.x2'])))
    s.check('the hyper hits and costs a bar', chk)


@test('chun_li_shichisei', 'blocked: she bounces off (no catch)', features=FEAT, p1=P1, p2=P2, original=True)
def _(s):
    air_hyper(s, guard=True)
    s.wait(120)
    s.p2.release()
    s.unwatch('w')

    def chk(r):
        ph = phases(r)
        r.say(f'phases {ph}')
        if s.original:
            return r.true(not ran(r), 'the hyper', 'never started', ph)
        return r.true(5 in ph and 4 not in ph, 'phases', 'fall (5) without the freeze (4)', ph)
    s.check('a blocked dash bounces off', chk)


@test('chun_li_shichisei', 'no bar: the air input does not start it', features=FEAT, p1=P1, p2=P2)
def _(s):
    air_hyper(s, bars=0)
    s.wait(60)
    s.unwatch('w')
    s.check('no hyper without a bar', lambda r: r.true(11 not in r.values('w', 'sp'), 'pl_sp_type 11',
                                                        'never', sorted(set(r.values('w', 'sp')))))


@test('chun_li_shichisei', 'on the ground QCF+LK+HK is still Senretsu Kyaku', features=FEAT, p1=P1, p2=P2)
def _(s):
    s.meter(0, bars=3)
    watch(s)
    s.p1.motion('236', 'LK', 'HK')
    s.wait(90)
    s.unwatch('w')
    s.check('Senretsu Kyaku (pl_sp_type 4)', lambda r: r.true(4 in r.values('w', 'sp') and 11 not in r.values('w', 'sp'),
                                                               'pl_sp_type', '4, never 11',
                                                               sorted(set(r.values('w', 'sp')))))


@test('chun_li_shichisei', 'demo: air combo into Shichisei Senkuu Kyaku', features=FEAT, p1=P1, p2=P2)
def _(s):
    s.clip_start()
    from record_sound import dsl_mark
    m = dsl_mark('demo-air-combo-into-shichisei-senkuu-kyaku')
    if m: s.touch(m)
    # Her launcher (down-forward + HK), a super jump straight up (Ryu stays ahead of her),
    # j.LP and j.LK, then the hyper. The catch takes an airborne victim (pl_sp_catch_ck
    # asks only for an unguarded hit on a victim in hit reaction who isn't knocked down),
    # but the dash is level: each air hit lifts Ryu, so the hyper waits until she has
    # risen to within 40 units of him (it catches from about 50 below her to 75 above).
    a, b = s.pt[0], s.pt[1]
    s.meter(0, bars=3)
    s.close_in(80)
    s.neutral()
    watch(s)
    s.watch('c', cc=a.combo_cnt, y=a.y, y2=b.y, gap=s.dist(), r2=a.r2, sp=a.field(0x1E9))
    s.p1.seq([(3, [], 2), (3, ['HK'], 3), (5, [], 1)])        # down-forward + HK, her launcher
    s.until(f'{b.y}>8', 40, 'Ryu launched')
    s.p1.seq([(8, [], 3), (5, [], 1)])                       # super jump
    s.until(f'{a.y}>{b.y}-100', 60, 'near Ryu')
    s.p1.press('LP', frames=2)                               # j.LP
    s.until(f'{a.combo_cnt}>=2', 30, 'the j.LP hits')
    s.wait(6)
    s.p1.press('LK', frames=2)                               # j.LK
    s.until(f'{a.combo_cnt}>=3', 30, 'the j.LK hits')
    s.until(f'{a.y}>{b.y}-40', 40, 'level with Ryu')
    s.p1.motion('236', 'LK', 'HK')                           # Shichisei Senkuu Kyaku
    s.until(f'{a.field(0x1E9)}==11 and {a.r2}==4', 120, 'the catch and freeze')
    s.wait(120)
    s.shot('demo_freeze')
    s.until(f'{a.field(0x1E9)}==11 and {a.r2}==5', 200, 'the knock-away')
    s.until(f'{a.y}<=0.01 and {b.y}<=0.01', 300, 'both landed')
    s.wait(60)
    s.clip_stop()
    s.unwatch('c')
    s.unwatch('w')

    def combo(r):
        cc = max(r.values('c', 'cc') or [0])
        r.say(f'combo {cc} hits; phases {phases(r)}')
        return r.true(4 in phases(r) and cc >= 5, 'launcher, j.LP, j.LK, the contact hit and the knock-away in one combo',
                      '5 hits and the freeze', cc)
    s.check('the air combo ends in the catch and freeze', combo)
