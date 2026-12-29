"""Rogue: Gauge Up (rogue_plus_bar, tools/rogue_plus_bar.py): Rogue on point drains a picked
character with Power Drain (down, down-back, back + HK) or Goodnight Sugah (down, down-forward,
forward + LP+HP). She gains one level of gauge, healthy or hurt, and no timer gauge is made;
at level 5 she gains nothing; during a Speed power she gains nothing. A character who isn't
picked gives the power of the original game. Each character is drained on the patch of
their own. Goodnight Sugah adds no gauge of its own before its drain lets go, so it shows the
bar going up a level from an empty fill.
"""
from dsl import test, METER_LEVEL, METER_FILL
import quick_start
import rogue_plus_bar as rp

POWER = 0xCC              # u32: the power power_set gave (5 Regeneration, 6 the bar)
POWER_TYPE = 0x2A8        # u32: the character she drained (rogue_steal_moves)
TM_POWER_3 = 0x2D8        # u32: the Speed timer
TM_POWER_5 = 0x2E8        # u32: the Regeneration timer
TIMER_GAUGE_W = 0x8C28C720   # timer_gauge_w[6]: the power gauges made by Timer_Gauge_Set
TEAM = 'rogue+ryu+ken'
SLUG = {v: k for k, v in quick_start.BY_SLUG.items()}
GIVES = {8: 3, 0x17: 1, 0x26: 1}     # START: the power each gives in the original game
LEAP = 8                  # pl0a_sp_leap: her Shoryuken's pl_sp_type


def level():
    return f'u8(0x{METER_LEVEL:08X})'


def gauges():
    return '+'.join(f'(u32(0x{TIMER_GAUGE_W + 4 * i:08X})~=0 and 1 or 0)' for i in range(6))


def poke_rogue(s, off, size, value):
    s.steps.append({'op': 'poke_pt', 'side': 0, 'off': off, 'size': size, 'value': value})


def drain(s, bars, red=False, sugah=False, speed=False):
    """Set Rogue's gauge and life, walk in and drain the opponent's point, then wait until
    both can act."""
    s.meter(0, bars=bars)
    s.health(1)
    s.health(0)
    s.close_in(100)
    s.neutral()
    if red:
        poke_rogue(s, 0x420, 16, 100)
    if speed:
        poke_rogue(s, TM_POWER_3, 32, 600)       # a Speed power running
        s.wait(2)
    s.snap('before', lv=level(), sp=s.pt[0].field(0x200))
    if sugah:
        s.p1.motion('236', 'LP', 'HP')
        s.wait(240)
    else:
        s.p1.motion('214', 'HK')
        s.wait(30)
    s.neutral()
    s.snap('after', lv=level(), fill=f'u16(0x{METER_FILL:08X})', power=s.pt[0].field(POWER, 'u32'),
           regen=s.pt[0].field(TM_POWER_5, 'u32'), tg=gauges(), pt=s.pt[0].field(POWER_TYPE, 'u32'))


def bar(s, lv=2, power=6):
    s.check('the level', lambda r: r.eq(r['after.lv'], lv, 'gauge level'))
    s.check('the power', lambda r: r.eq(r['after.power'], power, 'power'))
    s.check('no timer gauge', lambda r: r.eq(r['after.tg'], 0, 'timer gauges'))


def picked(cid):
    @test('rogue_plus_bar', f'{cid:02X} {SLUG[cid]}, picked alone: one more level', p1=TEAM,
          features=[f'rogue_plus_bar.{SLUG[cid]}'], p2=f'{SLUG[cid]}+ryu+ken', timeout=600)
    def _(s):
        drain(s, 1)
        bar(s)


for cid in rp.IDS:
    picked(cid)


def start_list(cid):
    for red in (False, True):
        @test('rogue_plus_bar', f'the starting list, drain {SLUG[cid]} {"hurt" if red else "healthy"}', p1=TEAM,
              p2=f'{SLUG[cid]}+ryu+ken', timeout=600, original=True)
        def _(s, red=red):
            drain(s, 1, red=red)
            if s.original:
                s.check('the level', lambda r: r.eq(r['after.lv'], 1, 'gauge level'))
                s.check('the power', lambda r: r.eq(r['after.power'], GIVES[cid], 'power'))
            else:
                bar(s)


for cid in rp.START:
    start_list(cid)


def from_level(bars, want):
    @test('rogue_plus_bar', f'drain Cable at level {bars}: level {want}', p1=TEAM, p2='cable+servbot+dan', timeout=600)
    def _(s):
        drain(s, bars)
        bar(s, want)


for bars, want in ((0, 1), (4, 5), (5, 5)):
    from_level(bars, want)


@test('rogue_plus_bar', 'Goodnight Sugah on Cable: its bar comes back as a level', p1=TEAM,
      p2='cable+servbot+dan', timeout=900)
def _(s):
    drain(s, 2, sugah=True)
    bar(s)
    s.check('the fill', lambda r: r.eq(r['after.fill'], 1, 'gauge fill'))


@test('rogue_plus_bar', 'drain Cable during a Speed power: no bar', p1=TEAM, p2='cable+servbot+dan', timeout=600)
def _(s):
    drain(s, 1, speed=True)
    s.check('sped up before the drain', lambda r: r.eq(r['before.sp'], 1, 'speed_up_flag'))
    bar(s, 1)


@test('rogue_plus_bar', 'Dhalsim, not picked, with red health: Regeneration', p1=TEAM, p2='dhalsim+servbot+dan',
      timeout=600, original=True)
def _(s):
    drain(s, 1, red=True)
    s.check('no level', lambda r: r.eq(r['after.lv'], 1, 'gauge level'))
    s.check('Regeneration', lambda r: r.eq(r['after.power'], 5, 'power') and
            r.true(r['after.regen'] > 0, 'TM_POWER_5', '> 0', r['after.regen']))
    s.check('its timer gauge', lambda r: r.eq(r['after.tg'], 1, 'timer gauges'))


@test('rogue_plus_bar', 'Dhalsim, not picked, at full life: nothing', p1=TEAM, p2='dhalsim+servbot+dan',
      timeout=600, original=True)
def _(s):
    drain(s, 1)
    bar(s, 1, 0)


@test('rogue_plus_bar', 'Sentinel, always in armour: Super Armour', p1=TEAM, features=['rogue_plus_bar.all'],
      p2='sentinel+ryu+ken', timeout=600)
def _(s):
    drain(s, 1)
    s.check('no level', lambda r: r.eq(r['after.lv'], 1, 'gauge level'))
    s.check('Super Armour', lambda r: r.eq(r['after.power'], 4, 'power'))


@test('rogue_plus_bar', 'Ken with Borrowed Moves: the bar, and his Shoryuken', p1=TEAM,
      features=['rogue_plus_bar.ken', 'rogue_steal_moves'], p2='ken+guile+morrigan', timeout=1800)
def _(s):
    a = s.pt[0]
    drain(s, 1)
    s.wait(940)
    s.snap('end', pt=a.field(POWER_TYPE, 'u32'), lv=level())
    s.watch('m', act=a.act, sp=a.field(0x1E9))
    s.p1.seq([(2, [], 12)])
    s.p1.motion('236', 'HK')
    s.wait(120)
    s.unwatch('m')
    bar(s)
    s.check("Ken's id, and one bar only", lambda r: r.eq((r['after.pt'], r['end.pt'], r['end.lv']), (0x27, 0x27, 2), 'power_type, power_type, level'))
    s.check('the Shoryuken', lambda r: r.true(any(d['sp'] == LEAP and d['act'] == 21 for _, _, d in r.watches['m']), 'pl_sp_type 8', 'seen', None))
