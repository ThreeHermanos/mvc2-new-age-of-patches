"""Rogue's +1 hyper bar (rogue_plus_bar, tools/rogue_plus_bar.py): Rogue on point drains a
Regeneration character (Anakaris, Jill, B.B. Hood, Dan, Dhalsim, Shuma-Gorath, Servbot)
with Power Drain (down, down-back, back + HK) or Goodnight Sugah (down, down-forward,
forward + LP+HP). With no red health she gains one level of gauge and no timer gauge is
made; at level 5 she gains nothing; during a Speed power she gains nothing; with red health
she regenerates as before. Goodnight Sugah adds no gauge of its own before its drain lets go,
so it shows the +1 bar going up a level from an empty fill. On the original game a drain at
full life gives nothing.
"""
from dsl import test, METER_LEVEL, METER_FILL

POWER = 0xCC              # u32: the power power_set gave (5 Regeneration)
TM_POWER_3 = 0x2D8        # u32: the Speed timer
TM_POWER_5 = 0x2E8        # u32: the Regeneration timer
TIMER_GAUGE_W = 0x8C28C720   # timer_gauge_w[6]: the power gauges made by Timer_Gauge_Set
TEAM = 'rogue+ryu+ken'
REGEN = ('anakaris', 'jill', 'bb_hood', 'dan', 'dhalsim', 'shuma_gorath', 'servbot')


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
    s.close_in(50)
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
           regen=s.pt[0].field(TM_POWER_5, 'u32'), tg=gauges())


def at_full_life(slug):
    @test('rogue_plus_bar', f'drain {slug} at full life: one more level, no timer gauge', p1=TEAM,
          p2=f'{slug}+ryu+ken', timeout=600, original=True)
    def _(s):
        drain(s, 1)
        s.check('the level', lambda r: r.eq(r['after.lv'], 1 if s.original else 2, 'gauge level'))
        s.check('no timer gauge', lambda r: r.eq(r['after.tg'], 0, 'timer gauges'))
        s.check('the power marker', lambda r: r.eq(r['after.power'], 0 if s.original else 5, 'power'))


for slug in REGEN:
    at_full_life(slug)


def from_level(bars, want):
    @test('rogue_plus_bar', f'drain Dhalsim at level {bars}: level {want}', p1=TEAM, p2='dhalsim+servbot+dan',
          timeout=600, original=True)
    def _(s):
        drain(s, bars)
        s.check(f'level {want}', lambda r: r.eq(r['after.lv'], bars if s.original else want, 'gauge level'))
        s.check('no timer gauge', lambda r: r.eq(r['after.tg'], 0, 'timer gauges'))


for bars, want in ((0, 1), (4, 5), (5, 5)):
    from_level(bars, want)


@test('rogue_plus_bar', 'drain Dhalsim with red health: Regeneration as before', p1=TEAM, p2='dhalsim+servbot+dan',
      timeout=600, original=True)
def _(s):
    drain(s, 1, red=True)
    s.check('no level', lambda r: r.eq(r['after.lv'], 1, 'gauge level'))
    s.check('Regeneration', lambda r: r.eq(r['after.power'], 5, 'power') and
            r.true(r['after.regen'] > 0, 'TM_POWER_5', '> 0', r['after.regen']))
    s.check('its timer gauge', lambda r: r.eq(r['after.tg'], 1, 'timer gauges'))


@test('rogue_plus_bar', 'Goodnight Sugah on Dhalsim at full life: its bar comes back as a level', p1=TEAM,
      p2='dhalsim+servbot+dan', timeout=900, original=True)
def _(s):
    drain(s, 2, sugah=True)
    s.check('the drain landed', lambda r: r.eq(r['after.power'], 0 if s.original else 5, 'power'))
    s.check('the level', lambda r: r.eq(r['after.lv'], 1 if s.original else 2, 'gauge level'))
    s.check('the fill', lambda r: r.eq(r['after.fill'], 0 if s.original else 1, 'gauge fill'))
    s.check('no timer gauge', lambda r: r.eq(r['after.tg'], 0, 'timer gauges'))


@test('rogue_plus_bar', 'drain Dhalsim during a Speed power: no bar', p1=TEAM, p2='dhalsim+servbot+dan',
      timeout=600, original=True)
def _(s):
    drain(s, 1, speed=True)
    s.check('sped up before the drain', lambda r: r.eq(r['before.sp'], 1, 'speed_up_flag'))
    s.check('no level', lambda r: r.eq(r['after.lv'], 1, 'gauge level'))
    s.check('no timer gauge', lambda r: r.eq(r['after.tg'], 0, 'timer gauges'))
